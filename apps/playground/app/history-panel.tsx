"use client";
import {useCallback,useEffect,useState} from "react";
import {Button} from "@astryxdesign/core/Button";
import {Badge} from "@astryxdesign/core/Badge";
type Media={file:string;name:string;type:string;sizeBytes?:number;sha256?:string|null};
type Run={id:string;workflow:string;status:string;variant:string;created:string;seconds:number|null;total:number|null;actionId:string|null;batchId?:string|null;batchIndex?:number|null;jobId:string|null;outputCount:number};
type Detail=Run&{verified:boolean;canDelete:boolean;canRecover:boolean;started:string|null;finished:string|null;parameters:Record<string,string|number|boolean>;inputs:Media[];outputs:Media[];error:string|null};
const date=(v:string|null)=>v?new Date(v).toLocaleString():"—";
const duration=(v:number|null)=>v==null?"—":v+" s";
function MediaCard({run,file,original}:{run:string;file:Media;original:boolean}){
 const [show,setShow]=useState(false);const [failed,setFailed]=useState(false);
 const src="/api/history/"+run+"/file?file="+encodeURIComponent(file.file);
 return <article className="history-media">
  {show&&!failed?<img src={src} alt={original?"Original reference":"Archived generated output"} onError={()=>setFailed(true)}/>:<div className="media-placeholder">{failed?"Media unavailable":original?"Original reference":"Archived output"}<Button label={failed?"Retry preview":"View image"} variant="secondary" size="sm" clickAction={()=>{setFailed(false);setShow(true)}}/></div>}
  <div className="muted break-all">{file.name}</div>
  <div className="muted">{file.sha256?"SHA-256 checked against history on retrieval":original?"Legacy original · R2 checksum checked":"Checksum unavailable"}</div>
  <a className="archive-link" href={src} download={file.name}>Download {original?"original":"output"}</a>
 </article>
}
export function HistoryPanel({activeId,onAttach,onDeleted}:{activeId:string|null;onAttach:(id:string)=>void;onDeleted:(id:string|null)=>void}){
 const [items,setItems]=useState<Run[]>([]);const [next,setNext]=useState<number|null>(null);const [selected,setSelected]=useState<string|null>(null);const [detail,setDetail]=useState<Detail|null>(null);
 const [busy,setBusy]=useState(false);const [loading,setLoading]=useState(false);const [error,setError]=useState("");const [confirm,setConfirm]=useState(false);const [deleting,setDeleting]=useState(false);
 const load=useCallback(async(offset=0)=>{setBusy(true);setError("");try{const r=await fetch("/api/history?offset="+offset,{cache:"no-store"});const v=await r.json();if(!r.ok)throw Error(v.error??"History unavailable");setItems(prev=>offset?[...new Map<string,Run>([...prev,...v.items].map((x:Run)=>[x.id,x])).values()]:v.items);setNext(v.nextOffset)}catch(e){setError(e instanceof Error?e.message:"History unavailable")}finally{setBusy(false)}},[]);
 useEffect(()=>{void load()},[load]);
 useEffect(()=>{setConfirm(false);setDetail(null);if(!selected)return;let alive=true;const c=new AbortController();setLoading(true);fetch("/api/history/"+selected,{cache:"no-store",signal:c.signal}).then(async r=>{const d=await r.json();if(!r.ok)throw Error(d.error??"Run unavailable");if(alive)setDetail(d)}).catch(e=>{if(alive)setError(e.message)}).finally(()=>{if(alive)setLoading(false)});return()=>{alive=false;c.abort()}},[selected]);
 async function remove(){if(!detail||!confirm||deleting)return;setDeleting(true);setError("");try{const r=await fetch("/api/history/"+detail.id,{method:"DELETE"});const v=await r.json();if(!r.ok||!v.deleted)throw Error(v.error??"Deletion not confirmed");onDeleted(detail.actionId);setSelected(null);setDetail(null);await load()}catch(e){setError(e instanceof Error?e.message:"Deletion unavailable")}finally{setDeleting(false);setConfirm(false)}}
 return <div className="history-layout">
 <section className="history-list"><div className="flex items-center justify-between gap-2"><h3 className="font-medium">Previous runs</h3><Button label="Refresh history" variant="ghost" size="sm" isDisabled={busy||deleting} clickAction={()=>void load()}/></div>
 {busy&&!items.length&&<p className="muted">Reading committed history…</p>}
 {!busy&&!items.length&&<p className="muted">{next!==null?"No owned runs on this page.":"No saved runs found."}</p>}
 {items.filter(r=>!r.batchId).map(r=><div className="history-row" key={r.id} data-selected={r.id===selected}><Button label={r.workflow+" · "+r.variant.toUpperCase()} width="full" variant={r.id===selected?"secondary":"ghost"} isDisabled={deleting} clickAction={()=>{setError("");setSelected(r.id)}}/><div className="flex justify-between gap-2 muted"><span>{r.status} · {duration(r.seconds)}</span><span>{date(r.created)}</span></div></div>)}
 {Array.from(new Set(items.map(r=>r.batchId).filter(Boolean))).map(id=><details key={id} className="history-row"><summary>Batch · {items.filter(r=>r.batchId===id).length} saved runs on page</summary><Button label="Open batch results" variant="secondary" isDisabled={!!activeId&&activeId!==id} clickAction={()=>{if(id)onAttach(id)}}/>{items.filter(r=>r.batchId===id).sort((a,b)=>(a.batchIndex??0)-(b.batchIndex??0)).map(r=><div key={r.id}><Button label={"Child "+((r.batchIndex??0)+1)+" · "+r.status} variant={r.id===selected?"secondary":"ghost"} clickAction={()=>{setError("");setSelected(r.id)}}/></div>)}</details>)}
 {next!==null&&<Button label="Load more" variant="secondary" isDisabled={busy||deleting} clickAction={()=>void load(next)}/>}
 </section>
 <section className="history-detail">{error&&<p role="alert" className="validation" data-valid="false">{error}</p>}
 {loading?<p className="muted">Loading run details…</p>:detail?<><div className="flex items-center justify-between gap-3"><h3 className="title">{detail.workflow}</h3><Badge label={detail.status}/></div>
 <dl className="meta"><dt>Run ID</dt><dd>{detail.id}</dd><dt>Job ID</dt><dd>{detail.jobId??"—"}</dd><dt>Variant</dt><dd>{detail.variant.toUpperCase()}</dd><dt>Created</dt><dd>{date(detail.created)}</dd><dt>GPU execution</dt><dd>{duration(detail.seconds)}</dd><dt>Managed duration</dt><dd>{duration(detail.total)}</dd><dt>Archive acknowledgment</dt><dd>{detail.verified?"Verified terminal state":"Not confirmed"}</dd></dl>
 {detail.error&&<p className="muted">{detail.error}</p>}
 {detail.batchId&&<Button label="Open parent batch" variant="secondary" isDisabled={!!activeId&&activeId!==detail.batchId} clickAction={()=>{if(detail.batchId)onAttach(detail.batchId)}}/>}{detail.canRecover&&!detail.batchId&&<Button label="Open original action for recovery" variant="secondary" isDisabled={!!activeId&&activeId!==detail.actionId} clickAction={()=>{if(detail.actionId)onAttach(detail.actionId)}}/>}
 {detail.outputs.length>0&&<><h4 className="font-medium mt-4">Outputs</h4><div className="history-media-grid">{detail.outputs.map(f=><MediaCard key={detail.id+f.file} run={detail.id} file={f} original={false}/>)}</div></>}
 {detail.inputs.length>0&&<><h4 className="font-medium mt-4">Original references</h4><div className="history-media-grid">{detail.inputs.map(f=><MediaCard key={detail.id+f.file} run={detail.id} file={f} original/>)}</div></>}
 <details className="mt-4"><summary>Resolved parameters</summary><pre className="history-parameters">{JSON.stringify(detail.parameters,null,2)}</pre></details>
 <div className="divider"/>{confirm?<div><p className="muted">Delete this run and all its archived inputs and outputs? This cannot be undone.</p><div className="flex gap-2 mt-2"><Button label="Confirm deletion" variant="primary" isDisabled={deleting} clickAction={remove}/><Button label="Keep run" variant="secondary" isDisabled={deleting} clickAction={()=>setConfirm(false)}/></div></div>:<Button label="Delete run and media" variant="secondary" isDisabled={!detail.canDelete||deleting} clickAction={()=>setConfirm(true)}/>}
 {!detail.canDelete&&<p className="muted">Deletion is disabled until the terminal state and archive acknowledgment are verified.</p>}
 </>:<div className="preview"><p>Select a saved run</p><p className="muted">Inspect original references, outputs and execution details.</p></div>}
 </section></div>
}
