# Render lifecycle FMEA (2026-12-12)

Owner standard (2026-12-12, [AGENTS.md](../../AGENTS.md)): every failure mode gets a real detection mechanism, a named error, diagnostics and verified handling. Timeouts are last-resort backstops only. Never auto-rerun a generation.

**Status legend:**
- ✅ handled and verified by fault injection: offline (layer A) and, where the fault can be produced without a GPU, live on Oracle (layer B)
- 🔵 handled and verified offline; the live check needs a GPU (in the §6 plan, waiting for owner OK)
- 🟡 handled by existing code, not newly fault-injected (reason given)
- 🟠 partly built
- 🔴 confirmed gap
- ❔ unknown or not detectable (stated why)

**Evidence levels:** `code` = read in this repository; `doc` = official provider documentation; `sdk` = installed provider source (Modal 1.7.0); `probe` = controlled CPU-only experiment 2026-12-12; `measured` = recorded live runs (cited).

**Evidence files:**

| Layer | File | Result |
|---|---|---|
| A offline | [`test_fault_injection.py`](../../model-infra/test_fault_injection.py) | 59 tests |
| A offline | [`test_async_jobs.py`](../../model-infra/test_async_jobs.py) (F3, F4, F6, lost reply, sweep) | 19 tests |
| A offline | [`failures.test.ts`](../../workflow-registry/test/failures.test.ts) (F9–F11) | 4 tests |
| B live, run 1 | [`evidence-fmea-live-oracle.json`](evidence-fmea-live-oracle.json) ([`fault_check.py`](../../deploy/oracle/fault_check.py)) | 10/10 |
| B live, run 2 | [`evidence-fmea-live-oracle-2.json`](evidence-fmea-live-oracle-2.json) (F1, F3, F26, alerts, X4) | 8/8 |
| B live, prompt | [`evidence-fmea-prompt-errors.json`](evidence-fmea-prompt-errors.json) ([`fault_check_prompt.py`](../../deploy/oracle/fault_check_prompt.py), F10) | 9/9 |
| provider probe | [`evidence-fmea-modal-probe.json`](evidence-fmea-modal-probe.json) | CPU only |

## 1. Lifecycle (direct GPU-pool path, single image or batch)

| Stage | Component (host) | Durable state written | Communication boundary |
|---|---|---|---|
| S1 Request | Caddy → API `auth_api.py` (Oracle renderlab-api) | — | HTTPS; Supabase JWT checked locally + session row |
| S2 Job record | `async_jobs.JobStore.submit` | Postgres `jobs`, `attempts` (phase `dispatching`) | Postgres (5 s connect/statement limits, `postgres_jobs.py:51,75`) |
| S3 Dispatch | `RoutingTransport` → `WriterClient` | `attempts.receipt` (phase `submitted`); writer journal `CallStore` file | Unix socket to the writer process |
| S4 Reserve | `history_app.render_direct` → `app_reserve` (writer lock, Node history service) | history volume (run reserved) | in-process + Node child protocol |
| S5 GPU claim | claim thread: `render_queue.admit_direct`, Modal `direct_batch.spawn` | `render_tasks` (direct), Modal call ID | Postgres; Modal API |
| S6 Prompt | `_prestage` → prompt server (renderlab-prompt) → Gemini | R2 staged inputs | HTTPS (internal CA); Gemini API |
| S7 Publish | writer `render_direct_start` | history runs; R2 `staged/<task>` (publish = request object) | writer lock; R2 |
| S8 GPU wait | worker `_published` (`render_pool_app.py:272`) | — | R2 HEAD polling, up to `DIRECT_WAIT` 300 s |
| S9 Render | worker `_render` (`:335`), ComfyUI | R2 `started.json`, previews, outputs, `manifest.json` or `failure.json` | local HTTP to ComfyUI; R2 |
| S10 Deliver | `_deliver` (`history_app.py:1058`) | `render_tasks` progress, `rendered` | R2 GET polling + Modal `get(timeout=0)` |
| S11 Record | writer `render_record` → `render_record.record` → history `recover` | history run final, ack, `render_tasks` settled; R2 cleanup | writer lock; R2; Postgres |
| S12 Return | `render_wait` returns the view → `CallStore.finish` → job poll | `attempts` settled + `error` | Unix socket; Postgres |
| Background | `render_dispatch` (every minute), P2 alerts (every 2 min), account worker, backups | queue sweeps, alert state | — |

