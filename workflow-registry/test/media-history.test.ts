import {test} from "node:test";
import {createHash} from "node:crypto";
import assert from "node:assert/strict";
import {mkdtempSync,mkdirSync,rmSync,readdirSync,readFileSync,writeFileSync,utimesSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {History,type JobLike} from "../server/history.ts";
import {R2MediaStore,type MediaStore} from "../server/media-storage.ts";
import {loadRegistry} from "../server/registry.ts";
import {RenderLabRunner,type Prepared} from "../renderlab.ts";
import {readFailure} from "../server/failures.ts";
const app=loadRegistry().apps.find(a=>a.id==="fibo-edit-1")!;
const image=new Uint8Array([137,80,78,71,1,2,3]);
const result=new Uint8Array([137,80,78,71,4,5,6]);
const values={vgl:"test",image_1:{bytes:image,name:"reference.png",type:"image/png"}};
class MemoryMedia implements MediaStore {
  objects=new Map<string,{bytes:Uint8Array;contentType:string}>();
  failOutput=false;
  failDelete=false;
  reads=0;
  async put(run:string,file:string,bytes:Uint8Array,contentType:string){
    if(this.failOutput&&file.startsWith("out-"))throw new Error("storage unavailable");
    this.objects.set(run+"/"+file,{bytes:bytes.slice(),contentType});
  }
  async get(run:string,file:string){
    this.reads++;
    const v=this.objects.get(run+"/"+file);if(!v)throw new Error("not found");return v;
  }
  async removeRun(run:string){
    if(this.failDelete)throw new Error("storage unavailable");
    for(const k of this.objects.keys())if(k.startsWith(run+"/"))this.objects.delete(k);
  }
}
function job(id="gpu-job"):JobLike{
  const now=new Date();
  return {
    id,status:"succeeded",startedAt:now,completedAt:now,
    outputs:[{name:"result.png",type:"image",nodeId:"8",contentType:"image/png",toBytes:async()=>result}],
    error:null,wait:async()=>{},cancel:async()=>{},async *events(){}
  };
}
test("history saves input/output bytes separately, isolates owners, and deletes the run only",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const history=new History(dir,store);
    await assert.rejects(history.start(app,values,undefined,""));
    const entry=await history.start(app,values,undefined,"alice");
    assert.equal(await history.remove(entry.id,"alice"),false);
    assert.equal(store.objects.size,1);
    const completed=await history.follow(entry,job());
    assert.equal(completed.status,"succeeded");assert.equal(store.objects.size,2);
    assert.deepEqual(readdirSync(join(dir,entry.id)),["meta.json"]);
    const disk=JSON.parse(readFileSync(join(dir,entry.id,"meta.json"),"utf8"));
    assert.equal(disk.job,"gpu-job");assert.equal(disk.owner,"alice");
    const reloaded=new History(dir,store);
    assert.equal(reloaded.get(entry.id,"bob"),null);
    assert.equal(reloaded.get(entry.id,undefined as unknown as string),null);
    assert.equal(reloaded.list(undefined,300,"bob").length,0);
    assert.equal(await reloaded.file(entry.id,"out-01.png","bob"),null);
    assert.equal(await reloaded.file(entry.id,"../meta.json","alice"),null);
    assert.equal(store.reads,0);
    assert.deepEqual((await reloaded.file(entry.id,"out-01.png","alice"))?.bytes,result);
    assert.equal(await reloaded.remove(entry.id,"bob"),false);
    const other=await reloaded.start(app,values,undefined,"bob");
    assert.equal(await reloaded.remove(entry.id,"alice"),true);
    assert.equal(reloaded.get(entry.id,"alice"),null);
    assert.equal(store.objects.size,1);
    assert.ok(store.objects.has(other.id+"/input-image_1.png"));
  }finally{rmSync(dir,{recursive:true,force:true});}
});
test("proven interruption settles the original run without GPU or another render",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const history=new History(dir,store);const entry=await history.start(app,values,undefined,"alice");
    const recovery=new History(dir,store);
    assert.throws(()=>recovery.settleInterrupted(entry.id,"bob","gpu-job"),/recovered/);
    const failed=recovery.settleInterrupted(entry.id,"alice","gpu-job");
    assert.equal(failed.status,"failed");assert.equal(failed.job,"gpu-job");
    assert.match(failed.error?.message??"",/Try again/);
    assert.deepEqual((await history.file(entry.id,"input-image_1.png","alice"))?.bytes,image);
    const reopened=new History(dir,store);
    assert.equal(reopened.settleInterrupted(entry.id,"alice","gpu-job").status,"failed");
    assert.throws(()=>reopened.settleInterrupted(entry.id,"alice","other-job"),/identity mismatch/);
    // P4: a render canceled while still queued settles as canceled, never as a failure.
    const queued=await history.start(app,values,undefined,"alice");
    const settler=new History(dir,store);
    const canceled=settler.settleInterrupted(queued.id,"alice","queue-job",true);
    assert.equal(canceled.status,"canceled");assert.equal(canceled.error?.message,"Canceled");
    assert.equal(settler.settleInterrupted(queued.id,"alice","queue-job").status,"canceled");
  }finally{rmSync(dir,{recursive:true,force:true});}
});
test("a failed render carries the worker's reason as a fixed message",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const history=new History(dir,store);
    const a=await history.start(app,values,undefined,"alice");
    const stopped=new History(dir,store).settleInterrupted(a.id,"alice","job-a",false,readFailure({error:"gpu_stopped"}));
    assert.equal(stopped.error?.code,"gpu_stopped");assert.equal(stopped.error?.message,"The GPU stopped unexpectedly. Try again.");
    const b=await history.start(app,values,undefined,"alice");
    const node=new History(dir,store).settleInterrupted(b.id,"alice","job-b",false,readFailure({error:"render_error",node_type:"KSampler"}));
    assert.equal(node.error?.message,"The render failed at step KSampler. Try again or change the settings.");
    assert.equal(node.error?.class_type,"KSampler");
    // Anything unknown or unsafe falls back to the default message; free text never reaches the user.
    assert.equal(readFailure({error:"oops /etc/passwd"}),null);
    assert.deepEqual(readFailure({error:"render_error",node_type:"<script>"}),{error:"render_error"});
    const c=await history.start(app,values,undefined,"alice");
    const plain=new History(dir,store).settleInterrupted(c.id,"alice","job-c",false,readFailure(null));
    assert.equal(plain.error?.code,"not_finished");assert.equal(plain.error?.message,"Could not finish. Try again.");
  }finally{rmSync(dir,{recursive:true,force:true});}
});
test("failed archive remains recoverable from the existing GPU job",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const history=new History(dir,store);const entry=await history.start(app,values,undefined,"alice");
    store.failOutput=true;
    assert.equal((await history.follow(entry,job())).status,"archive_pending");
    assert.equal(history.get(entry.id,"alice")?.outputs.length,0);
    store.failOutput=false;
    const restarted=new History(dir,store);
    let recovered=0;
    restarted.resume(async(id)=>{assert.equal(id,"gpu-job");recovered++;return job(id);});
    for(let i=0;i<50&&restarted.get(entry.id,"alice")?.status!=="succeeded";i++)await new Promise(r=>setTimeout(r,10));
    assert.equal(restarted.get(entry.id,"alice")?.status,"succeeded");
    assert.equal(recovered,1);
    assert.equal(store.objects.size,2);
  }finally{rmSync(dir,{recursive:true,force:true});}
});
test("failed deletion hides the run and can be retried after restart",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const history=new History(dir,store);const entry=await history.start(app,values,undefined,"alice");
    await history.follow(entry,job());store.failDelete=true;
    await assert.rejects(history.remove(entry.id,"alice"));
    assert.equal(history.get(entry.id,"alice"),null);assert.equal(await history.file(entry.id,"out-01.png","alice"),null);
    store.failDelete=false;const restarted=new History(dir,store);
    assert.equal(await restarted.remove(entry.id,"bob"),false);
    assert.equal(await restarted.remove(entry.id,"alice"),true);assert.equal(store.objects.size,0);
  }finally{rmSync(dir,{recursive:true,force:true});}
});
test("R2 adapter verifies bytes, restricts paths and deletes only the selected run",async()=>{
  const objects=new Map<string,any>();let corrupt=false;
  const fake={async send(cmd:any){
    const i=cmd.input;assert.equal(i.Bucket,"renderlab-media");
    switch(cmd.constructor.name){
      case "PutObjectCommand":objects.set(i.Key,{...i,Body:Uint8Array.from(i.Body)});return {};
      case "GetObjectCommand":{const o=objects.get(i.Key);if(!o)throw new Error("not found");
        return {Metadata:o.Metadata,ContentType:o.ContentType,Body:{transformToByteArray:async()=>corrupt?new Uint8Array([0]):o.Body}};}
      case "ListObjectsV2Command":return {Contents:[...objects.keys()].filter(k=>k.startsWith(i.Prefix)).map(Key=>({Key})),IsTruncated:false};
      case "DeleteObjectCommand":objects.delete(i.Key);return {};
      default:throw new Error("unexpected command");
    }
  }};
  const store=new R2MediaStore(fake as any,"renderlab-media");
  const run="20261202-123456789-abcd";const other="20261202-123456789-bcde";
  await store.put(run,"out-01.png",result,"image/png");
  await store.put(other,"out-01.png",image,"image/png");
  assert.deepEqual((await store.get(run,"out-01.png")).bytes,result);
  await assert.rejects(store.put(run,"../escape.png",result,"image/png"));
  await assert.rejects(store.removeRun("../escape"));
  corrupt=true;await assert.rejects(store.put(run,"out-02.png",result,"image/png"),/checksum/);
  corrupt=false;await store.removeRun(run);
  assert.equal(objects.size,1);
  assert.deepEqual((await store.get(other,"out-01.png")).bytes,image);
});

