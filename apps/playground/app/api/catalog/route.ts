import {offlineBridge,trustedRequest,json} from "../../../lib/form-bridge";
export const runtime="nodejs";
export const dynamic="force-dynamic";
export async function GET(request:Request){
 if(!trustedRequest(request))return json({error:"Forbidden"},403);
 try{const data=await offlineBridge("form_catalog.py");if(!data||typeof data!=="object"||!("models" in data))return json({error:"Catalog unavailable"},503);return json(data)}catch{return json({error:"Catalog unavailable"},503)}
}
