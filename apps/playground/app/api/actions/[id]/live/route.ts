import {json,trustedRequest} from "../../../../../lib/form-bridge";
import {actionBridge} from "../../../../../lib/actions";
export const runtime="nodejs";
export const dynamic="force-dynamic";
export async function GET(request:Request,{params}:{params:Promise<{id:string}>}){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 try{return json(await actionBridge("live",(await params).id))}catch{return json({progress:null,preview:null,queue:null},503)}
}
