import "server-only";
import {offlineBridge} from "./form-bridge";
export type Output={file:string;name:string;type:string;sizeBytes:number;sha256:string};
export type Action={actionId:string;runId:string|null;jobId:string|null;phase:string;createdAt:string;updatedAt:string;cancelAvailable:boolean;workflowId?:string;executionSeconds?:number|null;outputs:Output[];error?:string|null};
export const actionId=(id:string)=>/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(id);
export async function actionBridge(op:string,id:string,extra:Record<string,unknown>={}){
 if(!actionId(id))return {error:"Invalid action ID"};
 return await offlineBridge("action_bridge.py",{op,actionId:id,...extra},{timeout:op==="delete-batch"?240000:op==="file"?90000:45000,maxBytes:op==="file"?34*1024*1024:op==="live"?2*1024*1024:1024*1024}) as Action|{error:string}|null;
}
