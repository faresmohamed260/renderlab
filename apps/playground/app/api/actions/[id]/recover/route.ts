import {json,trustedRequest} from "../../../../../lib/form-bridge";
import {actionBridge} from "../../../../../lib/actions";
export const runtime="nodejs";
export async function POST(request:Request,{params}:{params:Promise<{id:string}>}){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 try{const r=await actionBridge("recover",(await params).id);return json(r,r&&"phase" in r?202:409)}catch{return json({error:"Recovery response unavailable; preserve action ID"},503)}
}
