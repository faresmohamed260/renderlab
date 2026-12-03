"use client";
import {useEffect,useRef,useState,type PointerEvent} from "react";
import {Button} from "@astryxdesign/core/Button";
import {Slider} from "@astryxdesign/core/Slider";

export function MaskPainter({source,onApply}:{source:File;onApply:(file:File)=>void}){
 const [open,setOpen]=useState(false),[url,setUrl]=useState(""),[size,setSize]=useState({w:0,h:0}),[brush,setBrush]=useState(24),[erase,setErase]=useState(false),[error,setError]=useState(""),[dirty,setDirty]=useState(false),[saving,setSaving]=useState(false);
 const mask=useRef<HTMLCanvasElement>(null),overlay=useRef<HTMLCanvasElement>(null),last=useRef<{x:number;y:number}|null>(null),sourceRef=useRef(source);
 sourceRef.current=source;
 useEffect(()=>{const u=URL.createObjectURL(source);setUrl(u);setSize({w:0,h:0});setDirty(false);setError("");setOpen(false);return()=>URL.revokeObjectURL(u)},[source]);
 useEffect(()=>{if(!open||!size.w)return;const c=mask.current?.getContext("2d");if(c){c.fillStyle="black";c.fillRect(0,0,size.w,size.h)}overlay.current?.getContext("2d")?.clearRect(0,0,size.w,size.h);setDirty(false)},[open,size]);
 function point(e:PointerEvent<HTMLCanvasElement>){const r=e.currentTarget.getBoundingClientRect();return {x:(e.clientX-r.left)*size.w/r.width,y:(e.clientY-r.top)*size.h/r.height}}
 function draw(e:PointerEvent<HTMLCanvasElement>){
  const p=point(e),prev=last.current??p;const width=brush*size.w/e.currentTarget.getBoundingClientRect().width;
  for(const [canvas,isOverlay] of [[mask.current,false],[overlay.current,true]] as const){const c=canvas?.getContext("2d");if(!c)continue;c.globalCompositeOperation=isOverlay&&erase?"destination-out":"source-over";c.strokeStyle=isOverlay?"rgba(255,60,60,1)":erase?"black":"white";c.fillStyle=c.strokeStyle;c.lineCap="round";c.lineJoin="round";c.lineWidth=width;c.beginPath();c.moveTo(prev.x,prev.y);c.lineTo(p.x,p.y);c.stroke();c.beginPath();c.arc(p.x,p.y,width/2,0,Math.PI*2);c.fill();c.globalCompositeOperation="source-over"}
  last.current=p;setDirty(true)
 }
 function clear(){const c=mask.current?.getContext("2d");if(c){c.fillStyle="black";c.fillRect(0,0,size.w,size.h)}overlay.current?.getContext("2d")?.clearRect(0,0,size.w,size.h);setDirty(false)}
 function apply(){const original=source;setSaving(true);mask.current?.toBlob(b=>{setSaving(false);if(sourceRef.current!==original)return;if(!b||b.size>24*1024*1024){setError("Mask export exceeds the allowed size.");return}onApply(new File([b],"drawn-mask.png",{type:"image/png"}));setOpen(false)},"image/png")}
 return <div className="flex flex-col gap-2"><Button label={open?"Close mask drawing":"Draw mask"} variant="secondary" clickAction={()=>setOpen(v=>!v)}/>{open&&<>
 <p className="muted">Paint the area to edit. Red indicates the selected region; exported PNG uses white on black.</p>
 <div className="flex gap-2"><Button label="Paint" variant={erase?"ghost":"secondary"} clickAction={()=>setErase(false)}/><Button label="Erase" variant={erase?"secondary":"ghost"} clickAction={()=>setErase(true)}/><Button label="Clear drawing" variant="ghost" clickAction={clear}/></div>
 <Slider label="Brush size" min={4} max={80} step={2} value={brush} valueDisplay="text" onChange={setBrush}/>
 <div className="mask-stage"><img src={url} alt="Mask source" onLoad={e=>{const {naturalWidth:w,naturalHeight:h}=e.currentTarget;if(!w||!h||w*h>16777216){setError("Source exceeds mask drawing pixel limit.");return}setSize({w,h})}} onError={()=>setError("Cannot decode source image.")}/>{size.w>0&&<><canvas ref={mask} width={size.w} height={size.h} hidden/><canvas aria-label="Mask drawing canvas" ref={overlay} width={size.w} height={size.h} className="mask-overlay" onPointerDown={e=>{if(e.button!==0)return;e.preventDefault();e.currentTarget.setPointerCapture(e.pointerId);last.current=null;draw(e)}} onPointerMove={e=>{if(last.current)draw(e)}} onPointerUp={()=>{last.current=null}} onPointerCancel={()=>{last.current=null}} onLostPointerCapture={()=>{last.current=null}}/></>}</div>
 {error&&<p role="alert">{error}</p>}<Button label="Use drawn mask" variant="primary" isDisabled={!dirty||saving||!!error} clickAction={apply}/></>}</div>
}