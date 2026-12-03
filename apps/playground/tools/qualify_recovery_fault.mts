/** P6 isolated storage fault: real history class and real R2, synthetic GPU receipt. */
import {readFileSync} from "node:fs";
import {RenderLabRunner} from "./renderlab.ts";
import {loadRegistry} from "./server/registry.ts";
import {R2MediaStore} from "./server/media-storage.ts";
const p=JSON.parse(readFileSync(0,"utf8"));
const media=R2MediaStore.fromEnv();
const bytes=Buffer.from(p.image,"base64");
const broken={put:async(run,file,data,type)=>{
 await media.put(run,file,data,type);
 if(file.startsWith("out-"))throw Error("Injected loss after verified R2 write");
},get:media.get.bind(media),removeRun:media.removeRun.bind(media)};
const runner=new RenderLabRunner("https://127.0.0.1:1","https://127.0.0.1:1",{token:"isolated",modalKey:"isolated",modalSecret:"isolated"});
const history=runner.createHistory(p.directory,broken);
const app=loadRegistry().apps.find(a=>a.id==="birefnet-remove-background");
const e=await history.start(app,{},undefined,p.owner,"full",{actionKey:p.gatewayKey,originals:[{id:"image-1",kind:"image",name:"synthetic.png",bytes,type:"image/png"}]});
const job={id:p.job,status:"succeeded",error:null,startedAt:new Date(),completedAt:new Date(),outputs:[{name:"synthetic.png",nodeId:"6",type:"image",contentType:"image/png",toBytes:async()=>bytes}],wait:async()=>{},cancel:async()=>{},async *events(){}};
// A restarted writer has no in-memory live entry. Retain the exact persisted
// identity and reopen it with a fresh History instance.
console.log(JSON.stringify({runId:e.id,stage:"input archived"}));
const restarted=runner.createHistory(p.directory,broken);
const r=await restarted.recover(e.id,p.owner,job,true);
if(r.status!=="archive_pending"||r.outputs.length!==0)throw Error("Fault not hidden");
const stored=await media.get(e.id,"out-01.png");
if(!Buffer.from(stored.bytes).equals(bytes))throw Error("Interrupted write did not reach R2");
console.log(JSON.stringify({entry:JSON.parse(readFileSync(p.directory+"/"+e.id+"/meta.json","utf8")),partialWrite:true}));
