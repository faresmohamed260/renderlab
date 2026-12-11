# Prompt model on our own GPU: plan (PROPOSAL, not built)

> 🟠 **Status (2026-12-11): P0 measured. Gemini itself takes only ~4 s; ~6–7 s of the ~10.5 s prompt step is our own worker start-up.** P0–P2 owner-approved; P1 (keep the worker loaded) is the clear next step; P2 (own prompt GPU) now looks unlikely to pay off. See [P0 results](#p0-results---2026-12-11). Follows [Direct render path](DIRECT-RENDER-PATH.md) stage 2; decision 1 there ("prompt model on the GPU, later").

![Prompt step: today vs proposed](../visuals/prompt-model-plan.svg)

## Why

After stage 2, a batch of 3 shows images at ~40 s. The biggest wait is now **prompt writing: 12–17 s** (`/prepare`, measured 2026-12-11). FIBO 2.0 cannot render a short prompt directly: Bria's official `bria-vgl` package expands it into a long structured JSON prompt (VGL) by calling **Gemini 3.5 Flash-Lite** over the internet.

## What we found

| Fact | Source | What it means |
|---|---|---|
| `bria-vgl` 0.10.2 calls any model through litellm (`create(..., llm=...)`); non-Gemini models get Bria's schema as `response_format` | package source (`api.py`, `gateway.py`) | we can keep **Bria's own prompts and schema** and swap only the model |
| Bria publishes `briaai/FIBO-edit-vlm`: Qwen3-VL, 4.4 B, bf16, 8.9 GB | Hugging Face | a ready open prompt model; license not stated on the card, made for the older FIBO schema |
| Bria's prompt-to-JSON blocks are CC BY-NC 4.0 | Hugging Face cards | same non-commercial terms as FIBO 2.0 itself |
| Generic Qwen3-VL instruct models | Hugging Face | Apache-2.0 option; quality with Bria's prompts unknown |
| FIBO 2.0 (8 B) plus a 4 B prompt model do not fit one A10G (24 GB) unquantized | sizes above | "on the GPU" means **our own Modal GPU next to the render GPU**, not the same card (no custom quantization) |
| We do not yet know how the 15 s splits (Gemini reply vs worker start-up, image upload, retries) | not measured | **measure first**; part of it may be cheap to remove |

## P0 results - 2026-12-11

Short-lived app `renderlab-prompt-measure` (same Bria SDK pins and Gemini secret as production, CPU only, no render), script `model-infra/qualification/measure_prompt_step.py`.

| Measure (4 test prompts: 3 generate, 1 edit) | Result |
|---|---|
| Production prompt step (`write_vgl`, new process + Gemini) | **10.1–10.9 s** |
| Gemini call inside it (Bria SDK's own timer) | **3.8–4.3 s** |
| New Python process loading litellm + Bria SDK (every request pays this) | **6.2–7.3 s** |
| Output size | 1–3.7 k characters of VGL |

**What it means:** ~60 % of the prompt step is our own start-up, not Gemini. Keeping the Bria SDK loaded in a long-lived worker (P1) should cut the step to ~4–5 s with the same model, prompts and quality. An own prompt GPU (P2) would then need to beat ~4 s warm, which the estimate (~4–8 s) does not.

Not measured: the in-process run failed on a parameter check (`UnsupportedParamsError`; the measuring script skipped the worker's Gemini 3.5 parameter patch), so per-call token counts are missing. The production numbers above do not depend on it. The remaining gap between ~10.5 s here and 12–17 s in `/prepare` live logs (request handling, images, network) is not yet split.

Disclosed: the first measuring attempt crash-looped at start-up for ~50 min without running (import outside the container guard); stopped (`ap-ahthVrUaY598PBGMziyGzU`), fixed, re-run.

## Plan

| Step | What | Cost / risk | Gate to continue |
|---|---|---|---|
| **P0** Measure | Split today's prompt time: worker start, Gemini call, output tokens, retries (logs + 3 QA runs) | ~3 QA renders | know where the 15 s goes |
| **P1** Quick check | Keep the Bria SDK loaded in a long-lived worker process (thinking is already at its minimum) | no new model, same output | prompt step ~4–5 s live |
| **P2** Benchmark | Short-lived Modal app serves 2 candidates (`FIBO-edit-vlm`, one Apache-2.0 Qwen3-VL) with vLLM; run Bria's prompts on a fixed set (30 generate + 20 edit); stopped after | small paid GPU time, owned ephemeral app | 100 % schema-valid; warm ≤ 6 s; cold start measured |
| **P3** Quality review | Same seeds, Gemini vs candidate, images side by side; **you pick** | your time (~15 min) | you approve the quality |
| **P4** Canary | Prompt GPU starts at reserve time (in parallel, like the render GPU); QA account only; per-owner switch | one more warm GPU while in use | live times better than Gemini, no failures |
| **P5** Roll out | Switch for everyone; Gemini kept as an explicit option or retired (your call) | — | your approval |

**Safety:** the prompt step runs before any GPU render and before the run is published, so switching models changes no recovery, ownership or archive rules. No silent fallback: if the chosen model fails, the job fails clearly (current rule) unless you approve a fallback.

## Expected gain (estimate, to be measured in P0/P2)

| | Prompt step | Images visible (batch of 3) |
|---|---|---|
| Today (Gemini, measured) | 12–17 s | ~40 s |
| Own prompt GPU, warm (estimate) | ~4–8 s | ~30–35 s |
| Own prompt GPU, cold start (risk) | could be slower than Gemini | — |

## Decisions for you

1. **Approve P0–P2** (measure, quick check, small paid benchmark). Nothing changes for users.
2. Later, after P3: accept the quality, the extra GPU cost while in use, and the non-commercial license terms (same as FIBO 2.0).
