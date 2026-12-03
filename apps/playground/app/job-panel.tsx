"use client";
import {useEffect,useState} from "react";
import {Button} from "@astryxdesign/core/Button";
import {terminal,labels,type ActionView,type LiveView} from "../lib/action-view";
export function JobPanel({id,action,setAction,clear}:{id:string;action:ActionView|null;setAction:(a:ActionView)=>void;clear:()=>void}){
 const [live,setLive]=useState<LiveView|null>(null);
 const [note,setNote]=useState("");
 const [pending,setPending]=useState(false);
 const [confirmDelete,setConfirmDelete]=useState(false);
 const [cancelRequested,setCancelRequested]=useState(false);
 const [connection,setConnection]=useState("Checking status");
 const [outputIndex,setOutputIndex]=useState(0);
 const [clock,setClock]=useState(()=>Date.now());
 useEffect(()=>{const t=setInterval(()=>setClock(Date.now()),1000);return()=>clearInterval(t)},[]);

 useEffect(()=>{
  let alive=true;let timer:ReturnType<typeof setTimeout>|undefined;let relayBusy=false;let ended=false;
  const controller=new AbortController();
  async function poll(){
   try{
    const r=await fetch("/api/actions/"+id,{cache:"no-store",signal:controller.signal});const v=await r.json();
    if(!r.ok||v.actionId!==id)throw Error();
    if(!alive)return;setAction(v);setConnection("Status verified");
    if(terminal(v.phase)){ended=true;setLive(null);return}
    if(v.cancelAvailable&&!relayBusy){
     relayBusy=true;
     void (async()=>{try{
      const lr=await fetch("/api/actions/"+id+"/live",{cache:"no-store",signal:controller.signal});const l=await lr.json();
      if(alive&&!ended&&lr.ok)setLive(prev=>{const same=prev?.childIndex===l.childIndex;return {childIndex:l.childIndex,progress:l.progress&&(!same||!prev?.progress||l.progress.fraction>=prev.progress.fraction)?l.progress:same?prev?.progress??null:null,preview:l.preview??(same?prev?.preview??null:null),queue:l.queue??null}});
     }catch{/* optional live data */}finally{relayBusy=false}})();
    }
   }catch{if(alive)setConnection("Status unavailable — reconnecting")}
   if(alive)timer=setTimeout(poll,1800);
  }
  void poll();return()=>{alive=false;controller.abort();if(timer)clearTimeout(timer)}
 },[id,setAction]);
 async function command(op:"cancel"|"recover"){
  setPending(true);setNote("");
  try{const r=await fetch("/api/actions/"+id+"/"+op,{method:"POST"});const v=await r.json();
   if(op==="cancel"){setCancelRequested(v.requested===true);setNote(v.reason??(v.requested?"Cancellation requested; awaiting terminal confirmation.":"Cancellation not confirmed."))}
   else if(r.ok){setAction(v);setNote("Same-action recovery requested. No new render.")}
   else setNote(v.error??"Recovery unavailable.");
  }catch{setNote("Response unavailable. Inspect current action; do not resubmit.")}finally{setPending(false)}
 }
 const phase=action?.phase??"dispatching";
 const isBatch=!!action?.batchCount;
 const out=action&&(terminal(action.phase)||action.phase==="recoverable")?action.outputs[outputIndex]??null:null;
 const currentLive=!isBatch||live?.childIndex===action?.activeChildIndex?live:null;
 const preview=currentLive?.preview;
 const src=out?"/api/actions/"+id+"/file?file="+encodeURIComponent(out.file):preview?"data:"+preview.type+";base64,"+preview.data:null;
 return <div className="flex flex-col gap-4">
  <div className="preview job-preview">{src?<img src={src} alt={out?"Verified generated output":"Live preview"}/>:<><h3>{labels[phase]??phase}</h3><p className="muted">{connection}</p>{["dispatching","preparing_or_waiting","starting","queued"].includes(phase)&&<p className="muted">Cloud preparation and GPU cold start can take longer than inference.</p>}</>}</div>
  <div className="flex items-center justify-between gap-2"><strong>{labels[phase]??phase}</strong><span className="muted">{out?"Verified archive":preview?"Live preview":connection}</span></div>
  {!isBatch&&!terminal(phase)&&<div><progress aria-label="Inference progress" max={1} value={live?.progress?.fraction??undefined} className="job-progress"/><p className="muted">{live?.progress?Math.round(live.progress.fraction*100)+"% · "+(live.progress.node??"Executing"):"Progress not reported"}{live?.progress?.steps?" · "+live.progress.step+"/"+live.progress.steps:""}</p></div>}
  {isBatch&&<div className="flex flex-col gap-2"><strong>Batch · {action?.completedCount??0}/{action?.batchCount} settled</strong><progress aria-label="Batch progress" max={action?.batchCount} value={Math.min(action?.batchCount??1,(action?.completedCount??0)+(action?.cancelAvailable?currentLive?.progress?.fraction??0:0))} className="job-progress"/>{action?.children?.map(c=><div key={c.index} className="history-row"><div className="flex justify-between"><span>Output {c.index+1}</span><strong>{labels[c.phase]??c.phase}</strong></div><p className="muted">{c.seed!=null?"Seed "+c.seed:""}{c.runId?" · "+c.runId:""}</p></div>)}</div>}
  <dl className="meta"><dt>Action ID</dt><dd>{id}</dd><dt>Workflow</dt><dd>{action?.workflowId??"—"}</dd><dt>Run ID</dt><dd>{action?.runId??"—"}</dd>{!terminal(phase)&&action?.createdAt&&<><dt>Elapsed</dt><dd>{Math.max(0,Math.floor((clock-Date.parse(action.createdAt))/1000))} s</dd></>}<dt>Execution time</dt><dd>{action?.executionSeconds!=null?action.executionSeconds+" s":"—"}</dd></dl>
  {out&&<div className="flex flex-wrap gap-2"><a href={src!} download={out.name} className="archive-link">Download verified output</a>{(action?.outputs.length??0)>1&&action?.outputs.map((o,i)=><Button key={o.file} label={"Output "+(i+1)} variant={i===outputIndex?"secondary":"ghost"} clickAction={()=>setOutputIndex(i)}/>)}</div>}
  <div className="flex flex-wrap gap-2">
   {!terminal(phase)&&<Button label={(cancelRequested||action?.cancelRequested)?"Cancellation requested":isBatch?"Cancel batch":"Cancel job"} variant="secondary" isDisabled={!action?.cancelAvailable||pending||cancelRequested||action?.cancelRequested} clickAction={()=>command("cancel")}/>}
   {phase==="recoverable"&&(action?.jobId||isBatch)&&<Button label="Recover same job" variant="secondary" isDisabled={pending} clickAction={()=>command("recover")}/>}
   {isBatch&&action?.deleteAvailable&&<Button label={confirmDelete?"Confirm delete entire batch":"Delete batch"} variant="secondary" isDisabled={pending} clickAction={async()=>{if(!confirmDelete){setConfirmDelete(true);return}setPending(true);try{const r=await fetch("/api/actions/"+id,{method:"DELETE"});const v=await r.json();if(r.ok&&v.deleted){clear()}else setNote(v.error??"Deletion unconfirmed; inspect batch.")}catch{setNote("Deletion response unavailable. Reopen the same batch.")}finally{setPending(false);setConfirmDelete(false)}}}/>}
   {terminal(phase)&&<Button label="New run" variant="secondary" clickAction={clear}/>}
  </div>
  {isBatch&&<p className="muted">Children run sequentially. Cancel stops later admissions; an already admitted child may settle.</p>}
  {action?.error&&<p className="muted">{action.error}</p>}
  {note&&<p role="status" className="muted">{note}</p>}
  {phase==="uncertain"&&<p className="muted">The original action is retained. Do not submit again until its state is resolved.</p>}
 </div>
}
