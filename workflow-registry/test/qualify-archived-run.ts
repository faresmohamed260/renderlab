/** Live CPU -> protected inference -> private R2 qualification, synthetic media only.
 * Uses the owner-provisioned Modal secrets; never reads or logs credential values.
 */
import assert from "node:assert/strict";
import {randomUUID} from "node:crypto";
import {mkdtempSync,readFileSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {RenderLabRunner,protectedFetch} from "../renderlab.ts";
import {R2MediaStore} from "../server/media-storage.ts";

const required=(name:string)=>{
  const value=process.env[name];if(!value)throw new Error("Required configuration missing: "+name);return value;
};
if(required("R2_BUCKET_NAME")!=="renderlab-media")throw new Error("Qualification requires dedicated media bucket");
const credentials={
  token:required("RENDERLAB_INFERENCE_TOKEN"),
  modalKey:required("MODAL_KEY"),modalSecret:required("MODAL_SECRET")
};
const runner=new RenderLabRunner(required("RENDERLAB_GPU_URL"),required("RENDERLAB_PREP_URL"),credentials);
const media=R2MediaStore.fromEnv();
const dir=mkdtempSync(join(tmpdir(),"renderlab-archived-"));
const history=runner.createHistory(dir,media);
const owner="synthetic-qualification";
const key=randomUUID();
let id:string|undefined;
let phase="preparation";
try{
  const preflight=await protectedFetch(required("RENDERLAB_PREP_URL"),credentials)(required("RENDERLAB_PREP_URL")+"/health",{signal:AbortSignal.timeout(60000)});
  if(!preflight.ok){
    function classify(body:string) {
      try { if(JSON.parse(body)?.error==="unauthorized") return "RenderLab bearer rejected"; } catch {}
      if(/missing credentials/i.test(body))return "Modal reports missing credentials";
      if(/invalid credentials|invalid proxy token|invalid token|incorrect secret/i.test(body))return "Modal reports invalid credentials";
      if(/environment|permission|not authorized|not allowed/i.test(body))return "Modal reports permission or environment denial";
      return "Unclassified edge rejection";
    }
    console.log("Preparation preflight:",preflight.status,classify(await preflight.text()));
    console.log("Proxy credential format:",credentials.modalKey.startsWith("wk-"),credentials.modalSecret.startsWith("ws-"),"whitespace:",credentials.modalKey!==credentials.modalKey.trim()||credentials.modalSecret!==credentials.modalSecret.trim());
    // Same protected endpoint, same proxy pair; intentionally omit the app bearer
    // to distinguish proxy authorization from application authorization.
    const edge=await fetch(required("RENDERLAB_PREP_URL")+"/health",{headers:{"Modal-Key":credentials.modalKey,"Modal-Secret":credentials.modalSecret},redirect:"error",signal:AbortSignal.timeout(60000)});
    console.log("Proxy-only diagnostic:",edge.status,classify(await edge.text()));
    throw new Error("Workflow preparation failed: HTTP "+preflight.status);
  }
  console.log("PASS: preparation authentication preflight");
  // A real FIBO edit, manual VGL, one synthetic input. No additional Gemini request.
  const bytes=new Uint8Array(readFileSync(new URL("../models/fibo-2/tests/fixtures/source.png",import.meta.url)));
  const prep=await runner.prepare("fibo-2",{mode:"edit",images:[Buffer.from(bytes).toString("base64")],
    vgl_json:{edit_instruction:"Change the red rectangle to green."},seed:42,steps:4});
  console.log("PASS: protected CPU preparation");
  phase="archive and inference";
  const originals=[{id:"source",kind:"image" as const,bytes,name:"source.png",type:"image/png"}];
  const run=await runner.runPreparedArchived(history,prep,owner,key,originals);
  id=run?.id;
  console.log("Run state:",run?.status??"missing", "job recorded:",Boolean(run?.job));
  assert.equal(run?.status,"succeeded");
  assert.ok(run?.job);
  assert.ok(run?.outputs.length);
  console.log("PASS: real render and verified R2 archive");
  // Reopen metadata; history retrieval uses R2, not a job lookup.
  const reopened=runner.createHistory(dir,media);
  assert.deepEqual((await reopened.file(id!,"input-source.png",owner))?.bytes,bytes);
  const file=run!.outputs[0].file;
  const output=await reopened.file(id!,file,owner);
  assert.equal(Buffer.from(output!.bytes).subarray(0,8).toString("hex"),"89504e470d0a1a0a");
  assert.equal(await reopened.file(id!,file,"other-owner"),null);
  const duplicate=await runner.runPreparedArchived(reopened,prep,owner,key,originals);
  assert.equal(duplicate?.job,run!.job);
  console.log("PASS: original input, archived PNG, ownership, no duplicate submission");
  assert.equal(await reopened.remove(id!,owner),true);
  await assert.rejects(media.get(id!,file),(e:any)=>e?.$metadata?.httpStatusCode===404 || e?.name==="NoSuchKey");
  console.log("PASS: archived test media deleted");
}catch(e){
  const status=e instanceof Error?e.message.match(/^Workflow preparation failed: HTTP (\d{3})$/)?.[1]:undefined;
  console.error("Live qualification failed:",phase,e instanceof Error?e.name:"Error",status?"HTTP "+status:"");
  process.exitCode=1;
}finally{
  if(!id)id=history.findAction(owner,key)?.id;
  if(id){try{await media.removeRun(id);}catch{console.error("Synthetic run cleanup failed; inspect run",id);process.exitCode=1;}}
  rmSync(dir,{recursive:true,force:true});
}
