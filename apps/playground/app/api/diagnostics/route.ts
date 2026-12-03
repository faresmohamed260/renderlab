import {modalDiagnostics} from "../../../lib/modal";
export const runtime="nodejs";
export const dynamic="force-dynamic";
let active:ReturnType<typeof modalDiagnostics>|null=null;
export async function GET(request:Request){
 const host=request.headers.get("host");
 const origin=request.headers.get("origin");
 if(host!=="127.0.0.1:3300"&&host!=="localhost:3300") return Response.json({error:"Loopback only"},{status:403});
 if(origin&&origin!=="http://"+host) return Response.json({error:"Origin rejected"},{status:403});
 if(request.headers.get("sec-fetch-site")==="cross-site") return Response.json({error:"Cross-site access rejected"},{status:403});
 active??=modalDiagnostics().finally(()=>{active=null});
 return Response.json(await active,{headers:{"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"}});
}
