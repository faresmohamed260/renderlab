import {json,trustedRequest} from "../../../lib/form-bridge";
import {readSubmission} from "../../../lib/multipart";
import {actionBridge,actionId} from "../../../lib/actions";
export const runtime="nodejs";
export const dynamic="force-dynamic";
let dispatching=false;
export async function POST(request:Request){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 if(dispatching)return json({error:"Submission already being processed"},409);
 if(!request.headers.get("content-type")?.startsWith("multipart/form-data;"))return json({error:"Expected multipart"},415);
 if(Number(request.headers.get("content-length"))>32*1024*1024)return json({error:"Body too large"},413);
 dispatching=true;
 try{const {actionId:id,...payload}=await readSubmission(request,true);if(typeof id!=="string"||!actionId(id))return json({error:"Invalid action ID"},400);
 const result=await actionBridge("submit",id,{payload});return json(result,result&&"phase" in result?202:422);
 }catch{return json({error:"Submission response unavailable; preserve action ID and check status before taking further action"},503)}finally{dispatching=false}
}