Credits/billing: **not applicable**. RenderLab has no credits, quotas or billing (owner decision 2026-12-08), so there is no balance to corrupt. Integrity here means: no duplicate generation, no orphaned GPU or storage objects, no stuck states, and history, queue and job API all agreeing.

## 2. Provider facts used (evidence)

| Fact | Source |
|---|---|
| A pending call raises the builtin `TimeoutError` whether it is still waiting for a container or already running; the two cannot be told apart. The call graph shows `PENDING` with no task ID for both, and is stale (a timed-out call still showed PENDING) | sdk `modal/_functions.py:282-284`; **probe** |
| Timeout → `FunctionTimeoutError`; Modal internal failure → `InternalFailure`; user code raising → `FunctionCallError`/that exception; container lost or cancelled → `RemoteError` (status TERMINATED); expired → `OutputExpiredError` (a `TimeoutError` subclass) | sdk `_utils/function_utils.py:549-600`, `exception.py`; **probe** (timeout, cancel) |
| `cancel()` of a running input: the input stops (did not keep running); `get` right after still raises `TimeoutError`, later `RemoteError` | **probe** |
| A deployed app re-runs an input whose container crashed, **even with `retries=0`** (3rd attempt returned) | **probe**; doc /guide/retries |
| A failing `@enter` crash-loops (~10 boots), the call stays PENDING indefinitely; after `cancel()` the boots stop | **probe** |
| Function timeout excludes scheduling time; per attempt; a separate `startup_timeout` covers container start | doc /guide/timeouts |
| R2 create-only PUT `If-None-Match: *`: first 200, second 412, body unchanged; 16 racing writers → exactly one 200 and 15× 412; a plain PUT overwrites; DELETE 204; strong read-after-write consistency | **probe** + live 2026-12-12 ([evidence](evidence-fmea-live-oracle.json)); doc R2 consistency |
| ComfyUI (pinned `dea870e1`): `/history` status = `{status_str, completed, messages:[(event, data)]}`; `execution_error` data has `node_type`, `exception_type`, `exception_message`; `/prompt` 400 returns `node_errors` with `class_type` | code (pinned ComfyUI source) |
| Gemini: 400 invalid, 403 permission, 404 model, 429 rate/quota, 500 internal, 503 overloaded, 504 deadline; the VGL worker relays them as a safe diagnostic `[{type, status, flags}]` | doc ai.google.dev; code `vgl_worker.safe_execute` |
| The installed SDK chain (Bria VGL + litellm 1.112) retries 429 twice and 5xx/504 six times, then gives up within 0.1–2.1 s; an invalid key surfaces as `AuthenticationError` 401. The first call in a fresh process spends ~30 s importing the SDK; the service keeps the worker loaded (`RENDERLAB_VGL_KEPT=1`) | **measured** 2026-12-12 on the prompt host against a fake endpoint ([evidence](evidence-fmea-prompt-errors.json)) |
| The writer's queue role has no DELETE on `render_tasks` | **measured** (`InsufficientPrivilege`, run 2) |
| Modal list prices (2026-12-12): "Nvidia A10" $0.000275/s (the page does not list A10G separately), CPU $0.0000131/core/s, memory $0.00000222/GiB/s, no minimum time per container | doc modal.com/pricing |

## 3. Failure-mode matrix

Every row lists its evidence. **Offline** = the real code path with the provider stubbed (layer A). **Live** = Oracle, real services, no GPU (layer B). **G#** = live GPU test in §6. "Not injectable live" means the fault can only be produced on the live system by adding a fault switch to production code, which this project does not do; the row is then qualified on the real code offline, and the reason is stated.

### S1–S3 request, job record, dispatch