test("shared runner archives original inputs before submission and preserves action identity",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const runner=Object.create(RenderLabRunner.prototype) as RenderLabRunner;
    let calls=0;
    runner.submit=async(workflowId,resolved,key)=>{
      calls++;
      assert.equal(workflowId,"fibo-edit-1");
      assert.equal(key,"stable-action");
      assert.deepEqual((resolved.image_1 as any).bytes,Buffer.from([9,8,7]));
      const original=[...store.objects.values()][0];
      assert.deepEqual(original.bytes,image);
      return job() as any;
    };
    const history=new History(dir,store);
    const prep:Prepared={model_id:"fibo-2",workflow_id:"fibo-edit-1",values:{vgl:"test"},
      uploads:[{input_id:"image_1",file_path:"prepared.png",content_type:"image/png",data_base64:Buffer.from([9,8,7]).toString("base64")}],
      metadata:{}};
    await assert.rejects(runner.runPreparedArchived(history,prep,"alice","stable-action",[]),/Original uploads/);
    const originals=[{id:"source",kind:"image" as const,bytes:image,name:"source.png",type:"image/png"}];
    const completed=await runner.runPreparedArchived(history,prep,"alice","stable-action",originals);
    assert.equal(completed?.status,"succeeded");
    assert.equal(completed?.variant,"lite");
    assert.equal(calls,1);
    const reopened=new History(dir,store);
    const duplicate=await runner.runPreparedArchived(reopened,prep,"alice","stable-action",originals);
    assert.equal(duplicate?.id,completed?.id);
    assert.equal(calls,1);
    assert.deepEqual((await reopened.file(completed!.id,"input-source.png","alice"))?.bytes,image);
    assert.equal(reopened.findAction("bob","stable-action"),null);
  }finally{rmSync(dir,{recursive:true,force:true});}
});

