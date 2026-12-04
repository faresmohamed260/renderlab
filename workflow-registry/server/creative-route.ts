/** Internal metadata emitted only by the trusted A4 resolver. */
export type CreativeRoute = {
  contractVersion:1; catalogRevision:string; requestHash:string;
  appId:string; implementationId:string; modelId:string; modeId:string;
  workflowId:string; variant:"full"|"lite"; batchCount:number;
};

export function assertCreativeRoute(route:CreativeRoute,modelId:string,workflowId:string,variant:unknown):void {
  const slug=/^[a-z0-9]+(?:-[a-z0-9]+)*$/;
  const hex=/^[a-f0-9]{64}$/;
  if(!route||route.contractVersion!==1 ||
     Object.keys(route).sort().join(",")!=="appId,batchCount,catalogRevision,contractVersion,implementationId,modeId,modelId,requestHash,variant,workflowId" ||
     ![route.appId,route.implementationId,route.modelId,route.workflowId].every(v=>typeof v==="string"&&v.length<=64&&slug.test(v)&&!v.includes("\n")) ||
     typeof route.modeId!=="string"||!/^[a-z][a-z0-9_-]{0,63}$/.test(route.modeId)||route.modeId.includes("\n") ||
     !hex.test(route.catalogRevision)||route.catalogRevision.length!==64||
     !hex.test(route.requestHash)||route.requestHash.length!==64||
     !["full","lite"].includes(route.variant)||!Number.isInteger(route.batchCount)||route.batchCount<1||route.batchCount>4||
     route.modelId!==modelId||route.workflowId!==workflowId||route.variant!==variant)
    throw new Error("Creative route mismatch; inference not admitted");
}