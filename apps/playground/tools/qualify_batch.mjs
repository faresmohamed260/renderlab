/** Explicit paid batch smoke. One journal; never dispatch a previously recorded action. */
import assert from "node:assert/strict";
import {randomUUID,createHash} from "node:crypto";
import {readFileSync,writeFileSync,existsSync} from "node:fs";
import {setTimeout as sleep} from "node:timers/promises";
const journal=process.env.RL_BATCH_JOURNAL,execute=process.argv.includes("--execute"),resume=process.argv.includes("--resume");
if(!execute&&!resume){console.log("Dry run: three FIBO Lite batches of four children, synthetic originals only");process.exit(0)}
assert(journal,"Dedicated RL_BATCH_JOURNAL required");
assert(!(execute&&resume));
assert(resume?existsSync(journal):!existsSync(journal),"Existing journal must be resumed, never replayed");
const rows=resume?JSON.parse(readFileSync(journal,"utf8")):[];
const root="http://127.0.0.1:3300",save=()=>writeFileSync(journal,JSON.stringify(rows,null,2));
const refs=[0,1].map(i=>readFileSync(new URL("p6-ref-"+i+".png",import.meta.url))),mask=readFileSync(new URL("p6-mask.png",import.meta.url));
const sha=b=>createHash("sha256").update(b).digest("hex");
async function request(path,opts={},ms=100000){const r=await fetch(root+path,{...opts,signal:AbortSignal.timeout(ms)});if(!r.ok)throw Error(path+" HTTP "+r.status);return r}
function form(p,files,id){const f=new FormData();f.append("envelope",JSON.stringify(id?{...p,actionId:id}:p));for(const [k,items] of Object.entries(files))items.forEach((b,i)=>f.append("file:"+k,new Blob([b],{type:"image/png"}),k+"-"+i+".png"));return f}
for(const count of [0,1,2]){
 const workflow=count?"fibo-edit-"+count:"fibo-generate",old=rows.find(r=>r.workflow===workflow);
 if(old?.deleted)continue;
 // Resume must not start any additional batch not already recorded.
 if(resume&&!old)break;
 const row=old??{workflow,id:randomUUID(),phase:"planned",count:4,variant:"lite",seed:2147483646};
 const p={modelId:"fibo-2",modeId:count?"edit":"generate",variant:row.variant,batchCount:4,values:{instruction:count?"Create a blue geometric sculpture from the supplied references.":"A red geometric cube on a white studio background.",seed:row.seed,steps:2,...(!count?{width:512,height:512}:{})}};
 const files=count?{images:refs.slice(0,count),...(count===1?{mask:[mask]}:{})}:{};
 if(!old){
  const v=await(await request("/api/validate",{method:"POST",body:form(p,files)})).json();assert(v.valid&&v.workflowId===workflow);
  rows.push(row);row.phase="dispatching";save();console.log("SUBMIT",workflow,row.id);
  const start=Date.now();try{const res=await request("/api/actions",{method:"POST",body:form(p,files,row.id)},65000);const ack=await res.json();assert.equal(res.status,202);assert.equal(ack.actionId,row.id);row.postMs=Date.now()-start;console.log("ACK",row.postMs,"ms")}catch(e){row.postError=String(e);console.log("Uncertain acknowledgment; inspect same action")};save();
 }
 let state,deadline=Date.now()+15*60*1000;
 while(Date.now()<deadline){
  try{state=await(await request("/api/actions/"+row.id,{},55000)).json()}catch(e){console.log("Status unavailable",String(e));await sleep(3000);continue}
  assert.equal(state.actionId,row.id);assert.equal(state.batchCount,4);
  const snapshot=JSON.stringify([state.phase,state.children?.map(c=>[c.phase,c.runId,c.jobId])]);
  if(snapshot!==row.last){row.last=snapshot;row.phase=state.phase;row.children=state.children;save();console.log("STATE",workflow,state.phase,state.completedCount,state.children?.map(c=>c.phase).join(","))}
  if(state.phase==="succeeded")break;
  if(["partial","failed","canceled","recoverable","uncertain","deleted"].includes(state.phase))throw Error("Batch needs inspection: "+row.id+" "+state.phase);
  await sleep(2500);
 }
 assert.equal(state?.phase,"succeeded","No terminal success; never replay");
 assert.equal(state.completedCount,4);assert.equal(state.children.length,4);assert.equal(state.outputs.length,4);
 assert.deepEqual(state.children.map(c=>c.seed),[2147483646,2147483647,1,2]);
 assert.equal(new Set(state.children.map(c=>c.jobId)).size,4);assert.equal(new Set(state.children.map(c=>c.runId)).size,4);
 for(const child of state.children){
  const detail=await(await request("/api/history/"+child.runId)).json();assert(detail.verified&&detail.batchId===row.id);assert.equal(detail.workflow,workflow);assert.equal(detail.parameters.seed,child.seed);assert.equal(detail.inputs.length,Object.values(files).flat().length);assert.equal(detail.outputs.length,1);
  for(const f of detail.inputs){const m=/^input-(.+)-(\d+)\./.exec(f.file);assert(m);const expected=files[m[1]]?.[Number(m[2])-1];const bytes=Buffer.from(await(await request("/api/history/"+child.runId+"/file?file="+encodeURIComponent(f.file))).arrayBuffer());assert(expected&&bytes.equals(expected));assert.equal(sha(bytes),f.sha256)}
  const out=child.outputs[0],bytes=Buffer.from(await(await request("/api/actions/"+row.id+"/file?file="+encodeURIComponent(out.file))).arrayBuffer());assert.equal(bytes.length,out.sizeBytes);assert.equal(sha(bytes),out.sha256);
 }
 row.verified=true;row.executionSeconds=state.executionSeconds;save();console.log("VERIFIED",workflow,row.executionSeconds,"GPU seconds");
 const del=await(await request("/api/actions/"+row.id,{method:"DELETE"},260000)).json();assert(del.deleted&&del.id===row.id);
 row.deleted=true;save();console.log("DELETED",workflow);
}
console.log("Batch qualification finished",rows.map(r=>[r.workflow,r.verified,r.deleted]));