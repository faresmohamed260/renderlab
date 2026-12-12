/** Why a render failed (FMEA, docs/architecture/RENDER-FMEA.md), from the trusted recorder or writer. Each
 * code is set only where its cause was observed. The user sees a fixed message per code; a node error names
 * ComfyUI's node type and an unexplained error on our side names the step, never prompt text or paths.
 * Same table as model-infra/render_worker.py FAILURE_MESSAGES (test_fault_injection checks they match). */
export type Failure = { error: string; node_type?: string; stage?: string };
export const FAILURES: Record<string, string> = {
  gpu_stopped: "The GPU stopped unexpectedly. Try again.",
  renderer_stopped: "The image renderer stopped unexpectedly. Try again.",
  gpu_unavailable: "No GPU could be started in time. Try again in a minute.",
  gpu_paused: "This model's GPU keeps failing to start, so new renders are paused for up to 10 minutes. Nothing was rendered. Try again later.",
  gpu_out_of_memory: "The GPU ran out of memory for these settings. Try a smaller size.",
  render_error: "The render failed. Try again or change the settings.",
  timed_out: "The render took too long and was stopped. Try again.",
  no_output: "The render finished without an image. Try again.",
  not_published: "Your request didn't reach the GPU. Try again.",
  invalid_request: "These settings aren't allowed. Check them and try again.",
  storage_unavailable: "Storage isn't responding, so the image couldn't be saved. Try again.",
  database_unavailable: "Our database isn't responding. Try again in a minute.",
  server_unavailable: "The render server is not running. Try again in a minute.",
  server_restarted: "The server restarted during your render. Try again.",
  prompt_busy: "The prompt writer is busy. Try again in a minute.",
  prompt_unavailable: "The prompt writer isn't responding. Try again in a minute.",
  prompt_rejected: "The prompt writer couldn't write a prompt for this request. Change it and try again.",
  prompt_setup: "The prompt writer has a setup problem on our side. Try again later.",
  prompt_timeout: "The prompt writer took too long. Try again.",
  prompt_failed: "Writing the prompt failed. Try again.",
  internal_error: "Something went wrong on our side. Try again.",
  not_confirmed: "We couldn't confirm this render. Try again.",
  not_started: "Could not start. Try again.",
  not_finished: "Could not finish. Try again.",
  delete_not_confirmed: "We couldn't confirm the deletion. Try again.",
  failed: "The render failed. Try again.",
};
export const STAGES: Record<string, string> = {
  starting: "starting your render",
  prompt: "writing the prompt",
  saving: "saving your request",
  gpu: "starting the GPU",
  rendering: "rendering",
  recording: "saving the image",
};
export function readFailure(value: unknown): Failure | null {
  if (!value || typeof value !== "object") return null;
  const v = value as Record<string, unknown>;
  if (typeof v.error !== "string" || !Object.hasOwn(FAILURES, v.error)) return null;
  const f: Failure = { error: v.error };
  if (typeof v.node_type === "string" && /^[A-Za-z0-9_ .:+-]{1,64}$/.test(v.node_type)) f.node_type = v.node_type;
  if (v.error === "internal_error" && typeof v.stage === "string" && Object.hasOwn(STAGES, v.stage)) f.stage = v.stage;
  return f;
}
export function failureMessage(f: Failure): string {
  if (f.error === "render_error" && f.node_type) return `The render failed at step ${f.node_type}. Try again or change the settings.`;
  if (f.error === "internal_error" && f.stage) return `Something went wrong on our side while ${STAGES[f.stage]}. Try again.`;
  return FAILURES[f.error] ?? FAILURES.not_finished;
}
/** A failure code carried by an error thrown on the way (prompt server reply): kept, never its text. */
export function errorCode(e: unknown): string | null {
  const code = e && typeof e === "object" ? (e as { code?: unknown }).code : null;
  return typeof code === "string" && Object.hasOwn(FAILURES, code) ? code : null;
}
