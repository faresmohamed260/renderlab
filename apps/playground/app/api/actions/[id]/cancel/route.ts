import {json,trustedRequest} from "../../../../../lib/form-bridge";
import {actionBridge} from "../../../../../lib/actions";
export const runtime="nodejs";
export async function POST(request:Request,{params}:{params:Promise<{id:string}>}){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 try{return json(await actionBridge("cancel",(await params).id))}catch{return json({requested:false,confirmed:false,reason:"Cancellation response uncertain; inspect status"},503)}
}
