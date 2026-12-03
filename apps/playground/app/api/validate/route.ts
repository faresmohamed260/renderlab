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
  const reader=request.body?.getReader();if(!reader)return json({error:"Missing body"},400);
  const chunks:Uint8Array[]=[];let n=0;
  for(;;){const {value,done}=await reader.read();if(done)break;n+=value.length;if(n>LIMIT){await reader.cancel();return json({error:"Form body exceeds 32 MiB"},413)}chunks.push(value)}
  const form=await new Response(Buffer.concat(chunks),{headers:{"content-type":request.headers.get("content-type")!}}).formData();
  const envelope=form.get("envelope");if(typeof envelope!=="string"||form.getAll("envelope").length!==1)return json({error:"Missing validation envelope"},400);
  const input=JSON.parse(envelope);
  if(!input||typeof input!=="object"||Array.isArray(input)||Object.keys(input).sort().join(",")!=="modeId,modelId,values,variant")return json({error:"Invalid envelope"},400);
  const files:Record<string,{name:string;type:string;data:string}[]>=Object.create(null);
  for(const [key,value] of form.entries()){
   if(key==="envelope")continue;
   if(typeof value==="string"||!/^file:[a-z][a-z0-9_-]{0,63}$/.test(key))return json({error:"Invalid file part"},400);
   (files[key.slice(5)]??=[]).push({name:value.name,type:value.type,data:Buffer.from(await value.arrayBuffer()).toString("base64")});
  }
  const result=await offlineBridge("form_validate.py",{...input,files});
  return json(result,result&&typeof result==="object"&&"valid" in result&&result.valid===true?200:422);
 }catch{return json({valid:false,error:"Validation unavailable or malformed request"},400)}finally{checking=false}
}
