import "server-only";
import {spawn} from "node:child_process";
import path from "node:path";
export function offlineBridge(script:"form_catalog.py"|"form_validate.py"|"action_bridge.py"|"history_bridge.py",input?:unknown,options:{timeout?:number;maxBytes?:number}={}):Promise<unknown>{
 return new Promise((resolve,reject)=>{
  const child=spawn(process.env.RENDERLAB_PYTHON||"python",[path.join(process.cwd(),"tools",script)],{cwd:process.cwd(),windowsHide:true,env:{...process.env,PYTHONUTF8:"1",MODAL_PROFILE:"faresmohamed260"},stdio:["pipe","pipe","ignore"]});
  const chunks:Buffer[]=[];let length=0;
  const timer=setTimeout(()=>{child.kill();reject(new Error("Validation timed out"))},options.timeout??45000);
  child.on("error",e=>{clearTimeout(timer);reject(e)});
  child.stdout.on("data",(b:Buffer)=>{length+=b.length;if(length>(options.maxBytes??1024*1024)){child.kill();reject(new Error("Invalid bridge response"))}else chunks.push(b)});
  child.on("close",code=>{clearTimeout(timer);try{if(code!==0)throw new Error("Bridge failed");resolve(JSON.parse(Buffer.concat(chunks).toString("utf8")))}catch(e){reject(e)}});
  child.stdin.on("error",()=>{});child.stdin.end(input===undefined?undefined:JSON.stringify(input));
 });
}
export function trustedRequest(request:Request){
 const h=request.headers.get("host"),o=request.headers.get("origin");
 return (h==="localhost:3300"||h==="127.0.0.1:3300")&&(!o||o==="http://"+h)&&request.headers.get("sec-fetch-site")!=="cross-site";
}
export function json(data:unknown,status=200){return Response.json(data,{status,headers:{"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"}})}