| ID | Failure mode | Handling now | Status | Code | Evidence |
|---|---|---|---|---|---|
| F1 | Invalid/expired sign-in | 401 before any state | ✅ | HTTP 401 | offline `test_auth_api`; **live**: no token and a malformed token → 401 (run 2) |
| F2 | Postgres unreachable | job endpoints answer 503 with the named code, nothing started | ✅ | `database_unavailable` | offline `JobStoreFaults`; **live**: real psycopg error classified (run 1) |
| F3 | API dies after the `dispatching` row, before the writer call | **new:** background job sweep in the API (`JobStore.sweep`, every 60 s = the dispatch grace period) runs the same check a status read runs (`app_recover`, never `app_run`), so a job nobody polls no longer shows `queued` forever | ✅ | `not_confirmed` | offline `test_F3_api_killed_mid_submit_nobody_polls_sweep_settles` + `test_crash_before_receipt_and_restart`; **live**: seeded `dispatching` job, real API sweep checked it once, job list shows `failed`/`not_confirmed`, 0 `app_run` (run 2) |
| F3b | Lost reply: writer started the render, the API never got the answer | read timeout = unknown delivery ⇒ `uncertain`; the sweep's check finds the original and follows it to its result | ✅ | — | offline `test_lost_reply_sweep_follows_the_original_to_success` (1 `app_run` in total); live uses the F3 path |
| F4 | Writer not reachable at submit | no connection made ⇒ nothing sent ⇒ failed at once, never resubmitted; a read timeout stays `uncertain` | ✅ | `server_unavailable` | offline 2 tests; **live**: real `ConnectError` classified (run 1) |
| F5 | Writer restarted mid-job | boot reconciliation takes over everything the old process owned | ✅ | `server_restarted` | offline `BootRecovery`; **live**: seeded dead-boot task closed 14 s after a real restart (run 1) |
| F6 | Job poll cannot reach the writer | transport error = unknown, job stays `running` and is read again until the 600 s window | ✅ | — | offline; **live**: real error class classified (run 1) |

### S4–S7 reserve, GPU claim, prompt, publish

