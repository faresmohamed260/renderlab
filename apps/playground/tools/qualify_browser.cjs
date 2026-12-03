/** Actual Edge UI test. --execute authorizes exactly one Full edit render; no replay. --references=1 draws a mask. */
const {chromium}=require(process.env.RL_PLAYWRIGHT||"playwright"),fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{performance}=require("node:perf_hooks"),{createHash}=require("node:crypto");
const root="http://127.0.0.1:3300",execute=process.argv.includes("--execute"),journal=process.env.RL_BROWSER_JOURNAL;
if(execute&&(!journal||fs.existsSync(journal)))throw Error("Require a new journal path for exactly one intentional submission");
const count=Number((process.argv.find(s=>s.startsWith("--references="))??"--references=1").split("=")[1]);assert(Number.isInteger(count)&&count>=1&&count<=4);const evidence={requests:0,phase:"offline",variant:"full",workflow:"fibo-edit-"+count};
function save(){if(journal)fs.writeFileSync(journal,JSON.stringify(evidence,null,2))}
(async()=>{const b=await chromium.launch({headless:true,channel:"msedge"});try{
 const p=await b.newPage({viewport:{width:1440,height:1000}});p.setDefaultTimeout(40000);const errors=[];p.on("pageerror",e=>errors.push(e.message));
 await p.goto(root);await p.getByRole("button",{name:"FIBO 2.0",exact:true}).click();await p.getByRole("button",{name:"Edit",exact:true}).click();await p.getByRole("button",{name:"Run edit",exact:true}).waitFor();
 await p.getByRole("combobox",{name:"Variant"}).click();await p.getByRole("option",{name:"Full",exact:true}).click();
 await p.getByRole("textbox",{name:"Prompt Required"}).fill(count===1?"Change the selected geometric shape to blue.":"Arrange the reference shapes into a clean geometric composition.");
 const source=path.join(__dirname,"p6-ref-0.png");const file=p.locator('input[type=file]').first();await file.setInputFiles(Array.from({length:count},(_,i)=>path.join(__dirname,"p6-ref-"+i+".png")));
 if(count===1){
 await p.getByRole("button",{name:"Draw mask",exact:true}).click();const canvas=p.getByLabel("Mask drawing canvas");await canvas.waitFor();await canvas.scrollIntoViewIfNeeded();
 const r=await canvas.boundingBox();assert(r&&r.width>0&&r.height>0);
 await p.mouse.move(r.x+r.width*.35,r.y+r.height*.4);await p.mouse.down();await p.mouse.move(r.x+r.width*.65,r.y+r.height*.4,{steps:8});await p.mouse.up();
 const pixels=await p.evaluate(()=>{const c=document.querySelector(".mask-stage canvas[hidden]"),g=c.getContext("2d");return {w:c.width,h:c.height,center:g.getImageData(Math.floor(c.width*.5),Math.floor(c.height*.4),1,1).data[0],corner:g.getImageData(0,0,1,1).data[0]}});
 assert.equal(pixels.center,255);assert.equal(pixels.corner,0);
 await p.getByRole("button",{name:"Erase",exact:true}).click();await p.mouse.click(r.x+r.width*.5,r.y+r.height*.4);
 assert.equal(await p.evaluate(()=>{const c=document.querySelector(".mask-stage canvas[hidden]");return c.getContext("2d").getImageData(Math.floor(c.width*.5),Math.floor(c.height*.4),1,1).data[0]}),0);
 await p.getByRole("button",{name:"Paint",exact:true}).click();await p.mouse.click(r.x+r.width*.5,r.y+r.height*.4);
 if(process.env.RL_SCREENSHOT)await p.screenshot({path:process.env.RL_SCREENSHOT,fullPage:true});
 await p.getByRole("button",{name:"Use drawn mask",exact:true}).click();await p.getByText("drawn-mask.png",{exact:false}).first().waitFor();
 await p.getByRole("button",{name:"Validate inputs",exact:true}).click();await p.getByText("Inputs valid",{exact:true}).waitFor();assert((await p.locator(".validation").innerText()).includes("2 original files"));
 evidence.mask=pixels;console.log("PASS mask drawing, erase, native-size white/black export",pixels);
 }else{assert.equal(await p.getByRole("button",{name:"Draw mask",exact:true}).count(),0);await p.getByRole("button",{name:"Validate inputs",exact:true}).click();await p.getByText("Inputs valid",{exact:true}).waitFor();assert((await p.locator(".validation").innerText()).includes(count+" original files"))}
 evidence.offlineValidated=true;save();
 if(!execute){if(count===1){await file.setInputFiles(path.join(__dirname,"p6-ref-1.png"));await p.getByText("drawn-mask.png",{exact:false}).first().waitFor({state:"detached"});await p.getByRole("button",{name:"Validate inputs",exact:true}).click();await p.getByText("Inputs valid",{exact:true}).waitFor();assert((await p.locator(".validation").innerText()).includes("1 original files"));console.log("PASS replacing source clears stale mask")};assert.equal(errors.length,0);return}
 let requestStart,clickStart;
 const isPost=req=>req.method()==="POST"&&new URL(req.url()).pathname==="/api/actions";
 p.on("request",req=>{if(isPost(req)){evidence.requests++;requestStart=performance.now();evidence.phase="dispatching";save();console.log("POST observed")}});
 p.on("requestfailed",req=>{if(isPost(req)){evidence.requestError=req.failure()?.errorText;save()}});
 p.on("response",r=>{if(!isPost(r.request()))return;evidence.responseMs=Math.round(performance.now()-requestStart);evidence.clickToResponseMs=Math.round(performance.now()-clickStart);evidence.status=r.status();save();console.log("POST response headers",evidence.status,evidence.responseMs,"ms")});
 clickStart=performance.now();evidence.phase="planned";save();
 await p.getByRole("button",{name:"Run edit",exact:true}).click({noWaitAfter:true});
 await p.waitForFunction(()=>!!localStorage.getItem("renderlab-active-action"));
 const id=await p.evaluate(()=>localStorage.getItem("renderlab-active-action"));evidence.actionId=id;save();
 await p.locator('[data-submission="acknowledged"]').waitFor({timeout:65000});
 evidence.browserAckMs=Math.round(performance.now()-clickStart);evidence.phase="accepted";save();
 assert.equal(evidence.status,202);assert.equal(evidence.requests,1);assert.equal(await p.evaluate(()=>localStorage.getItem("renderlab-active-action")),id);
 console.log("PASS browser JSON acknowledgment",evidence.browserAckMs,"ms",id);
 await p.reload();assert.equal(await p.evaluate(()=>localStorage.getItem("renderlab-active-action")),id);
 await p.getByRole("link",{name:"Download verified output"}).waitFor({timeout:240000});
 await p.waitForFunction(()=>{const i=document.querySelector('img[alt="Verified generated output"]');return i?.complete&&i.naturalWidth>0},null,{timeout:90000});
 const v=await(await p.request.get(root+"/api/actions/"+id)).json();assert.equal(v.phase,"succeeded");evidence.runId=v.runId;evidence.jobId=v.jobId;evidence.gpuSeconds=v.executionSeconds;save();
 const d=await(await p.request.get(root+"/api/history/"+v.runId)).json();assert.equal(d.variant,"full");assert.equal(d.workflow,evidence.workflow);assert.equal(d.actionId,id);assert(d.verified&&d.canDelete);assert.equal(d.inputs.length,count===1?2:count);
 for(const f of [...d.inputs,...d.outputs]){const res=await p.request.get(root+"/api/history/"+v.runId+"/file?file="+encodeURIComponent(f.file));assert(res.ok());const bytes=await res.body();assert.equal(bytes.length,f.sizeBytes);assert.equal(createHash("sha256").update(bytes).digest("hex"),f.sha256);const m=/^input-images-(\d+)\./.exec(f.file);if(m)assert.equal(createHash("sha256").update(bytes).digest("hex"),createHash("sha256").update(fs.readFileSync(path.join(__dirname,"p6-ref-"+(Number(m[1])-1)+".png"))).digest("hex"))}
 evidence.verified=true;save();const del=await(await p.request.delete(root+"/api/history/"+v.runId)).json();assert.equal(del.deleted,true);assert.equal(del.id,v.runId);evidence.deleted=true;evidence.phase="complete";save();assert.equal(errors.length,0,errors.join(";"));console.log("PASS Full "+evidence.workflow+", browser reload/output, all archive checksums, exact guarded synthetic delete",v.runId,v.executionSeconds);
 }finally{await b.close()}})().catch(e=>{evidence.error=e.message;save();console.error(e);process.exit(1)});