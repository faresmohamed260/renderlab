import "server-only";
import {offlineBridge} from "./form-bridge";
export const runId=(id:string)=>/^\d{8}-\d{9}-[0-9a-f]{4}$/.test(id);
export async function historyBridge(op:"list"|"get"|"file"|"delete",args:Record<string,unknown>={}){
 return await offlineBridge("history_bridge.py",{op,...args},{timeout:op==="file"||op==="delete"?90000:45000,maxBytes:op==="file"?34*1024*1024:1024*1024}) as Record<string,unknown>;
}
