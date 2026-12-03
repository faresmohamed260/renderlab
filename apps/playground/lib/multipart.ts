import "server-only";
const LIMIT=32*1024*1024;
export async function readSubmission(request:Request,withAction=false){
  const reader=request.body?.getReader();if(!reader)throw new Error("Missing body");
  const chunks:Uint8Array[]=[];let n=0;
  for(;;){const {value,done}=await reader.read();if(done)break;n+=value.length;if(n>LIMIT){await reader.cancel();throw new Error("Form body exceeds 32 MiB")}chunks.push(value)}
  const form=await new Response(Buffer.concat(chunks),{headers:{"content-type":request.headers.get("content-type")!}}).formData();
  const envelope=form.get("envelope");if(typeof envelope!=="string"||form.getAll("envelope").length!==1)throw new Error("Missing envelope");
  const input=JSON.parse(envelope);
  if(!input||typeof input!=="object"||Array.isArray(input)||Object.keys(input).filter(k=>k!=="batchCount").sort().join(",")!==(withAction?"actionId,modeId,modelId,values,variant":"modeId,modelId,values,variant"))throw new Error("Invalid envelope");
  const files:Record<string,{name:string;type:string;data:string}[]>=Object.create(null);
  for(const [key,value] of form.entries()){
   if(key==="envelope")continue;
   if(typeof value==="string"||!/^file:[a-z][a-z0-9_-]{0,63}$/.test(key))throw new Error("Invalid file part");
   (files[key.slice(5)]??=[]).push({name:value.name,type:value.type,data:Buffer.from(await value.arrayBuffer()).toString("base64")});
  }
  return {...input,files};
}
