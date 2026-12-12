# P4 · Parallel renders design (accepted, being built)

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [P4 scaling](P4-SCALING.md) · [Release checklist](AUTH-READINESS.md)

**Status: 🟠 accepted 2026-12-10 (O1–O3 as recommended); M0–M3 built, M4 (switch-over) next.** Owner asked for it on 2026-12-10 after decisions D4 and D7–D10 and the [GPU test](P4-SCALING.md#gpu-test-one-a10g-1-render-vs-2-at-once---2026-12-10-d9).

> **Superseded in part (2026-12-12):** the dispatcher, budget, fair order, fallback path and 2-renders-per-GPU described here are replaced by the [single-path design](SINGLE-PATH-RENDER-DESIGN.md) (built offline, deployed at P7). Kept as history.

![Parallel renders design](../visuals/p4-parallel-renders.svg)

| Goal | How the design meets it |
|---|---|
| Renders run in parallel | Up to **N GPUs** at once (N = 4 today, a database setting) |
| Different models used at once | **One GPU pool per model**; each GPU keeps its model loaded |
| Grows past 4 | Change N or a pool's limits; no code change |
| Loosely coupled | Queue, dispatcher, GPU workers and records talk only through the queue and storage |
| Standard practice | Durable queue + dispatcher + stateless workers ([check](P4-SCALING.md#owner-direction---2026-12-10-parallel-renders-discussion)) |
| Existing guarantees kept | Commit before submit, never replay an uncertain job, owner checks, private archive, recovery, deletion |

## 1. Today (single-GPU design)

| Step | Where | Limit |
|---|---|---|
| API records the job (`jobs`, `attempts`), then spawns `history_action` | Postgres, `async_jobs.py` | Modal's function queue is the real queue (invisible to us) |
| `history_action` runs the Node history child for the **whole render** | `history_app.py`, max 1 container | 🔴 renders one after another |
| Child prepares, submits to the GPU gateway, polls, archives to R2, writes the run | `history-service.ts`, `renderlab.ts` | |
| GPU `Inference`: one shared scratch batch, claims/receipts on a shared volume, `hold` in the same container | `modal_app.py`, max 1 container | 🔴 unsafe with more than one container ([why](P4-SCALING.md#gpu-hold-lifted---2026-12-10)) |

## 2. Proposed components

| # | Component | Runs on | Does | Never does |
|---|---|---|---|---|
| 1 | **API** (unchanged contract) | `renderlab-api` (EU) | Validates, records the job as `queued` with its **pool** (the app route's `modelId`), returns at once; status/list/queue position read the queue | Call a GPU or wait for one |
| 2 | **Job queue** | Postgres (`renderlab_jobs`, existing receipts schema + additions) | Single source of truth: job, attempts, phase, pool, owner, lease, result manifest | Hold media |
| 3 | **Dispatcher** | Small CPU function, one at a time (scheduled every few seconds + woken on submit) | Picks next jobs: **fair order across users** (round-robin by owner, ordering only), **only into free slots** of the job's pool, never over N; records intent, starts the render, records the call ID | Limit anyone (no quotas); retry anything uncertain |
| 4 | **GPU pools** | One Modal GPU class per model (`Render`, parameter `pool`), GPU type and renders-per-GPU from the pool settings | Boots ComfyUI, loads its model once, renders, archives outputs to R2 with hashes, returns a manifest | Write shared volumes or the database; start renders on its own |
| 5 | **Recorder** | Short CPU step (today's history writer, short actions only) | Verifies the manifest against R2, writes the run record, library index, thumbnails, acknowledgment | Wait for a GPU |

### Pool settings (in the database, changeable without deploy)

| Pool | Model | GPU type | Max GPUs | Renders per GPU | Keep warm after last job |
|---|---|---|---|---|---|
| FIBO | `fibo-2` | A10G | up to N | 1 (fills 22 of 23 GB) | 5 min (O1) |
| Kandinsky ImageSR | `kandinsky-imagesr-2` | A10G | up to N | 1 (2 at once ran out of memory, M2) | 5 min |
| BiRefNet | `birefnet` | A10G | up to N | 2 (measured 1.2× gain) | 5 min |
| **All pools together** | | | **N = 4** | | |

Offloading to system memory stays on as a safety net and is recorded when it happens; a pool that offloads often moves to a bigger GPU type (D8).

## 3. Job lifecycle

| Phase | Set by | Meaning | If a crash happens here |
|---|---|---|---|
| `queued` | API | Accepted, waiting for a GPU slot | Safe: dispatcher picks it up later |
| `dispatching` | Dispatcher, **committed before** the render call | Intent recorded | Becomes `uncertain`: **never replayed** (as today) |
| `submitted` + call ID | Dispatcher, after the call starts | Render running | Status reads the call; worker loss shows as a failed call |
| `rendered` + manifest | Recorder, after verifying R2 objects and hashes | Outputs safe in the archive | Recorder can repeat this step: idempotent by job ID |
| `settled` (succeeded / failed / canceled / interrupted) | Recorder | Final; run record, library row, thumbnails | Same as today |

- **Automatic retry only when it is certain no render started**: the job never left `queued`, or the call was refused before any GPU work. Anything else → `uncertain` / `interrupted`, user decides (owner rule, kept).
- **Cancel**: `queued` → canceled at once; `submitted` → call cancel, then settled only on confirmation.
- **Batches** (2–4 children): children are separate queue entries linked to the parent; existing batch rules (shared delete, recover) unchanged.
- **Progress**: workers report stages to a short-lived progress store (not durable, display only). **Queue position** comes straight from the queue in the job's pool (replaces today's estimate).

## 4. Scaling and capacity

| Lever | Today | Later |
|---|---|---|
| Total GPUs | N = 4 | Raise N (and Modal workspace GPU limit) |
| Per pool | GPU type, max GPUs, renders per GPU | Bigger GPU type for heavy workflows |
| Database connections | Workers use **none**; dispatcher 1–2, recorder as today | Unchanged as GPUs grow |
| Cold start | ComfyUI boot + model load (FIBO 14–21 s) | Keep-warm time per pool (O1); Modal memory snapshots later |

## 5. Build and qualification plan

| Step | Work | Proof before moving on |
|---|---|---|
| M0 | Update qualification scripts for Modal 1.7.0 list JSON keys | Dry runs |
| M1 | Queue additions (pool, `queued`, lease, manifest) + dispatcher | Offline tests: fairness, caps per pool and total, crash at every phase, never replay |
| M2 | `Render` GPU class (isolated, not wired to users) + measure Kandinsky | 4 renders in parallel across pools; container killed mid-render → `interrupted`, no replay |
| M3 | Recorder short actions | Offline + QA-account end-to-end |
| M4 | API submits to the queue (switch), old path kept only to settle old jobs | Live QA checks (relay), recovery and deletion |
| M5 | Load test with ~10-image render sample; retire old single-GPU path after every old job is settled and acknowledged | p95 targets, 0 errors, Modal closeout |

## 6. Owner decisions (accepted 2026-12-10: all three recommendations)

| # | Decision | Recommendation |
|---|---|---|
| O1 | Keep a GPU warm after its last job | **5 min** per pool (balance of cost vs 15–20 s model load); scale to zero after |
| O2 | R2 access for GPU workers | **New dedicated write key** for workers (separate from the history writer's, rotatable on its own) |
| O3 | Automatic retry only when certain nothing started | **Yes** (standard middle ground; anything uncertain still waits for the user) |

Unchanged rules: no quotas or caps on users; Modal only; no custom quantization; private archive; never stop production deployments; qualification closeout checks Modal apps and containers.

## Build progress

| Step | Status | Evidence |
|---|---|---|
| M0 · Modal 1.7.0 list keys | 🟢 done 2026-12-10 | `inspect_scratch.py` (its idle check would otherwise always pass), `qualify_a5_batch`, `qualify_batch_hardening`, `qualify_concurrent_history`, `qualify_gpu_interruption`, dashboard Modal check (also: one warm API container is now "normal", D3) accept both old and new keys |
| M1 · Queue + dispatcher | 🟢 offline 2026-12-10 | [`render_queue.py`](../../model-infra/render_queue.py), 14 tests in [`test_render_queue.py`](../../model-infra/test_render_queue.py): budget N never exceeded, 2 per GPU for BiRefNet, pools share N, pool caps, N and caps are settings, fair order (late light user not stuck; heavy user not limited), intent committed before the call, failed call → `uncertain` never re-run, `NotStarted` → queued again (O3), dead dispatcher → `uncertain`, uncertain holds its slot ≤ 1 h, idempotent enqueue, cancel/settle rules, queue position. Postgres tables drafted in [`render-queue.sql`](../../model-infra/render-queue.sql) (**not applied**; applied at M4 with its own role). Regression gate OK (303 + 9 + 34 + 5 + 10 + 8). |
| M2 · GPU pools | 🟢 live-qualified 2026-12-10 (isolated, not wired to users) | See [M2 results](#m2-results---2026-12-10) |
| M3 · Recorder | 🟢 live-checked 2026-12-10 (isolated history folder, not wired to users) | See [M3 results](#m3-results---2026-12-10) |
| M4 · Switch-over | 🟠 built, deployed, live canary passed 2026-12-10 (QA account, direct call). **No real user uses it yet** (canary list empty) | See [M4 build](#m4-build---2026-12-10) |

**Inputs (decided in M1, standard claim-check pattern):** the queue never stores images or prompts; a task holds `input_ref`, a reference to the request staged in private R2 by the preparation step (which already has write access). The API keeps its read-only R2 key.

## M4 build - 2026-12-10

**How a run flows now (canary accounts only):**

| Step | Where | What it does |
|---|---|---|
| 1 | API ([`RoutingTransport`](../../model-infra/async_jobs.py)) | A listed account's single app run is sent to `render_wait` instead of the writer. List = Modal secret `renderlab-render-rollout` (**empty = nobody**). Polling is unchanged (by call ID). |
| 2 | `render_wait` (history app, CPU, 200 waits per container) | Asks the writer for `app_run_queued`, kicks the dispatcher, then waits on the queue (one small query every 3 s). Returns the same `app_get` result the API already understands. Holds no state. |
| 3 | Writer `app_run_queued` | Reserves the action (as today), runs preparation, records the run (`starting`), builds the **exact graph today's submit would send** (`render_stage`), writes inputs then `request.json` to `v1/staged/<task>/`, queues the task. Batches and models without a pool keep the old path. |
| 4 | `render_dispatch` (1 at a time, every minute + kicked) | Records finished calls first, then starts queued tasks inside the GPU budget N. Exits when the queue is empty (idle cost: one query a minute). |
| 5 | Writer `render_record` | Task must equal the one derived from (owner, action key). Outputs verified against R2 checksums; a lost call is decided from R2 (manifest = finished, else "Could not finish"); never re-run. Writes a `render-queue` proof that `app_get` and delete accept. |

**Database:** tables + role `renderlab_render_queue` applied ([`render-queue.sql`](../../model-infra/render-queue.sql)). Password generated on this PC (DPAPI copy only); only its SCRAM hash went to the database; Modal secret `renderlab-render-queue`. Login probe: render tables readable; refused on `auth.users`, receipts, library, deletions, pool-setting writes, task deletes, `CREATE TABLE` (7/7).

**Deployed:** `renderlab-history` (new functions `render_wait`, `render_dispatch`; new actions unreachable until an account is listed) and `renderlab-render` (GPU pools). Offline: 339 + 9 + 34 + 5 + 11 Python and 24 Node tests OK.

**Live canary (QA account `548102c5…`, called directly, [`qualify_render_queue.py`](../../archive/model-infra/qualify_render_queue.py)):**

| Check | Result |
|---|---|
| 3 background removals sent at once through `render_wait` | 🟢 3/3 succeeded; run job = task derived from (owner, key); input and output bytes match their checksums; `app_get` equal |
| GPU part (dispatched → recorded) | 🟢 48 s, 58 s, 68 s (includes GPU cold start; recording is one at a time on the writer) |
| Same action sent again | 🟢 same run in 0.48 s, no new task, no render |
| Delete through the normal `app_delete` path | 🟢 3/3 deleted (uses the new render-queue proof) |
| Dispatcher pass | 🟢 3 started, 3 recorded, 0 uncertain, 0 deferred |
| Cleanup | 🟢 15/15 staged/render objects confirmed gone (read check, since R2 answers every delete with OK) |

**Finding during the canary:** the GPU pool app had only been run as temporary apps in M2, so the first dispatcher passes found no `renderlab-render` app. It failed before marking anything (safe), the 3 tasks stayed queued, and they started once the app was deployed.

**Before listing real accounts (open items):**

| Item | Why it matters |
|---|---|
| 🟢 Remove `v1/staged/` and `v1/renders/` objects after a run is recorded | Done 2026-12-10: the recorder deletes them after the proof is written (manifest last); a retry after cleanup returns the saved run. Live: 17/17 recorded tasks left nothing behind |
| 🟢 Group commit on the writer | Done 2026-12-10 (see below): starts **~4.8 s each** (was ~7 s incl. save), recordings **~5.3 s each** (was ~9 s) |
| 🟡 Writer per-run work still one at a time (~3 s History child + ~0.5 s R2 per start) | 100 people starting together: last one saved after ~8 min. Next lever: stage several runs in one History child process |
| ⚪ Cancel of a still-queued render | Not wired to the API cancel route yet |
| ⚪ Batches (2–4 images) | Still use the old path |
| ⚪ Signed-in check through the real API | Needs an account on the canary list and a browser sign-in (owner) |

### Fixes after the first canary - 2026-12-10

| Change | Why | Live result (6 at once, QA account) |
|---|---|---|
| Recorder removes staged/render files after the proof | No R2 build-up | 17/17 recorded tasks clean; 1 stray input from a repeat bug (fixed) removed by hand |
| Preparation + input upload in the waiter (parallel), writer only saves | Writer was ~10–14 s per run | Writer's own staging 3.0–3.7 s; ~7 s per run incl. reservation save |
| Dispatcher starts renders first, records without waiting | Starts waited 20–79 s behind recordings | Queue wait **0.1–5 s** |
| Queue login limit 4 → 12, waiters max 6 containers, connection retry, waiters ignore brief DB errors | A 6-run burst hit "too many connections": 5/6 ran; 1 stopped safely as `reserved` (no run, nothing started; fail-closed, not replayed) | No connection errors |
| Queue unreachable before staging → existing path; queueing fails after the run was saved → run settles "Could not finish" | Never leave a run `starting` forever | Offline tests |
| Repeat checks the queue first | After cleanup, a repeat re-prepared and uploaded unused inputs | Repeat 1.7 s, nothing staged |

End to end for 6 at once: 125–129 s (prepare ~10 s, writer queue up to ~52 s, GPU + record ~50 s incl. cold start). Journals `m4-canary-2..4.json` (outside Git).

### Group commit - 2026-12-10

The writer now takes up to 16 requests at once (`@modal.concurrent`) but still works one at a time under one lock ([group_commit.py](../../model-infra/group_commit.py)). Queued starts and recordings that are waiting together form a group:

| Step | Before | Group |
|---|---|---|
| Volume reload | 1 per request | 1 per group |
| Durable save (commit) | 2 per start, 4 per recording (~0.8 s each) | **1 per group** |
| Queueing the render, deleting temp files, library update | right after each save | only after the group's save succeeded |
| Anything that may reach a GPU (existing non-queue path) | save first | still saves everything first (`stop_deferring`), then normal |
| Save fails | that request fails | every request in the group fails; nothing queued or deleted |

Measured live (6 at once, QA account, `m4-canary-6.json`): one group of 5 starts in 23.8 s (1 commit), one group of 5 recordings in 26.4 s (1 commit); 6/6 succeeded, verified, deleted; R2 0 objects left; queue wait avg 3.2 s; end to end 106–118 s (was 125–129 s); repeat 0.98 s. Before the change (`m4-canary-5.json`): start 5.2–5.7 s with 2 commits, recording 7.7–18 s with 4 commits.

> 🟠 **Direct path stage 1 live (2026-12-11):** [Direct render path](DIRECT-RENDER-PATH.md): batch of 3 54.5 s (was 68 s); stage 2: images shown at ~40 s while history records.

### Speed fixes 1–5 - 2026-12-10

Built and live (owner-approved). Batch of 3 (QA, `batch-8.json`, after the snapshot was created by `batch-7.json`): **108 s → 68 s**, verified, repeat-safe (1.4 s), deleted.

| Fix | Result (measured) | Verdict |
|---|---|---|
| 1 GPUs start while the prompt is written | 3 GPUs restored during prompt writing (warm call, same pool options as renders) | 🟢 hidden behind the prompt |
| 2 FIBO in the GPU snapshot | render 21 s → 13–15 s; restore with model 3 s → 11 s (in parallel, so hidden) | 🟢 |
| 3 Identity index + warm writer | save + queue 17 s → 9 s (no full history scan per key) | 🟢 |
| 4 Waiter records as soon as the GPU returns | record 4.5 s after the render; 1 s polling | 🟡 the dispatcher still records the same tasks, so the writer does duplicate (cheap) work |
| 5 Prompt service warm, 1 CPU, up to 10 | 13.6 s → 10.3 s (no cold start) | 🟢 |

**Still slow (next round):**

| Gap | Cost | Fix idea |
|---|---|---|
| Waiter cold start (first request after idle) | ~10 s | keep one waiter warm |
| Dispatcher start after queueing | ~5 s | keep the dispatcher warm, or dispatch from the waiter |
| 1 of 3 renders went to a new GPU instead of the warmed one | ~15 s | investigate Modal routing (warm count / buffer) |
| Duplicate recordings (waiter + dispatcher) | 2–6 s writer contention | dispatcher skips tasks the waiter is recording |

### Inference audit - 2026-12-10

Question (owner): why is a batch of 3 slower in the cloud than the owner's local RTX 3060 ComfyUI Studio (`B:/ComfyUI/Fibo-2.0-Local`)?

![Batch timeline audit](../visuals/p4-batch-timeline-audit.svg)

**Answer: ComfyUI and the model are not the problem.** Same INT8 FIBO weights (cloud default variant is `lite` = local `fibo2_edit_turbo_int8_convrot`), same 4 steps. A warm cloud render is as fast as local. The 88 s is mostly hand-offs and saving around the render.

| Step (batch-6, measured) | Cloud | Local 3060 | Verdict |
|---|---|---|---|
| Prompt writing | 17 s (Gemini call ~11 s + cold CPU function 0.5 CPU, max 2 at once) | 7–15 s (Qwen INT8 on the GPU) | 🟠 cold, capped at 2 users |
| Save + queue (writer) | 17 s | none | 🔴 overhead |
| GPU start | 6 s (snapshot) | none (already running) | 🟢 fixed today |
| Model load | ~9 s per new GPU | from RAM cache | 🟠 |
| Drawing | ~12–15 s each, 3 in parallel | ~12 s each, one after another | 🟢 |
| Save results | ~13 s after the last image | none | 🔴 overhead |
| Waiter notices | ~6 s (3 s polling + read) | none | 🟠 |

Local reference numbers come from the Studio logs (`studio-persistent-ram-v2.log`: create VGL 6–15 s, render 8–19 s). The Studio benchmark of 6.8–9.7 s per Create used 512×512 and typed-in VGL (no prompt writing), so it is not comparable.

**Proposed fixes (not built):**

| # | Fix | Expected gain |
|---|---|---|
| 1 | Start the GPU while the prompt is written (dispatch first, attach the prompt when ready) | −15 s |
| 2 | Put FIBO in the GPU snapshot (warm-up render before the snapshot) | −9 s |
| 3 | Faster save + queue: one small record, fewer Volume commits | −12 s |
| 4 | Faster results: render worker reports completion directly; no 3 s polling | −15 s |
| 5 | Prompt service: more CPU, more than 2 at once, keep one warm | −3 s, and 100-user safe |

Target: batch of 3 in ~25–30 s. Fixes 3–4 touch the history writer and archive verification; they keep the no-replay, ownership and verified-archive rules.

### Fast GPU start - 2026-12-10

The render pool now uses Modal memory snapshots (GPU snapshot, Modal alpha feature). ComfyUI boots once; later GPUs restore from that snapshot instead of booting.

| Live batch of 3 (QA) | Queued → GPU ready | ComfyUI start | Whole batch |
|---|---|---|---|
| Before (`batch-4.json`) | 🔴 ~21–26 s | boot 15–22 s | 108 s |
| First run, snapshot created (`batch-5.json`) | 🟠 same as before | boot 15–22 s | 124 s |
| **Restored (`batch-6.json`)** | 🟢 **~6 s** | **restore ~1–2 s** | 🟢 **88 s** |

Safety: secrets, render slots and the worker ID are set after every restore, never captured. The worker ID is unique per container (needed so a moved render is never started twice, rule O3); an offline test guards this. All batches verified (hashes), repeat-safe and deleted.

Still slow: the first render on each new GPU (~21 s) includes loading FIBO into GPU memory (~9 s; sampling ~12 s). A GPU that is already warm keeps FIBO loaded for its next renders; in a batch each image gets its own GPU, so each of them loads once. Next option: load the model before the snapshot (larger snapshot; to be measured).

### Speed vs other image apps - 2026-12-10

Research only (no change). Competitors publish little about their internals; what is public:

| App | What is public |
|---|---|
| Higgsfield | Kafka-queued GPU workers with autoscaling, several GPU providers ([Nebius](https://nebiusatlas.com/customers/higgsfield-ai), [GMI](https://www.tipranks.com/news/private-companies/gmi-cloud-showcases-generative-ai-inference-gains-with-higgsfield-ai), vendor claims) |
| OpenArt | ComfyUI on Modal, autoscaled to hundreds of GPU containers ([Modal](https://modal.com/blog/openart-case-study)); later an inference API ([Runware](https://runware.ai/case-studies/openart)) |
| SeaArt | Cloud ComfyUI with pre-loaded models (marketing, no detail) |
| Kling | Priority queue by plan; free users report waits of minutes to hours (third-party) |

Industry pattern: models stay loaded on warm GPUs (fal `min_concurrency` / Modal `min_containers`, billed 24/7), fast cold starts (Modal memory snapshots: ComfyUI 10–15 s → under 3 s, [Modal](https://modal.com/blog/comfyui-mem-snapshots)), and a separate always-warm preparation service.

| Step (batch of 3) | RenderLab now | Ideal |
|---|---|---|
| Prompt preparation | 🟠 ~18 s, cold | 🟢 warm service, a few s |
| Save + queue | 🟡 ~12 s | 🟢 ~1–3 s |
| GPU start | 🔴 ~25 s (pool scales to zero) | 🟢 0 s warm / ~3 s with snapshots |
| Render | 🟡 ~21 s (includes model load) | 🟢 ~12 s (sampling only) |
| Save results | 🟠 ~15–20 s before shown | 🟢 a few s |
| **Total** | **~108 s** | **~20–30 s (estimate)** |

### Batches on the render queue - 2026-12-10

A batch (2–4 images) now runs on the GPU pool like single renders: every image is queued at once and renders in parallel. Pool off or unavailable → the existing one-after-another path.

| Check | Result |
|---|---|
| Live batch of 3 (create-image, QA account) | 🟢 succeeded in 213 s; 3 GPUs started together, renders 22–29 s in parallel; every output hash re-checked; same keys/seeds as the old batch plan |
| Repeat of the finished batch | 🟢 same parent and runs, 1.2 s, nothing re-rendered |
| Delete through the normal app path | 🟢 deleted (render-queue proof per image); temp R2 files cleaned (3 × 4 objects) |
| First attempt | 🔴 failed before any GPU work: shared preparation was sent to the batch handler. Fixed (exact routing; the batch handler now refuses unknown actions instead of falling through to delete). The failed QA batch was deleted |
| Offline tests | 🟢 7 new (all staged at once, independent results → partial, no replay, staging failure → recoverable, cancel, recover keeps rendering images, pool-off fallback) |
| Cancel while queued | 🟡 built and tested offline only (needs a full pool to test live) |

**Behaviour change:** one failed image no longer stops the others; the batch shows **partial**.

**Writer hold fixed (🟢):** batch staging held the writer for 108 s, almost all of it shared preparation (FIBO prompt preparation, ~96 s; staging 3 images only ~11 s). Shared preparation now runs in the render waiter, outside the writer (`prestage_batch`: pure, records/uploads/queues nothing; the writer keeps all its checks on the result). Media from earlier runs and modes without shared preparation still prepare in the writer.

| Live batch of 3 | Writer hold | Preparation (waiter, not blocking) | Whole batch | Repeat |
|---|---|---|---|---|
| Before (`batch-2.json`) | 🔴 108 s | — (in the writer) | 213 s | 1.2 s |
| After (`batch-3.json`) | 🟢 8.7 s | 57 s | 169 s | 🟠 30 s (prepared again) |
| After repeat fix (`batch-4.json`) | 🟢 7.4 s | 18 s | 108 s | 🟢 1.4 s, nothing prepared |

All three passed: outputs hash-checked, repeat-safe, deleted. Staging the images themselves (~2.5 s each) still runs in the writer.

Evidence: `B:/homelab/renderlab-inference/p4-qualification/batch-1.json` (failed attempt), `batch-2.json`, `batch-3.json`, `batch-4.json` (passes). Script: [`qualify_render_batch.py`](../../archive/model-infra/qualify_render_batch.py).

### Writer measurement - 2026-12-10

![History writer time per render by phase](../visuals/p4-writer-phases.svg)

12 live QA renders (4 rounds of 3, about a minute apart; all verified, repeat-safe, deleted; journals `measure-1..4.json`). Medians per render, slowest in brackets:

| Phase | Start a render | Save a finished render |
|---|---|---|
| Reload | 0.43 s (1.73) | 0.47 s (1.65) |
| Own work | 5.44 s (17.69) | 1.81 s (5.41) |
| Save (volume commit) | 1.58 s (3.37) | 1.01 s (3.08) |
| After save | 1.50 s (5.33) | 0.88 s (2.70) |
| **Total** | **~9 s** | **~4.2 s** |

| Finding | Evidence |
|---|---|
| 🟢 R2 clean-up off the writer is a real gain | writer hand-off **0.06 s** (max 0.22) vs the clean-up itself **0.94 s** (now in `render_cleanup`): ~0.9 s less writer time per finished render |
| 🟠 First start after an idle gap is slow | First start of each round 5.4–17.7 s, later starts ~2 s. Most likely the writer container shut down during the gap (`scaledown_window=15` s), losing the warm worker. Not yet proven |
| ⚪ Still after the save | starts 1.5 s (queue hand-off + library update), recordings 0.9 s (library update + thumbnail start). Both touch shared state, so they stay under the lock for now |
| ⚪ Save itself | 1.0–1.6 s per group (Modal volume commit); one per group, already shared |

### Post-save wait - 2026-12-10

| Step | Result |
|---|---|
| Try 1: all follow-ups after the lock (one ordered background thread) | 🔴 **Reverted the same hour.** The library follow-up deletes a marker file on the history **volume**; outside the lock it overlapped the next group's reload/commit (seen live: extra commits, 6 s reload). Nothing was lost: 5/5 renders verified and deleted, all 25 temporary R2 objects gone (`follow-ups-1.json`). Rule kept: **anything that touches the history volume stays under the writer lock** |
| Try 2 (live): R2 clean-up off the writer | The clean-up touches **R2 only** (best effort, repeatable). After the ack is durable the writer now **spawns `render_cleanup`** (separate small function) instead of doing 2 reads + ~5 deletes itself; deletes run in parallel, manifest last. Queue publish and library update stay under the lock |
| Live check | 🟢 3/3 renders verified, repeat-safe, deleted; all 15 temporary R2 objects gone (HEAD 404, `follow-ups-2.json`). Tests: Python render-record + group-commit pass, gate green |
| Speed | ⚪ **Not proven yet.** One clean recording group: ~0.8 s left after save (was 1.3–1.5 s). The other groups were dominated by an R2 slowdown (one history step 19 s, R2 reads 2.6 s). Needs a quieter multi-run measurement before claiming a number |

### Warm History worker - 2026-12-10

| Question | Answer |
|---|---|
| Where did the ~3 s per run go? | Loading the Node/TypeScript modules (SDK, History, registry) for **every** action: ~1.5 s on this PC, more on Modal's 1 CPU. Node's compile cache did not help (measured) |
| Fix ([history_child.py](../../model-infra/history_child.py)) | One **warm Node worker per container**, reused, for actions that finish all their work before replying: `render_stage`, `render_prepare`, settling recover (committed / canceled / interrupted / unstarted), `get`, `list`, `file`, `delete`, `library_project`. Each action still builds a fresh History from disk. Long GPU runs and job polling stay one-shot (no background work can outlive its action). A worker is retired on any failure/interruption and after 200 actions; ≤ 6 idle per configuration |
| Measured (live, QA, 3 parallel renders ×2, verified, deleted) | History child in a recording: **~3 s → 0.43 s** (first in a container 1.27 s). Start staging: **3.9 s → 1.1–1.7 s**. Locally: 1.6 s first, then **0.05 s** per action |
| Tests | Python 40/40 (classification, reuse, failure retires the worker, one-shot never reused, recycling), Node 25/25, gate green. Journals `warm-child-1.json`, `warm-child-2.json` |
| What the writer still spends per group | reload ~0.8–1.3 s · item 0.7–2 s · commit 1.3–2 s · **~2 s after the commit** (follow-ups: queue publish, R2 cleanup, library index). Next cut: run those follow-ups outside the writer lock. Now logged per group (`reload`, `item_seconds`) and per recording (`render_record_seconds`) |

### Old-path 422 investigation - 2026-12-10

| Question | Answer |
|---|---|
| Is the old GPU path broken? | 🟢 **No.** Same request from this PC: accepted (diagnostic job canceled at once). Through the writer afterwards: **succeeded in 48 s**, checksums match, deleted (`old-path-1.json`) |
| What happened? | The refused job reached a GPU container that had just started (18:51:10) and had received **no** model prepare or input upload, unlike a normal submission (prepare → asset check → upload → job). The proxy refuses such a job with 422, almost certainly `missing_asset`. Likely the single old GPU container was replaced (idle shut-down edge) between upload and submit. The original body was not recorded, so the code is inferred |
| Our defect | A definite proxy refusal was recorded as "submission outcome uncertain" (`lost`): wrong message, and the run can never be settled |
| Fix ([renderlab.ts](../../workflow-registry/renderlab.ts)) | Definite refusals (`invalid_workflow`, `missing_asset`, `workflow_format_ui`, `hash_mismatch`, `blob_not_found`, `invalid_request` with 400/422) → **failed "Could not start. Try again."**. No automatic retry: the GPU gateway durably records every key it receives (refusals too) and refuses a reused key, so the person starts a new try (a same-key retry was briefly added, then removed before any live use). `idempotency_key_reuse`, 429, 5xx, network → still `lost` (never resubmitted). Proxy error code logged to the writer log. Node tests 19/19 history, 25/25 suite |
| Delete job-less runs (fixed same day) | `app_delete` of a `lost` run with **no job** now works only with proof it never reached a GPU: the gateway's durable record says **refused** (proof at once), or there is **no gateway record and no render-queue row** 15 min after the run was created (nothing can still be in flight). Then the run is settled as "Could not start. Try again." through the trusted path and deleted normally. Any run with a job, an accepted/unsure gateway record or a live queue row keeps the old rule (verified result first). Tests: Python 21/21 (`unstarted_evidence` rules + delete-with/without-proof), Node 19/19 |
| Live check | 🟢 The stuck QA run `p4-cancel-69f0…` (`lost`, no job, gateway refused): `app_delete` → **deleted**, tombstone verified (no inputs, no outputs). Journal `m4-cancel-1.json` |

### Cancel while queued - 2026-12-10

`POST /v1/jobs/{id}/cancel` (existing endpoint → `batch_cancel`) now also works for a **single render that is still waiting in the render queue**. A render that already left the queue is never stopped; it finishes normally.

| Step | How |
|---|---|
| Cancel | `render_cancel` on the writer: `cancel_queued` changes the row only while `queued` (same queue lock as the dispatcher) |
| Record | history settles the run as **canceled** ("Canceled", `canceled_job`, trusted recorder only); ack + staged files removed |
| Cut off halfway | repeat cancel or the waiter records it (row `canceled`, history not final) |

| Live check (QA, API owner form) | Result |
|---|---|
| Queued render (GPU budget paused to 0) | 🟢 cancel 11.2 s → `canceled`, never dispatched; receipt `canceled`; repeat harmless; deleted; R2 0 left (`m4-cancel-2.json`) |
| Started render | 🟢 cancel refused "Render already started; it will finish" → `succeeded`; deleted (`m4-cancel-3.json`) |
| 🟠 Finding (first attempt, `m4-cancel-1.json`) | Setting a **pool** to 0 GPUs means "pool off → old path" by design. The QA render went to the old GPU path, which refused it (HTTP 422). The run is left `lost`, with no job, fail-closed. It is not deletable or replayed and stays in QA history. **The old-path fallback for remove-background looks broken: investigate before relying on it.** Budget/pools restored to 4. |

### Signed-in rollout - 2026-12-10

| Step | Result |
|---|---|
| QA account `548102c5…` added to `renderlab-render-rollout`, API restarted | 🟢 health 200, anonymous 401 |
| **Bug found before any signed-in run:** signed-in owners reach the backend as `supabase:<project>:<account id>`, the list held bare IDs, so a listed account would never have been routed | 🟢 fixed (`RoutingTransport.listed`), tests added, API redeployed |
| Signed-in render through the real API ([p4_signed_in_check.py](../../archive/model-infra/qualification/p4_signed_in_check.py), local page, owner signed in) | 🟢 owner signed in as QA; `POST /v1/jobs` 202 → API receipt `succeeded` in **79 s**; prestaged in the waiter, 1 group save (0.85 s), birefnet pool; run job = derived task; 1+1 file checksums match; deleted via `app_delete`; R2 0 objects left; journal `m4-signed-in-1.json` |

## M2 results - 2026-12-10

Code: [`render_pool_app.py`](../../model-infra/render_pool_app.py) (Modal app `renderlab-render`, class `Render(pool, slots)`: models read-only, container-local scratch, R2 render key only, `retries=0`, `restrict_modal_access=True`, no database), [`render_worker.py`](../../model-infra/render_worker.py) (pure logic, 13 offline tests in [`test_render_worker.py`](../../model-infra/test_render_worker.py)), live check [`qualify_render_pool.py`](../../archive/model-infra/qualify_render_pool.py) (ephemeral runs, all test objects deleted). R2 render key checked first: write/read/delete in `renderlab-media` OK, another bucket refused (403).

| Check | Result |
|---|---|
| 2 FIBO + 4 BiRefNet started at once | 🟢 all 6 succeeded in 68.9 s; 2 FIBO GPUs + 2 BiRefNet GPUs (2 renders each); 4 renders overlapping; every output hash re-checked from R2 |
| Same task asked again | 🟢 same manifest in 0.88 s, nothing rendered |
| Kandinsky ImageSR, 2 at once on one GPU | 🔴 one ran out of GPU memory (reported cleanly as `failed`), the other succeeded → **1 render per GPU** |
| GPU server stopped mid-render | 🟢 call reports `interrupted / moved_after_interruption`; no manifest; **not rendered again** |

**Two findings fixed during M2:**
1. ComfyUI skips a repeated identical request and reports its earlier files, which the worker had already wiped → each task now gets its own output name (`isolate_outputs`), so outputs are always saved fresh.
2. **Modal moves an input to a new container when its container is stopped mid-render, even with `retries=0`.** That would re-run a started render (against O3). The worker now writes `v1/renders/<task>/started.json` (its container ID) before any GPU work; a moved input that finds another worker's start record returns `interrupted` without rendering. A job stopped *before* it started (container still booting) is simply run on the new container, which O3 allows.

Modal closeout: every `renderlab-render` run is an ephemeral app, all stopped (0 tasks); containers now: `renderlab-api` 1 (warm, D3). Early attempts that failed before any render: image build order, module not in the container, Modal 1.7.0 `container stop` needs `--yes`; one test stopped an idle container (inconclusive, no re-run); fixed by stopping the container named in the start record.

## M3 results - 2026-12-10

**The recorder reuses the existing, reviewed history writer.** It does not have its own saving code: it turns a pool's R2 manifest into the same "verified committed outputs" evidence the writer already accepts on recovery, then the writer archives, verifies, marks the run and emits the library row (thumbnails follow from the same hooks).

| Piece | File | What it does |
|---|---|---|
| Recorder | [`render_record.py`](../../model-infra/render_record.py) | Manifest identity + limits, stream each output from R2 with size/SHA-256 check, build the writer request, write the acknowledgment only for a terminal run. Job ID = task ID in UUID form (deletion guard format). Failed/interrupted renders settle without any GPU |
| Writer protocol | [`history_child.py`](../../model-infra/history_child.py) | Commit-before-acknowledge checkpoint loop, now shared by the old path and the recorder (refactor, same order: outbox → commit → library → thumbnails) |
| Entry point | `history_app.record_render` | Runs on the single history writer. **Not reachable from `history_action` yet**: M4 calls it after checking the queue row (owner, key, phase) |
| Worker | `render_worker.py` | Manifest now also records each output's workflow node and original name (the writer only archives declared output nodes) |

Tests: 11 offline in [`test_render_record.py`](../../model-infra/test_render_record.py) (evidence rejection cases, idempotent repeat, no ack before terminal, commit order of the protocol). Regression gate 324 + 9 + 34 + 5 + 11 + 8 OK.

**Live check** ([`qualify_render_record.py`](../../archive/model-infra/qualify_render_record.py), isolated: real Node writer in a throwaway history folder, real R2 archive, real BiRefNet render on the M2 pool, synthetic owner):

| Step | Result |
|---|---|
| Run created before render (input archived) | 🟢 `starting` |
| Render on `birefnet` pool | 🟢 succeeded |
| Recorded | 🟢 run `succeeded`, history job ID = task, `out-01.png` |
| Archived output read back through the writer | 🟢 hash equals the render manifest |
| Recorded again | 🟢 identical result, nothing changed |
| Acknowledgment | 🟢 written (`source: render-queue`, succeeded, right run) |
| Deleted through the normal deletion guard | 🟢 accepted; R2 history objects gone |
| Second run recorded as `interrupted` | 🟢 `failed`, "Could not finish. Try again.", no GPU; deleted |

8 durable checkpoints. Cleanup: all test objects removed; a read-only listing found **0** objects under `v1/staged/`, `v1/renders/`, `qualification/` and today's 14:xx UTC history runs. Modal: every run stopped; only the warm API container. Two attempts failed before results (image missing two modules; one remote error Modal could not return; it is now caught and returned as text).

**Left for M4 (not covered here):** library index + thumbnails with the production database (same hooks as today), queue row check before recording, `app_get` terminal verification for queue-recorded runs (today it checks the old gateway claim), cancel of a still-queued task.
