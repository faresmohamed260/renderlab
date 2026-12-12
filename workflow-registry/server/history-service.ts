/** Native Modal CPU history entrypoint, using the existing SDK and History.
 * One writer; no public HTTP or browser-supplied identity.
 * Parent commits the volume synchronously before acknowledging state transitions.
 */
import {readSync,writeSync,existsSync,readFileSync} from "node:fs";
import {join} from "node:path";
import {createHash} from "node:crypto";
import {RenderLabRunner,type Prepared} from "../renderlab.ts";
import {R2MediaStore} from "./media-storage.ts";
import type {OriginalMedia,JobLike} from "./history.ts";
import {readFailure,errorCode} from "./failures.ts";
import {assertCreativeRoute} from "./creative-route.ts";
let pending=Buffer.alloc(0);
function line():string {
  const chunks:Buffer[]=[];
  for(;;){
    const newline=pending.indexOf(10);
    if(newline>=0){chunks.push(pending.subarray(0,newline));pending=pending.subarray(newline+1);return Buffer.concat(chunks).toString("utf8");}
    if(pending.length)chunks.push(pending);
    const buf=Buffer.allocUnsafe(65536), n=readSync(0,buf,0,buf.length,null);
    if(!n)throw new Error("History control pipe closed");
    pending=buf.subarray(0,n);
  }
}
const emit=(value:unknown)=>writeSync(1,JSON.stringify(value)+"\n");
async function reply(value:unknown){
  await new Promise<void>((resolve,reject)=>process.stdout.write(JSON.stringify(value)+"\n",e=>e?reject(e):resolve()));
}
let projectRun:(id:string)=>unknown=()=>null;
// The parent commits first, then (best effort) updates the P1 library index from this row.
function checkpoint(runId?:string){emit({checkpoint:true,...(runId?{library:projectRun(runId)}:{})});if(line()!=="committed")throw new Error("Durable checkpoint failed");}
function required(name:string){const v=process.env[name];if(!v)throw new Error("Missing service configuration");return v;}
async function main(request:any){
  if(request.action==="library_project"){
    // Trusted writer only (no owner): rows for the given run IDs, or every run when ids is null.
    const ids=request.ids;
    if(ids!==null&&(!Array.isArray(ids)||ids.length>500||ids.some((i:unknown)=>typeof i!=="string"||!/^\d{8}-\d{9}-[a-f0-9]{4}$/.test(i))))throw new Error("Invalid library projection request");
    const {History}=await import("./history.ts");
    const {loadRegistry}=await import("./registry.ts");
    const {apps}=loadRegistry();
    const history=new History(required("RENDERLAB_HISTORY_DIR"),{} as any,{appInfo:(id)=>{const app=apps.find(a=>a.id===id);return app?{outputs:app.outputs.map(o=>o.node),nodes:Object.keys(app.graph??{}).length,classOf:(node:string)=>(app.graph as any)?.[node]?.class_type??null}:undefined;}});
    return history.projection(ids??undefined);
  }
  const owner=request.owner;
  if(typeof owner!=="string"||!owner.trim()||owner.length>200)throw new Error("Trusted owner required");
  const runner=new RenderLabRunner(required("RENDERLAB_GPU_URL"),required("RENDERLAB_PREP_URL"),{
    token:required("RENDERLAB_INFERENCE_TOKEN"),modalKey:required("MODAL_KEY"),modalSecret:required("MODAL_SECRET")});
  const media=R2MediaStore.fromEnv();
  const history=runner.createHistory(required("RENDERLAB_HISTORY_DIR"),media,checkpoint);
  projectRun=(id)=>{try{return history.projection([id])[0]??null;}catch{return null;}};
  const action=request.action;
  if(action==="batch_shared_inspect")return media.inspectBatch(request.batch_parent,request.runs);
  if(action==="batch_shared_delete"){await media.removeBatch(request.batch_parent);return true;}
  if(action==="list")return history.list(undefined,300,owner);
  if(action==="get")return history.get(request.id,owner);
  if(action==="file"){
    const file=await history.file(request.id,request.file,owner);
    return file?{data_base64:Buffer.from(file.bytes).toString("base64"),content_type:file.contentType}:null;
  }
  if(action==="delete"){
    // Refuse ambiguous and incomplete runs. A verified terminal run alone is eligible.
    if(!/^\d{8}-\d{9}-[a-f0-9]{4}$/.test(request.id))throw new Error("Invalid run ID");
    const metaPath=join(required("RENDERLAB_HISTORY_DIR"),request.id,"meta.json");
    const raw=existsSync(metaPath)?JSON.parse(readFileSync(metaPath,"utf8")):null;
    if(raw&&(raw.id!==request.id||raw.owner!==owner))return false;
    if(raw?.sharedBatch&&raw.sharedBatch!==request.batch_parent)throw new Error("Delete through parent batch");
    const entry=history.get(request.id,owner)??raw;
    if(entry?.deleted)return false;
    if(entry?.sharedBatch&&entry.sharedBatch!==request.batch_parent)throw new Error("Delete through parent batch");
    if(entry&&!["succeeded","failed","canceled"].includes(entry.status)&&!(entry.status==="deleting"&&entry.sharedBatch===request.batch_parent))throw new Error("Resolve outstanding job before deletion");
    if(entry?.job && (!/^[0-9a-fA-F-]{36}$/.test(entry.job) ||
      !existsSync(join(required("RENDERLAB_HISTORY_DIR"),"..","acks",entry.job+".json"))))
      throw new Error("Recover and acknowledge the archived job before deletion");
    return history.remove(request.id,owner);
  }
  if(typeof request.key!=="string"||!request.key||request.key.length>200)throw new Error("Stable action key required");
  // Owner-scoped gateway key; Python uses the same hash to resolve existing claims.
  const key=createHash("sha256").update(JSON.stringify([owner,request.key])).digest("hex");
  const existing=history.findAction(owner,key);
  if(action==="recover"){
    // FMEA F0b: "no run" only when every history entry could be read; otherwise the answer is unknown.
    if(!existing){if(history.unreadable().length)throw new Error("History entry unreadable; run existence unknown");return null;}
    if(["succeeded","failed","canceled"].includes(existing.status))return existing;
    // P4: trusted Python parent proved no GPU job exists for this action (gateway claim + queue).
    if(request.unstarted===true)return history.settleUnstarted(existing.id,owner);
    if(typeof request.job_id!=="string")return existing;
    if(request.interrupted_job===request.job_id)return history.settleInterrupted(existing.id,owner,request.job_id,false,readFailure(request.failure));
    // R7 / O1: a render the user canceled before an image existed (trusted render recorder only, from R2 evidence).
    if(request.canceled_job===request.job_id)return history.settleInterrupted(existing.id,owner,request.job_id,true);
    if(request.recovery_blocked)return existing;
    if(request.committed_job){
      // Only the trusted Python parent can supply verified local paths; it
      // strips caller-supplied recovery metadata before reading Modal state.
      const c=request.committed_job;
      if(c.id!==request.job_id || c.status!=="succeeded")throw new Error("Recovery identity mismatch");
      const job:JobLike={id:c.id,status:"succeeded",error:null,
        startedAt:c.started_at?new Date(c.started_at):null,completedAt:c.completed_at?new Date(c.completed_at):null,
        outputs:c.outputs.map((o:any)=>({name:o.name,type:o.type,nodeId:o.node_id,contentType:o.content_type,
          toBytes:async()=>{
            const bytes=readFileSync(o.local_file);
            if(bytes.length!==o.size_bytes||createHash("sha256").update(bytes).digest("hex")!==o.sha256)
              throw new Error("Committed output checksum mismatch");
            return bytes;
          }})),
        wait:async()=>{},cancel:async()=>{},async *events(){}};
      return history.recover(existing.id,owner,job,true);
    }
    return history.recover(existing.id,owner,await runner.jobs().get(request.job_id));
  }
  if(action!=="run"&&action!=="batch_prepare"&&action!=="render_stage"&&action!=="render_prepare")throw new Error("Unknown history action");
  // P4: render_prepare runs OUTSIDE the writer (render waiter, empty scratch history): it prepares and
  // builds the staged graph but records nothing. Sources from earlier runs need the archive: the writer does those.
  if(action==="render_prepare"&&(request.originals??[]).some((o:any)=>o.source))return {prepared:null,stage:null};
  if(existing&&action!=="render_prepare"){
    if(JSON.stringify(existing.creative??null)!==JSON.stringify(request.creative??null))throw new Error("Creative action identity mismatch");
    return action==="render_stage"?{entry:existing,stage:null}:existing;
  }
  const originals:OriginalMedia[]=[];
  for(const item of request.originals??[]){
    let bytes:Uint8Array, type:string;
    if(item.source){
      const file=await history.file(item.source.run,item.source.file,owner);
      if(!file)throw new Error("Owned source media not found");
      bytes=file.bytes; type=file.contentType;
    }else{
      bytes=Buffer.from(item.data_base64??"","base64");type=item.type;
    }
    originals.push({id:item.id,kind:item.kind,name:item.name,bytes,type});
  }
  // Trusted server supplies model inputs; optional explicit source bindings inject
  // original bytes from R2 before the existing model-specific CPU preparation.
  let prep:Prepared;
  if(request.prepared)prep=request.prepared;
  else{
    const inputs=structuredClone(request.inputs??{});
    for(const binding of request.bindings??[]){
      const original=originals.find(o=>o.id===binding.original_id);
      if(!original)throw new Error("Unknown original binding");
      if(!/^[a-z][a-z0-9_]*$/.test(binding.field)||["constructor","prototype","__proto__"].includes(binding.field))throw new Error("Invalid source binding");
      const data=Buffer.from(original.bytes).toString("base64");
      if(binding.index===undefined)inputs[binding.field]=data;
      else {
        if(!Number.isInteger(binding.index)||binding.index<0||binding.index>31)throw new Error("Invalid source binding index");
        const list=inputs[binding.field]??=[];
        if(!Array.isArray(list))throw new Error("Source binding requires list");
        list[binding.index]=data;
      }
    }
    prep=await runner.prepare(request.model_id,inputs);
  }
  if(request.variant!==undefined&&request.variant!=="full"&&request.variant!=="lite")throw new Error("Invalid model variant");
  if(request.creative){
    assertCreativeRoute(request.creative,request.model_id,prep.workflow_id,request.variant);
    assertCreativeRoute(request.creative,prep.model_id,prep.workflow_id,request.variant);
  }
  if(action==="batch_prepare")return prep;
  if(action==="render_prepare")return {prepared:prep,stage:runner.prepareStage(prep,request.variant,request.creative)};
  if(action==="render_stage")return runner.stagePreparedArchived(history,prep,owner,key,originals,request.variant,request.batch_parent,request.creative);
  return runner.runPreparedArchived(history,prep,owner,key,originals,request.variant,request.batch_parent,request.creative);
}
const failed={error:"History action failed; inspect durable state before retry"};
// FMEA: a step that knows why it failed (e.g. the prompt server's reason) passes its code, never its text.
const failedWith=(e:unknown)=>{const code=errorCode(e);return code?{...failed,code}:failed;};
if(process.env.RENDERLAB_HISTORY_SERVE==="1"){
  // P4 warm worker: module loading (~1.5 s) is paid once per container, not per action. The Python
  // parent sends only actions that finish all their work before replying, one at a time; every action
  // still builds a fresh History from disk. Any failure ends the worker (the next action starts a new one).
  for(;;){
    let request:any;
    try{request=JSON.parse(line());}catch{break;}
    projectRun=()=>null;
    try{await reply({result:await main(request)});}catch(e){await reply(failedWith(e));process.exit(1);}
  }
}else{
  try{await reply({result:await main(JSON.parse(line()))});}catch(e){await reply(failedWith(e));process.exitCode=1;}
}
