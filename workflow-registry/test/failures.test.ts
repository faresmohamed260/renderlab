/** FMEA F9-F11 fault injection for the prompt client and the shared failure table (offline). */
import test from "node:test";
import assert from "node:assert/strict";
import { RenderLabRunner } from "../renderlab.ts";
import { FAILURES, readFailure, failureMessage, errorCode } from "../server/failures.ts";

function runner(reply: () => Promise<Response>) {
  const r = new RenderLabRunner("https://gpu.example.test", "https://prep.example.test", { token: "t", modalKey: "k", modalSecret: "s" });
  (r as unknown as { prepFetch: typeof fetch }).prepFetch = (() => reply()) as typeof fetch;
  return r;
}
async function codeOf(reply: () => Promise<Response>) {
  try { await runner(reply).prepare("fibo-2", {}); } catch (e) { return errorCode(e); }
  assert.fail("prepare should have failed");
}

test("F10 prompt server's own code is kept", async () => {
  const body = JSON.stringify({ error: "Gemini says no", code: "prompt_busy" });
  assert.equal(await codeOf(async () => new Response(body, { status: 503 })), "prompt_busy");
});

test("F9 no connection is prompt_unavailable, timeout is prompt_timeout", async () => {
  assert.equal(await codeOf(async () => { throw new TypeError("fetch failed"); }), "prompt_unavailable");
  assert.equal(await codeOf(async () => { throw Object.assign(new Error("t"), { name: "TimeoutError" }); }), "prompt_timeout");
});

test("F10 unknown or forged codes fall back to the HTTP status", async () => {
  assert.equal(await codeOf(async () => new Response("{\"code\":\"rm -rf\"}", { status: 403 })), "prompt_setup");
  assert.equal(await codeOf(async () => new Response("not json", { status: 502 })), "prompt_unavailable");
});

test("failure notes: only known codes, step named only for internal errors", () => {
  assert.equal(readFailure({ error: "made_up" }), null);
  assert.deepEqual(readFailure({ error: "internal_error", stage: "prompt" }), { error: "internal_error", stage: "prompt" });
  assert.deepEqual(readFailure({ error: "timed_out", stage: "prompt" }), { error: "timed_out" });
  assert.equal(failureMessage({ error: "internal_error", stage: "prompt" }), "Something went wrong on our side while writing the prompt. Try again.");
  assert.equal(failureMessage({ error: "not_confirmed" }), FAILURES.not_confirmed);
});

test("F17 chain: the recorder's real history request names the failing node in the user's message", async () => {
  // Pinned by model-infra test_fault_injection.NodeErrorChain (real worker + ComfyUI 400 stand-in + real recorder).
  const { readFileSync } = await import("node:fs");
  const fixture = JSON.parse(readFileSync(new URL("../../model-infra/contracts/f17_node_error_chain.json", import.meta.url), "utf8"));
  const failure = readFailure(fixture.failure);
  assert.deepEqual(failure, { error: "render_error", node_type: "KSampler" });
  assert.equal(failureMessage(failure!), "The render failed at step KSampler. Try again or change the settings.");
});
