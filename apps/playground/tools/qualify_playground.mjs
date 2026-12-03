/** P6 bounded real HTTP smoke. Six synthetic jobs max, no retries or user deletion. */
import {randomUUID,createHash,randomInt} from "node:crypto";
import {writeFileSync,readFileSync,existsSync} from "node:fs";
import {setTimeout as sleep} from "node:timers/promises";
const fullMulti=process.argv.includes("--full-multiref");
if(!process.argv.includes("--execute")){console.log(fullMulti?"Dry run: two Full synthetic 3/4-reference jobs via loopback, no replay":"Dry run: six synthetic paid jobs via loopback playground, no replay");process.exit(0)}
const base="http://127.0.0.1:3300";
const refs=Array.from({length:4},(_,i)=>readFileSync(new URL("p6-ref-"+i+".png",import.meta.url)));
const mask=readFileSync(new URL("p6-mask.png",import.meta.url));
const plan=fullMulti?[3,4]:[0,1,2,3,4,5];
const journal=process.env.P6_JOURNAL;if(!journal)throw Error("Dedicated P6_JOURNAL required");
if(!process.argv.includes("--resume")&&existsSync(journal))throw Error("Journal already exists; use --resume, never replay");
const results=process.argv.includes('--resume')?JSON.parse(readFileSync(journal,'utf8')):[];
function save(){writeFileSync(journal,JSON.stringify(results,null,2))}
async function request(path,opts={},ms=100000){
 const r=await fetch(base+path,{...opts,signal:AbortSignal.timeout(ms)});
 if(!r.ok)throw Error(path+" HTTP "+r.status);
 return r;
}
function body(p,files,id){const f=new FormData();f.append("envelope",JSON.stringify(id?{...p,actionId:id}:p));for(const [field,items] of Object.entries(files))items.forEach((b,i)=>f.append("file:"+field,new Blob([b],{type:"image/png"}),"p6-"+field+"-"+i+".png"));return f}
for(const count of plan){
 const bi=count===5,workflow=bi?"birefnet-remove-background":count?"fibo-edit-"+count:"fibo-generate";
 const previous=results.find(r=>r.workflow===workflow);if(previous?.deleted)continue;
 const id=previous?.id??randomUUID();
 const p={modelId:bi?"birefnet":"fibo-2",modeId:bi?workflow:count?"edit":"generate",variant:bi||fullMulti?"full":"lite",values:bi?{}:{instruction:count?"Arrange the colored shapes into a clean geometric composition.":"Create a minimal red geometric sculpture on white.",seed:previous?.seed??randomInt(1,2147483647),steps:4,...(!count?{width:512,height:512}:{})}};
 const files=bi?{image:[refs[0]]}:count?{images:refs.slice(0,count),...(count===1?{mask:[mask]}:{})}:{inspiration:[refs[0]]};
 if(previous?.variant&&previous.variant!==p.variant)throw Error("Journal variant mismatch; never replay");if(fullMulti&&previous&&!previous.variant)throw Error("Full qualification requires a Full-specific journal");
 const row=previous??{id,workflow,variant:p.variant,seed:p.values.seed,phase:"planned",preview:false,progress:false};if(!previous)results.push(row);save();
 console.log("START",workflow,id);
 if(!previous){
 const valid=await (await request("/api/validate",{method:"POST",body:body(p,files)})).json();
 if(!valid.valid||valid.workflowId!==workflow)throw Error("Validation mismatch");
 row.phase="dispatching";save();
 const start=Date.now();
 try{const r=await request("/api/actions",{method:"POST",body:body(p,files,id)},65000);const v=await r.json();if(r.status!==202||v.actionId!==id)throw Error("Wrong submission identity");row.postMs=Date.now()-start;console.log("POST",workflow,row.postMs,"ms");}
 catch(e){row.postError=String(e);console.log("POST response uncertain; retain same action",id)}
 save();
 }else console.log("RESUME original action",id);
 let state,livePending=null;
 const deadline=Date.now()+240000;
 while(Date.now()<deadline){
  try{state=await(await request("/api/actions/"+id,{},45000)).json();}catch(e){console.log("Status unavailable",id);await sleep(2000);continue}
  if(state.actionId!==id)throw Error("Identity mismatch");
  if(state.phase!==row.phase){row.phase=state.phase;row.runId=state.runId;row.jobId=state.jobId;save();console.log("STATE",workflow,state.phase,state.runId,state.jobId)}
  if(state.phase==="succeeded")break;
  if(["failed","canceled","recoverable","uncertain"].includes(state.phase))throw Error("Original action needs inspection: "+id+" "+state.phase);
  if(state.cancelAvailable&&!livePending){
   livePending=(async()=>{try{const l=await(await request("/api/actions/"+id+"/live",{},45000)).json();if(l.progress){row.progress=true;console.log("PROGRESS",workflow,l.progress.fraction)}if(l.preview?.data){const bytes=Buffer.from(l.preview.data,"base64");if(bytes.length>0){row.preview=true;console.log("PREVIEW",workflow,bytes.length)}}save()}catch{}finally{livePending=null}})();
  }
  await sleep(1800);
 }
 if(state?.phase!=="succeeded")throw Error("Timed out; do not resubmit "+id);
 row.runId=state.runId;row.jobId=state.jobId;row.seconds=state.executionSeconds;
 const detail=await(await request("/api/history/"+state.runId)).json();
 if(!detail.verified||detail.workflow!==workflow||detail.actionId!==id||detail.variant!==p.variant||!detail.canDelete)throw Error("History verification failed");
 for(const f of detail.outputs){
  const bytes=Buffer.from(await(await request("/api/history/"+state.runId+"/file?file="+encodeURIComponent(f.file))).arrayBuffer());
  if(bytes.length!==f.sizeBytes||createHash("sha256").update(bytes).digest("hex")!==f.sha256)throw Error("Archive checksum mismatch");
 }
 for(const f of detail.inputs){
  const m=/^input-(.+)-(\d+)\./.exec(f.file);if(!m)throw Error("Unexpected original identity");
  const expected=files[m[1]]?.[Number(m[2])-1];
  const got=Buffer.from(await(await request("/api/history/"+state.runId+"/file?file="+encodeURIComponent(f.file))).arrayBuffer());
  if(!expected||!got.equals(expected))throw Error("Original bytes mismatch");
 }
 if(detail.inputs.length!==Object.values(files).flat().length||!detail.outputs.length)throw Error("Media count mismatch");
 row.verified=true;save();console.log("PASS",workflow,"GPU seconds",row.seconds,"originals",detail.inputs.length,"outputs",detail.outputs.length);
 // Only delete exact just-created synthetic run, correlated to this unique action.
 const del=await(await request("/api/history/"+state.runId,{method:"DELETE"})).json();
 if(!del.deleted||del.id!==state.runId)throw Error("Deletion not confirmed");
 row.deleted=true;save();console.log("DELETE PASS",workflow);
}
console.log(fullMulti?"FULL 3/4 REFERENCE QUALIFICATION PASSED":"ALL SIX PASSED");
