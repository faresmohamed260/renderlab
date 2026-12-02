/** Operator-only live qualification. Synthetic fixtures only; never list or delete other runs. */
import assert from "node:assert/strict";
import {mkdtempSync,readFileSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {History,type JobLike} from "../server/history.ts";
import {R2MediaStore} from "../server/media-storage.ts";
import {loadRegistry} from "../server/registry.ts";

if(process.env.R2_BUCKET_NAME!=="renderlab-media")throw new Error("Qualification requires the dedicated renderlab-media bucket");
const media=R2MediaStore.fromEnv();
const root=mkdtempSync(join(tmpdir(),"renderlab-r2-"));
const owner="synthetic-qualification";
const app=loadRegistry().apps.find(a=>a.id==="fibo-edit-1")!;
const source=new Uint8Array(readFileSync(new URL("../models/fibo-2/tests/fixtures/source.png",import.meta.url)));
const output=new Uint8Array(readFileSync(new URL("../models/fibo-2/tests/fixtures/ref.png",import.meta.url)));
const now=new Date();
const fakeJob:JobLike={id:"qualification-synthetic-job",status:"succeeded",startedAt:now,completedAt:now,
  outputs:[{name:"result.png",type:"image",nodeId:"8",contentType:"image/png",toBytes:async()=>output}],
  error:null,wait:async()=>{},cancel:async()=>{},async *events(){}};
let id:string|undefined;
try{
  const h=new History(root,media);
  const e=await h.start(app,{vgl:"Synthetic qualification",image_1:{bytes:source,name:"source.png",type:"image/png"}},undefined,owner);
  id=e.id;
  console.log("PASS: input archived and checksum verified");
  assert.equal((await h.follow(e,fakeJob)).status,"succeeded");
  console.log("PASS: output archived and checksum verified");
  const reopened=new History(root,media);
  assert.deepEqual((await reopened.file(id,"out-01.png",owner))?.bytes,output);
  assert.deepEqual((await reopened.file(id,"input-image_1.png",owner))?.bytes,source);
  assert.equal(await reopened.file(id,"out-01.png","different-owner"),null);
  assert.equal(await reopened.remove(id,"different-owner"),false);
  console.log("PASS: restart retrieval and owner isolation, without GPU");
  assert.equal(await reopened.remove(id,owner),true);
  for(const filename of ["out-01.png","input-image_1.png"]){
    await assert.rejects(media.get(id,filename),(e:any)=>e?.$metadata?.httpStatusCode===404 || e?.name==="NoSuchKey");
  }
  console.log("PASS: both test objects removed and verified absent");
}catch(e){
  // Do not expose provider diagnostics, endpoints, or credentials.
  console.error("Qualification failed:",e instanceof Error?e.name:"Error");
  process.exitCode=1;
}finally{
  if(id){try{await media.removeRun(id);}catch{console.error("Synthetic run cleanup failed; inspect run",id);process.exitCode=1;}}
  rmSync(root,{recursive:true,force:true});
}