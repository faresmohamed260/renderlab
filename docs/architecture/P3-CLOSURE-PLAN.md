# P3 closure plan (2026-12-13)

> 🟡 **For owner review. Proposal only:** no code changed, nothing deployed, $0 spent. Sources: the code at `284a33a`, [RENDER-FMEA §10](RENDER-FMEA.md#10-cancellation-o1-and-n1-review-2026-12-13), [SINGLE-PATH-RENDER-DESIGN](SINGLE-PATH-RENDER-DESIGN.md#p7-qualification), measured limits in [RENDER-FMEA §6b](RENDER-FMEA.md#6b-live-gpu-qualification-run-2-2026-12-12-owner-cap-040), prices in [`gpu_budget.py`](../../tools/gpu_budget.py).

## At a glance

| # | Question | Short answer |
|---|---|---|
| 1 | C10 / C11: platform or our gap? | 🟠 **Both are our own gaps**, fixable offline with one small change in the **existing Supabase Postgres render queue** (no new database; [flow](#1b-proposed-cancel-flow-corrected-2026-12-13)). Only one platform unknown is left in C11 (does Modal still boot a container for a call cancelled before it starts?) → measured at P7 (o) |
| 2 | Batch after the fallback | 🟢 The rest of the batch renders on a fresh ComfyUI in the same container, and finished images are kept. 🟠 **New finding B1:** a canceled or failed image is only reported when the *whole* batch call ends. 🟡 B2: a fresh ComfyUI is started even when nothing is left to render |
| 3 | Kandinsky hook | Correctness: 🟢 no effect (the hook never touches tensors). Speed: ~3 µs per layer call (measured on CPU), thought to be under 1 % of a render, ❔ until P7 (p). Other workflows: active in all three pools, adds stop points only |
| 4 | P7 plan and cost | 16 check groups. **Expected ≈ $0.89, worst case ≈ $2.89** (A10G all-in $0.000398/s). Recommended cap **$1.50**, enforced per test by `gpu_budget.py` |
| 5 | Repeat your sign-in check? | It has **never run** (no result file on Oracle). Run it **once, after the P7 deploy**. Running it now would test code that P7 replaces, so it would have to be repeated |
| 6 | Why P3 waited for P7 | That came from my wording, not your decision. **Recommended:** close P3 once the engineering is complete offline; live proof becomes P7's acceptance criteria. Perceived Performance then starts next |

---

## 1. C10 and C11

| | What happens today | Platform limit? | Gap | Proposed fix (not built) |
|---|---|---|---|---|
| **C10** cancel, then storage (R2) fails while the request is published | Nothing is rendered. The job shows **"Could not finish" (`storage_unavailable`) instead of "Canceled"**. Also, `render_stage.stage_run` writes its stop marker *without* create-only, so it can overwrite your cancel marker (the C1 fix covered only `history_app.py`) | ❌ No. The render queue (Supabase Postgres) is a different provider from R2 (Cloudflare), so it still works while R2 is down | 🟠 ours | (a) make `stage_run`'s stop write create-only; (b) also record the cancel in the render queue; settle as `canceled` when it is there |
| **C11** cancel in the first moment, before the task row exists | The GPU is still started. It finds the marker and renders nothing, but costs one start: restore 0.5–9 s, fresh boot 23–128 s (≈ $0.0002–0.05). That container then stays warm for the next render | 🟡 Partly. If the cancel arrives after Modal accepted the call but before a GPU took it, we cancel the call, but whether Modal still boots or bills a container is ❔ undocumented | 🟠 ours (the main window) | The same queue-database record: the start step checks it in the same transaction that claims the task, and refuses to start a GPU for a canceled task. Measure the leftover Modal window at P7 (o) |

One change closes both: a cancel record in the render queue (one small table, added to the single-path migration that P7 applies anyway), plus about 3 call sites and tests.

> **Correction (2026-12-13, owner question):** an earlier version of this plan said "our own database on Oracle is local". That was wrong. The render queue is the existing **Supabase Postgres** database (schema `renderlab_jobs`, login role `renderlab_render_queue`, TLS to Supabase: [`queue_db.py`](../../model-infra/queue_db.py)). The Oracle writer uses it over the network. Nothing on Oracle stores render state locally. The fix still holds, because it only needs a store that is independent of R2.

### 1b. Proposed cancel flow (corrected 2026-12-13)

**Where state lives** (unchanged roles; no new database, no local store on Oracle):

| Store | Provider | Holds | Who can reach it |
|---|---|---|---|
| Render queue (`renderlab_jobs`) | Supabase Postgres | **The cancel decision (new):** one row per canceled task, plus task rows, stages, pools | Oracle writer and API only |
| Stop marker `staged/<task>/abort` | Cloudflare R2 | **The GPU's signal:** create-only body `{"reason":"canceled"}` | Oracle writer (writes), GPU (reads) |
| ComfyUI job | inside the GPU container | the running render | the GPU worker |

The GPU never gets database credentials: it holds only its R2 render secret (`restrict_modal_access`). So R2 stays the only way a stop reaches it.

**Flow** (all writes are idempotent; nothing is ever re-run):

| # | Where | Step | If it fails |
|---|---|---|---|
| 1 | API (Oracle) | Checks the session in Supabase, finds the job and its owner | Error to the user; nothing written |
| 2 | Writer → Supabase | **Saves the cancel** (`INSERT … ON CONFLICT DO NOTHING`) inside the queue's advisory lock, the same lock the GPU-start claim takes | Error 503; nothing written to R2, so nothing is left half done |
| 3 | GPU start (Oracle, same lock) | Before starting a GPU, the claim checks for a saved cancel and refuses to start one (closes C11's main window) | — |
| 4 | Writer → R2 | Writes the create-only stop marker | The API still answers "stop requested". The reconciler (runs every minute) writes markers for saved cancels whose task is not yet settled |
| 5 | Writer → Modal | Cancels the GPU call only if no GPU has taken it and every image in it is canceled | Logged; the GPU still sees the marker |
| 6 | GPU (Modal) | Checks the R2 marker before the request, before ComfyUI, then every 1 s while drawing → ComfyUI's targeted cancel (fallback: kill + retire) | A failed check is retried the next second |
| 7 | Writer → Supabase | Records the outcome: a finished image is kept as `succeeded`; otherwise a saved cancel settles as `canceled`, even when R2 is down (closes C10) | Existing bounded record retry until Supabase answers |

**When Supabase is unavailable:**

| Moment | What happens | Why |
|---|---|---|
| Before you press cancel | The cancel is **refused with an error**; nothing changes. You can try again later | Every signed-in request checks the session in Supabase (instant sign-out), and the job's owner is stored there. We do not bypass that check |
| New generations | None start: the claim needs the render queue | No new GPU spend during the outage |
| Renders already running | Continue to the end. Each is bounded by its per-image limit (FIBO 80 s, Kandinsky 115 s, BiRefNet 30 s) | The GPU only uses R2 |
| Cancel already saved | The GPU still stops: the marker is in R2. If the R2 write was pending, the reconciler retries it once Supabase answers | Step 4 |
| Results | Wait in R2 and are recorded when Supabase is back (existing bounded retry). Status pages need Supabase too | Unchanged behaviour |

**Not chosen:** a separate local database on Oracle. It would create a second record of the truth on one free server. It also could not help, because sign-in and job ownership already depend on Supabase, so no cancel can be accepted without it.

## 2. Batch continuation when the fallback retires a container

The fallback runs when ComfyUI does not confirm a stop within 10 s. Order of events for image *k* of a batch of up to 4 (code: `render_pool_app._stop_render`, `_kill_comfy`, `direct_batch`):

| Step | What happens |
|---|---|
| 1 | Images before *k*: already delivered, untouched |
| 2 | ComfyUI's process is killed. Its GPU work stops and the driver frees its memory |
| 3 | The container is **retired** (`stop_fetching_inputs`): Modal sends it no new work and it exits after this call, so it is not kept warm |
| 4 | A fresh ComfyUI starts **in the same container** (waits up to 300 s for it to answer) |
| 5 | Image *k* is returned as `canceled` |
| 6 | Images after *k* render on the fresh ComfyUI. The first one loads the model again; its time limit (FIBO 80 s, Kandinsky 115 s) was measured on cold first renders, so it should fit (❔ live at P7 (q)) |
| 7 | If the restart fails, the remaining images fail `renderer_stopped`. Nothing is re-run; the batch shows `partial` |
| 8 | If you cancel the rest too, each later image is skipped before it reaches ComfyUI |
| 9 | The next render on that pool needs a new container (restore 0.5–9 s, or fresh boot 23–128 s) |

**Findings from this review (code reading; not covered by the 34 offline tests):**

| ID | Gap | Effect | Proposed fix (not built) |
|---|---|---|---|
| B1 | The Oracle side learns that an image was canceled (or failed) only when the **whole call** returns. It watches only for each image's finished-image record (manifest) in R2 | In a batch, the canceled image keeps showing "running" until the later images finish (FIBO up to ~80 s each). Single images are not affected. Failed batch images had the same delay before O1 | The GPU writes a small "image finished: canceled/failed" note to R2 at once, and the delivery loop checks for it next to the manifest |
| B2 | The fresh ComfyUI is started even when no image is left (single image, or the last image of a batch) | Wasted GPU seconds (ComfyUI start time) before a retired container exits, and the cancel shows up later | Start ComfyUI again only before the next image actually renders |

## 3. Kandinsky interruption hook

| Aspect | Finding | Evidence |
|---|---|---|
| Model correctness | 🟢 No change to results: the hook reads one flag and returns `None`, so layer inputs and outputs are untouched | `comfy_module_interrupt.py`; PyTorch contract (`None` = inputs unchanged) |
| When it fires | Only after our targeted job cancel (or ComfyUI's own interrupt) set the flag. ComfyUI clears the flag at every job start, so it cannot stop a later job | ComfyUI `dea870e` source; `test_interrupt_state_never_leaks_into_the_next_image` |
| Speed | **+2.9–3.0 µs per layer call** (measured on this PC's CPU, torch 2.5.1, 2 runs). A global hook also turns off PyTorch's no-hook fast path. Estimate: tens of thousands of layer calls per render ≈ 0.1–0.3 s, under 1 % of a 15–46 s render, and partly hidden behind GPU work. **Estimate only, ❔ until P7 (p)** | scratchpad `hookbench.py` (CPU microbenchmark, no model) |
| Other workflows | It is a global hook in the one shared image, so it is active for FIBO, BiRefNet and Kandinsky. FIBO and BiRefNet already stop per layer through ComfyUI's own `comfy.ops`, so the hook only adds stop points in their plain-PyTorch parts | `render_pool_app.py` image |
| Interrupted mid-layer | The stop is a `BaseException`, which model code's `except Exception` handlers do not catch. Weight patching and model loading do not run layer forwards, so they are never cut off. Kandinsky's two-GPU path (not used: one A10G) could finish one more tile before stopping | Kandinsky `328b8a2` `pipeline.py`; `ModuleInterruptHook` tests |
| Compiled models | The hook steps aside while compiling. Our workflow compiles nothing | `test_kandinsky_workflow_compiles_nothing` |
| Way back | If P7 measures a real slowdown, enable the hook only for the Kandinsky pool (environment switch; small change) | P7 (p) decides |

## 4. P7 qualification plan

**Before any spend (free):** deploy `renderlab-render`, the Oracle writer and the single-path migration together. Then run your sign-in check, open the spend guard (`gpu_budget.py open --cap 1.50`), and confirm 0 containers running.

Rate: $0.000398 per container-second (A10G + 4 CPU + 32 GiB, Modal list prices 2026-12-12, matched the bill in run 2). Expected = measured times. Worst = start limit + render limits + stop + 30 s until the container is stopped, per container.

| Check | What | GPUs | Expected | Worst |
|---|---|---|---|---|
| (b) | 1 cold + 1 warm render per model (also creates the new snapshots) | 3 | $0.12 | $0.40 |
| P7 | Your timing: single + batch of 4, press Generate → image | 1 | $0.05 | $0.17 |
| (c)(g) | 2 BiRefNet at once; cancel one, the other finishes | 2 | $0.05 | $0.27 |
| (d) | Pool full: BiRefNet limited to 1 GPU, the 2nd render waits and is not failed | 1 | $0.03 | $0.15 |
| (e) | A start that hangs hits the start limit (GPU copy that never starts) | 1 | $0.04 | $0.04 |
| (f) | Breaker: 2 failed starts → pause → 1 trial start | 3 | $0.11 | $0.13 |
| (i) | ComfyUI killed mid-render → `renderer_stopped`, container retired | 1 | $0.04 | $0.09 |
| (j)(k)(l) | Cancel mid-render ×3 per model; Kandinsky mid-image; GPU memory after each stop | 3 | $0.09 | $0.36 |
| (m) | Reuse: same seed before and after a cancel, outputs compared | 3 | $0.05 | $0.22 |
| (n) | Batch of 3, cancel image 2; images 1 and 3 kept | 1 | $0.03 | $0.11 |
| (o) | Cancel before the GPU starts: no image, call cancelled; does Modal still boot? (C11) | 1 | $0.04 | $0.06 |
| (p) | Hook speed cost: copy without the hook vs with it, 5 warm renders each (FIBO, Kandinsky) | 2 | $0.09 | $0.48 |
| (q) | Fallback: no-hook copy, cancel heavy Kandinsky → kill → restart → image 2 renders | 1 | $0.08 | $0.25 |
| R2 | Per-call render limit → `timed_out` with a confirmed stop | 1 | $0.03 | $0.05 |
| G7 | Wrong storage secret on a GPU copy (deferred from P3) | 1 | $0.04 | $0.06 |
| F17 | Node error end to end on a GPU (deferred from P3) | 1 | $0.02 | $0.04 |
| **Total** | | | **≈ $0.89** | **≈ $2.89** |

Free during the run: R3 start labels, R4 pool counts, (h) no stray GPUs afterwards, Modal app/container closeout. Not in the table: Modal image builds (CPU, not measured) and about 10 prompt-writer calls.

**Spend control:** the guard admits a test only if its worst case still fits the cap and refuses while any container is running, so a $1.50 cap stops the run early instead of going over. Run 2 went $0.006 over before the guard existed. Order: cheapest and most important first, (b) → P7 → (j)–(n) → (c)(d) → (o) → (q)(p) → (e)(f)(i) → R2, G7, F17.

**Stays offline (cannot be produced safely or cheaply):** F8 spawn failure after a reservation, the N1 2,200 s last-resort limit, GPU out of memory, the $30 workspace limit (N2), Modal's order inside a pool (N3).

## 5. Your sign-in check

- **Status:** not run yet (`/var/lib/renderlab/p3-auth-check.json` does not exist on `renderlab-api`, checked 2026-12-13).
- **What it proves:** a real sign-in through the public API; invalid requests refused before any job exists; instant sign-out. No GPU.
- **Why after the deploy:** P7 replaces `auth_api.py` (new cancel envelope), `async_jobs.py` and the writer. A result from today would cover the old code and would have to be repeated.
- **Recommendation:** run it once, right after the P7 deploy and before any GPU spend. Optional, free extension (needs your OK): also check that a malformed `{"image": …}` cancel is refused.

## 6. Why P3 closure was tied to P7

- **Your decision (2026-12-12):** live GPU checks were deferred to P7, with their criteria and procedures kept.
- **My wording:** "P3 closes after P7" went further than that decision. Its reasons were the reliability rule "never mark a scenario resolved until its handling is verified", and the fact that the new design is **not deployed**: production still runs the older render path (no mid-render cancel, the BiRefNet M13 defect). Production holds only disposable test data.

| Option | P3 closes when | Perceived Performance starts | Trade-off |
|---|---|---|---|
| **A (recommended)** | Engineering complete offline + C10/C11/B1/B2 decided (fixed or accepted). Every 🟡 FMEA row stays labelled "offline-verified, live at P7" | Right after P3 closes. Its baseline numbers come from P7's timed renders (perceived time = press Generate → image) | Matches your 2026-12-12 decision; P7 carries the live proof |
| B | After P7's live checks pass | After P7 | Stricter label; delays Perceived Performance until after the deploy |

## Decisions for you

| # | Decision | Agent recommendation |
|---|---|---|
| D1 | C10 + C11 (cancel record in the Supabase render queue, [flow](#1b-proposed-cancel-flow-corrected-2026-12-13)) | Fix before P7 (offline, small, rides on the P7 migration) |
| D2 | B1 (canceled or failed batch images reported when they stop, not at the end) | Fix before P7 |
| D3 | B2 (restart ComfyUI only when an image is left) | Fix before P7 |
| D4 | P7 spend cap | $1.50 with the guard (expected $0.89, worst $2.89) |
| D5 | P3 closure rule | Option A |

Perceived Performance Engineering stays scheduled immediately after Reliability Engineering is formally completed.
