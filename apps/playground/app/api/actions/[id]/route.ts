import {json,trustedRequest} from "../../../../lib/form-bridge";
import {actionBridge} from "../../../../lib/actions";
export const runtime="nodejs";
export const dynamic="force-dynamic";
export async function GET(request:Request,{params}:{params:Promise<{id:string}>}){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 try{const r=await actionBridge("status",(await params).id);return json(r,r&&"phase" in r?200:503)}catch{return json({error:"Status unavailable; action retained"},503)}
}