test("shared runner fails closed after ambiguous submission and does not resend",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const runner=Object.create(RenderLabRunner.prototype) as RenderLabRunner;
    let calls=0;runner.submit=async()=>{calls++;throw new Error("network error");};
    const history=new History(dir,store);
    const e=await runner.runArchived(history,app.id,values,"alice","ambiguous");
    assert.equal(e?.status,"lost");
    const reopened=new History(dir,store);
    const duplicate=await runner.runArchived(reopened,app.id,values,"alice","ambiguous");
    assert.equal(duplicate?.id,e?.id);
    assert.equal(calls,1);
  }finally{rmSync(dir,{recursive:true,force:true});}
});


test("a definite GPU proxy refusal is a clean failure, never an uncertain run",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const runner=Object.create(RenderLabRunner.prototype) as RenderLabRunner;
    const refuse=(code:string,httpStatus:number)=>async()=>{throw Object.assign(new Error("refused"),{code,httpStatus});};
    const history=new History(dir,store);
    let tries=0;
    runner.submit=(async()=>{tries++;return refuse("missing_asset",422)();}) as any;
    const refused=await runner.runArchived(history,app.id,values,"alice","refused");
    assert.equal(refused?.status,"failed");assert.equal(refused?.error?.message,"Could not start. Try again.");
    assert.equal(tries,1);  // never resent: the gateway refuses a reused key
    // P4: a proven-unstarted uncertain run settles as "Could not start" (no job), only when job-less.
    runner.submit=refuse("idempotency_key_reuse",422) as any;
    const uncertain=await runner.runArchived(history,app.id,values,"alice","proven");
    const settled=new History(dir,store).settleUnstarted(uncertain!.id,"alice");
    assert.equal(settled.status,"failed");assert.equal(settled.error?.message,"Could not start. Try again.");
    runner.submit=async()=>job() as any;
    const started=await runner.runArchived(history,app.id,values,"alice","started");
    assert.throws(()=>new History(dir,store).settleUnstarted(started!.id,"alice"),/has a job/);
    // A reused key may mean an earlier attempt exists: stays uncertain (recover, never resubmit).
    runner.submit=refuse("idempotency_key_reuse",422) as any;
    assert.equal((await runner.runArchived(history,app.id,values,"alice","reused"))?.status,"lost");
    runner.submit=refuse("queue_full",429) as any;
    assert.equal((await runner.runArchived(history,app.id,values,"alice","busy"))?.status,"lost");
  }finally{rmSync(dir,{recursive:true,force:true});}
});

