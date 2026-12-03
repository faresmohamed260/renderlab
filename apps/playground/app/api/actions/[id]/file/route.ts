import {json,trustedRequest} from "../../../../../lib/form-bridge";
import {actionBridge} from "../../../../../lib/actions";
export const runtime="nodejs";
export const dynamic="force-dynamic";
export async function GET(request:Request,{params}:{params:Promise<{id:string}>}){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 const file=new URL(request.url).searchParams.get("file")??"";
 if(!/^out-[a-z0-9_-]+\.[a-z0-9]{1,5}$/.test(file))return json({error:"Invalid output"},400);
 try{const r=await actionBridge("file",(await params).id,{file}) as unknown as {data_base64?:string;content_type?:string};
 if(!r?.data_base64||!["image/png","image/jpeg","image/webp"].includes(r.content_type??""))return json({error:"Output unavailable"},404);
 return new Response(Buffer.from(r.data_base64,"base64"),{headers:{"Content-Type":r.content_type!,"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"}});
 }catch{return json({error:"Archive read unavailable"},503)}
}
