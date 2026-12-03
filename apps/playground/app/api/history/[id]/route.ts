import {json,trustedRequest} from "../../../../lib/form-bridge";
import {historyBridge,runId} from "../../../../lib/history";
export const runtime="nodejs";
export const dynamic="force-dynamic";
export async function GET(request:Request,{params}:{params:Promise<{id:string}>}){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 const {id}=await params;if(!runId(id))return json({error:"Invalid run"},400);
 try{const r=await historyBridge("get",{id});return json(r,r.id===id?200:404)}catch{return json({error:"History unavailable"},503)}
}
export async function DELETE(request:Request,{params}:{params:Promise<{id:string}>}){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 const {id}=await params;if(!runId(id))return json({error:"Invalid run"},400);
 try{const r=await historyBridge("delete",{id});return json(r,r.deleted===true?200:409)}catch{return json({error:"Deletion response unavailable; refresh before retrying"},503)}
}