test("durable checkpoint failure prevents submission and deleted actions cannot resurrect",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    let commits=0, submits=0, fail=true;
    const runner=Object.create(RenderLabRunner.prototype) as RenderLabRunner;
    runner.submit=async()=>{submits++;assert.ok(commits>=2);return job() as any;};
    const history=new History(dir,store,{checkpoint:()=>{commits++;if(fail)throw new Error("commit failed");}});
    await assert.rejects(runner.runArchived(history,app.id,values,"alice","first"),/commit failed/);
    assert.equal(submits,0);assert.equal(store.objects.size,0);
    fail=false;
    const completed=await runner.runArchived(history,app.id,values,"alice","second");
    assert.equal(completed?.status,"succeeded");assert.equal(submits,1);
    assert.equal(await history.remove(completed!.id,"alice"),true);
    const reloaded=new History(dir,store);
    assert.equal(reloaded.get(completed!.id,"alice"),null);
    await assert.rejects(runner.runArchived(reloaded,app.id,values,"alice","second"),/Action already recorded/);
    assert.equal(submits,1);
  }finally{rmSync(dir,{recursive:true,force:true});}
});

test("durable history recovers a known accepted job after an ambiguous submission",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const runner=Object.create(RenderLabRunner.prototype) as RenderLabRunner;
    let calls=0;runner.submit=async()=>{calls++;throw new Error("connection interrupted");};
    const history=new History(dir,store);
    const entry=await runner.runArchived(history,app.id,values,"alice","uncertain");
    assert.equal(entry?.status,"lost");assert.equal(calls,1);
    const reopened=new History(dir,store);
    await assert.rejects(reopened.recover(entry!.id,"bob",job("accepted-job")),/cannot be recovered/);
    const recovered=await reopened.recover(entry!.id,"alice",job("accepted-job"));
    assert.equal(recovered?.status,"succeeded");assert.equal(recovered?.job,"accepted-job");
    assert.equal(calls,1);
  }finally{rmSync(dir,{recursive:true,force:true});}
});
test("fast terminal job reads native timestamps from durable receipt",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-timing-"));
  try {
    const fast={...job(),startedAt:null,completedAt:null};
    const timed={...job(),startedAt:new Date("2026-12-03T02:00:00.000Z"),completedAt:new Date("2026-12-03T02:00:01.250Z")};
    const history=new History(dir,new MemoryMedia(),{recheck:async(id)=>{assert.equal(id,fast.id);return timed;}});
    const entry=await history.start(app,values,undefined,"timing-owner");
    const done=await history.follow(entry,fast);
    assert.equal(done.status,"succeeded");
    assert.equal(done.seconds,1.3);
    assert.equal(done.started,timed.startedAt.toISOString());
  }finally{rmSync(dir,{recursive:true,force:true});}
});
test("unavailable native timing remains null rather than a polling estimate",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-timing-"));
  try {
    const fast={...job(),startedAt:null,completedAt:null};
    const history=new History(dir,new MemoryMedia(),{recheck:async()=>fast});
    const entry=await history.start(app,values,undefined,"timing-owner");
    const done=await history.follow(entry,fast);
    assert.equal(done.status,"succeeded");
    assert.equal(done.seconds,null);
  }finally{rmSync(dir,{recursive:true,force:true});}
});