| ID | Failure mode | Handling now | Status | Code | Evidence |
|---|---|---|---|---|---|
| F7 | Reserve fails | **new:** the writer call is synchronous, so when it raises the writer is done. Nothing saved ⇒ existing path decides (as before). Saved, then the error ⇒ that reservation is ours and nothing would run it: failed at once with the step's reason (was: waited for the 600 s window + 60 s check). Writer cannot answer either ⇒ existing path + job check | ✅ | `internal_error` at `saving` (or the classified cause) | offline `DirectStartFaults` ×3 on the real `_render_direct`; not injectable live (the in-process writer would need a switch to raise after committing) |
| F8 | Modal spawn fails | claimed slot handed to the queue, any waiting GPU told to stop, a half-made call cancelled; the run is still recorded and the dispatcher renders it once | 🔵 | queue decides | offline `test_F8_spawn_fails…`, `test_F8_call_made_but_claim_lost…`; live needs Modal blocked at submit, which then starts a GPU when unblocked: **G6** |
| F9 | Prompt server unreachable | the code travels from the client through the child protocol to `render_fail`; unpublished images aborted + GPU calls cancelled | 🔵 | `prompt_unavailable`, `prompt_timeout` | offline Node + Python; live needs a submit (starts a GPU): **G5** |
| F10 | Gemini error | the prompt server maps the VGL diagnostic to a code | ✅ | 429 `prompt_busy`; 5xx/504/network `prompt_unavailable`; 400 `prompt_rejected`; bad key/403/404 `prompt_setup`; else `prompt_failed` | offline mapping; **live on the prompt host 9/9**: the real SDK chain against a fake endpoint with Google's documented replies (no Gemini call, dummy key). Not covered: Google returning a body that differs from its documentation |
| F11 | Prompt slow | 300 s client backstop unchanged until measured; failure chains end in ≤ 2.1 s (measured), so the backstop only covers a hung call | 🔵 backstop | `prompt_timeout` | offline; success-time distribution: **G1** (auto prompts) |
| F12 | Publish/staging write to R2 fails | `StorageError` → `render_fail`: unpublished requests aborted, run settled with the reason | ✅ | `storage_unavailable` | offline `RenderFailFaults`; **live**: unreachable R2 host classified (run 1) |
| F13 | Request never published, GPU waited | waiter note `not_published`, create-only (the GPU's own reason wins) | ✅ | `not_published` | offline `RecorderFaults`; **live**: create-only note on real R2 (run 1) |

### S8–S10 GPU wait, render, deliver

| ID | Failure mode | Handling now | Status | Code | Evidence |
|---|---|---|---|---|---|
| F14 | No GPU capacity / never starts | `accepted.json` first thing; stages on the task row; per-pool start limit **off until measured** | 🔵 | `gpu_unavailable` | offline `WaiterFaults` ×5; measurement: **G1** |
| F15 | Container fails to start | crash loop = no `accepted.json` ⇒ same as F14 (cannot be told apart, so one code); explicit call results map by type | 🔵 | `gpu_unavailable` | offline; probe (crash loop is Modal behaviour, CPU); live detection: **G4 (CPU only)** |
| F16 | GPU crash mid-render; Modal re-runs it | atomic claim: the re-run loses `started.json` (412), reports `gpu_stopped`, never calls ComfyUI | 🔵 | `gpu_stopped` | offline real `_render`; **live** claim race on R2 (run 1); kill test: **G3** |
| F16b | Worker crashes after claiming: could the job stay stuck? | no. Re-run ⇒ returns at once; no re-run ⇒ Modal ends the call (`RemoteError` → `gpu_stopped`); waiter and writer also gone ⇒ boot recovery releases it, the dispatcher's poll gets the same result and settles it; call hung ⇒ bounded by the function timeout (`timed_out`); meanwhile the P2 alert fires after 900 s | ✅ offline / 🔵 live | `gpu_stopped`, `timed_out` | offline `ClaimCrashFaults` ×4; live: **G3** |
| F17 | ComfyUI node error / out of memory | OOM type → `gpu_out_of_memory`; else `render_error` + node type; `/prompt` 400 → node from `node_errors` | 🔵 | `render_error`, `gpu_out_of_memory` | offline; live: **G2** (node error). OOM cannot be produced safely on purpose (would need an oversized job): offline only |
| F18 | Render over pool limit | `/interrupt` + `timed_out` | 🔵 | `timed_out` | existing offline; live: **G2** (pool limit is ≥ 30 s by database rule) |
| F19 | No output files | `no_output` | ✅ offline | `no_output` | offline `test_render_worker`. Not producible live: a graph with no save node is rejected by ComfyUI at `/prompt` (400 → F17), so this stays a defensive check |
| F20 | R2 fails on the GPU | `StorageError` → failed `storage_unavailable`; acceptance-marker failure → `storage_unavailable` without waiting | 🔵 | `storage_unavailable` | offline `WorkerFaults` ×5 (same `Signer` class verified against real R2 errors live); live on a GPU container: **G7** |
| F21 | Duplicate execution of one task | prevented: one atomic claim per task before any GPU work; waiter notes create-only | ✅ | — | offline 16-thread race + real `_render`; **live**: 16 racing writers on R2 → 1 × 200, 15 × 412 (run 1) |
| F22 | Waiter/dispatcher cannot reach Modal | transport errors keep waiting; R2 manifest still decides | 🔵 | — | offline; live: **G6** |
| F23 | Modal hard timeout | `FunctionTimeoutError` → `timed_out` in waiter and dispatcher | ✅ | `timed_out` | **probe** on real Modal (CPU): the exception class Modal raises; offline mapping in waiter and dispatcher. GPU type does not change it, so no GPU test (old G7 dropped) |

### S11–S12 record, return

| ID | Failure mode | Handling now | Status | Code | Evidence |
|---|---|---|---|---|---|
| F24 | Recording fails 3× | task released to the dispatcher at once, recorded next pass from evidence | ✅ | — | offline `OwnershipFaults`, `TransitionFaults`; **live** Postgres SQL (run 1). Failure itself not injectable live |
| F25 | Image saved, history write fails (partial write) | task stays `rendered`, recorded next pass; recording is idempotent (existing ack returns the final run); a settled task never changes | ✅ | — | offline `test_record_fails_midway…`, `test_crash_after_rendered…`, `test_settle_after_record_is_idempotent`, `test_render_record`. Not injectable live |
| F26 | R2 temporary objects left behind | daily reconciler deletes render objects of settled/canceled tasks; **new:** also every listed object no manifest names (outputs from a GPU that crashed before its manifest); objects of live tasks and of tasks with no row are never deleted; a listing or database error deletes nothing | ✅ | — | offline `CleanupSafety` ×4 (every phase, DB down, listing down, live writer's own tasks); **live deletion**: settled task's 6 objects removed incl. the unmanifested output, active and unowned objects kept (run 2) |
| F27 | render_tasks stuck | P2 alert after 900 s (stuck) or at once (uncertain) | ✅ | — | **live**: seeded uncertain render → email "1 problem" delivered, removed → "all clear" delivered (run 2) |
| F28 | Writer journal write fails (e.g. disk full) | **new:** the finished reply is kept in memory and returned to the poll (was: the call stayed "pending" until the 600 s window); a restart loses it, and then the job's check reads history (`app_get`), which stays authoritative | ✅ | — | offline `JournalFaults` (reply delivered, never re-run), `test_oracle_host` (lost at restart, not re-run); **live**: the check path ran against the real writer (F3, run 2). A failing journal write is not injectable live without filling the disk |
| — | Unknown outcome (nobody observed why) | recorder says `not_confirmed`, never guesses | ✅ | `not_confirmed` | offline `RecorderFaults`, `test_render_record` |

### Cross-cutting

| ID | Failure mode | Status | Handling and evidence |
|---|---|---|---|
| X1 | No correlation ID across logs | ✅ | every render-lifecycle log line is one JSON event with the task ID (`render_worker.log_event`, `history_app._log`); offline `CorrelationFaults` also fails the build if a free-text line returns to the render paths. Library-index lines (not render) stay plain |
| X2 | Error reason not kept where it happened | ✅ | `render_tasks.stage/stage_at/error`; offline `X2` |
| X3 | Disk full on Oracle | ✅ | alert below 12 GiB (48 writer threads × 256 MiB, from code limits); offline; live "all clear" |
| X4 | Clock skew between hosts | ✅ | every stored age is written and compared on the API host's clock; **live**: both hosts "System clock synchronized: yes" (run 2). Modal timestamps are never compared with Oracle ones |
| X5 | GPU progressing forever inside ComfyUI | 🔵 | pool render limit (F18): **G2** |
| X6 | Input still running after `cancel()` | ❔ partly | probe: a cancelled running input stopped. **G5** checks 0 containers after a real cancel. A late write is harmless (atomic claim, create-only notes) |
| X7 | Alerts never reach the owner | ✅ | **live**: event, problem and all-clear emails each Resend `delivered` and found in the owner's Gmail inbox (2026-12-11 and run 2). Not covered: Resend itself down (the alert retries next run because state is only saved after a successful send) |

## 4. Fault-injection status

| Layer | What ran | Result |
|---|---|---|
| A. Offline | fault injection 59 + job store 19 + Node 4; full CI gate | all pass (gate 577 Python; Node 30) |
| B. Live Oracle, no GPU | run 1: claim race, notes, listing, SQL, error classes, writer restart. Run 2: API killed mid-submit (F3), live orphan deletion (F26), alert delivery (F27, X7), sign-in refusal (F1), clock sync (X4). Prompt host: Gemini error mapping (F10) | 10/10, 8/8, 9/9 |
| C. Live GPU | not run | §6, needs owner OK |

**Test data:** every row and object the live runs created is exported in the evidence files and deleted (4 `render_tasks` rows incl. the 2 from run 1, 1 job + 2 attempts, all R2 test objects). `render_tasks` is empty again.

**Real gaps found and fixed in this pass:** F3 (job nobody polls stayed `queued` forever), F7 (reservation saved before an error waited ~11 min, then a vague failure), F26 (outputs uploaded before a crash were never deleted), F28 (journal write failure left the call "pending").

**Open before P3 can close:** the §6 GPU tests (F8, F9, F14–F18, F20, F22, F16b live, X5, X6), then the measured start limit (F14) and prompt backstop (F11).

## 5. What changed (2026-12-12)

| Area | Change |
|---|---|
| Duplicate execution | atomic create-only claim (`started.json`), create-only waiter notes |
| GPU acceptance + lifecycle | `accepted.json`; stages on `render_tasks`; per-pool start limit (off until G1) |
| Restart recovery | writer boot ID ownership; boot reconciliation; immediate dispatcher handoff; **API job sweep (F3)** |
| Orphans | daily R2 reconciler, **incl. unmanifested leftovers**; `accepted.json` in cleanup |
| Classification | one code table, parity-tested; prompt codes end to end; **F7 fails a saved reservation with its reason**; unknown = `not_confirmed` |
| Logs | **render lifecycle logs are JSON with the task ID (X1)** |
| Safety mechanisms kept | no-replay rule, uncertain slot hold, 60 s auto-check, all backstops unchanged |

## 6. Live GPU qualification plan (owner approval needed)

Reviewed again to cut spend without losing coverage. The old plan (G1–G11, ≈ $2.60) is replaced:

- **Keep-warm was most of the cost.** The test pool's keep-warm is set to 2 s for cold samples (each sample then costs only its own seconds), and to 60 s only while warm tests run back to back.
- **G11 (happy path) is merged into G1:** the same renders are the samples.
- **G2 prompt timings are merged into G1:** its renders use automatic prompts.
- **Old G7 (function timeout) is dropped:** the Modal behaviour was observed on real Modal (CPU probe), and the mapping is tested offline. A GPU changes neither.
- **G4 (`@enter` failure) runs on a CPU-only copy:** the crash loop is Modal behaviour, and detection runs on Oracle.

Rate: A10 worker ≈ $0.024 per minute (A10 $0.000275/s + 4 cores + 32 GiB, modal.com/pricing 2026-12-12). Durations come from measured runs: snapshot restore ~11 s, render 13–15 s, first run after a deploy ~70 s ([P4](P4-PARALLEL-RENDERS.md), [direct path](DIRECT-RENDER-PATH.md)).

| # | Test | FMEA | Expected outcome | GPU time | Est. cost |
|---|---|---|---|---|---|
| G1 | 8 cold single renders (keep-warm 2 s, 0 containers between), then 1 batch of 4 + 4 warm singles, all with automatic prompts | F14 (start limit), F11 (prompt time), happy path | all succeed; stages `claimed → gpu_accepted → rendering → recorded`; acceptance delay and prompt time recorded per render; start limit set to 2 × the slowest cold acceptance (the project's "slow = ~2× measured" rule) | ~8 min incl. the first post-deploy start | ≈ $0.20 + Gemini |
| G2 | warm: (a) one request with an invalid node value; (b) one long render (high step count) with the pool limit at its 30 s minimum | F17, F18, X5 | (a) `render_error` naming the node; (b) `timed_out` at ~30 s, ComfyUI interrupted, GPU free | ~1 min | ≈ $0.03 |
| G3 | long render, `modal container stop` mid-render | F16, F16b | Modal re-runs it; the re-run loses the claim; job `gpu_stopped`; 1 `started.json`; 0 images; task settled | ~1.5 min | ≈ $0.04 |
| G4 | CPU-only ephemeral copy whose `@enter` raises; start limit from G1 | F15 | `gpu_unavailable` at the limit; call cancelled; boots stop | 0 (CPU) | < $0.01 |
| G5 | stop `renderlab-prep` for one submit | F9, X6 | `prompt_unavailable`; the parallel GPU call cancelled; 0 containers after | ~0.5 min | ≈ $0.01 |
| G6 | block the Modal API from the writer for 30 s: (a) at submit; (b) during a render | F8, F22 | (a) task goes to the queue, rendered once after unblock; (b) image delivered, no false failure | ~2 min | ≈ $0.05 |
| G7 | ephemeral GPU copy with a wrong R2 secret | F20 | `storage_unavailable` at the acceptance marker, no stuck task (no snapshot: full cold start) | ~2.5 min | ≈ $0.06 |

**Estimated total ≈ $0.40 GPU + a few cents of Gemini (about 16 automatic prompts on your plan). Hard cap: $1.00** (≈ 40 GPU-minutes). Was $2.60.

**Isolation**
- Runs only on your account. Sign-ups are closed and there are no other users. All test data is disposable.
- One test window. Nothing else renders during it.
- G4 and G7 use temporary ephemeral apps, stopped by their exact app ID. No production code gains a test switch.
- Pool settings (keep-warm, render limit, start limit) and `renderlab-prep` are changed only for the window and restored afterwards; the restore is checked.

**Abort conditions** (stop, close out, report):
- cumulative GPU time over 40 minutes;
- any container alive more than 10 minutes unexpectedly;
- any duplicate (2 claim winners or 2 images for one task);
- any task unsettled 15 minutes after its test;
- an unexpected app or container in the Modal list;
- the API health check failing;
- any result that contradicts the expected outcome. That one is investigated, never retried blindly.

**Cleanup check after every test:**
- `modal app list` + `modal container list`: 1 deployed app (`renderlab-render`), 0 containers once keep-warm ends;
- no unsettled `render_tasks`;
- the orphan reconciler leaves 0 objects for test tasks;
- pool settings back to their saved values.

At the end, the test renders are deleted through the normal delete path. Your OK to the plan covers these deletions. Then handoff, evidence and FMEA statuses are updated.
