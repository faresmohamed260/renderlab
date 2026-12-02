// Operator qualification. Uses synthetic references and the official SDK only.
import { readFileSync } from "node:fs";
import { randomUUID } from "node:crypto";
import { RenderLabRunner } from "../../../renderlab.ts";

const root=process.argv[2];
if(!root)throw new Error("Pass operator credential directory");
const proxy=JSON.parse(readFileSync(root+"/proxy-secret.json","utf8"));
const secret=JSON.parse(readFileSync(root+"/inference-secret.json","utf8"));
const r=new RenderLabRunner("https://faresmohamed260-main--renderlab-inference-serve.us-east.modal.run",
  "https://faresmohamed260-main--renderlab-prepare.us-east.modal.run",
  {token:secret.RENDERLAB_INFERENCE_TOKEN,modalKey:proxy["Modal-Key"],modalSecret:proxy["Modal-Secret"]});
const img=(name:string)=>readFileSync(new URL("./fixtures/"+name+".png", import.meta.url)).toString("base64");
const cases=[
  ["generate",{mode:"generate",width:512,height:512,instruction:"A red cube on a white background."}],
  ["single",{mode:"edit",images:[img("source")],instruction:"Change the red rectangle to green."}],
  ["multi",{mode:"edit",images:[img("source"),img("ref")],instruction:"Keep the red rectangle from <image_1> and add the blue circle from <image_2> on the right."}],
  ["mask",{mode:"edit",images:[img("source")],mask:img("mask"),instruction:"Replace the masked rectangle with a yellow triangle."}]
] as const;
for(const [name,payload] of cases){
  const start=Date.now();
  const prep=await r.prepare("fibo-2",{...payload,seed:42,steps:4});
  if(prep.metadata.vgl_writer!=="gemini"||!prep.workflow_id||!prep.values||"workflow" in prep)throw new Error("Registry preparation contract mismatch");
  console.log("PASS",name,"prepared",prep.workflow_id,prep.metadata.vgl_model);
  const key=randomUUID();
  const job=await r.submitPrepared(prep,key);
  console.log("Submitted",name,job.id);
  // Use the SDK's job handle and output bytes. Retry only status reads, never submissions.
  await job.wait(600000);
  if(job.status!=="succeeded")throw new Error("Render "+job.status);
  const output=job.outputs[0];
  if(!output)throw new Error("Missing output");
  const bytes=await output.toBytes();
  if(Buffer.from(bytes).subarray(0,8).toString("hex")!=="89504e470d0a1a0a")throw new Error("Not a PNG");
  console.log("PASS",name,"PNG",bytes.byteLength,"bytes",((Date.now()-start)/1000).toFixed(1),"s");
}
