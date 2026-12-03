/** Actual browser, synthetic input, one explicit submit, no automatic replay. */
const {chromium}=require(process.env.RL_PLAYWRIGHT||"playwright"),fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{createHash}=require("node:crypto"),{performance}=require("node:perf_hooks");
const root="http://127.0.0.1:3300",journal=process.env.RL_IMAGESR_JOURNAL,execute=process.argv.includes("--execute"),resume=process.argv.includes("--resume");
if(execute&&(!journal||fs.existsSync(journal)))throw Error("New qualification journal required");
if(resume&&(!journal||!fs.existsSync(journal)||execute))throw Error("Resume requires existing journal only");
const evidence=resume?JSON.parse(fs.readFileSync(journal,"utf8")):{workflow:"kandinsky-imagesr-upscale",variant:"full",requests:0,phase:"offline",scale:"x4",creativity:4};
const sha=b=>createHash("sha256").update(b).digest("hex");
const save=()=>{if(journal)fs.writeFileSync(journal,JSON.stringify(evidence,null,2))};
const source=path.resolve(__dirname,"../../../workflow-registry/models/kandinsky-imagesr-2/tests/fixtures/source.png");
const visuals=path.resolve(__dirname,"../../../docs/visuals");
(async()=>{const b=await chromium.launch({headless:true,channel:"msedge"});try{
 const p=await b.newPage({viewport:{width:1440,height:1000}});p.setDefaultTimeout(60000);
 const errors=[];p.on("pageerror",e=>errors.push(e.message));
 if(resume){assert(evidence.actionId&&evidence.requests===1&&!evidence.deleted);evidence.initialHarnessError??=evidence.error;if(evidence.error&&evidence.error!==evidence.initialHarnessError)evidence.resumeHarnessError=evidence.error;delete evidence.error;await p.addInitScript(k=>localStorage.setItem("renderlab-active-action",k),evidence.actionId);await p.goto(root)}else{
 await p.goto(root);await p.getByRole("button",{name:"Kandinsky ImageSR 2.0",exact:true}).click();
 await p.getByRole("button",{name:"Enhance / Upscale",exact:true}).last().waitFor();
 await p.locator('input[type=file]').first().setInputFiles(source);
 const tiles=p.locator(".choice-tile");assert.equal(await tiles.count(),3);
 assert.equal(await tiles.nth(2).getAttribute("data-selected"),"true");
 for(let i=0;i<3;i++){await tiles.nth(i).click();assert.equal(await tiles.nth(i).getAttribute("data-selected"),"true")}
 const slider=p.getByRole("slider",{name:/Creativity/i});await slider.waitFor();
 await slider.focus();await slider.press("Home");
 const val=()=>slider.evaluate(el=>Number(el.getAttribute("aria-valuenow")??el.value));
 assert.equal(await val(),0);await slider.press("End");assert.equal(await val(),8);
 for(let i=0;i<4;i++)await slider.press("ArrowLeft");assert.equal(await val(),4);
 assert.deepEqual(await p.locator(".scale-labels span").allTextContents(),["Faithful","Balanced","Creative"]);
 await p.getByRole("button",{name:"Validate inputs",exact:true}).click();
 await p.getByText("Inputs valid",{exact:true}).waitFor();
 await p.screenshot({path:path.join(visuals,"playground-imagesr-controls.png"),fullPage:true});
 evidence.controlsVerified=true;save();console.log("PASS control defaults, all three tiles, slider 0/4/8, offline validation");
 if(!execute)return;
 let start=0;
 const isPost=r=>r.method()==="POST"&&new URL(r.url()).pathname==="/api/actions";
 p.on("request",r=>{if(isPost(r)){evidence.requests++;evidence.phase="dispatching";start=performance.now();save();console.log("POST observed")}});
 p.on("response",r=>{if(isPost(r.request())){evidence.postMs=Math.round(performance.now()-start);evidence.httpStatus=r.status();save();console.log("POST",r.status(),evidence.postMs)}});
 evidence.phase="planned";save();
 await p.getByRole("button",{name:"Enhance / Upscale",exact:true}).last().click({noWaitAfter:true});
 await p.waitForFunction(()=>!!localStorage.getItem("renderlab-active-action"));
 const id=await p.evaluate(()=>localStorage.getItem("renderlab-active-action"));evidence.actionId=id;save();
 await p.locator('[data-submission="acknowledged"]').waitFor({timeout:120000});
 assert.equal(evidence.requests,1);assert.equal(evidence.httpStatus,202);
 await p.reload();}
 const id=evidence.actionId;await p.getByRole("link",{name:"Download verified output"}).waitFor({timeout:480000});
 await p.waitForFunction(()=>{const i=document.querySelector('img[alt="Verified generated output"]');return i?.complete&&i.naturalWidth>0},null,{timeout:120000});
 const dims=await p.locator('img[alt="Verified generated output"]').evaluate(i=>[i.naturalWidth,i.naturalHeight]);assert.deepEqual(dims,[1028,772]);evidence.output=dims;
 await p.screenshot({path:path.join(visuals,"playground-imagesr-result.png"),fullPage:true});
 const v=resume&&evidence.runId?{runId:evidence.runId,jobId:evidence.jobId,executionSeconds:evidence.gpuSeconds,phase:"succeeded"}:await(await p.request.get(root+"/api/actions/"+id,{timeout:120000})).json();assert.equal(v.phase,"succeeded");evidence.runId=v.runId;evidence.jobId=v.jobId;evidence.gpuSeconds=v.executionSeconds;save();
 const detail=await(await p.request.get(root+"/api/history/"+v.runId,{timeout:120000})).json();assert(detail.verified&&detail.canDelete&&detail.workflow===evidence.workflow&&detail.actionId===id);assert.equal(detail.parameters.scale,"x4");assert.equal(detail.parameters.creativity,4);assert.equal(detail.inputs.length,1);assert.equal(detail.outputs.length,1);
 for(const f of [...detail.inputs,...detail.outputs]){
  const res=await p.request.get(root+"/api/history/"+v.runId+"/file?file="+encodeURIComponent(f.file),{timeout:120000});assert(res.ok());const bytes=await res.body();assert.equal(bytes.length,f.sizeBytes);assert.equal(sha(bytes),f.sha256);
  if(f.file.startsWith("input-"))assert.equal(sha(bytes),sha(fs.readFileSync(source)));
 }
 evidence.verified=true;save();
 await p.screenshot({path:path.join(visuals,"playground-imagesr-result.png"),fullPage:true});
 const del=await(await p.request.delete(root+"/api/history/"+v.runId,{timeout:120000})).json();assert(del.deleted&&del.id===v.runId);evidence.deleted=true;evidence.phase="complete";save();assert.equal(errors.length,0,errors.join(";"));console.log("PASS browser managed output, verified R2 originals and result, guarded delete",v.runId,v.executionSeconds);
 }finally{await b.close()}})().catch(e=>{evidence.error=e.message;save();console.error(e);process.exit(1)});