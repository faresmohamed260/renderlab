// RenderLab's thin transport adapter around Freefield's original runner.
// Server-side only: no credentials or unrestricted URLs from browser input.
import { loadRegistry } from "./server/registry.ts";
import { Runner, type Values, type FileValue } from "./server/runner.ts";

export type Credentials = { token: string; modalKey: string; modalSecret: string };
export type Prepared = { workflow_id: string; values: Values; uploads: {file_path:string;content_type:string;data_base64:string}[];
  vgl_writer: string; vgl_model: string | null; vgl_json: unknown };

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

export class RenderLabRunner {
  private readonly runner: Runner;
  private readonly prepOrigin: string;
  private readonly prepFetch: typeof fetch;
  constructor(gpu: string, cpu: string, creds: Credentials) {
    this.runner = new Runner({baseUrl:httpsOrigin(gpu), token:creds.token, fetch:protectedFetch(gpu,creds)});
    this.prepOrigin=httpsOrigin(cpu);
    this.prepFetch=protectedFetch(cpu,creds);
  }
  async prepareFibo(data: Record<string,unknown>): Promise<Prepared> {
    const res=await this.prepFetch(this.prepOrigin+"/prepare",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({...data,format:"registry"}),signal:AbortSignal.timeout(300000)});
    if(!res.ok) throw new Error("FIBO preparation failed: HTTP "+res.status);
    return await res.json() as Prepared;
  }
  async submit(workflowId: string, values: Values, key: string, presetId?: string) {
    if (!key || key.length>200) throw new Error("A stable per-action Idempotency-Key is required");
    const {apps,problems}=loadRegistry();
    if(problems.some(p=>p.severity==="error")) throw new Error("Invalid workflow registry");
    const app=apps.find(a=>a.id===workflowId);
    if(!app) throw new Error("Unknown workflow");
    return this.runner.submit(app,values,presetId,"full",key);
  }
  async submitPrepared(prep: Prepared, key: string) {
    const values={...prep.values};
    if(!Array.isArray(prep.uploads)) throw new Error("Invalid prepared assets");
    prep.uploads.forEach((u,i)=>{
      values["image_"+(i+1)]={bytes:Buffer.from(u.data_base64,"base64"),name:u.file_path,type:u.content_type} satisfies FileValue;
    });
    return this.submit(prep.workflow_id,values,key);
  }
  jobs() { return this.runner.jobs(); }
  frames(jobId:string,signal:AbortSignal) { return this.runner.frames(jobId,signal); }
}
