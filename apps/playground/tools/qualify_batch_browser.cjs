/** Offline UI and read-only attachment to an existing synthetic batch. Never submits or deletes. */
const {chromium}=require(process.env.RL_PLAYWRIGHT||"playwright"),assert=require("node:assert/strict");
const root="http://127.0.0.1:3300",id=process.env.RL_BATCH_ACTION;
(async()=>{const b=await chromium.launch({headless:true,channel:"msedge"});try{
 const p=await b.newPage({viewport:{width:1440,height:1000}});p.setDefaultTimeout(45000);const errors=[];p.on("pageerror",e=>errors.push(e.message));
 await p.goto(root);await p.getByRole("button",{name:"FIBO 2.0",exact:true}).click();
 await p.getByRole("combobox",{name:"Batch count"}).click();await p.getByRole("option",{name:"4",exact:true}).click();
 await p.getByRole("textbox",{name:"Prompt Required"}).fill("A geometric cube on a white background.");
 await p.getByRole("button",{name:"Validate inputs",exact:true}).click();await p.getByText("Inputs valid",{exact:true}).waitFor();
 await p.getByRole("button",{name:"Generate × 4",exact:true}).waitFor();
 assert(await p.getByRole("button",{name:"Generate × 4",exact:true}).isEnabled());
 if(process.env.RL_BATCH_SCREENSHOT)await p.screenshot({path:process.env.RL_BATCH_SCREENSHOT,fullPage:true});
 await p.getByRole("button",{name:"BiRefNet",exact:true}).click();
 await p.getByRole("button",{name:"Validate inputs",exact:true}).waitFor();assert.equal(await p.getByRole("combobox",{name:"Batch count"}).count(),0);
 console.log("PASS registry-driven batch control, count 4 validation, hidden for unsupported mode");
 if(id){assert(/^[0-9a-f-]{36}$/.test(id));await p.addInitScript(k=>localStorage.setItem("renderlab-active-action",k),id);await p.reload();
  await p.getByText(/Batch · \d+\/4 settled/).waitFor({timeout:120000});
  assert.equal(await p.locator(".panel").getByText(/^Output [1-4]$/).count(),4);
  if(process.env.RL_BATCH_PROGRESS_SCREENSHOT)await p.screenshot({path:process.env.RL_BATCH_PROGRESS_SCREENSHOT,fullPage:true});
  console.log("PASS read-only parent reattachment and four child rows");
 }
 assert.equal(errors.length,0,errors.join(";"));
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});