test("missing declared output or empty bytes cannot be acknowledged as success",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-partial-"));
  try{
    const media=new MemoryMedia();
    const history=new History(dir,media,{appInfo:()=>({outputs:["8","9"],nodes:9,classOf:()=>null})});
    const e=await history.start(app,values,undefined,"partial-owner");
    const partial=job();
    const pending=await history.follow(e,partial);
    assert.equal(pending.status,"archive_pending");
    assert.equal(pending.outputs.length,0);
    const empty={...partial,outputs:[...partial.outputs,{...partial.outputs[0],nodeId:"9",toBytes:async()=>new Uint8Array()}]};
    assert.equal((await history.recover(e.id,"partial-owner",empty))?.status,"archive_pending");
    const recovered={...partial,outputs:[...partial.outputs,{...partial.outputs[0],nodeId:"9"}]};
    const done=await history.recover(e.id,"partial-owner",recovered);
    assert.equal(done?.status,"succeeded");
    assert.equal(done?.job,partial.id);
    assert.equal(done?.outputs.length,2);
  }finally{rmSync(dir,{recursive:true,force:true});}
});

test("committed output recovery never contacts GPU frames or recheck",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-cold-recovery-"));
  try{
    const media=new MemoryMedia();
    let calls=0;
    const history=new History(dir,media,{frames:async function*(){calls++;throw new Error("GPU must remain off");},
      recheck:async()=>{calls++;throw new Error("GPU must remain off");}});
    const e=await new History(dir,media).start(app,values,undefined,"cold-owner");
    const completed={...job(),startedAt:null,completedAt:null};
    const done=await history.recover(e.id,"cold-owner",completed,true);
    assert.equal(done?.status,"succeeded");
    assert.equal(calls,0);
  }finally{rmSync(dir,{recursive:true,force:true});}
});

test("original reference manifest independently checks stored bytes and preserves legacy reads",async()=>{
 const dir=mkdtempSync(join(tmpdir(),"renderlab-checksum-"));const store=new MemoryMedia();
 try{
  const h=new History(dir,store);
  const e=await h.start(app,values,undefined,"alice");
  const f=e.inputs[0];
  assert.equal(f.sha256,createHash("sha256").update(image).digest("hex"));
  assert.equal(f.size_bytes,image.length);
  assert.deepEqual((await h.file(e.id,f.file,"alice"))?.bytes,image);
  const original=store.objects.get(e.id+"/"+f.file)!;
  store.objects.set(e.id+"/"+f.file,{...original,bytes:result});
  await assert.rejects(h.file(e.id,f.file,"alice"),/checksum/);
  store.objects.set(e.id+"/"+f.file,original);
  const path=join(dir,e.id,"meta.json");
  const disk=JSON.parse(readFileSync(path,"utf8"));
  delete disk.inputs[0].sha256;delete disk.inputs[0].size_bytes;
  writeFileSync(path,JSON.stringify(disk));
  assert.deepEqual((await new History(dir,store).file(e.id,f.file,"alice"))?.bytes,image);
  const other=await h.start(app,{},undefined,"bob","full",{originals:[{id:"image-1",kind:"image",name:"original.png",bytes:image,type:"image/png"}]});
  assert.equal(other.inputs[0].sha256,createHash("sha256").update(image).digest("hex"));
  assert.equal(other.inputs[0].size_bytes,image.length);
 }finally{rmSync(dir,{recursive:true,force:true});}
});

