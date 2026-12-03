/** Operator-only live qualification. Synthetic fixtures only; never list or delete other runs. */
import assert from "node:assert/strict";
import {spawnSync,spawn} from "node:child_process";
import {createHash} from "node:crypto";
import {createInterface} from "node:readline";
import {fileURLToPath} from "node:url";
import {mkdtempSync,readFileSync,rmSync,writeFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {History,type JobLike} from "../server/history.ts";
import {R2MediaStore,type MediaStore} from "../server/media-storage.ts";
import {loadRegistry} from "../server/registry.ts";

if(process.env.R2_BUCKET_NAME!=="renderlab-media")throw new Error("Qualification requires the dedicated renderlab-media bucket");
const media=R2MediaStore.fromEnv();
const interrupted=process.argv[2]==="--interrupt";
const prolonged=process.argv.includes("--prolonged");
const root=interrupted?process.argv[3]:mkdtempSync(join(tmpdir(),"renderlab-r2-"));
const owner="synthetic-qualification";
const app=loadRegistry().apps.find(a=>a.id==="fibo-edit-1")!;
const source=new Uint8Array(readFileSync(new URL("../models/fibo-2/tests/fixtures/source.png",import.meta.url)));
const output=new Uint8Array(readFileSync(new URL("../models/fibo-2/tests/fixtures/ref.png",import.meta.url)));
const now=new Date();
const fakeJob:JobLike={id:"qualification-synthetic-job",status:"succeeded",startedAt:now,completedAt:now,
  outputs:[{name:"result.png",type:"image",nodeId:"8",contentType:"image/png",toBytes:async()=>output}],
  error:null,wait:async()=>{},cancel:async()=>{},async *events(){}};
if(process.argv.includes("--aged-offline")){
  // Separate isolated history and real R2. Model seven elapsed days by
  // advancing persisted timestamps; do not wait seven days or disrupt R2.
  let id:string|undefined;
  try{
    const key="aged-recovery";
    const hashed=createHash("sha256").update(JSON.stringify([owner,key])).digest("hex");
    const entry=await new History(root,media).start(app,{vgl:"Synthetic qualification",image_1:{bytes:source,name:"source.png",type:"image/png"}},undefined,owner,"full",{actionKey:hashed});
    id=entry.id;
    const unavailable:MediaStore={put:async()=>{throw new Error("Injected storage unavailable");},
      get:(run,file)=>media.get(run,file),removeRun:run=>media.removeRun(run)};
    const first=await new History(root,unavailable).recover(id,owner,fakeJob);
    assert.equal(first?.status,"archive_pending");
    const metadata=join(root,id,"meta.json");
    const saved=JSON.parse(readFileSync(metadata,"utf8"));
    const old=new Date(Date.now()-7*24*3600*1000).toISOString();
    saved.created=old;saved.started=old;saved.finished=old;
    writeFileSync(metadata,JSON.stringify(saved));
    for(let i=0;i<3;i++){
      const pending=await new History(root,unavailable).recover(id,owner,fakeJob,true);
      assert.equal(pending?.status,"archive_pending");
      assert.equal(pending?.job,fakeJob.id);
      assert.equal(pending?.outputs.length,0);
    }
    const proof=join(root,"verified-output.png");
    writeFileSync(proof,output);
    const request={action:"recover",owner,key,job_id:fakeJob.id,committed_job:{
      id:fakeJob.id,status:"succeeded",started_at:old,completed_at:old,outputs:[{
        name:"result.png",type:"image",node_id:"8",content_type:"image/png",
        size_bytes:output.length,sha256:createHash("sha256").update(output).digest("hex"),local_file:proof}]}};
    // Use the exact native history child with intentionally unreachable GPU URLs.
    const child=spawn(process.execPath,["--experimental-strip-types","server/history-service.ts"],{
      cwd:fileURLToPath(new URL("..",import.meta.url)),env:{...process.env,RENDERLAB_HISTORY_DIR:root,
        RENDERLAB_GPU_URL:"https://invalid.invalid",RENDERLAB_PREP_URL:"https://invalid.invalid",
        RENDERLAB_INFERENCE_TOKEN:"qualification-only",MODAL_KEY:"qualification-only",MODAL_SECRET:"qualification-only"},
      stdio:["pipe","pipe","inherit"]});
    const exit=new Promise<number|null>((resolve,reject)=>{child.once("error",reject);child.once("close",resolve);});
    child.stdin.write(JSON.stringify(request)+"\n");
    let result:any;
    for await(const line of createInterface({input:child.stdout})){
      const m=JSON.parse(line);
      if(m.checkpoint)child.stdin.write("committed\n");
      else if(m.result!==undefined){result=m.result;child.stdin.end();}
      else throw new Error("Isolated history service failed");
    }
    assert.equal(await exit,0);
    assert.equal(result?.status,"succeeded");
    assert.equal(result?.id,id);
    assert.equal(result?.job,fakeJob.id);
    assert.deepEqual((await media.get(id,"out-01.png")).bytes,output);
    assert.deepEqual((await media.get(id,"input-image_1.png")).bytes,source);
    console.log("PASS: seven-day-old archive recovered through exact native CPU history child, unavailable GPU URL, same job, real R2 hashes");
    assert.equal(await new History(root,media).remove(id,owner),true);
    for(const file of ["input-image_1.png","out-01.png"])
      await assert.rejects(media.get(id,file),(e:any)=>e?.$metadata?.httpStatusCode===404 || e?.name==="NoSuchKey");
    id=undefined;
  }finally{
    if(id)await media.removeRun(id);
    rmSync(root,{recursive:true,force:true});
  }
  console.log("QUALIFIED: aged archive recovery with isolated injected outage");
  process.exit(0);
}
if(interrupted){
  // Terminate the isolated CPU child after a real verified R2 write, before
  // history can mark the archive complete. No production service is stopped.
  const crashing:MediaStore={
    put:async(run,file,bytes,type)=>{
      await media.put(run,file,bytes,type);
      if(file.startsWith("out-"))process.exit(91);
    },
    get:(run,file)=>media.get(run,file),
    removeRun:run=>media.removeRun(run)
  };
  const history=new History(root,crashing);
  await history.recover(process.argv[4],owner,fakeJob);
  throw new Error("Expected interrupted output archive");
}
let id:string|undefined;
try{
  const h=new History(root,media);
  const e=await h.start(app,{vgl:"Synthetic qualification",image_1:{bytes:source,name:"source.png",type:"image/png"}},undefined,owner);
  id=e.id;
  console.log("PASS: input archived and checksum verified");
  const child=spawnSync(process.execPath,["--experimental-strip-types",fileURLToPath(import.meta.url),"--interrupt",root,id],{stdio:"inherit"});
  assert.equal(child.status,91,"child must exit at archive checkpoint");
  const pending=new History(root,media).get(id,owner);
  assert.equal(pending?.status,"archive_pending","archive must remain pending after interruption");
  assert.equal(pending?.job,fakeJob.id);
  assert.deepEqual((await media.get(id,"out-01.png")).bytes,output);
  console.log("PASS: CPU child terminated after verified R2 copy; pending metadata and same job survived");
  const unavailable:MediaStore={
    put:async()=>{throw new Error("Injected storage outage");},
    get:(run,file)=>media.get(run,file),
    removeRun:run=>media.removeRun(run)
  };
  const failed=await new History(root,unavailable).recover(id,owner,fakeJob);
  assert.equal(failed?.status,"archive_pending");
  assert.equal(failed?.job,fakeJob.id);
  if(prolonged){
    // A bounded, repeated denial of storage access to this isolated synthetic
    // run. Real provider credentials and availability are left untouched.
    const multi:JobLike={...fakeJob,outputs:[...fakeJob.outputs,
      {...fakeJob.outputs[0],name:"second.png",nodeId:"9",toBytes:async()=>source}]};
    const opts={appInfo:()=>({outputs:["8","9"],nodes:9,classOf:()=>null})};
    const partialStore:MediaStore={
      put:async(run,file,bytes,type)=>{
        if(file==="out-02.png")throw new Error("Injected sustained outage");
        await media.put(run,file,bytes,type);
      },
      get:(run,file)=>media.get(run,file),
      removeRun:run=>media.removeRun(run)
    };
    const first=await new History(root,partialStore,opts).recover(id,owner,multi);
    assert.equal(first?.status,"archive_pending");
    assert.equal(first?.outputs.length,0);
    assert.deepEqual((await media.get(id,"out-01.png")).bytes,output);
    assert.equal(await new History(root,media).file(id,"out-01.png",owner),null);
    const started=Date.now();
    for(let i=0;i<3;i++){
      await new Promise(r=>setTimeout(r,20000));
      const reopened=new History(root,unavailable,opts);
      const pending=await reopened.recover(id,owner,multi);
      assert.equal(pending?.status,"archive_pending");
      assert.equal(pending?.job,fakeJob.id);
      assert.equal(pending?.outputs.length,0);
      console.log("PASS: isolated outage attempt",i+1,"elapsed",Math.round((Date.now()-started)/1000),"seconds");
    }
    const missing=await new History(root,media,opts).recover(id,owner,fakeJob);
    assert.equal(missing?.status,"archive_pending");
    const complete=await new History(root,media,opts).recover(id,owner,multi);
    assert.equal(complete?.status,"succeeded");
    assert.equal(complete?.job,fakeJob.id);
    assert.equal(complete?.outputs.length,2);
    assert.deepEqual((await media.get(id,"out-02.png")).bytes,source);
    console.log("PASS: sustained fault, partial output hidden, missing declared output rejected, same job restored with real R2");
    assert.equal(await new History(root,media).remove(id,owner),true);
    for(const file of ["input-image_1.png","out-01.png","out-02.png"])
      await assert.rejects(media.get(id,file),(e:any)=>e?.$metadata?.httpStatusCode===404 || e?.name==="NoSuchKey");
    console.log("PASS: all three synthetic R2 objects verified absent");
    id=undefined;
  } else {
  const recovered=await new History(root,media).recover(id,owner,fakeJob);
  assert.equal(recovered?.status,"succeeded");
  assert.equal(recovered?.job,fakeJob.id);
  console.log("PASS: injected outage retained pending archive; same synthetic job recovered with real R2");
  const reopened=new History(root,media);
  assert.deepEqual((await reopened.file(id,"out-01.png",owner))?.bytes,output);
  assert.deepEqual((await reopened.file(id,"input-image_1.png",owner))?.bytes,source);
  assert.equal(await reopened.file(id,"out-01.png","different-owner"),null);
  assert.equal(await reopened.remove(id,"different-owner"),false);
  console.log("PASS: restart retrieval and owner isolation, without GPU");
  assert.equal(await reopened.remove(id,owner),true);
  for(const filename of ["out-01.png","input-image_1.png"]){
    await assert.rejects(media.get(id,filename),(e:any)=>e?.$metadata?.httpStatusCode===404 || e?.name==="NoSuchKey");
  }
  console.log("PASS: both test objects removed and verified absent");
  }
}catch(e){
  // Do not expose provider diagnostics, endpoints, or credentials.
  console.error("Qualification failed:",e instanceof Error?e.name:"Error",e instanceof assert.AssertionError?e.stack?.split("\n").slice(0,2).join(" "):"");
  process.exitCode=1;
}finally{
  if(id){try{await media.removeRun(id);}catch{console.error("Synthetic run cleanup failed; inspect run",id);process.exitCode=1;}}
  rmSync(root,{recursive:true,force:true});
}