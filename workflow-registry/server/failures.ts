/** Why a render failed, from the trusted recorder (the GPU worker's reason code). The user sees a fixed
 * message per code; a node error names ComfyUI's node type, never prompt text or paths. */
export type Failure = { error: string; node_type?: string };
const FAILURES: Record<string, string> = {
  gpu_stopped: "The GPU stopped unexpectedly. Try again.",
  render_error: "The render failed. Try again or change the settings.",
  timed_out: "The render took too long and was stopped. Try again.",
  no_output: "The render finished without an image. Try again.",
  storage_unavailable: "Storage isn't responding, so the image couldn't be saved. Try again.",
  not_published: "Your request didn't reach the GPU. Try again.",
  not_finished: "Could not finish. Try again.",
};
export function readFailure(value: unknown): Failure | null {
  if (!value || typeof value !== "object") return null;
  const v = value as Record<string, unknown>;
  if (typeof v.error !== "string" || !(v.error in FAILURES)) return null;
  const node = typeof v.node_type === "string" && /^[A-Za-z0-9_ .:+-]{1,64}$/.test(v.node_type) ? v.node_type : undefined;
  return node ? { error: v.error, node_type: node } : { error: v.error };
}
export function failureMessage(f: Failure): string {
  if (f.error === "render_error" && f.node_type) return `The render failed at step ${f.node_type}. Try again or change the settings.`;
  return FAILURES[f.error] ?? FAILURES.not_finished;
}

