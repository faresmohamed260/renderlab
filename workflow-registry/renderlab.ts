// RenderLab's thin transport adapter around Freefield's original runner.
// Server-side only: no credentials or unrestricted URLs from browser input.
import { loadRegistry } from "./server/registry.ts";
import { Runner, resolveValues, applyInputs, applyVariant, type Values, type FileValue } from "./server/runner.ts";
import { readFileSync } from "node:fs";
import { History, type OriginalMedia } from "./server/history.ts";
import type { MediaStore } from "./server/media-storage.ts";
import {assertCreativeRoute,type CreativeRoute} from "./server/creative-route.ts";
import {hasLite,resolveVariant,type Variant} from "./server/variants.ts";

export type Credentials = { token: string; modalKey: string; modalSecret: string };
export type Prepared = { model_id: string; workflow_id: string; values: Values; uploads: {input_id:string;file_path:string;content_type:string;data_base64:string}[]; metadata: Record<string,unknown> };

function httpsOrigin(value: string): string {
  const u = new URL(value);
  if (u.protocol !== "https:" || u.username || u.password || u.pathname !== "/" || u.search || u.hash)
    throw new Error("Use an HTTPS origin without path or credentials");
  return u.origin;
}
export function protectedFetch(base: string, creds: Credentials, transport: typeof fetch = fetch): typeof fetch {
  const origin = httpsOrigin(base);
  return async (input, init) => {
    const target = new URL(input instanceof Request ? input.url : input.toString(), origin);
    if (target.origin !== origin) throw new Error("Cross-origin inference request blocked");
    const headers = new Headers(input instanceof Request ? input.headers : undefined);
    new Headers(init?.headers).forEach((v,k) => headers.set(k,v));
    headers.set("Authorization", "Bearer " + creds.token);
    headers.set("Modal-Key", creds.modalKey);
    headers.set("Modal-Secret", creds.modalSecret);
    return transport(input, {...init, headers, redirect:"error"});
  };
}

/** comfy-api-proxy refusals that prove no job was created (the claim is released before answering).
 * Not here on purpose: idempotency_key_reuse (an earlier attempt may exist), 409/429/5xx, network errors. */
const DEFINITE_REFUSALS=new Set(["invalid_workflow","workflow_format_ui","missing_asset","hash_mismatch","blob_not_found","invalid_request"]);
export function definiteRefusal(error:unknown):{status:number;code:string}|null{
  const e=error as {httpStatus?:unknown;code?:unknown}|null;
  if(!e||typeof e!=="object")return null;
  if((e.httpStatus===400||e.httpStatus===422)&&typeof e.code==="string"&&DEFINITE_REFUSALS.has(e.code))
    return {status:e.httpStatus,code:e.code};
  return null;
}

