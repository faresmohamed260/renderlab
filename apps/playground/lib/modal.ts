import "server-only";
import {execFile} from "node:child_process";
import {promisify} from "node:util";
import path from "node:path";
const run = promisify(execFile);
export async function modalDiagnostics(){
  const fallback = {status:"error",handles:false,files:null,expected:6,checkedAt:new Date().toISOString(),inventory:"Not verified",message:"Bounded local bridge check failed or timed out."};
  try {
    const {stdout} = await run(process.env.RENDERLAB_PYTHON || "python", [path.join(process.cwd(),"tools","modal_diagnostics.py")], {
      cwd:process.cwd(),timeout:40000,windowsHide:true,maxBuffer:16384,
      env:{...process.env,MODAL_PROFILE:"faresmohamed260",PYTHONUTF8:"1"},
    });
    const data=JSON.parse(stdout);
    if(!["ready","partial","error"].includes(data.status)||typeof data.handles!=="boolean"||typeof data.expected!=="number") return fallback;
    // Explicitly project only known diagnostic values; never forward raw bridge data.
    return {packs:Array.isArray(data.packs)?data.packs.filter((p: any)=>typeof p.id==="string"&&Number.isInteger(p.files)&&Number.isInteger(p.expected)).map((p:any)=>({id:p.id,files:p.files,expected:p.expected})):[],status:data.status,handles:data.handles,files:typeof data.files==="number"?data.files:null,expected:data.expected,checkedAt:data.checkedAt,inventory:["Reachable","Pack not ready","Unavailable"].includes(data.inventory)?data.inventory:"Not verified",message:data.handles?(data.status==="ready"?"Native handles, checkpoint sizes and representative CPU inventory verified.":"Partial connectivity; see inventory status."):"Modal native handle resolution failed."};
  }catch{return fallback}
}
