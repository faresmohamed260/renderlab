import {test} from "node:test";
import {mkdtempSync,mkdirSync,writeFileSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import assert from "node:assert/strict";
import {loadRegistry,modelKey} from "../server/registry.ts";
import {applyInputs,resolveValues,Runner, type Values} from "../server/runner.ts";
import {protectedFetch,RenderLabRunner} from "../renderlab.ts";
import {hasLite,loadLite,modelsFor,renames,resolveVariant} from "../server/variants.ts";
const {apps,problems}=loadRegistry();
test("all registered models validate with separate pack identities",()=> {
  assert.deepEqual(problems,[]);
  const fibo=apps.filter(a=>a.pack==="fibo-2");
  assert.equal(fibo.length,5);
  assert.equal(new Set(fibo.map(a=>modelKey(a))).size,1);
  const bg=apps.find(a=>a.id==="birefnet-remove-background")!;
  assert.ok(bg);
  assert.notEqual(modelKey(bg),modelKey(fibo[0]));
  const graph=structuredClone(bg.graph!);
  const values:Values={image:{bytes:new Uint8Array([1]),name:"input.png"}};
  applyInputs(bg,resolveValues(bg,values),{setInput:(n,k,v)=>graph[n].inputs[k]=v},f=>f.name);
  assert.equal(graph["1"].inputs.image,"input.png");
  assert.equal(graph["2"].inputs.bg_removal_name,"birefnet.safetensors");
  assert.equal(graph["5"].class_type,"JoinImageWithAlpha");
  assert.equal(graph["6"].class_type,"SaveImage");
});
test("generation and all reference counts bind exact graph inputs",()=>{
  for(let count=0;count<5;count++){
    const app=apps.find(a=>a.id===(count?"fibo-edit-"+count:"fibo-generate"))!;
    const graph=structuredClone(app.graph!);
    const values:Values={vgl:'{"edit_instruction":"test"}',seed:123,steps:5,negative_prompt:"blur",cfg:2,prefix:"test",width:768,height:512};
    for(let i=1;i<=count;i++)values["image_"+i]={bytes:new Uint8Array([1]),name:"ref-"+i+".png"};
    applyInputs(app,resolveValues(app,values),{setInput:(n,k,v)=>graph[n].inputs[k]=v},f=>f.name);
    assert.equal(graph["5"].inputs.prompt,values.vgl);
    assert.equal(graph["6"].inputs.seed,123);
    assert.equal(graph["6"].inputs.cfg,2);
    assert.equal(graph["6"].inputs.steps,5);
    assert.equal(graph["8"].inputs.filename_prefix,"test");
    assert.equal(graph["5"].inputs.width,count?0:768);
    for(let i=1;i<=count;i++)assert.equal(graph["image-"+i].inputs.image,"ref-"+i+".png");
  }
});
test("transport never leaks credentials to another origin or redirect",async()=>{
  let calls=0;
  const f=protectedFetch("https://gpu.example",{token:"test",modalKey:"id",modalSecret:"secret"},async(input,init)=>{
    calls++;const h=new Headers(init?.headers);assert.equal(h.get("modal-key"),"id");assert.equal(h.get("authorization"),"Bearer test");assert.equal(init?.redirect,"error");return new Response("{}");
  });
  await assert.rejects(f("https://evil.example"),/Cross-origin/);
  await f("https://gpu.example/api/v2/jobs");
  assert.equal(calls,1);
});
test("runner forwards stable idempotency key through official SDK",async()=>{
  const app=apps.find(a=>a.id==="fibo-generate")!;
  let saw=false;
  const runner=new Runner({baseUrl:"https://gpu.example",token:"test",fetch:async(input,init)=>{
    const u=new URL(input instanceof Request?input.url:input.toString());
    if(u.pathname==="/models/prepare")return new Response("",{status:404});
    if(u.pathname==="/api/v2/jobs"){
      const headers=new Headers(init?.headers ?? (input instanceof Request?input.headers:undefined));
      assert.equal(headers.get("Idempotency-Key"),"fixed-action");
      saw=true;
      return new Response(JSON.stringify({id:"test",status:"queued",outputs:[],urls:{self:"/api/v2/jobs/test",events:"/api/v2/jobs/test/events",cancel:"/api/v2/jobs/test/cancel"}}),{status:201,headers:{"Content-Type":"application/json"}});
    }
    throw new Error("Unexpected route "+u.pathname);
  }});
  await runner.submit(app,{vgl:'{"short_description":"test"}'},undefined,"full","fixed-action");
  assert.equal(saw,true);
});

test("lite selection requires a reviewed mapping and swaps only declared weights",async()=>{
  const bridge=Object.create(RenderLabRunner.prototype) as any;
  bridge.runner={submit:async()=>{throw new Error("should not submit")}};
  await assert.rejects(bridge.submit("birefnet-remove-background",{},"stable",undefined,"lite"),/No reviewed lite/);
  const dir=mkdtempSync(join(tmpdir(),"renderlab-lite-"));
  try{
    mkdirSync(join(dir,"lite"));
    const path=join(dir,"lite","variants.json");
    writeFileSync(path,JSON.stringify({variants:{"full.safetensors":{
      repo:"Example/Model",file:"lite.safetensors",gb:0.5,format:"fp8",source:"official"}}}));
    const model={repo:"Example/Model",file:"full.safetensors",dir:"vae",gb:1,phase:"decode" as const,
      lite:loadLite(dir).get("full.safetensors")};
    assert.equal(hasLite({models:[model]}),true);
    assert.equal(modelsFor({models:[model]},"lite")[0].file,"lite.safetensors");
    assert.equal(renames({models:[model]},"lite").get("full.safetensors"),"lite.safetensors");
    writeFileSync(path,JSON.stringify({variants:{"full.safetensors":{
      repo:"Example/Model",file:"../bad.safetensors",gb:0.5,format:"fp8",source:"official"}}}));
    assert.throws(()=>loadLite(dir),/Invalid reviewed/);
  }finally{rmSync(dir,{recursive:true,force:true});}
});

test("FIBO default preserves INT8, explicit full selects BF16",()=>{
  const app=apps.find(a=>a.id==="fibo-generate")!;
  assert.equal(resolveVariant(app),"lite");
  assert.equal(resolveVariant(app,"full"),"full");
  assert.equal(resolveVariant(apps.find(a=>a.id==="birefnet-remove-background")!),"full");
  const full=modelsFor(app,"full").map(m=>m.file);
  const lite=modelsFor(app,"lite").map(m=>m.file);
  assert.ok(full.includes("diffusion_models/fibo2_edit_turbo_bf16.safetensors"));
  assert.ok(lite.includes("diffusion_models/fibo2_edit_turbo_int8_convrot.safetensors"));
  assert.ok(lite.includes("text_encoders/qwen3vl_4b_int8_convrot.safetensors"));
  assert.ok(full.includes("vae/flux2-vae.safetensors")&&lite.includes("vae/flux2-vae.safetensors"));
  assert.notEqual(modelKey(app,"full"),modelKey(app,"lite"));
  assert.equal(modelKey(app),modelKey(app,"lite"));
});
