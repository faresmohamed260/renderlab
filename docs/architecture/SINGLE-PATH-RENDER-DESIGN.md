# Single-path render design (P3, 2026-12-12)

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Checklist](AUTH-READINESS.md) | [Assessment](MODAL-ARCHITECTURE-ASSESSMENT.md) | [Render FMEA](RENDER-FMEA.md)

> 🟡 **Status:** built and verified offline (full gate passes). Not deployed. Follow-up: [started-render cancel study](RENDER-CANCELLATION-STUDY.md) (R7, on hold).
> - Deploying needs the GPU app, the Oracle writer and the database migration together, at P7.
> - Live GPU checks are listed in [P7 qualification](#p7-qualification).
> - No paid resources were used.

## Owner decisions (2026-12-12)

| # | Approved change |
|---|---|
| 1 | One active generation per GPU container, for every model. Warm containers are still reused. |
| 2 | A ComfyUI that is unhealthy retires its container, through Modal's own `stop_fetching_inputs()`. |
| 3 | One submission path. Modal schedules the GPUs; the direct and fallback paths go. |
| 4 | Our cross-pool GPU limit goes. Modal's own per-pool limit stays, plus the existing $30 workspace spend limit. |
| 5 | Our fair ordering between users goes. Modal's scheduler decides the order. |

**Kept:**
- the GPU starts early, while the prompt is being written;
- durable job records and reconciliation;
- no duplicate generations;
- no automatic reruns;
- the circuit breaker;
- accurate failure codes;
- monitoring and alerts.

## Before and after

| Step | Before (two paths) | After (one path) |
|---|---|---|
| Submit | `render_wait` tries the direct path. With no free slot in **our** budget, it falls back: prepare, queue the task in Postgres, warm a GPU, let the dispatcher start it | `render_wait` → `_render_direct` for **every** job |
| GPU start | Started in 3 places: direct `claim()`, the dispatcher's `spawn`, and the fallback `_warm_gpus` | Started in **1 place**: `claim()` commits the task row, then calls `direct_batch.spawn` |
| Waiting for a GPU | Our Postgres queue, budget N, fair order between users, queue position | Modal's waiting list for the pool. Each model's pool is capped at `max_gpus` containers (Modal `max_containers`) |
| Renders per container | FIBO 1, Kandinsky 1, BiRefNet 2 (two ComfyUI servers, `Slots`) | 1 for every model (one ComfyUI) |
| Unhealthy ComfyUI | Not detected after start-up. The container kept taking renders, each failing `render_error` | ComfyUI process gone or its port closed → the render fails `renderer_stopped` and the container calls `stop_fetching_inputs()` |
| Cancelling a GPU call | Container terminated on 1-slot pools only. On BiRefNet, the other render was restarted (M13) | Always `terminate_containers=True`. The container held only this call |
| Dispatcher | Started GPUs, recorded results, applied the queue-path start limit | **Reconciler**: records tasks whose submit function is gone, from the call result and R2 evidence. It never starts a GPU |
| Watchdog | Also trusted "warm notes", because a fallback warm-up started a GPU before its task row existed | No warm notes. Every GPU start has a task row committed first |

## Lifecycle (one path)

1. **API → `render_wait`** on Oracle. The request is validated (F0).
2. **Repeat?** If the action is already known (a task row exists, or the reservation is not new), nothing new starts. The waiter follows it until the queue settles it, then answers from history.
3. **Breaker**
   - `open`: a new action fails `gpu_paused`.
   - `half_open`: `take_trial` picks exactly one new action as the trial. Any others fail `gpu_paused`.
4. **Reserve** in the writer: the identity is saved before any preparation.
5. **Claim, at the same time as prompt writing**
   1. Insert the task rows (`dispatching`) and commit.
   2. Call `direct_batch.spawn(tasks, limit)` on the pool's class (1 input per container, `max_containers = max_gpus`).
   3. Mark them `submitted` with the call ID.
   - If the pool is full, Modal holds the input in its waiting list.
6. **Record and publish:** the writer saves the run, then publishes `request.json`. A GPU never renders an unsaved run.
7. **Deliver** (`_deliver`, one per image)
   - `accepted.json` arrives → `gpu_accepted` → breaker closed.
   - `started.json` arrives → `rendering`.
   - Step previews → progress.
   - `manifest.json` arrives → record, then settle.
8. **Owner gone:** the writer restarted, or the submit function gave up (F24). The task is released, and the reconciler records it from the call result and R2 evidence. Nothing is re-run.

## Start limit while the pool is full (new rule)

A queued input and a stuck start look the same in Modal (both PENDING, probe E1).

**Before:** our budget meant a spawned input had a free container waiting for it.

**Now:** an input may wait in Modal's list behind other renders of the same pool. The start limit must not count that wait, or a busy pool would fail healthy jobs as `gpu_unavailable`.

**Rule:** the start-limit clock only runs while the pool has free capacity.
- "Full" comes from our own durable evidence, not from Modal's counts:
  - count the pool's batches (`gpu_group`) that are submitted and accepted (`accepted.json` seen), and not settled;
  - the pool is full when that count is ≥ `max_gpus`.
- While it is full, the clock restarts.
- Modal's own counts are still only logged (R4).

| Case | Result |
|---|---|
| Pool full, our input waits 3 min, then starts | Not failed. Its clock starts when a container frees up |
| Pool not full, the GPU never starts | Fails `gpu_unavailable` at the pool's start limit, as before |
| A finished container is still warm (idle) | Counts as free (its task is settled) |
| A task left unsettled (stuck recorder, reconciler down) | Counts only until Modal's own call limit (2,100 s) after its GPU accepted it; then it no longer makes the pool full |
| The pool never frees for our input | Last-resort backstop: the pause ends at 2,200 s after submission (the submit path's follow time, beyond Modal's call limit) and the start limit decides: `gpu_unavailable`, abort written, call stopped, never re-run |

**N1 investigation (owner question, 2026-12-13):** before this fix, yes, a request could wait without limit:
- a row nobody settled kept its pool "full" forever, pausing every start limit behind it;
- at the submit path's 2,200 s backstop the task was recorded as lost while its call **stayed queued at Modal**, so it could later start, render and leave an unrecorded image.
Both are fixed and tested offline (`test_N1_*`, `test_full_pool_pauses_the_limit_only_until_the_backstop`). A task that a GPU *has* accepted at the backstop is handed to the reconciler instead of being recorded as lost. Residual: under continuous load Modal's undocumented order (N3) could still starve one input until the backstop; it then fails with a clear reason and is never re-run.

## What was removed

| Removed | Why it is no longer needed |
|---|---|
| Fallback path: `app_run_queued` from the waiter, `_prestage` without a direct claim, `queue_run(direct=False)`, `enqueue`, `_Follower` | One path |
| Dispatcher GPU starts: `plan`, `dispatch`, `NotStarted`, `_dispatch_spawn`, `_publish_gate`, `STALE_DISPATCH`, `uncertain` phase | Modal holds and starts waiting inputs |
| Cross-pool budget: `render_budget` table, `set_budget`, budget checks in `admit_direct` | Owner decision 4 |
| Fair order: the per-owner sort in `plan` | Owner decision 5 |
| Queue cancel: `cancel_queued`, `cancel_queued_render`, `canceled` phase, `position` | Nothing waits in our queue any more. Cancelling a submitted render is R7 (on hold) |
| Prewarm: `warm()` method, `_warm_gpus`, warm-hold (`WARM_CALLS_DIR`, `_warm_holds`, `_note_warm_calls`), watchdog warm notes (`WARM_FILE`, `_note_warm`, `_last_warm`) | The GPU already starts early with the real job |
| F8 hand-over: `direct_to_queue` | A spawn that fails before publishing fails the job with its reason (`gpu_unavailable` if Modal is unreachable). It is never handed on or re-run |
| GPU sharing: `slots` parameter, `Slots`, one ComfyUI per slot, `renders_per_gpu`, the 1-slot vs multi-slot cancel split, `with_concurrency` | Owner decision 1 |
| The queue-path `render()` method and its separate `stop` marker | The single `abort` marker covers it. The GPU checks it before rendering |

## Data migration (apply at P7, with the deploy)

[`render-queue-single-path.sql`](../../model-infra/render-queue-single-path.sql):
- drops `render_budget` and `renders_per_gpu` (every model now renders 1 per container);
- closes leftover `queued`/`uncertain` test rows (never started, never re-run);
- narrows the allowed phases to `dispatching`, `submitted`, `rendered`, `settled`.

All task data is disposable test data. The new code cannot insert pool settings on the old schema, so it must be deployed together with the migration.

Then [`render-cancel.sql`](../../model-infra/render-cancel.sql) (D1, 2026-12-13): adds `render_cancels` and `jobs.cancel`. Additive; also before the API/writer deploy.

## New or changed failure modes

See [RENDER-FMEA.md §9](RENDER-FMEA.md#9-single-path-reassessment-2026-12-12) for the full reassessment.

| New risk | Handling | Verified |
|---|---|---|
| N1: a busy pool's wait is mistaken for a stuck start | Pool-full clock rule (above) | offline tests |
| N2: no cross-pool cap. Up to Σ `max_gpus` GPUs at once | Per-pool caps (Modal `max_containers`), plus the owner's $30 workspace limit | config; ❔ what Modal does when the $30 is reached is not verified (it covers promotional credits only: [audit R5](MODAL-PLATFORM-AUDIT.md)) |
| N3: Modal's order inside a pool is not documented | Accepted (decision 5). Logged wait times show it | ❔ live at P7 |
| N4: more containers under parallel BiRefNet load (1 per render) | Accepted (decision 1). Each extra container costs a start plus its keep-warm tail | ❔ cost at P7 |
| N5: a ComfyUI that hangs but still listens is not retired | Bounded by the render limit (`timed_out`). The container stays until scale-down | residual, disclosed |
| N6 (found in review): a task left `dispatching` with no call ID after a writer restart while storage was down | The reconciler records it from R2 evidence once any GPU has surely stopped (2,700 s) | offline test |
| N7: a reservation error with nothing saved has no other path | The job fails with its reason; never re-run | offline test |
| N1b (owner question 2026-12-13): unbounded wait behind a stale "full" pool; backstop left the Modal call queued | Stale rows expire at Modal's call limit; backstop is a failed start (abort + cancel) | offline tests |
| R7 / O1 cancel | See [RENDER-FMEA §10](RENDER-FMEA.md#10-cancellation-o1-and-n1-review-2026-12-13) | offline tests |

## P7 qualification

> **Complete list now in [P7-ACCEPTANCE](P7-ACCEPTANCE.md)** (adds D1–D3, G7, F17 and the owner's authenticated API test). The list below is kept for its detail.

Run once, on the final design:
- (a) Deploy the migration, the writer and `renderlab-render` together.
- (b) One render per model, cold and warm.
- (c) Two BiRefNet renders at once: two containers, both succeed.
- (d) Pool full: more renders than `max_gpus`; the waiting ones are not failed.
- (e) Start limit on a stuck start.
- (f) Breaker trial.
- (g) Cancel terminates only the one container (R7).
- (h) Watchdog with no stray GPUs.
- (i) ComfyUI killed mid-life → `renderer_stopped` and the container retired.

Cancellation (R7 / O1, owner 2026-12-13; [study](RENDER-CANCELLATION-STUDY.md)). Measure, per model (FIBO, Kandinsky, BiRefNet):
- (j) Cancel during inference: seconds from cancel to ComfyUI's stop (`render_stopped` log), how = `stopped` (not `killed`). This re-derives `STOP_CONFIRM_SECONDS` and `CANCEL_CHECK_SECONDS`.
- (k) Kandinsky mid-image stop through the module hook: stops within the same image (not at its end).
- (l) GPU memory after a stop: `vram_free` back to the `vram_ready` level within measurement noise; set the reuse rule from these numbers.
- (m) Reuse: the next render on the same warm container succeeds, with normal timing.
- (n) One image of a batch canceled while drawing: the others finish on the same container; the batch shows `partial`.
- (o) Cancel before the GPU starts (single): no image, the Modal call cancelled, job `canceled`.
- (p) Hook overhead: render time with the module hook within the run-to-run spread of the measured baseline (if not, limit the hook to pools that need it).
- (q) Termination fallback: a stop that ComfyUI does not confirm kills ComfyUI, retires the container, and the rest of the batch still renders.