test("batch originals share exact scoped R2 objects, retain per-child checksums and delete only through the parent prefix",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-shared-"));
  const objects=new Map<string,any>();let inputPuts=0;
  const client={async send(cmd:any){
    const i=cmd.input;
    switch(cmd.constructor.name){
      case "PutObjectCommand":if(i.Key.startsWith("v1/batches/"))inputPuts++;objects.set(i.Key,{...i,Body:Uint8Array.from(i.Body)});return {};
      case "GetObjectCommand":{const o=objects.get(i.Key);if(!o)throw Object.assign(new Error("not found"),{name:"NoSuchKey"});return {Metadata:o.Metadata,ContentType:o.ContentType,Body:{transformToByteArray:async()=>o.Body}};}
      case "ListObjectsV2Command":return {Contents:[...objects.keys()].filter(k=>k.startsWith(i.Prefix)).map(Key=>({Key,Size:objects.get(Key).Body.length})),IsTruncated:false};
      case "DeleteObjectCommand":objects.delete(i.Key);return {};
      default:throw Error("unexpected");
    }
  }};
  try{
    const store=new R2MediaStore(client as any,"renderlab-media",dir);
    const h=new History(dir,store);const scope="a".repeat(64),otherScope="b".repeat(64);
    const first=await h.start(app,values,undefined,"alice","full",{sharedBatch:scope});
    const second=await h.start(app,values,undefined,"alice","full",{sharedBatch:scope});
    const other=await h.start(app,values,undefined,"bob","full",{sharedBatch:otherScope});
    assert.equal(inputPuts,2);
    await h.follow(first,job("job-one"));await h.follow(second,job("job-two"));
    assert.deepEqual((await h.file(second.id,"input-image_1.png","alice"))?.bytes,image);
    assert.equal(await h.file(first.id,"input-image_1.png","bob"),null);
    const report=await store.inspectBatch(scope,[first.id,second.id]);
    assert.equal(report.shared.length,1);assert.equal(report.children.every(x=>x.objects.length===1&&x.objects[0].file.startsWith("out-")),true);
    await h.remove(first.id,"alice");
    assert.deepEqual((await h.file(second.id,"input-image_1.png","alice"))?.bytes,image);
    await h.remove(second.id,"alice");await store.removeBatch(scope);
    assert.equal((await store.inspectBatch(scope,[first.id,second.id])).shared.length,0);
    assert.deepEqual((await h.file(other.id,"input-image_1.png","bob"))?.bytes,image);
  }finally{rmSync(dir,{recursive:true,force:true});}
});
test("creative prepared route guard precedes metadata and GPU admission; recovery retains route",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-creative-"));const store=new MemoryMedia();
  try{
    const history=new History(dir,store);
    const runner=new RenderLabRunner("https://gpu.example.test","https://prep.example.test",{token:"t",modalKey:"k",modalSecret:"s"});
    let submitted=0;
    runner.submit=async()=>{submitted++;return job() as any};
    const route={contractVersion:1 as const,catalogRevision:"a".repeat(64),requestHash:"b".repeat(64),
      appId:"edit-image",implementationId:"fibo-2",modelId:"fibo-2",modeId:"edit",workflowId:"fibo-edit-1",variant:"full" as const,batchCount:1};
    const prep:Prepared={model_id:"fibo-2",workflow_id:"fibo-edit-1",values:{vgl:"test"},uploads:[{input_id:"image_1",file_path:"ref.png",content_type:"image/png",data_base64:Buffer.from(image).toString("base64")}],metadata:{}};
    const originals=[{id:"image-1",kind:"image" as const,name:"ref.png",type:"image/png",bytes:image}];
    for(const mismatch of [{...prep,workflow_id:"fibo-edit-2"},{...prep,model_id:"other-model"}])
      await assert.rejects(runner.runPreparedArchived(history,mismatch,"alice","key",originals,"full",undefined,route),/Creative route mismatch/);
    await assert.rejects(runner.runPreparedArchived(history,prep,"alice","key",originals,"lite",undefined,route),/Creative route mismatch/);
    assert.equal(submitted,0);assert.equal(readdirSync(dir).length,0);
    store.failOutput=true;
    const entry=await runner.runPreparedArchived(history,prep,"alice","key",originals,"full",undefined,route);
    assert.equal(entry?.status,"archive_pending");assert.equal(submitted,1);
    assert.deepEqual(entry?.creative,route);
    const reloaded=new History(dir,store);
    assert.equal(reloaded.get(entry!.id,"bob"),null);
    assert.deepEqual(reloaded.get(entry!.id,"alice")?.creative,route);
    await assert.rejects(runner.runPreparedArchived(reloaded,prep,"alice","key",originals,"full",undefined,{...route,requestHash:"c".repeat(64)}),/identity mismatch/);
    assert.equal(submitted,1);
    store.failOutput=false;
    const recovered=await reloaded.recover(entry!.id,"alice",job());
    assert.equal(recovered?.status,"succeeded");assert.deepEqual(recovered?.creative,route);
    assert.equal(submitted,1);assert.equal(await reloaded.remove(entry!.id,"alice"),true);
    const tomb=JSON.parse(readFileSync(join(dir,entry!.id,"meta.json"),"utf8"));
    assert.equal(tomb.deleted,true);assert.deepEqual(tomb.creative,route);
  }finally{rmSync(dir,{recursive:true,force:true});}
});
test("P1 projection: every save reports its run, rows equal the library view and keep the owner",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const seen:string[]=[];
    const history=new History(dir,store,{checkpoint:(id)=>{if(id)seen.push(id);}});
    const entry=await history.start(app,values,undefined,"alice");
    await history.follow(entry,job());
    assert.ok(seen.length>=2&&seen.every(id=>id===entry.id));
    const [row]=history.projection([entry.id]) as any[];
    assert.equal(row.owner,"alice");assert.equal(row.status,"succeeded");
    assert.deepEqual(row.view,{...history.get(entry.id,"alice"),progress:null,queue:null,preview:null});
    assert.equal("owner" in row.view,false);assert.equal("actionHash" in row.view,false);
    // B3: exact R2 keys for every archived file, same layout as the media store.
    const files=[...row.view.inputs,...row.view.outputs].map((f:any)=>f.file);
    assert.ok(row.view.outputs.length>=1);
    assert.deepEqual(Object.keys(row.objects).sort(),files.sort());
    for(const f of files)assert.equal(row.objects[f],"v1/history/"+entry.id+"/"+f);
    assert.deepEqual(history.projection(["20991231-000000000-abcd"]),[{id:"20991231-000000000-abcd",owner:null}]);
    const all=new History(dir,store).projection() as any[];
    assert.deepEqual(all.map(r=>r.id),[entry.id]);
    assert.deepEqual(all[0].view,row.view);
  }finally{rmSync(dir,{recursive:true,force:true});}
});

