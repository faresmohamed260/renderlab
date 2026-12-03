"use client";
import {useEffect,useState} from "react";
import {ModelForm} from "./model-form";
import {JobPanel} from "./job-panel";
import {HistoryPanel} from "./history-panel";
import type {ActionView} from "../lib/action-view";
import type {Catalog} from "../lib/forms";
import {Theme} from "@astryxdesign/core/theme";
import {neutralTheme} from "@astryxdesign/theme-neutral/built";
import {Button} from "@astryxdesign/core/Button";
type Diagnostic={status:"ready"|"partial"|"error"; handles:boolean; files:number|null; expected:number; checkedAt:string; inventory:string; message?:string;packs?:{id:string;files:number;expected:number}[]};
export function Playground(){
 const [theme,setTheme]=useState<"dark"|"light">("dark");
 const [catalog,setCatalog]=useState<Catalog|null>(null);
 const [catalogError,setCatalogError]=useState(false);
 const [view,setView]=useState("");
 const [mode,setMode]=useState("");
 useEffect(()=>{let alive=true;fetch("/api/catalog",{cache:"no-store"}).then(async r=>{if(!r.ok)throw Error();return r.json()}).then((c:Catalog)=>{if(!alive)return;setCatalog(c);const model=c.models.find(m=>m.id==="fibo-2")??c.models[0];setView(current=>current||model?.id||"Diagnostics");setMode(model?.modes[0]?.id??"")}).catch(()=>{if(alive)setCatalogError(true)});return()=>{alive=false}},[]);
 const [health,setHealth]=useState<Diagnostic|null>(null);
 const [busy,setBusy]=useState(false);
 const [actionId,setActionId]=useState<string|null>(null);
 const [action,setAction]=useState<ActionView|null>(null);
 useEffect(()=>{setActionId(localStorage.getItem("renderlab-active-action"))},[]);
 function start(id:string){localStorage.setItem("renderlab-active-action",id);setAction(null);setActionId(id)}
 function clear(){localStorage.removeItem("renderlab-active-action");setAction(null);setActionId(null)}

 async function check(){setBusy(true);try{const r=await fetch("/api/diagnostics",{cache:"no-store"});setHealth(await r.json());}catch{setHealth({status:"error",handles:false,files:null,expected:6,checkedAt:new Date().toISOString(),inventory:"unknown",message:"Local diagnostic request failed."});}finally{setBusy(false)}}
 const tool=view==="Diagnostics"||view==="History";
 const model=catalog?.models.find(m=>m.id===view);
 const selectedMode=model?.modes.find(m=>m.id===mode)??model?.modes[0];
 return <Theme theme={neutralTheme} mode={theme}><div className="shell">
  <header className="top"><div className="brand"><span className="mark" aria-hidden="true"><i/><i/><i/><i/></span>RenderLab <span className="muted">Playground</span></div>
   <div className="flex items-center gap-3"><span className="status"><span className="dot" data-state={health?.status??"unknown"}/>{busy?"Checking…":health?.status==="ready"?"Handles verified":health?.status==="partial"?"Partial connectivity":health?"Check failed":"Not checked"}</span><Button label={theme==="dark"?"Light":"Dark"} variant="ghost" clickAction={()=>setTheme(theme==="dark"?"light":"dark")}/></div></header>
  <div className="workspace">
   <aside className="sidebar"><div className="section-label">Models</div>{catalog?.models.map(m=><div className="navitem" key={m.id}><Button label={m.name} variant={view===m.id?"secondary":"ghost"} clickAction={()=>{setView(m.id);setMode(m.modes[0]?.id??"")}}/></div>)}{!catalog&&<p className="muted">{catalogError?"Catalog unavailable":"Loading models…"}</p>}<div className="divider"/><div className="section-label">Tools</div>{["History","Diagnostics"].map(name=><div className="navitem" key={name}><Button label={name} variant={view===name?"secondary":"ghost"} clickAction={()=>setView(name)}/></div>)}<div className="divider"/><div className="muted">Local development<br/>P5 · History and diagnostics</div></aside>
   <section className="controls"><h1 className="title">{model?.name??(view||"Models")}</h1>{tool ? <><p className="muted">{view==="Diagnostics"?"Read-only Modal connection check. No GPU is started.":"Browse saved runs and their archived media. Deletion is guarded."}</p>{view==="Diagnostics"&&<div className="mt-4"><Button label={busy?"Checking…":"Check connection"} variant="primary" isDisabled={busy} clickAction={check}/></div>}</>:model&&selectedMode?<>{model.modes.length>1&&<div className="flex gap-2 mb-6">{model.modes.map(m=><Button key={m.id} label={m.label} variant={selectedMode.id===m.id?"secondary":"ghost"} clickAction={()=>setMode(m.id)}/>)}</div>}<ModelForm key={model.id+":"+selectedMode.id} modelId={model.id} mode={selectedMode} active={!!actionId} onAction={start}/></>:<p className="muted">{catalogError?"Catalog validation failed. Inspect the registry.":"Select a model."}</p>}</section>
   <section className="panel"><h2 className="title">{view==="Diagnostics"?"Connection details":view==="History"?"History":"Output"}</h2>
   {view==="History"?<HistoryPanel activeId={actionId} onAttach={id=>{start(id);setView(catalog?.models[0]?.id??"");}} onDeleted={id=>{if(id&&id===actionId)clear()}}/>:view==="Diagnostics"?<><div className="preview" style={{minHeight:180}}><h3>{busy?"Checking Modal…":health?.status==="ready"?"Native handles reachable":health?.status==="partial"?"Partial result":health?"Connection check failed":"No check run yet"}</h3><p className="muted">{health?.message??"Select Check connection to inspect native handles and model volume."}</p></div><dl className="meta"><dt>Native handles</dt><dd>{health?.handles?"Resolved":"—"}</dd><dt>Checkpoint presence</dt><dd>{health?.files!=null?health.files+"/"+health.expected:"—"}</dd><dt>CPU inventory RPC</dt><dd>{health?.inventory??"Not checked"}</dd><dt>Last check</dt><dd>{health?new Date(health.checkedAt).toLocaleTimeString():"—"}</dd></dl>{health?.packs?.length?<><h3 className="font-medium">Model packs</h3><dl className="meta">{health.packs.map(p=><div className="contents" key={p.id}><dt>{p.id}</dt><dd>{p.files}/{p.expected} checkpoint files</dd></div>)}</dl><p className="muted">Checkpoint presence and size, not a new checksum or inference test.</p></>:null}</>:actionId?<JobPanel key={actionId} id={actionId} action={action} setAction={setAction} clear={clear}/>:<><div className="preview"><svg width="42" height="42" viewBox="0 0 42 42" fill="none" aria-hidden="true"><rect x="4" y="5" width="34" height="32" rx="4" stroke="currentColor" strokeWidth="1.5"/><path d="m5 31 10-10 7 7 6-8 10 11" stroke="currentColor" strokeWidth="1.5"/><circle cx="29" cy="13" r="3" stroke="currentColor" strokeWidth="1.5"/></svg><p>Generated output</p><p className="muted">Submit a validated form to generate media.</p></div><div className="mt-6"><h3 className="font-medium">Execution details</h3><dl className="meta"><dt>Configured GPU</dt><dd>A10G</dd><dt>Inference time</dt><dd>—</dd></dl></div></>}
   </section>
  </div>
 </div></Theme>;
}
