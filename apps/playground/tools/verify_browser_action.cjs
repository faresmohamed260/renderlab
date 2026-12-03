/** Verify/reconnect an already-dispatched synthetic qualification. Never submit another job. */
const {chromium}=require(process.env.RL_PLAYWRIGHT||"playwright"),fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{createHash}=require("node:crypto");
const root="http://127.0.0.1:3300",journal=process.env.RL_BROWSER_JOURNAL;
if(!journal||!process.argv.includes("--verify-and-delete"))throw Error("Require exact existing journal and opt-in to guarded synthetic deletion.");
const row=JSON.parse(fs.readFileSync(journal,"utf8"));const id=row.actionId;
assert(/^[0-9a-f-]{36}$/.test(id)&&row.requests===1&&row.offlineValidated&&!row.deleted&&/^fibo-edit-[1-4]$/.test(row.workflow)&&row.variant==="full");
const hash=b=>createHash("sha256").update(b).digest("hex"),save=()=>fs.writeFileSync(journal,JSON.stringify(row,null,2));
(async()=>{const b=await chromium.launch({headless:true,channel:"msedge"});try{
 const p=await b.newPage({viewport:{width:1440,height:1000}}),errors=[];p.on("pageerror",e=>errors.push(e.message));
 await p.addInitScript(k=>localStorage.setItem("renderlab-active-action",k),id);await p.goto(root);
 await p.getByRole("link",{name:"Download verified output"}).waitFor({timeout:240000});
 await p.waitForFunction(()=>{const i=document.querySelector('img[alt="Verified generated output"]');return i?.complete&&i.naturalWidth>0},null,{timeout:90000});
 const v=await(await p.request.get(root+"/api/actions/"+id)).json();assert.equal(v.phase,"succeeded");assert.equal(v.actionId,id);row.runId=v.runId;row.jobId=v.jobId;row.gpuSeconds=v.executionSeconds;save();
 const d=await(await p.request.get(root+"/api/history/"+v.runId)).json();assert.equal(d.variant,row.variant);assert.equal(d.workflow,row.workflow);assert.equal(d.actionId,id);assert(d.verified&&d.canDelete);
 const n=Number(row.workflow.split("-").pop());assert.equal(d.inputs.length,n===1?2:n);assert(d.outputs.length>0);
 for(const f of [...d.inputs,...d.outputs]){
  const r=await p.request.get(root+"/api/history/"+v.runId+"/file?file="+encodeURIComponent(f.file));assert(r.ok());const bytes=await r.body();assert.equal(bytes.length,f.sizeBytes);assert.equal(hash(bytes),f.sha256);
  const m=/^input-images-(\d+)\./.exec(f.file);if(m)assert.equal(hash(bytes),hash(fs.readFileSync(path.join(__dirname,"p6-ref-"+(Number(m[1])-1)+".png"))));
  if(f.file.startsWith("input-mask-")){const pixels=await p.evaluate(async data=>{const b=await(await fetch("data:image/png;base64,"+data)).blob(),i=await createImageBitmap(b),c=document.createElement("canvas");c.width=i.width;c.height=i.height;const g=c.getContext("2d");g.drawImage(i,0,0);return {w:i.width,h:i.height,center:g.getImageData(Math.floor(i.width*.5),Math.floor(i.height*.4),1,1).data[0],corner:g.getImageData(0,0,1,1).data[0]}},bytes.toString("base64"));assert.deepEqual(pixels,{w:512,h:512,center:255,corner:0});row.archivedMask=pixels;}
 }
 assert.equal(errors.length,0,errors.join(";"));row.verified=true;row.reattached=true;save();const del=await(await p.request.delete(root+"/api/history/"+v.runId)).json();assert(del.deleted&&del.id===v.runId);row.deleted=true;row.phase="complete";save();
 console.log("PASS original action reattached without replay; source/output checksums and archived mask verified; exact synthetic deletion",v.runId,v.executionSeconds);
 }finally{await b.close()}})().catch(e=>{row.verificationError=e.message;save();console.error(e);process.exit(1)});