test("P4 stage records the run once and builds the submitted graph with staged inputs",async()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const runner=Object.create(RenderLabRunner.prototype) as RenderLabRunner;
    runner.submit=async()=>{throw new Error("stage must never submit");};
    const history=new History(dir,store);
    const prep:Prepared={model_id:"fibo-2",workflow_id:"fibo-edit-1",values:{vgl:"test"},
      uploads:[{input_id:"image_1",file_path:"prepared.png",content_type:"image/png",data_base64:Buffer.from([9,8,7]).toString("base64")}],
      metadata:{}};
    const originals=[{id:"source",kind:"image" as const,bytes:image,name:"source.png",type:"image/png"}];
    const first=await runner.stagePreparedArchived(history,prep,"alice","stage-action",originals);
    assert.equal(first.entry?.status,"starting");
    assert.equal(first.entry?.job,null);
    assert.equal(first.stage!.files.length,1);
    assert.equal(first.stage!.files[0].name,"input-0.png");
    assert.deepEqual(Buffer.from(first.stage!.files[0].data_base64,"base64"),Buffer.from([9,8,7]));
    // The staged name is bound exactly where submit would bind the uploaded asset.
    const bound=Object.values(first.stage!.graph as Record<string,any>).filter(n=>JSON.stringify(n.inputs??{}).includes("input-0.png"));
    assert.equal(bound.length,1);
    assert.equal((await history.file(first.entry!.id,"input-source.png","alice"))?.bytes.length,image.length);
    // Outside the writer: same graph and staged inputs, nothing recorded.
    const outside=runner.prepareStage(prep);
    assert.deepEqual(outside,first.stage);
    assert.equal(history.findAction("alice","other-action"),null);
    const again=await runner.stagePreparedArchived(new History(dir,store),prep,"alice","stage-action",originals);
    assert.equal(again.entry?.id,first.entry?.id);
    assert.equal(again.stage,null);  // never staged (or rendered) twice
    const bad={...prep,uploads:[{...prep.uploads[0],content_type:"image/gif"}]};
    await assert.rejects(runner.stagePreparedArchived(history,bad,"alice","stage-gif",originals),/PNG, JPEG or WebP/);
    assert.equal(history.findAction("alice","stage-gif"),null);  // no run recorded for an input pools cannot take
  }finally{rmSync(dir,{recursive:true,force:true});}
});

