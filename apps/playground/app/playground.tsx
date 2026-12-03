"use client";
import {useState} from "react";
import {Theme} from "@astryxdesign/core/theme";
import {neutralTheme} from "@astryxdesign/theme-neutral/built";
import {Button} from "@astryxdesign/core/Button";
import {Badge} from "@astryxdesign/core/Badge";
type Diagnostic={status:"ready"|"partial"|"error"; handles:boolean; files:number|null; expected:number; checkedAt:string; inventory:string; message?:string};
export function Playground(){
 const [theme,setTheme]=useState<"dark"|"light">("dark");
 const [view,setView]=useState("FIBO 2.0");
 const [mode,setMode]=useState("Generate");
 const [health,setHealth]=useState<Diagnostic|null>(null);
 const [busy,setBusy]=useState(false);
 async function check(){setBusy(true);try{const r=await fetch("/api/diagnostics",{cache:"no-store"});setHealth(await r.json());}catch{setHealth({status:"error",handles:false,files:null,expected:6,checkedAt:new Date().toISOString(),inventory:"unknown",message:"Local diagnostic request failed."});}finally{setBusy(false)}}
 const tool=view==="Diagnostics"||view==="History";
 return <Theme theme={neutralTheme} mode={theme}><div className="shell">
  <header className="top"><div className="brand"><span className="mark" aria-hidden="true"><i/><i/><i/><i/></span>RenderLab <span className="muted">Playground</span></div>
   <div className="flex items-center gap-3"><span className="status"><span className="dot" data-state={health?.status??"unknown"}/>{busy?"Checking…":health?.status==="ready"?"Handles verified":health?.status==="partial"?"Partial connectivity":health?"Check failed":"Not checked"}</span><Button label={theme==="dark"?"Light":"Dark"} variant="ghost" clickAction={()=>setTheme(theme==="dark"?"light":"dark")}/></div></header>
  <div className="workspace">
   <aside className="sidebar"><div className="section-label">Models</div>{["FIBO 2.0","BiRefNet"].map(name=><div className="navitem" key={name}><Button label={name} variant={view===name?"secondary":"ghost"} clickAction={()=>{setView(name);setMode("Generate")}}/></div>)}<div className="divider"/><div className="section-label">Tools</div>{["History","Diagnostics"].map(name=><div className="navitem" key={name}><Button label={name} variant={view===name?"secondary":"ghost"} clickAction={()=>setView(name)}/></div>)}<div className="divider"/><div className="muted">Local development<br/>P2 · Application shell</div></aside>
   <section className="controls"><h1 className="title">{view}</h1>{tool ? <><p className="muted">{view==="Diagnostics"?"Read-only Modal connection check. No GPU is started.":"Managed history integration is planned for P5."}</p>{view==="Diagnostics"&&<div className="mt-4"><Button label={busy?"Checking…":"Check connection"} variant="primary" isDisabled={busy} clickAction={check}/></div>}</>:<>{view==="FIBO 2.0"&&<div className="flex gap-2 mb-6">{["Generate","Edit"].map(m=><Button key={m} label={m} variant={mode===m?"secondary":"ghost"} clickAction={()=>setMode(m)}/>)}</div>}<Badge label="Shell preview"/><p className="muted mt-4">Model input forms will be derived from the registry in P3. No generation is enabled in this phase.</p><div className="divider"/><dl className="meta"><dt>Variant</dt><dd>{view==="FIBO 2.0"?"Lite · INT8 (default)":"Full"}</dd><dt>Backend</dt><dd>Modal</dd></dl><Button label={view==="BiRefNet"?"Remove background":"Generate"} isDisabled variant="primary"/></>}</section>
   <section className="panel"><h2 className="title">{view==="Diagnostics"?"Connection details":view==="History"?"History":"Output"}</h2>
   {view==="Diagnostics"?<><div className="preview" style={{minHeight:180}}><h3>{busy?"Checking Modal…":health?.status==="ready"?"Native handles reachable":health?.status==="partial"?"Partial result":health?"Connection check failed":"No check run yet"}</h3><p className="muted">{health?.message??"Select Check connection to inspect native handles and model volume."}</p></div><dl className="meta"><dt>Native handles</dt><dd>{health?.handles?"Resolved":"—"}</dd><dt>Checkpoint presence</dt><dd>{health?.files!=null?health.files+"/"+health.expected:"—"}</dd><dt>CPU inventory RPC</dt><dd>{health?.inventory??"Not checked"}</dd><dt>Last check</dt><dd>{health?new Date(health.checkedAt).toLocaleTimeString():"—"}</dd></dl></>:<><div className="preview"><svg width="42" height="42" viewBox="0 0 42 42" fill="none" aria-hidden="true"><rect x="4" y="5" width="34" height="32" rx="4" stroke="currentColor" strokeWidth="1.5"/><path d="m5 31 10-10 7 7 6-8 10 11" stroke="currentColor" strokeWidth="1.5"/><circle cx="29" cy="13" r="3" stroke="currentColor" strokeWidth="1.5"/></svg><p>{view==="History"?"No history loaded":"Generated output"}</p><p className="muted">{view==="History"?"History integration pending":"Inference lifecycle integration pending"}</p></div><div className="mt-6"><h3 className="font-medium">Execution details</h3><dl className="meta"><dt>Configured GPU</dt><dd>A10G</dd><dt>Inference time</dt><dd>—</dd></dl></div></>}
   </section>
  </div>
 </div></Theme>;
}
