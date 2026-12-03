import type {Output} from "./actions";
export type ActionView={actionId:string;runId:string|null;jobId:string|null;phase:string;createdAt?:string;cancelAvailable:boolean;workflowId?:string;executionSeconds?:number|null;outputs:Output[];error?:string|null};
export type LiveView={progress:{fraction:number;step:number|null;steps:number|null;node:string|null}|null;preview:{data:string;type:string}|null;queue:number|null};
export const terminal=(phase?:string)=>["succeeded","failed","canceled"].includes(phase??"");
export const labels:Record<string,string>={dispatching:"Submitting",preparing_or_waiting:"Preparing / waiting",starting:"Starting GPU",queued:"Queued",running:"Running",archiving:"Verifying archive",succeeded:"Completed",failed:"Failed",canceled:"Canceled",recoverable:"Recovery required",uncertain:"Submission uncertain"};