test("FMEA F0b: an unreadable history entry makes 'no run' unknown, never 'none'",()=>{
  const dir=mkdtempSync(join(tmpdir(),"renderlab-unreadable-"));
  try{
    const history=new History(dir,{} as any);
    assert.deepEqual(history.unreadable(),[]);
    const id="20261212-120000000-abcd";
    mkdirSync(join(dir,id));
    assert.deepEqual(history.unreadable(),[id]);            // folder without meta.json, young: being written
    const old=new Date(Date.now()-120_000);utimesSync(join(dir,id),old,old);
    assert.deepEqual(history.unreadable(),[]);              // left over > 1 min: never a record (atomic write)
    writeFileSync(join(dir,id,"meta.json"),"{not json");
    assert.deepEqual(history.unreadable(),[id]);            // corrupt: unknown
    writeFileSync(join(dir,id,"meta.json"),JSON.stringify({id,owner:"bob"}));
    assert.deepEqual(history.unreadable(),[]);
  }finally{rmSync(dir,{recursive:true,force:true});}
});
test("GPU never started: the recorder's real request becomes a final failed job with the fixed message",async()=>{
  // Fixture pinned by model-infra test_fault_injection.StartFailureClaims (real _render_direct + real recorder).
  const fixture=JSON.parse(readFileSync(new URL("../../model-infra/contracts/gpu_start_failure_chain.json",import.meta.url),"utf8"));
  const dir=mkdtempSync(join(tmpdir(),"renderlab-history-"));const store=new MemoryMedia();
  try{
    const run=await new History(dir,store).start(app,values,undefined,"alice");
    const failed=new History(dir,store).settleInterrupted(run.id,"alice","job-s",false,readFailure(fixture.failure));
    assert.equal(failed.status,"failed");assert.equal(failed.error?.code,"gpu_unavailable");
    assert.equal(failed.error?.message,"No GPU could be started in time. Try again in a minute.");
    // Final: settling again (a late or repeated report) changes nothing.
    const again=new History(dir,store).settleInterrupted(run.id,"alice","job-s");
    assert.equal(again.status,"failed");assert.equal(again.error?.code,"gpu_unavailable");
  }finally{rmSync(dir,{recursive:true,force:true});}
});
