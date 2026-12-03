/** Local trusted worker only. The Python bridge supplies a committed owned job.
 * Reuse the upstream runner and progress Meter, never a browser-specified URL.
 */
import {readFileSync} from "node:fs";
import {RenderLabRunner} from "../../../workflow-registry/renderlab.ts";
import {Meter} from "../../../workflow-registry/server/history.ts";
import {loadRegistry} from "../../../workflow-registry/server/registry.ts";
const request=JSON.parse(readFileSync(0,"utf8"));
if(!/^[0-9a-fA-F-]{36}$/.test(request.jobId)||!["live","cancel"].includes(request.op))throw new Error("Invalid relay request");
const dir="B:/homelab/renderlab-inference/";
const secret=JSON.parse(readFileSync(dir+"inference-secret.json","utf8"));
const proxy=JSON.parse(readFileSync(dir+"proxy-secret.json","utf8"));
const runner=new RenderLabRunner("https://faresmohamed260-main--renderlab-inference-serve.us-east.modal.run","https://faresmohamed260-main--renderlab-prepare.us-east.modal.run",{token:secret.RENDERLAB_INFERENCE_TOKEN,modalKey:proxy["Modal-Key"],modalSecret:proxy["Modal-Secret"]});
if(request.op==="cancel"){
 const job=await runner.jobs().get(request.jobId);
 if(["succeeded","failed","canceled","expired"].includes(job.status))console.log(JSON.stringify({requested:false,confirmed:false,reason:"Job is already terminal"}));
 else{await job.cancel(AbortSignal.timeout(10000));console.log(JSON.stringify({requested:true,confirmed:false}))}
}else{
 const app=loadRegistry().apps.find(a=>a.id===request.workflowId);
 if(!app)throw new Error("Unknown workflow");
 const meter=new Meter(Object.keys(app.graph??{}).length,id=>app.graph?.[id]?.class_type??null);
 const stop=AbortSignal.timeout(3500);
 let progress=null,preview=null,queue=null;
 try{for await(const f of runner.frames(request.jobId,stop)){
   if(f.event==="progress"){const p=meter.feed(f.data);progress={fraction:p.value,step:p.step,steps:p.steps,node:p.node}}
   if(f.event==="status"&&typeof f.data.queue_position==="number")queue=f.data.queue_position;
   if(f.event==="preview"&&typeof f.data.data_base64==="string"&&f.data.data_base64.length<=1400000&&["image/jpeg","image/png","image/webp"].includes(String(f.data.content_type)))preview={data:f.data.data_base64,type:f.data.content_type};
 }}catch{/* disconnected or bounded observation window */}
 console.log(JSON.stringify({progress,preview,queue}));
}
