import {json,trustedRequest} from "../../../../../lib/form-bridge";
import {historyBridge,runId} from "../../../../../lib/history";
export const runtime="nodejs";
export const dynamic="force-dynamic";
export async function GET(request:Request,{params}:{params:Promise<{id:string}>}){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 const {id}=await params,file=new URL(request.url).searchParams.get("file")??"";
 if(!runId(id)||!/^(input|out)-[a-z0-9_-]{1,64}\.[a-z0-9]{1,5}$/.test(file))return json({error:"Invalid media"},400);
 try{const r=await historyBridge("file",{id,file});
 if(typeof r.data_base64!=="string"||!["image/png","image/jpeg","image/webp"].includes(String(r.content_type)))return json({error:"Media unavailable"},404);
 return new Response(Buffer.from(r.data_base64,"base64"),{headers:{"Content-Type":String(r.content_type),"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Content-Security-Policy":"default-src 'none'"}});
 }catch{return json({error:"Media unavailable"},503)}
}