export class RenderLabRunner {
  private readonly runner: Runner;
  private readonly prepOrigin: string;
  private readonly prepFetch: typeof fetch;
  constructor(gpu: string, cpu: string, creds: Credentials) {
    this.runner = new Runner({baseUrl:httpsOrigin(gpu), token:creds.token, fetch:protectedFetch(gpu,creds)});
    this.prepOrigin=httpsOrigin(cpu);
    this.prepFetch=protectedFetch(cpu,creds);
  }
  async prepare(modelId: string, inputs: Record<string,unknown>): Promise<Prepared> {
    // FMEA F9-F11: the error carries what was observed (prompt server code, HTTP status or no connection).
    // 300 s is the last-resort backstop only (measured prompt step 12-17 s; RENDER-FMEA.md F11).
    let res: Response;
    try{
      res=await this.prepFetch(this.prepOrigin+"/prepare",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({model_id:modelId,inputs}),signal:AbortSignal.timeout(300000)});
    }catch(e){
      const timedOut=e instanceof Error&&(e.name==="TimeoutError"||e.name==="AbortError");
      throw Object.assign(new Error("Workflow preparation unreachable"),{code:timedOut?"prompt_timeout":"prompt_unavailable"});
    }
    if(!res.ok){
      let code: unknown=null;
      try{code=(await res.json() as {code?:unknown}).code;}catch{/* no JSON body */}
      if(typeof code!=="string"||!/^prompt_[a-z]+$/.test(code))
        code=res.status===401||res.status===403?"prompt_setup":res.status===422?"prompt_rejected":"prompt_unavailable";
      throw Object.assign(new Error("Workflow preparation failed: HTTP "+res.status),{code});
    }
    return await res.json() as Prepared;
  }
  async submit(workflowId: string, values: Values, key: string, presetId?: string, variant?: Variant) {
    if (!key || key.length>200) throw new Error("A stable per-action Idempotency-Key is required");
    const {apps,problems}=loadRegistry();
    if(problems.some(p=>p.severity==="error")) throw new Error("Invalid workflow registry");
    const app=apps.find(a=>a.id===workflowId);
    if(!app) throw new Error("Unknown workflow");
    variant=resolveVariant(app,variant);
    if(variant==="lite"&&!hasLite(app))throw new Error("No reviewed lite variant for this workflow");
    return this.runner.submit(app,values,presetId,variant,key);
  }
  private preparedValues(prep: Prepared): Values {
    const values={...prep.values};
    if(!Array.isArray(prep.uploads)) throw new Error("Invalid prepared assets");
    const {apps,problems}=loadRegistry();
    const app=apps.find(a=>a.id===prep.workflow_id);
    if(!app || problems.some(p=>p.severity==="error")) throw new Error("Invalid prepared workflow");
    const files=new Set(app.inputs.filter(i=>["image","video","audio"].includes(i.type)).map(i=>i.id));
    const seen=new Set<string>();
    for(const u of prep.uploads){
      if(!files.has(u.input_id)||seen.has(u.input_id)||Object.hasOwn(values,u.input_id))throw new Error("Invalid prepared file binding");
      seen.add(u.input_id);
      values[u.input_id]={bytes:Buffer.from(u.data_base64,"base64"),name:u.file_path,type:u.content_type} satisfies FileValue;
    }
    return values;
  }
  async submitPrepared(prep: Prepared, key: string, variant?: Variant) {
    return this.submit(prep.workflow_id,this.preparedValues(prep),key,undefined,variant);
  }

  /** Same upstream history lifecycle, with persistent metadata and verified R2 media. */
  createHistory(directory: string, media: MediaStore, checkpoint?: (runId?: string) => void) {
    const {apps,problems}=loadRegistry();
    if(problems.some(p=>p.severity==="error")) throw new Error("Invalid workflow registry");
    return new History(directory,media,{
      checkpoint,
      appInfo:(id)=>{
        const app=apps.find(a=>a.id===id);
        if(!app)return undefined;
        return {outputs:app.outputs.map(o=>o.node),nodes:Object.keys(app.graph??{}).length,
          classOf:(node)=>app.graph?.[node]?.class_type??null};
      },
      frames:(id,signal)=>this.frames(id,signal),
      recheck:(id)=>this.jobs().get(id)
    });
  }

  /** Operator/trusted server only. The caller provides the authenticated owner.
   * No submission is retried automatically. A failed archive retains the original job ID.
   * The current worker volume is retained until the live archive/cleanup gate passes.
   */
  async runArchived(history:History,workflowId:string,values:Values,owner:string,key:string,
                    originals?:readonly OriginalMedia[],variant?:Variant,sharedBatch?:string,creative?:CreativeRoute) {
    if(!owner?.trim()||!key||key.length>200)throw new Error("Authenticated owner and stable action key required");
    const existing=history.findAction(owner,key);
    if(existing){
      if(JSON.stringify(existing.creative??null)!==JSON.stringify(creative??null))throw new Error("Creative action identity mismatch");
      return existing;
    }
    const {apps,problems}=loadRegistry();
    if(problems.some(p=>p.severity==="error"))throw new Error("Invalid workflow registry");
    const app=apps.find(a=>a.id===workflowId);
    if(!app)throw new Error("Unknown workflow");
    if(app.status!=="ready"&&!this.runner.allowDrafts)throw new Error("Workflow is not qualified");
    const resolved=resolveValues(app,values);
    variant=resolveVariant(app,variant);
    if(variant==="lite"&&!hasLite(app))throw new Error("No reviewed lite variant for this workflow");
    if(creative)assertCreativeRoute(creative,creative.modelId,workflowId,variant);
    const entry=await history.start(app,resolved,undefined,owner,variant,{actionKey:key,originals,sharedBatch,creative});
    let job;
    try {
      // No automatic retry: the GPU gateway durably records every key it receives (refusals too),
      // so the same key can never be sent again; the person starts a new try.
      job=await this.submit(workflowId,resolved,key,undefined,variant);
    }catch(error){
      const refusal=definiteRefusal(error);
      // Diagnostic code only (no payload, no credentials): the GPU proxy's own error code.
      console.error("render submit refused: "+JSON.stringify(refusal??{code:"uncertain"}));
      if(refusal){
        // The GPU proxy answered and accepted nothing (no job exists): a new try is safe.
        history.fail(entry,"Could not start. Try again.","failed");
        return history.get(entry.id,owner);
      }
      // A network error (or a reused key) can be ambiguous. Never resubmit with a fresh key.
      history.fail(entry,"Submission outcome uncertain; recover by original action key","lost");
      return history.get(entry.id,owner);
    }
    await history.follow(entry,job);
    return history.get(entry.id,owner);
  }

  /** Preprocessing may alter a reference or consume a mask/inspiration image.
   * The trusted caller supplies original uploads explicitly, not the prepared copies.
   */
  async runPreparedArchived(history:History,prep:Prepared,owner:string,key:string,originals:readonly OriginalMedia[],variant?:Variant,sharedBatch?:string,creative?:CreativeRoute) {
    if(creative)assertCreativeRoute(creative,prep.model_id,prep.workflow_id,variant);
    if(!Array.isArray(originals))throw new Error("Original uploads required");
    if(prep.uploads.length && !originals.length)throw new Error("Original uploads required for reference workflows");
    return this.runArchived(history,prep.workflow_id,this.preparedValues(prep),owner,key,originals,variant,sharedBatch,creative);
  }

  /** P4 M4 (render pools): the exact graph `submit` would send, without sending it.
   * File inputs become staged names `input-N.ext` (images only; the pools read them from R2).
   * Same checks as submit: ready (or drafts allowed), reviewed lite variant, resolved values. */
  stageGraph(app:any, rawValues:Values, variant?:Variant) {
    variant=resolveVariant(app,variant);
    if(variant==="lite"&&!hasLite(app))throw new Error("No reviewed lite variant for this workflow");
    if(!app.workflowPath)throw new Error("Workflow has no graph");
    if(app.status!=="ready"&&!this.runner?.allowDrafts)throw new Error("Workflow is not qualified");
    const values=resolveValues(app,rawValues);
    const graph=JSON.parse(readFileSync(app.workflowPath,"utf8"));
    const wf={setInput(node:string,field:string,value:unknown){const n=(graph[node]??={});(n.inputs??={})[field]=value;}};
    const names=applyVariant(app,wf,variant);
    const EXT:Record<string,string>={"image/png":"png","image/jpeg":"jpg","image/webp":"webp"};
    const files:{name:string;type:string;data_base64:string}[]=[];
    const staged=new Map<FileValue,string>();
    applyInputs(app,values,wf,(f:FileValue)=>{
      const known=staged.get(f);if(known)return known;
      const ext=EXT[(f.type||"").toLowerCase()];
      if(!ext)throw new Error("Render pools accept PNG, JPEG or WebP inputs only");
      if(files.length>=32)throw new Error("Too many inputs");
      const name=`input-${files.length}.${ext}`;
      files.push({name,type:f.type as string,data_base64:Buffer.from(f.bytes).toString("base64")});
      staged.set(f,name);return name;
    },undefined,names);
    return {graph,files,variant};
  }

  /** P4: the staged graph for a prepared request, recording nothing (runs outside the writer). */
  prepareStage(prep:Prepared,variant?:Variant,creative?:CreativeRoute) {
    const {apps,problems}=loadRegistry();
    if(problems.some(p=>p.severity==="error"))throw new Error("Invalid workflow registry");
    const app=apps.find(a=>a.id===prep.workflow_id);
    if(!app)throw new Error("Unknown workflow");
    const stage=this.stageGraph(app,resolveValues(app,this.preparedValues(prep)),variant);
    if(creative)assertCreativeRoute(creative,creative.modelId,app.id,stage.variant);
    return stage;
  }

  /** P4 M4: record the run (inputs archived, status "starting") and return its staged graph.
   * Nothing is submitted: the caller stages the graph in R2 and queues it. An existing action
   * returns its run and no graph (never stage or render the same action twice). */
  async stagePreparedArchived(history:History,prep:Prepared,owner:string,key:string,originals:readonly OriginalMedia[],variant?:Variant,sharedBatch?:string,creative?:CreativeRoute) {
    if(creative)assertCreativeRoute(creative,prep.model_id,prep.workflow_id,variant);
    if(!Array.isArray(originals))throw new Error("Original uploads required");
    if(prep.uploads.length && !originals.length)throw new Error("Original uploads required for reference workflows");
    if(!owner?.trim()||!key||key.length>200)throw new Error("Authenticated owner and stable action key required");
    const existing=history.findAction(owner,key);
    if(existing){
      if(JSON.stringify(existing.creative??null)!==JSON.stringify(creative??null))throw new Error("Creative action identity mismatch");
      return {entry:existing,stage:null};
    }
    const {apps,problems}=loadRegistry();
    if(problems.some(p=>p.severity==="error"))throw new Error("Invalid workflow registry");
    const app=apps.find(a=>a.id===prep.workflow_id);
    if(!app)throw new Error("Unknown workflow");
    const resolved=resolveValues(app,this.preparedValues(prep));
    // Build the graph first: an input the pools cannot take never records a run.
    const stage=this.stageGraph(app,resolved,variant);
    if(creative)assertCreativeRoute(creative,creative.modelId,app.id,stage.variant);
    const entry=await history.start(app,resolved,undefined,owner,stage.variant,{actionKey:key,originals,sharedBatch,creative});
    return {entry:history.get(entry.id,owner),stage};
  }

  resumeHistory(history:History) {
    history.resume(id=>this.jobs().get(id));
  }

  jobs() { return this.runner.jobs(); }
  frames(jobId:string,signal:AbortSignal) { return this.runner.frames(jobId,signal); }
}
