"use client";
import {useState} from "react";
import {MaskPainter} from "./mask-painter";
import {Button} from "@astryxdesign/core/Button";
import {TextInput} from "@astryxdesign/core/TextInput";
import {TextArea} from "@astryxdesign/core/TextArea";
import {NumberInput} from "@astryxdesign/core/NumberInput";
import {Slider} from "@astryxdesign/core/Slider";
import {Selector} from "@astryxdesign/core/Selector";
import {FileInput} from "@astryxdesign/core/FileInput";
import {CheckboxInput} from "@astryxdesign/core/CheckboxInput";
import {defaults,matches,prune,type Mode,type Values,type Files,type Field,type Variant} from "../lib/forms";
function FieldControl({field:f,value,files,change,setFiles,required}:{field:Field;value:Values[string];files:File[];change:(v:Values[string])=>void;setFiles:(fs:File[])=>void;required:boolean}){
 const shared={label:f.label,description:f.help,isRequired:required,width:"full" as const};
 switch(f.type){
 case "text":return <TextInput {...shared} value={String(value??"")} onChange={change}/>;
 case "textarea":case "json":return <TextArea {...shared} value={String(value??"")} rows={f.type==="json"?5:4} maxLength={f.maxLength} onChange={change}/>;
 case "slider":return <div><Slider {...shared} min={f.min} max={f.max} step={f.step} value={Number(value??f.min??0)} valueDisplay="text" onChange={change}/>{f.scaleLabels&&<div className="scale-labels">{f.scaleLabels.map((label,i)=><span key={i}>{label}</span>)}</div>}</div>;
 case "number":case "seed":return <div><NumberInput {...shared} min={f.min} max={f.max} step={f.step} isIntegerOnly={f.step===1||Number.isInteger(f.step)} value={typeof value==="number"?value:null} onChange={change} hasClear/>{f.type==="seed"&&<div className="mt-2"><Button label="Randomize seed" variant="secondary" size="sm" clickAction={()=>{const low=f.min??1,high=f.max??2147483647;change(low+Math.floor(crypto.getRandomValues(new Uint32Array(1))[0]/4294967296*(high-low+1)))}}/></div>}</div>;
 case "select":if(f.presentation==="tiles")return <fieldset className="choice-field"><legend>{f.label}<span className="choice-value">{f.options?.find(o=>o.value===value)?.label}</span></legend><div className="choice-tiles" style={{gridTemplateColumns:"repeat("+Math.min(f.options?.length??1,4)+",minmax(0,1fr))"}}>{f.options?.map((o,i)=><label className="choice-tile" data-selected={o.value===value} key={i}><input type="radio" name={f.id} checked={o.value===value} onChange={()=>change(o.value)}/><strong>{o.label}</strong>{o.description&&<small>{o.description}</small>}</label>)}</div>{f.help&&<p className="muted">{f.help}</p>}</fieldset>;return <Selector {...shared} options={(f.options??[]).map((o,i)=>({label:o.label,value:String(i)}))} value={String((f.options??[]).findIndex(o=>o.value===value))} onChange={i=>change(f.options?.[Number(i)]?.value)}/>;
 case "toggle":return <CheckboxInput label={f.label} value={value===true} onChange={change}/>;
 case "image":case "video":case "audio":{
  const spec=f.media!;
  return <div><FileInput {...shared} value={spec.maxCount>1?files:files[0]??null} accept={spec.mime.join(",")} isMultiple={spec.maxCount>1} maxFiles={spec.maxCount} maxSize={spec.maxBytes} mode="dropzone" onChange={v=>setFiles(Array.isArray(v)?v:v?[v]:[])}/>{spec.ordered&&files.length>1&&<div className="mt-2 flex flex-col gap-1">{files.map((file,i)=><div className="flex items-center justify-between gap-2" key={i}><span className="muted truncate">{i+1}. {file.name}</span><div className="flex gap-1"><Button label={"Move reference "+(i+1)+" up"} size="sm" variant="ghost" isDisabled={i===0} clickAction={()=>{const a=[...files];[a[i-1],a[i]]=[a[i],a[i-1]];setFiles(a)}}/><Button label={"Remove reference "+(i+1)} size="sm" variant="ghost" clickAction={()=>setFiles(files.filter((_,j)=>j!==i))}/></div></div>)}</div>}</div>
 }
 }
}
type Validation={valid:boolean;error?:string;workflowId?:string;encodedBytes?:number;originalCount?:number};
export function ModelForm({modelId,mode,active,onAction}:{modelId:string;mode:Mode;active:boolean;onAction:(id:string)=>void}){
 const [values,setValues]=useState<Values>(()=>defaults(mode));
 const [files,setFiles]=useState<Files>({});
 const [variant,setVariant]=useState<Variant>(mode.defaultVariant);
 const [batchCount,setBatchCount]=useState(1);
 const [advanced,setAdvanced]=useState(false);
 const [result,setResult]=useState<Validation|null>(null);
 const [busy,setBusy]=useState(false);
 const [submission,setSubmission]=useState<"pending"|"acknowledged"|"unconfirmed"|null>(null);
 function update(v:Values,fs:Files){for(const f of mode.fields){const source=f.media?.paintOver;if(source&&files[source]?.[0]!==fs[source]?.[0])delete fs[f.id]}const next=prune(mode,v,fs);setValues(next.values);setFiles(next.files);setResult(null)}
 async function submit(){
  if(active||busy)return;
  const id=crypto.randomUUID();
  // Persist the identity before dispatch. A lost response is not authorization to replay.
  setSubmission("pending");onAction(id);
  const form=new FormData(),p=prune(mode,values,files);
  form.append("envelope",JSON.stringify({actionId:id,modelId,modeId:mode.id,variant,values:p.values,...(batchCount>1?{batchCount}:{})}));
  for(const [key,items] of Object.entries(p.files))for(const f of items)form.append("file:"+key,f,f.name);
  try{const response=await fetch("/api/actions",{method:"POST",body:form});const ack=await response.json();setSubmission(response.status===202&&ack?.actionId===id?"acknowledged":"unconfirmed")}catch{setSubmission("unconfirmed")/* status checks retain the same ID */}
 }
 async function validate(){
  setBusy(true);setResult(null);
  try{
   const form=new FormData();const p=prune(mode,values,files);
   form.append("envelope",JSON.stringify({modelId,modeId:mode.id,variant,values:p.values,...(batchCount>1?{batchCount}:{})}));
   for(const [key,items] of Object.entries(p.files))for(const f of items)form.append("file:"+key,f,f.name);
   const response=await fetch("/api/validate",{method:"POST",body:form});const data=await response.json();setResult({valid:response.ok&&data.valid===true,error:data.error,workflowId:data.workflowId,encodedBytes:data.encodedBytes,originalCount:data.originalCount});
  }catch{setResult({valid:false,error:"Could not validate inputs."})}finally{setBusy(false)}
 }
 const selected=mode.variants.find(v=>v.id===variant);
 return <div className="flex flex-col gap-4">
  {mode.variants.length>1?<Selector label="Variant" value={variant} options={mode.variants.map(v=>({label:v.label+(v.id===mode.defaultVariant?" (default)":""),value:v.id}))} onChange={v=>{setVariant(v as Variant);setResult(null)}} width="full"/>:<div className="muted">Variant: {selected?.label}</div>}
  <p className="muted">{selected?.note}</p>
  {mode.batch&&<Selector label="Batch count" value={String(batchCount)} options={Array.from({length:mode.batch.maxCount},(_,i)=>({label:String(i+1),value:String(i+1)}))} onChange={v=>{setBatchCount(Number(v));setResult(null)}} width="full"/>}
  {mode.fields.filter(f=>matches(f.visibleWhen,{...values,...files})&&(!f.advanced||advanced)).map(f=><div key={f.id} className="flex flex-col gap-2"><FieldControl field={f} value={values[f.id]} files={files[f.id]??[]} required={!!f.required||!!f.requiredWhen&&matches(f.requiredWhen,{...values,...files})} change={v=>update({...values,[f.id]:v},files)} setFiles={fs=>update(values,{...files,[f.id]:fs})}/>{f.media?.paintOver&&files[f.media.paintOver]?.length===1&&<MaskPainter source={files[f.media.paintOver][0]} onApply={file=>update(values,{...files,[f.id]:[file]})}/>}</div>)}
  {mode.fields.some(f=>f.advanced)&&<Button variant="ghost" label={advanced?"Hide advanced parameters":"Advanced parameters"} clickAction={()=>setAdvanced(!advanced)}/>}
  {!advanced&&mode.fields.some(f=>f.advanced&&values[f.id]!==undefined&&values[f.id]!==f.default)&&<p className="muted">Custom advanced values are retained.</p>}
  <Button label={busy?"Validating…":"Validate inputs"} variant="secondary" isDisabled={busy||mode.status!=="ready"} clickAction={validate}/>
  {result&&<div role="status" className="validation" data-valid={result.valid}><strong>{result.valid?"Inputs valid":"Validation failed"}</strong><p className="muted">{result.valid?result.workflowId+" · "+result.originalCount+" original files · "+result.encodedBytes+" encoded bytes":result.error??"Invalid input"}</p></div>}
  <Button label={(mode.label==="Edit"?"Run edit":mode.label)+(batchCount>1?" × "+batchCount:"")} variant="primary" isDisabled={active||busy||!result?.valid||mode.status!=="ready"} clickAction={submit}/>
  {active&&submission&&<p role="status" className="muted" data-submission={submission}>{submission==="acknowledged"?"Submission acknowledged":submission==="pending"?"Waiting for submission acknowledgment…":"Submission response not confirmed; check the existing action. Do not resubmit."}</p>}
  <p className="muted">Validate inputs before submitting. Inference runs on Modal.</p>
 </div>
}
