# P4 · Parallel renders design (proposal)

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [P4 scaling](P4-SCALING.md) · [Release checklist](AUTH-READINESS.md)

**Status: 🟠 accepted 2026-12-10 (O1–O3 as recommended); building M0–M1.** Owner asked for it on 2026-12-10 after decisions D4 and D7–D10 and the [GPU test](P4-SCALING.md#gpu-test-one-a10g-1-render-vs-2-at-once---2026-12-10-d9).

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
| M3 · Recorder | ⚪ next | |

**Inputs (decided in M1, standard claim-check pattern):** the queue never stores images or prompts; a task holds `input_ref`, a reference to the request staged in private R2 by the preparation step (which already has write access). The API keeps its read-only R2 key.

## M2 results - 2026-12-10

Code: [`render_pool_app.py`](../../model-infra/render_pool_app.py) (Modal app `renderlab-render`, class `Render(pool, slots)`: models read-only, container-local scratch, R2 render key only, `retries=0`, `restrict_modal_access=True`, no database), [`render_worker.py`](../../model-infra/render_worker.py) (pure logic, 13 offline tests in [`test_render_worker.py`](../../model-infra/test_render_worker.py)), live check [`qualify_render_pool.py`](../../model-infra/qualify_render_pool.py) (ephemeral runs, all test objects deleted). R2 render key checked first: write/read/delete in `renderlab-media` OK, another bucket refused (403).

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
