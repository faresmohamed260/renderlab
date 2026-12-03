import {json,trustedRequest} from "../../../lib/form-bridge";
import {historyBridge} from "../../../lib/history";
export const runtime="nodejs";
export const dynamic="force-dynamic";
export async function GET(request:Request){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 const offset=Number(new URL(request.url).searchParams.get("offset")??0);
 if(!Number.isInteger(offset)||offset<0||offset>10000)return json({error:"Invalid page"},400);
 try{const r=await historyBridge("list",{offset});return json(r,"error" in r?503:200)}catch{return json({error:"History unavailable"},503)}
}
