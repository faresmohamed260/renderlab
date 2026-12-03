import {readSubmission} from "../../../lib/multipart";
import {offlineBridge,trustedRequest,json} from "../../../lib/form-bridge";
export const runtime="nodejs";
export const dynamic="force-dynamic";
const LIMIT=32*1024*1024;
let checking=false;
export async function POST(request:Request){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 if(checking)return json({error:"Validation already running"},409);
 if(!request.headers.get("content-type")?.startsWith("multipart/form-data;"))return json({error:"Expected multipart form"},415);
 if(Number(request.headers.get("content-length"))>LIMIT)return json({error:"Form body exceeds 32 MiB"},413);
 checking=true;
 try{
  const input=await readSubmission(request);
  const result=await offlineBridge("form_validate.py",input);
  return json(result,result&&typeof result==="object"&&"valid" in result&&result.valid===true?200:422);
 }catch{return json({valid:false,error:"Validation unavailable or malformed request"},400)}finally{checking=false}
}
