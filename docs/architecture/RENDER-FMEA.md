# Render lifecycle FMEA (2026-12-12)

Owner standard (2026-12-12, [AGENTS.md](../../AGENTS.md)): every failure mode gets a real detection mechanism, a named error, diagnostics and verified handling. Timeouts are last-resort backstops only. Never auto-rerun a generation.

**Status legend (final, after live GPU qualification 2026-12-12):**
- ✅ **Qualified:** handled, and verified by fault injection live wherever the fault can be produced live (Oracle, real A10G); otherwise on the real code offline, with the reason it cannot be produced live
- 🟡 **Partially verified:** handled and verified offline (real code, provider stubbed) and/or partly live; the missing part is named
- ❔ **Inherently uncertain:** cannot be produced or observed from RenderLab; the residual risk is stated
- 🔴 **Open gap:** confirmed, not fixed; detection and proposed fix stated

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
| C live GPU | [`evidence-fmea-gpu-qualification.json`](evidence-fmea-gpu-qualification.json) ([`gpu_qual.py`](../../deploy/oracle/gpu_qual.py), [`render_fault_copy.py`](../../model-infra/probes/render_fault_copy.py)) | G1–G5 run on A10G; G6, G7 not run (spend cap); $0.86 of $1.00 |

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
| Each distinct render parameter set (pool, slots, limits) gets its own memory snapshot: the first start after changing `render_limit_seconds` was a fresh boot + snapshot creation (47.1 s to acceptance, 56.7 s from spawn) | **measured** G1/G3 |
| Ephemeral apps get no memory snapshots (every boot is a full boot: 13–19 s boot + 11–15 s warm-up, n=5), so a CPU or ephemeral probe cannot qualify the snapshot restore path | **measured** G4 |
| After `cancel()`, Modal may still start a container for that call (G5: ~25 s after the cancel); a crash-looping `@enter` kept booting ≥ 30 s after the cancel (the CPU probe's "boots stop" did not hold on the GPU copy within that window) | **measured** G4, G5 |
| Modal list prices (2026-12-12): "Nvidia A10" $0.000275/s (the page does not list A10G separately), CPU $0.0000131/core/s, memory $0.00000222/GiB/s, no minimum time per container | doc modal.com/pricing |

## 3. Failure-mode matrix

Every row lists its evidence. **Offline** = the real code path with the provider stubbed (layer A). **Live** = Oracle, real services, no GPU (layer B). **G#** = live GPU test in §6. "Not injectable live" means the fault can only be produced on the live system by adding a fault switch to production code, which this project does not do; the row is then qualified on the real code offline, and the reason is stated.

### S1–S3 request, job record, dispatch

| ID | Failure mode | Handling now | Status | Code | Evidence |
|---|---|---|---|---|---|
| F0 | Invalid creative request (e.g. > 1,572,864 px, steps out of range, unknown app) | **fixed 2026-12-12:** one validator (`creative_routing.resolve` over the checked-in form manifests) runs (1) in the API before any job exists → HTTP 400 `invalid_request` + the validator's own message, and (2) in the writer before anything is reserved → typed `RequestRejected` → the job fails at once with `invalid_request`. The catalog is cached by a file fingerprint (was rebuilt per call: 214–413 ms), so the check costs **12.8 ms p50 / 62.8 ms p95** on Oracle (n=50, API sandbox) instead of the 119–167 ms remote check. A broken checked-in manifest stays a server error (503), never the user's fault | ✅ | `invalid_request` | offline `RequestValidationFaults` ×8, `RequestCheckFaults` ×5, `CatalogCacheFaults` ×3; **live**: 2 invalid requests through the real job store + writer → `invalid_request` in 0.25–0.29 s (was `not_confirmed` after ~60 s), 0 render tasks, 0 GPU; both then **deleted** via the normal path. Not live: the HTTP 400 through a signed-in request (no test sign-in exists; sign-ups closed) — the same validator ran live in the API's sandbox |
| F0b | Job whose request the writer never saved (API died mid-submit, writer restart before reserving) | was `not_confirmed` and **could not be deleted** (`JobConflict`); now, after the same 60 s of checks, a check that finds no record says `not_started`, and a job the user sees as failed can be deleted (the writer still refuses anything it cannot prove finished; a missing record for a saved run is never treated as deleted) | ✅ | `not_started` | offline `test_not_started_job_can_be_deleted`, `test_delete_still_refused_while_the_server_is_checking`, `test_writer_record_with_runs_is_never_tombstoned_locally`, F3 tests updated; live F3 path ran in run 2 |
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
| F8 | Modal spawn fails | claimed slot handed to the queue, any waiting GPU told to stop, a half-made call cancelled; the run is still recorded and the dispatcher renders it once | 🟡 | queue decides | offline `test_F8_spawn_fails…`, `test_F8_call_made_but_claim_lost…`. **Not live:** G6 (Modal blocked) was not run: the $1.00 cap was at risk ($0.86 billed + ~$0.05 + billing lag) **Run 2 (G6, [run 2](evidence-fmea-gpu-qualification-2.json)):** Modal blocked for 86 s for the writer user: the first Modal call failed with `ConnectionError` after ~60 s (the client's own retry); nothing was reserved, the job took the queue path once Modal answered and succeeded; no duplicate, nothing stuck. The exact F8 branch (spawn fails *after* the reservation) was not hit and stays offline-tested. **Final pass:** publish gate (no GPU before the request is published) + end-to-end offline test (§6c). |
| F9 | Prompt server unreachable | the code travels from the client through the child protocol to `render_fail`; unpublished images aborted + GPU calls cancelled | ✅ | `prompt_unavailable`, `prompt_timeout` | offline Node + Python; **live G5**: prep stopped → `prompt_unavailable` in 8.6 s, GPU never accepted (abort first), task settled. Residual: a container still started after the cancel (X6) |
| F10 | Gemini error | the prompt server maps the VGL diagnostic to a code | ✅ | 429 `prompt_busy`; 5xx/504/network `prompt_unavailable`; 400 `prompt_rejected`; bad key/403/404 `prompt_setup`; else `prompt_failed` | offline mapping; **live on the prompt host 9/9**: the real SDK chain against a fake endpoint with Google's documented replies (no Gemini call, dummy key). Not covered: Google returning a body that differs from its documentation |
| F11 | Prompt slow | 300 s client backstop kept: measured successful prompts 7.7–24.3 s (n=15, G1) and failure chains ≤ 2.1 s, so 300 s only covers a hung call | ✅ | `prompt_timeout` | offline; **measured** G1. Not a guaranteed maximum: Gemini latency varies; the backstop is 12× the slowest sample |
| F12 | Publish/staging write to R2 fails | `StorageError` → `render_fail`: unpublished requests aborted, run settled with the reason | ✅ | `storage_unavailable` | offline `RenderFailFaults`; **live**: unreachable R2 host classified (run 1) |
| F13 | Request never published, GPU waited | waiter note `not_published`, create-only (the GPU's own reason wins) | ✅ | `not_published` | offline `RecorderFaults`; **live**: create-only note on real R2 (run 1) |

### S8–S10 GPU wait, render, deliver

| ID | Failure mode | Handling now | Status | Code | Evidence |
|---|---|---|---|---|---|
| F14 | No GPU capacity / never starts | `accepted.json` first thing; stages on the task row; **start limit now on: fibo-2 120 s** | ✅ | `gpu_unavailable` | offline `WaiterFaults` ×5; **measured** acceptance (G1): warm 0.26–4.6 s (n=17), snapshot restore 0.5–8.7 s (n=6), slow restore 25.1/25.5 s, fresh boot + snapshot creation 47.1 s (56.7 s from spawn); limit = 2 × 56.7 rounded up. **Live G4**: limit fired at 121.06 s → `gpu_unavailable`, call cancelled. Caveat: n=2 creation boots; capacity shortage itself not producible. **Kandinsky / BiRefNet: 120 s (derived, not measured):** same image and boot path, smaller model loads (Kandinsky ImageSR 8.1 GB, BiRefNet < 1 GB vs FIBO ~16 GB staged), so FIBO's measured bound is conservative; `start_limit` is not a container parameter, so no new snapshot. Before: no start limit, a GPU that never started was waited for up to 2,200 s **Run 2 ([run 2](evidence-fmea-gpu-qualification-2.json)) — each pool from its own evidence (the 120 s above was copied from FIBO and was wrong):** Kandinsky acceptance 20–29 s (n=4 cold) → **60 s**; BiRefNet fresh boots **23.2 s and 127.9 s** (same image) → the 120 s limit failed a healthy slow boot as `gpu_unavailable` live → **280 s** (2 × ~135 s). No snapshot restore was used in run 2 (every cold start logged *Creating GPU memory snapshot*). |
| F15 | Container fails to start | crash loop = no `accepted.json` ⇒ same as F14 (cannot be told apart, so one code); explicit call results map by type | 🟡 | `gpu_unavailable` | **live G4** (ephemeral GPU copy, `@enter` failing, 5 boots in 176 s): detected at the start limit, job failed with the code, nothing rendered. Not covered: failure on the **snapshot restore** path (ephemeral apps have no snapshots; producing it needs a fault switch in production). Boots after the cancel: X6 **Crash-loop containment (2026-12-12, probe [x6](evidence-fmea-x6-probe.json) + run 2):** a crash-looping call boots ~12 times in ~80 s, then Modal stops booting but the call stays *pending* forever; a cancel (default or terminate) does not change that. So containment stops **new** calls: per-pool breaker (2 failed starts in a row → new renders fail at once `gpu_paused` for 10 min, one trial start per pause, owner email until a start succeeds). Queue path now also has the start limit (`_start_check`, stop marker first). Offline `CrashLoopContainment` ×9; live (no GPU): paused job failed in 0.91 s, 0 runs, alert raised; real start failure counted. **Final pass:** half-open single trial (§6c 4). |
| F16 | GPU crash mid-render; Modal re-runs it | atomic claim: the re-run loses `started.json` (412), reports `gpu_stopped`, never calls ComfyUI | ✅ | `gpu_stopped` | offline real `_render`; **live** claim race on R2 (run 1); **live G3**: container stopped mid-render → job `gpu_stopped` at 89 s; Modal re-ran the input in a new container, which attached and never sent a prompt; 1 `started.json`, 0 images |
| F16b | Worker crashes after claiming: could the job stay stuck? | no. Re-run ⇒ returns at once; no re-run ⇒ Modal ends the call (`RemoteError` → `gpu_stopped`); waiter and writer also gone ⇒ boot recovery releases it, the dispatcher's poll gets the same result and settles it; call hung ⇒ bounded by the function timeout (`timed_out`); meanwhile the P2 alert fires after 900 s | ✅ | `gpu_stopped`, `timed_out` | offline `ClaimCrashFaults` ×4; **live G3**: task settled `interrupted`, both containers gone |
| F17 | ComfyUI node error / out of memory | OOM type → `gpu_out_of_memory`; else `render_error` + node type; `/prompt` 400 → node from `node_errors` | 🟡 | `render_error`, `gpu_out_of_memory` | **live G2a**: invalid KSampler value → `render_error` in 9.4 s, nothing rendered. The node name was missing only because the G2a harness read the GPU's raw result, not the job. The job chain is tested link by link offline: worker → `failure.json` (`test_fault_injection` node errors), recorder (`test_render_record`), Node history → `class_type` + message (`media-history.test.ts`), API message (`test_async_jobs`). Live end to end needs one GPU render (≈ $0.02). OOM: offline only (cannot be produced safely) **Run 2:** no live end-to-end node error: the cheap trigger found (image with scrambled pixels and valid checksums passed `verify()` and reached the GPU) is now refused at submit (F0, live 0.66 s); budget exhausted before another trigger. Stays offline link-by-link + G2a. **Final pass:** whole chain offline across Python and TypeScript (§6c 6b). |
| F18 | Render over pool limit | `/interrupt` + `timed_out` | ✅ | `timed_out` | **live G2b**: pool limit 30 s → ComfyUI interrupted at 30.0 s (worker log), job `timed_out` with the fixed message, recorded 2 s later. **Limit now fibo-2 80 s** = 2 × 36.4 s, the heaviest request the app allows (Full, 8 steps = max, 1248² = 99 % of the pixel cap, first render on the container incl. model load). Was 60 s (1.6×) **Run 2 live:** Kandinsky's 30 s limit cut the *first* heavy render on a fresh container (model loads on first render: 45.9 s cold vs 1.8–2.8 s warm) → `timed_out`; limit now **115 s** (2.5 × 45.9 s). BiRefNet slowest 5.7 s → 30 s (schema minimum). |
| F19 | No output files | `no_output` | ✅ offline | `no_output` | offline `test_render_worker`. Not producible live: a graph with no save node is rejected by ComfyUI at `/prompt` (400 → F17), so this stays a defensive check |
| F20 | R2 fails on the GPU | `StorageError` → failed `storage_unavailable`; acceptance-marker failure → `storage_unavailable` without waiting | 🟡 | `storage_unavailable` | offline `WorkerFaults` ×5 (same `Signer` class verified against real R2 errors live on Oracle). **Not live:** G7 (wrong R2 secret on a GPU copy) not run: spend cap **Run 2:** G7 not run (budget used up). **Final pass:** G7 live on CPU with the real worker + bucket; dropped reason fixed (§6c 6a). |
| F21 | Duplicate execution of one task | prevented: one atomic claim per task before any GPU work; waiter notes create-only | ✅ | — | offline 16-thread race + real `_render`; **live**: 16 racing writers on R2 → 1 × 200, 15 × 412 (run 1) |
| F22 | Waiter/dispatcher cannot reach Modal | transport errors keep waiting; R2 manifest still decides | 🟡 | — | offline. **Not live:** G6 not run (spend cap) **Run 2 (G6):** Modal unreachable → `ConnectionError` after ~60 s, fallback path, then success; see F8. |
| F23 | Modal hard timeout | `FunctionTimeoutError` → `timed_out` in waiter and dispatcher | ✅ | `timed_out` | **probe** on real Modal (CPU): the exception class Modal raises; offline mapping. Applicability to the GPU setup checked: timeout/retry semantics are the same kind, but the probe had no snapshots or restore; the production render limit is self-enforced (verified live, G2b), so the 2,100 s Modal timeout is only a backstop |

### S11–S12 record, return

| ID | Failure mode | Handling now | Status | Code | Evidence |
|---|---|---|---|---|---|
| F24 | Recording fails 3× | task released to the dispatcher at once, recorded next pass from evidence | ✅ | — | offline `OwnershipFaults`, `TransitionFaults`; **live** Postgres SQL (run 1). Failure itself not injectable live |
| F25 | Image saved, history write fails (partial write) | task stays `rendered`, recorded next pass; recording is idempotent (existing ack returns the final run); a settled task never changes | ✅ | — | offline `test_record_fails_midway…`, `test_crash_after_rendered…`, `test_settle_after_record_is_idempotent`, `test_render_record`. Not injectable live |
| F26 | R2 temporary objects left behind | daily reconciler deletes render objects of settled/canceled tasks; also every listed object no manifest names; objects of live tasks and of tasks with no row are never deleted; a listing or database error deletes nothing | ✅ | — | offline `CleanupSafety` ×4; **live deletion** run 2; **live after GPU tests**: 5 tasks closed without recording (4 batch, 1 G5) had 10 objects; the production reconciler cleaned 5/5, 0 active, 0 unowned, 0 failed → bucket `staged/` 0, `renders/` 0 |
| F27 | render_tasks stuck | P2 alert after 900 s (stuck) or at once (uncertain) | ✅ | — | **live** run 2; **live, unplanned (F11b)**: the real batch failure raised "4 GPU render(s) waiting or running for over 15 min" by email on its own |
| F28 | Writer journal write fails (e.g. disk full) | **new:** the finished reply is kept in memory and returned to the poll (was: the call stayed "pending" until the 600 s window); a restart loses it, and then the job's check reads history (`app_get`), which stays authoritative | ✅ | — | offline `JournalFaults` (reply delivered, never re-run), `test_oracle_host` (lost at restart, not re-run); **live**: the check path ran against the real writer (F3, run 2). A failing journal write is not injectable live without filling the disk |
| F11b | **New (G1), fixed:** every multi-image batch failed silently since the Oracle move: `batch_canceled` read history through `LocalVolume.read_file`, which did not exist; `queue_batch` swallowed the error, children were skipped, the GPU idled 300 s and the dispatcher retried recording run-less tasks ~60/min | `LocalVolume.read_file`/`batch_upload` (create-only, never overwrites); `queue_batch` logs `batch_prepare_failed`; `_direct_start` raises when children were skipped, so the direct path aborts and closes the tasks at once | ✅ | the step's reason | offline `LocalVolumeFaults` ×5, `test_F11b…`, `DirectStartBatchFaults` ×2; **live** batch of 4 after the fix: 4/4 images in 92.3 s on one GPU |
| — | Unknown outcome (nobody observed why) | recorder says `not_confirmed`, never guesses | ✅ | `not_confirmed` | offline `RecorderFaults`, `test_render_record` |

### Cross-cutting

| ID | Failure mode | Status | Handling and evidence |
|---|---|---|---|
| X1 | No correlation ID across logs | ✅ | every render-lifecycle log line is one JSON event with the task ID (`render_worker.log_event`, `history_app._log`); offline `CorrelationFaults` also fails the build if a free-text line returns to the render paths. Library-index lines (not render) stay plain |
| X2 | Error reason not kept where it happened | ✅ | `render_tasks.stage/stage_at/error`; offline `X2` |
| X3 | Disk full on Oracle | ✅ | alert below 12 GiB (48 writer threads × 256 MiB, from code limits); offline; live "all clear" |
| X4 | Clock skew between hosts | ✅ | every stored age is written and compared on the API host's clock; **live**: both hosts "System clock synchronized: yes" (run 2). Modal timestamps are never compared with Oracle ones |
| X5 | GPU progressing forever inside ComfyUI | ✅ | pool render limit (F18): **live G2b** |
| X6 | Container starts or keeps booting after `cancel()` | ✅ | **measured** G5/G4 (GPU) and the CPU probe ([evidence](evidence-fmea-x6-probe.json)): a default cancel leaves the container up; a cancel right after spawn still starts the input (~18 s later); `terminate_containers=True` removes it in ≤ 9 s; a graceful stop lets the running input finish (17.2 s) and stops an idle one in 4.4 s. **Containment (2026-12-12):** cancel terminates for 1-slot pools; `render_gpu_watch_every` (writer, 60 s) lists `renderlab-render` containers, and with no open task stops gracefully only a container unexplained on two passes (past keep-warm + start + 60 s, or started after the last activity); never the app, never another app; unknown Modal output is an error, not "0 containers". Report file + alert (stale, error, each stop). No render follows (abort marker; atomic claim). Offline `GpuWatchFaults` ×14; live: report fresh, 0 containers, 0 stops. **Not live:** a real stop (needs a stray GPU); crash-loop end after cancel (probe F inconclusive) **Live stop seen ([run 2](evidence-fmea-gpu-qualification-2.json)):** a GPU started with no task was listed at 2.9 s, stopped by the watchdog at 112.9 s (`started_after_last_render`), gone at 133.7 s. **Lost signal found:** no email, because the report is rewritten every 60 s and the alert job reads it every 2 min; fixed (stops kept 24 h, one email per container), offline test + live dry run. Crash loops: see F15 (breaker). |
| X7 | Alerts never reach the owner | ✅ | **live**: event, problem and all-clear emails each Resend `delivered` and found in the owner's Gmail inbox (2026-12-11 and run 2). Not covered: Resend itself down (the alert retries next run because state is only saved after a successful send) |

## 4. Fault-injection status

| Layer | What ran | Result |
|---|---|---|
| A. Offline | fault injection 59 + job store 19 + Node 4; full CI gate | all pass (gate 577 Python; Node 30) |
| B. Live Oracle, no GPU | run 1: claim race, notes, listing, SQL, error classes, writer restart. Run 2: API killed mid-submit (F3), live orphan deletion (F26), alert delivery (F27, X7), sign-in refusal (F1), clock sync (X4). Prompt host: Gemini error mapping (F10) | 10/10, 8/8, 9/9 |
| C. Live GPU (A10G) | G1 cold ×8, batch ×4, warm ×3, heavy; G2a node error; G2b render limit; G3 container stopped; G4 start failure (ephemeral GPU copy); G5 prep down. G6, G7 not run (spend cap) | all expected outcomes except 2 new findings (F0, X6) and 1 real defect found and fixed (F11b); $0.86 billed |

**Test data:** every row and object the live runs created is exported in the evidence files and deleted (4 `render_tasks` rows incl. the 2 from run 1, 1 job + 2 attempts, all R2 test objects). `render_tasks` is empty again.

**Real gaps found and fixed in this pass:** F3 (job nobody polls stayed `queued` forever), F7 (reservation saved before an error waited ~11 min, then a vague failure), F26 (outputs uploaded before a crash were never deleted), F28 (journal write failure left the call "pending").

**Real defect found by the GPU tests:** F11b (every batch failed silently on Oracle), fixed and verified live.

**GPU test data:** 23 `render_tasks`, 35 attempts and 17 jobs of the test owner exported to the evidence file and deleted; 0 open tasks; R2 temp objects 0; history keeps 37 media-free deletion records by design (action keys are never reused). Modal: `renderlab-render` deployed with 0 tasks, the ephemeral app stopped, 0 containers.

**Open:** see §7.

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

## 6. Live GPU qualification (run 2026-12-12, owner-approved, cap $1.00)

Production app `renderlab-render` on A10G, real Oracle API + writer + Postgres + R2, a test owner nobody signs in as. G4 used an ephemeral GPU copy of the worker (`renderlab-fmea-gpu`), stopped by its exact app ID. Full data: [evidence-fmea-gpu-qualification.json](evidence-fmea-gpu-qualification.json).

| # | Test | FMEA | Result | Status |
|---|---|---|---|---|
| G1 | 8 cold singles, batch of 4, 3 warm, 1 heaviest allowed | F11, F14, happy path | 8/8 cold 33–67 s end to end; warm 35–52 s; batch 4/4 in 92 s **after fixing F11b**; heavy render 36.4 s; 2 invalid requests exposed F0 | ✅ + F11b fixed, F0 open |
| G2a | invalid node value | F17 | `render_error` in 9.4 s, nothing rendered | 🟡 node name not seen in result |
| G2b | render limit 30 s | F18, X5 | interrupted at 30.0 s, `timed_out`, recorded 2 s later | ✅ |
| G3 | container stopped mid-render | F16, F16b | `gpu_stopped` at 89 s; Modal's re-run lost the claim, sent no prompt; no duplicate | ✅ |
| G4 | `@enter` fails (ephemeral GPU copy) | F15, F14 limit | start limit fired at 121 s → `gpu_unavailable`, call cancelled; boots continued after the cancel | ✅ detection / 🔴 X6 |
| G5 | prompt server stopped | F9, X6 | `prompt_unavailable` in 8.6 s, GPU never accepted; a container started ~25 s after the cancel | ✅ / 🔴 X6 |
| G6 | Modal API blocked | F8, F22 | **not run**: $0.86 billed + ~$0.05 per test + billing lag put the $1.00 cap at risk | 🟡 offline only |
| G7 | wrong R2 secret on a GPU copy | F20 | **not run**: same reason | 🟡 offline only |

**Thresholds set from measurement** (`render_pools`, fibo-2; the others unchanged, not measured):

| Setting | Before | After | Basis | Caveat |
|---|---|---|---|---|
| `start_limit_seconds` | off | **120** | 2 × 56.7 s, the slowest spawn → acceptance seen (fresh boot + snapshot creation) | n=2 creation boots, n=8 restores. Not a guaranteed maximum: a slower Modal start fails the job `gpu_unavailable` (never re-run; the user can press Generate again). Every render logs `gpu_accepted` seconds, so the limit can be re-derived from production data |
| `render_limit_seconds` | 60 | **80** | 2 × 36.4 s, the heaviest request the app allows (8 steps, 99 % of the pixel cap, first render on the container) | n=1 heavy sample; Lite 4-step renders take 15.5–18 s (n=20) |
| `keep_warm_seconds` | 300 | 300 | unchanged | — |

**CPU-probe applicability (owner question):** only partly applicable. The probe's timeout, cancel and retry semantics are Modal behaviour and matched the GPU (G3 re-run, G4 crash loop). It could not show snapshot behaviour (ephemeral apps have none), restore-path failures, or that boots stop after a cancel. That last point did **not** hold on the GPU copy (X6).

**Spend:** $0.86 billed (Modal `billing report`, all resources) of the $1.00 cap; `renderlab-fmea-gpu` $0.06 of that. Plus about 16 Gemini prompts.

## 6b. Live GPU qualification run 2 (2026-12-12, owner cap $0.40)

Same setup. Data: [evidence-fmea-gpu-qualification-2.json](evidence-fmea-gpu-qualification-2.json). Before any spend: bounded record retry, fail-closed "no run" check, writer tombstone on delete, watchdog pre-warm race, crash-loop breaker (all offline-tested and deployed).

| # | Test | FMEA | Result | Status |
|---|---|---|---|---|
| K | Kandinsky cold ×4, warm ×4, heaviest (1024² ×4) | F14, F18 | start 20–29 s cold, 2–4 s warm; **first heavy render on a fresh GPU 45.9 s** (warm 1.8–2.8 s) → the old 30 s limit cut it (`timed_out`) | ✅ found + fixed |
| B | BiRefNet cold ×2, warm ×2, heaviest (4096²) | F14 | renders 2.2–5.7 s; fresh boots **23.2 s and 127.9 s** → the old 120 s start limit failed the slow one (`gpu_unavailable`) | ✅ found + fixed |
| W | GPU started with no task | X6 | watchdog stopped it at 112.9 s, gone at 133.7 s; **alert email lost** (report overwritten) → fixed | ✅ found + fixed |
| G6 | Modal API blocked 86 s (writer user only) | F8, F22 | first Modal call `ConnectionError` after ~60 s; fallback path; job succeeded after Modal was back; 2 containers for 1 render (cost) | 🟡 F8 branch not hit |
| P | breaker, no GPU | F15 | paused pool: job failed `gpu_paused` in 0.91 s, 0 runs; alert raised | ✅ |
| C | corrupt image (valid checksums), no GPU | F0 | passed `verify()` before; now `invalid_request` in 0.66 s | ✅ found + fixed |
| G7 | wrong R2 secret on a GPU copy | F20 | **not run**: budget used up | 🟡 offline only |

**Limits now (each pool from its own evidence):**

| Pool | Start limit | Basis | Render limit | Basis |
|---|---|---|---|---|
| fibo-2 | 120 s | 2 × 56.7 s (G1) | 80 s | 2 × 36.4 s (G1) |
| kandinsky-imagesr-2 | **60 s** (was 120) | 2 × 29.3 s, n=4 cold | **115 s** (was 30) | 2.5 × 45.9 s cold first heavy render |
| birefnet | **280 s** (was 120) | 2 × ~135 s (boot 127.9 s + ~7 s spawn) | 30 s | 5.7 s slowest; 30 s is the schema minimum |

**Spend: $0.406 of the $0.40 cap (over by $0.006).** Every container was stopped right after its runs; 0 left. Root cause (corrected in §6c item 5): too much container **time**, not a wrong price.

## 6c. P3 final pass (2026-12-12, no GPU spend)

Owner direction: fix our remaining defects, no paid GPU. Data: [evidence-fmea-p3-final.json](evidence-fmea-p3-final.json).

| # | Item | Finding | Fix / proof | Status |
|---|---|---|---|---|
| 1 | Duplicate GPU on the fallback path | the pre-warm `warm` input and the dispatcher's `render` input both wait for one booting 1-slot container, so Modal starts a 2nd | the dispatcher holds a pool's render while that pool's warm-up still boots (warm call IDs noted **before** the spawn; a lost spawn reply holds 10 s at most; a delayed reply never past the start limit; a Modal error while checking requeues, never "uncertain"). Warm-ups also skip a pool whose breaker is not closed | ✅ offline `WarmHoldFaults` ×10 |
| 1b | F8 hand-over (found while tracing) | a task handed to the queue before its request is published could be started at once; its GPU would find no request (`render_error`) | dispatcher starts a task only once its request is published; unpublished + owner process gone → closed `interrupted`, no GPU | ✅ offline `PublishGateFaults` ×3 + F8 end-to-end |
| 2 | Watchdog alert email | — | synthetic `gpu-stop:` event injected into the real watch file (no GPU) → real timer → Resend **delivered** 14:46:46 UTC. Subject said "GPU render error" → now "stopped 1 idle GPU" | ✅ live |
| 3 | 45-min "no run" window | the window bounds a **live** submit function: GPU wait 300 s + Modal call limit 1,800 s + margin = 2,700 s. Retry 30 s (≥ 7× the slowest measured recording, 3.8 s) doubling to 900 s (the F27 stuck-task alert) | state-aware: runs are created only inside the task's own writer process, so a task with no owner (queue task, released) or a dead owner closes after 2 "no run" answers **30 s** apart; only a live owner waits the 45 min | ✅ offline `RecordRetryFaults` ×10 |
| 4 | Breaker | after the pause **every** waiting render could start (one crash loop each) | half-open: exactly one trial start per lease (start limit + 360 s); trial accepted → closed; failed → paused again at once; never judged → lease ends, next render is the trial. Direct path and warm-ups leave the trial to the dispatcher | ✅ offline 7 new tests (8 concurrent failures, 8 concurrent dispatchers) |
| 5 | Budget overrun | bill 14:00: A10G $0.2794 + memory $0.0723 + CPU $0.0534; each ÷ list price = the same ~1,018 container-s → real rate $1.43/h (assumed $1.49/h was **higher**). Overrun = container time: GPUs idle between tests + 2nd G6 container. Modal bills full hours only (current hour invisible) | [`tools/gpu_budget.py`](../../tools/gpu_budget.py): each test admitted only if its **worst case** fits (containers × (start + render limit + 2× measured stop) × rate); refuses while any container runs; counts unexpected containers; spend = max(bill, own ledger) | ✅ offline ×6 |
| 6a | G7 wrong R2 secret | the GPU's reason was **dropped** (it can write no `failure.json`; recorder ignored the call result) | writer now records the call result's reason on both paths. CPU-only live probe on Oracle: real worker code + real bucket + wrong secret → 403 → `storage_unavailable` (queue and direct), 0 objects left | ✅ live CPU + offline chain |
| 6b | F17 node name end to end | — | real worker → ComfyUI 400 stand-in on 127.0.0.1 → real recorder → pinned request → TypeScript API message "failed at step KSampler" | ✅ offline cross-language |
| 6c | F8 | — | end-to-end offline (spawn fails → queued → not started until published → exactly one start) | ✅ offline |

**Start failure, no automatic retry (owner question, verified by test, no GPU):** `StartFailureClaims` ×6 + TypeScript job test. (1) The real Generate path with a GPU that never accepts: `gpu_unavailable` at the 120 s start limit, failure note in R2, real recorder request, task settled; the history writer makes it a final failed job with the fixed message (fixture shared by both languages). (2) Through 5 breaker cooldowns × 3 dispatcher passes, no failed task is started again; clicking again with the same request starts no GPU (idempotent job). (3) Only `queued` tasks start; no finished or uncertain task can return to the queue. (4) With nothing waiting, no GPU starts in any breaker state (6 cycles; no trial taken); a source inventory pins the only 3 GPU start points, all reached from a user request or a queued render.

**Still unverified on a real GPU:** the warm-up hold and half-open trial with real Modal timing; G7 on a GPU container (same code, run on CPU); F17 with real ComfyUI to the job view (both halves proven separately); F8's spawn failure after reservation (Modal cannot be made to fail exactly there).

## 6d. Modal platform audit follow-up (2026-12-12, no paid resources)

[Audit](MODAL-PLATFORM-AUDIT.md#round-2-owner-decisions-2026-12-12).

**Built and tested offline, not deployed.** The render app and the writer must be deployed together at P7.
- **R2:** the per-image limit is passed with each call. It is no longer a pool or snapshot parameter.
- **R3:** every GPU start is labelled `fresh`, `snapshot_created`, `restored` or `unknown`, from Modal's own restore mechanics.
- **R4:** Modal's per-pool counts are logged at every start-limit event and in the watchdog report. They are kept apart from the guess drawn from them.

**New defect M13** ✅ (confirmed from SDK source; not live):
- On the 2-slot BiRefNet pool, any Modal cancel of an input already inside the container makes the SDK send SIGINT to the whole container.
- The other render is then re-scheduled, loses its claim and fails as `gpu_stopped`.
- Proposed fix A: no Modal cancel on multi-slot pools; the abort/stop markers stop the input. Waiting for the owner's decision.

**§2 correction:** Modal reports queued vs running **per pool** via `get_current_stats()`. It cannot do so per call.

**CPU probe (2026-12-12, ≤ $0.006 of the $0.05 cap)** ([results](MODAL-PLATFORM-AUDIT.md#probe-results-2026-12-12-cpu-only), [evidence](evidence-modal-audit-probe.json)):
- (1) Passing `startup_timeout` **restarts** the start in a loop (11 starts in 115 s, then back-off). The call stays PENDING. A cancel stopped further starts.
- (2) Pool counts are confirmed **per parameterized pool**. They lag a cancel by ≥ 45 s.
- (3) M13 is **confirmed live**: a cancel on a shared sync container restarted the other input from scratch in a new container. An async method spared it.

## 7. Final engineering review of the render lifecycle (2026-12-12)

Walk-through S1 → S12 with the GPU evidence. Each stage has a durable record, a named failure code and an owner that settles it. Restart, crash, lost reply and lost GPU are recovered without any re-run. Duplicate execution is prevented by one atomic claim, proven live twice (16-writer race; G3 re-run). Clean-up worked end to end after real failures (F26 live).

**P3 closeout review (after run 2):** every row in §3 has a detection mechanism, a named code and evidence. Fixed this pass, each verified (offline fault injection + live where stated): unbounded record retry (bounded backoff 30 → 900 s, closes only after two "no run" answers and 45 min), "no record" proven to mean "never started" (writer tombstone on delete; unreadable history fails closed), pre-warm race in the watchdog, crash-loop breaker, queue-path start limit, 2 wrong derived limits, lost watchdog alert, corrupt images reaching the GPU, and one regression of my own (queue-path abort check) caught by test before it was triggered.

**Residual risks for the owner's acceptance:**

| Residual | Kind | Impact | Mitigation in place |
|---|---|---|---|
| Fresh GPU boots vary widely (23 → 128 s, same image) and snapshots were not used on any cold start today | 🟦 provider (Modal) | a boot slower than ever measured fails as `gpu_unavailable`; 2 in a row pause the pool 10 min | limits are 2 × slowest seen; every start logs `gpu_accepted` seconds so limits can be re-derived; breaker emails the owner |
| Kandinsky start limit 60 s from n=4; the 128 s boot tail was seen on BiRefNet (same boot path) | 🟨 our choice, per "own evidence" rule | a tail boot on Kandinsky would fail one job | raise to 280 s if you prefer fewer false failures over faster detection |
| Crash-looping call stays *pending* forever after Modal stops booting it | 🟦 provider | none for the user (start limit fails the job); the call object lingers | start limit + cancel; breaker stops new calls |
| No pause-to-zero for a pool (`max_containers` must be ≥ 1); the only full stop is stopping the app | 🟦 provider | a broken image can still cost ≤ one trial start per 10 min (~$0.05) | breaker; owner email; stopping production stays a manual owner decision |
| G7 and F8 not run on a GPU | 🟨 not GPU-verified | G7 ran live on CPU with the real worker code and bucket; F8 offline end to end | 2 defects found and fixed on the way (§6c 1b, 6a) |
| F17 not run end to end on a GPU | 🟨 not GPU-verified | GPU half live (G2a); job half offline, joined by one pinned fixture | cross-language test fails if either half changes |
| Fallback 2-container fix, half-open trial: no live GPU run | 🟨 not GPU-verified | relies on Modal reporting a finished `warm` call; an unknown Modal state lets the render start (at worst the old cost: 1 extra boot) | offline ×17; bounded by the start limit |
| Cancel on a 2-slot GPU stops the other render there (M13) | ✅ eliminated in source by the single-path design (one render per container; [§9](#9-single-path-reassessment-2026-12-12)) | none once deployed | live check at P7 (g) |
| Qualification spend | 🟨 process | a run could still go over if the guard is not used | [`gpu_budget.py`](../../tools/gpu_budget.py) required for any future paid run |
| Restore-path start failure, Google bodies unlike its docs, GPU out of memory | ❔ cannot be produced | classified as start failure / `prompt_failed` / offline-only OOM | none possible without a real event |

**Owner decisions on this table (2026-12-12):** variable GPU start times accepted; Kandinsky start limit stays 60 s; live GPU verification of the 🟨 rows deferred to P7 with these acceptance criteria and procedures preserved; breaker unchanged. Container restarts and delayed container stop after cancel: acceptance on hold pending the [Modal platform audit](MODAL-PLATFORM-AUDIT.md) (which also corrects §2: Modal does report queued vs running per pool via `get_current_stats()`, just not per call).

## 8. Time limits vs. when the user sees the failure (2026-12-12)

The owner asked why a job's failure time differs from the limit that caused it. Answer from the measured G-test timelines: each limit counts only its own step. The time before that step (prompt, GPU start) is added on top, plus a short detection delay.

| Failure | Limit and where it counts from | Measured timeline (job created → failed) | Detection delay after the event |
|---|---|---|---|
| `timed_out` (G2b) | render limit, from the GPU's `started.json` | 57.3 s to GPU acceptance (fresh boot + snapshot creation, caused by the limit change) + 0.7 s + **30.0 s** limit + 3.8 s = **91.8 s** | 3.8 s (interrupt → record) |
| `gpu_stopped` (G3) | none: Modal reports it | 44.8 s to acceptance + 1.8 s + ~19 s rendering until the kill + **~24 s** = **89.3 s** | ~24 s: Modal re-queued the input ~19 s after the kill; the re-run lost the claim and reported in ~5 s |
| `gpu_unavailable` (G4) | start limit, from "request ready" (after the prompt) | **121.06 s** limit check (1 s poll) | ≤ 1.3 s |
| `prompt_unavailable` (G5) | none: the prompt client's connection fails | **8.6 s** | — |
| `invalid_request` (F0) | none: checked before anything is saved | **0.25–0.29 s** (was ~60 s as `not_confirmed`) | — |

**Worst case for one image, by construction:** prompt (≤ 24.3 s measured; 300 s backstop) + start limit (120 s) + render limit (80 s FIBO) + ~4 s report ≈ **3.8 min** when every step runs to its limit. The Modal function timeout (`RENDER_TIMEOUT` + 300 s) and the waiter's 2,200 s wait are **backstops only**: they apply only if the self-enforced limits fail, which no test produced.

**Not bounded by our limits:** `gpu_stopped` depends on Modal re-queuing a crashed input (~19 s, n=1). If Modal did not re-queue it, the call ends with `RemoteError` → also `gpu_stopped`. The time Modal takes for that is not measured.

## 9. Single-path reassessment (2026-12-12)

**Scope:** the five owner-approved changes in [SINGLE-PATH-RENDER-DESIGN.md](SINGLE-PATH-RENDER-DESIGN.md). Built and verified **offline only**. Not deployed; no paid resources used. Live checks are at P7.

**Offline evidence:** `test_fault_injection` 136 tests, `test_render_queue` 24, `test_render_stage` 19, `test_render_worker` 18; full gate (`tools/check_regressions.py`) passes.

### 9a. Failure modes eliminated

| Was | Why it no longer exists | Proof |
|---|---|---|
| **M13** cancel on a 2-slot GPU stops the other render | One render per container for every model; every cancel terminates only its own container | `test_cancel_always_terminates_the_container`, `test_one_render_per_container_and_no_slots`; live at P7 (g) |
| F8 hand-over race (spawn fails → queue → dispatcher must wait for publication) | No hand-over: the job fails `gpu_unavailable` with its reason, never re-run | `test_F8_spawn_fails_job_fails_gpu_unavailable_never_handed_on_or_retried` |
| Fallback warm-up starting a 2nd GPU (G6 "2 containers") | No warm-up call; the real job's GPU starts early | removed; AST inventory: exactly 1 GPU call site |
| Watchdog stopping a pre-warmed GPU before its task row | Task row committed before every GPU call | `test_container_of_a_new_task_is_protected_from_its_first_sighting` |
| Dispatcher races: stale `dispatching`, `uncertain` hold, publish gate requeue loop | No dispatcher; the reconciler never starts a GPU | `test_claim4_exactly_one_gpu_start_site…`, `test_claim4_no_new_action_no_gpu…` |
| Budget starvation / unfair order across pools and users | Budget and fair order removed (owner decisions 4–5) | `test_no_capacity_check_modal_schedules_the_gpus`, `test_more_renders_than_gpus_are_all_submitted…` |
| Queue-path `stop` marker vs `abort` marker confusion | One marker (`abort`) | `test_abort_is_the_only_stop_marker` |
| User cancel of a queued render racing the dispatcher | Nothing waits in our queue | `test_canceled_is_not_a_render_outcome_any_more` |

### 9b. Failure modes that remain (unchanged handling)

F0–F7, F9–F21, F23, F25–F28, X1–X7 keep their rows in §3. Changed wording only:
- **F8** now means: spawn fails after the reservation → `gpu_unavailable`, tasks closed, abort marker written, never retried.
- **F22, F24, F16b:** "dispatcher" is now the **reconciler** (`render_reconcile`, every minute); it records from call results and R2 evidence and never spawns.
- **F14/F15:** the reconciler's start limit uses the abort marker (was `stop`).
- **F17/F20:** a render exception is `render_error` only when ComfyUI is still healthy; otherwise `renderer_stopped` (9c N5).

### 9c. New or changed risks

| ID | Risk | Detection and handling | Status |
|---|---|---|---|
| N1 | A busy pool's wait in Modal's queue looks like a stuck start (both PENDING, probe E1) → healthy jobs failed `gpu_unavailable` | Start-limit clock runs only while the pool has a free GPU by our own evidence (`pool_full`: distinct accepted, unsettled GPU calls ≥ `max_gpus`). Unknown pool state (database error) keeps the clock running (old behaviour) and logs `pool_full_unknown`. Submit path and reconciler | 🟡 offline `PoolFullStartLimit` ×3, `test_N1_…`, `test_pool_full_counts_…`; live P7 (d) |
| N2 | No cross-pool cap: up to Σ `max_gpus` GPUs at once | Modal per-pool `max_containers` = `max_gpus` (tested option set); $30 workspace limit. **Not verified:** what Modal does when the $30 is reached (it covers promotional credits only, [audit R5](MODAL-PLATFORM-AUDIT.md)) | 🟡 config; ❔ limit behaviour |
| N3 | Modal's order inside a pool is undocumented | Accepted (owner decision 5); wait times logged (`waited_for_pool`) | ❔ |
| N4 | More containers for parallel BiRefNet work (1 per render) | Accepted (decision 1); keep-warm tail per container | ❔ cost at P7 (c) |
| N5 | ComfyUI dies inside a running container | Checked before each image and after any render exception: process exited or port refused → `renderer_stopped`, `stop_fetching_inputs()` once, later images in the call fail at once; a slow answer is **not** proof. A ComfyUI that hangs but still listens is bounded by the render limit (`timed_out`) | 🟡 offline `ComfyHealthTests` ×4, `test_comfy_that_stopped_mid_render…`; live P7 (i) |
| N6 | **Found in this review:** writer restarts between commit and claim while storage is down → boot reconciliation cannot tell if the request was published → task released in `dispatching` with no call ID, never recorded (would have stayed stuck; the F27 alert would fire) | Reconciler now also takes unowned `dispatching` tasks, waits `DIRECT_OWNED_SECONDS` (2,700 s > GPU wait 300 s + render limit 1,800 s) so any GPU has stopped, then records `lost` (the R2 manifest decides succeeded/interrupted). Never polls or starts a call | ✅ offline `test_stale_dispatching_task_is_judged_…`; not injectable live |
| N7 | Reservation raises with nothing saved: there is no other path any more | The error is raised to the job (failed with its reason); never re-run | ✅ offline `test_F7_reserve_raises_before_saving_raises_and_starts_nothing` |

### 9d. R1, R6, R7 against the new design

**Final owner decisions (2026-12-13):** R1 not configured (keep our safeguards) · R6 accepted (Modal restarts + our duplicate protection) · R7 = **O1, implemented offline** ([§10](#10-cancellation-o1-and-n1-review-2026-12-13)).

| Item | Before | Now | Finding |
|---|---|---|---|
| **R1** native `startup_timeout` | Recommended "don't add" (it restarts the start in a loop, probe E1) | Unchanged reasoning. N1 makes our start limit *later* while a pool is full, but a busy pool's queued input is not starting at all, so `startup_timeout` would not apply to it either | **Still don't add.** No change needed |
| **R6** container restarts | Accept O1 (the restart loses the atomic claim, ends `gpu_stopped`) + O2 | Same mechanics; one render per container means a crash restarts exactly one input, never a sibling | **Accept O1 + O2.** Simpler: no sibling case left |
| **R7** cancellation | M13 defect; option A proposed | M13 gone. Every system cancel writes the abort marker first, then `cancel(terminate_containers=True)`; only its own container stops. User cancel of a *started* render is still not offered (`cancel_render` says "already started; it will finish") | **Accept as is.** A user cancel of started renders is a separate feature (Perceived Performance programme) |

## 10. Cancellation (O1) and N1 review (2026-12-13)

**Scope:** owner-approved R7 / O1 ([study](RENDER-CANCELLATION-STUDY.md)) and the owner's N1 question. Built and verified **offline only**: no GPU, no Modal run, nothing deployed. Live checks (j)–(q) are in the [P7 list](SINGLE-PATH-RENDER-DESIGN.md#p7-qualification).

**Offline evidence:** new `test_render_cancel.py` (34 tests; real worker code against a ComfyUI stand-in that follows ComfyUI's source at `dea870e`); `test_fault_injection` 138, `test_render_queue` 27, `test_job_management` 11 (+1); full gate 609 model-infra tests pass; registry Node tests 33/33.

### 10a. How a cancel flows

| Stage when the user cancels | What happens | Result | Proof |
|---|---|---|---|
| Before the task row exists (reserving) | User stop marker written; the GPU sees it before the request | `canceled`, nothing drawn | `test_cancel_before_the_task_row_exists_…` |
| GPU not started yet (Modal queue) | Marker; if no GPU holds the call and every image in it is canceled, the Modal call is cancelled too | `canceled`; Modal queue freed | `test_cancel_writes_the_user_marker_and_cancels_an_unused_single_call` |
| GPU waiting for the request | `_published` sees the user marker | `canceled` | `test_cancel_before_the_gpu_takes_the_image_…` |
| Request arrived, ComfyUI not started | Checked just before `/prompt` | `canceled`, no ComfyUI job | `test_cancel_after_the_request_before_comfy_starts_…` |
| **ComfyUI drawing** | Checked every 1 s → ComfyUI's own targeted job cancel → wait for its confirmation | `canceled`; container stays warm | `test_cancel_during_inference_stops_that_job_natively_…` |
| One image of a batch | Only that image's marker; the batch call is never cancelled | others finish; batch `partial` | `test_one_image_of_a_batch_canceled_…` |
| ComfyUI does not confirm in `STOP_CONFIRM_SECONDS` | ComfyUI process killed (GPU work ends), container retired, fresh ComfyUI for the rest of the call | `canceled`; rest of batch renders | `test_comfy_that_does_not_confirm_…`, `test_after_the_fallback_…` |
| Image finished first | ComfyUI reports completed; the manifest is written | `succeeded`, image kept | `test_cancel_that_lands_as_the_image_finishes_keeps_the_image` |
| Already recorded | Nothing written | "Render already finished" | `test_a_finished_render_cannot_be_canceled` |

**Kandinsky (owner: do not assume the limit):** the limit was real in the custom node (it checks only between images; its pipeline is plain PyTorch, not ComfyUI's layers, and our workflow compiles nothing). It is now lifted without changing the third-party node: `comfy_module_interrupt.py` registers ComfyUI's own interrupt check before **every PyTorch module call**, so the same native cancel stops Kandinsky at its next layer. ✅ logic offline (`ModuleInterruptHook` ×5); ❔ inside real PyTorch/ComfyUI and its overhead: P7 (k), (p).

### 10b. New failure modes and their handling

| ID | Failure mode | Detection | Handling | Status |
|---|---|---|---|---|
| C1 | A system stop marker overwrites a user cancel (cancel then reported as failed) | — | Every system stop write is create-only (`_put_abort`); a user cancel never overwrites a system stop either | ✅ `test_system_stops_are_create_only_…`, `test_a_system_stop_is_never_overwritten` |
| C2 | Cancel races the image's completion | ComfyUI `/history` says completed | Image kept (`succeeded`); a late cancel never deletes an image | ✅ race test |
| C3 | Cancel reaches ComfyUI after the job ended and hits the next job | — | Targeted, atomic job cancel (`interrupt_if_running`); ComfyUI clears its flag at each job start | ✅ source + `test_interrupt_state_never_leaks_…` |
| C4 | ComfyUI cannot be interrupted (node never checks) | No confirmation within `STOP_CONFIRM_SECONDS` | Kill ComfyUI, retire container, fresh ComfyUI for the rest | ✅ offline; ❔ timing P7 (j), (q) |
| C5 | GPU memory not released after a stop | `render_stopped` logs `vram_free` vs `vram_ready` | Logged; reuse rule set from P7 measurements. A later OOM is still `gpu_out_of_memory` | 🟡 detection only until P7 (l) |
| C6 | Marker read fails while rendering (storage blip) | Exception on the 1 s check | Keep rendering; check again next second (a cancel is delayed, never lost) | ✅ `test_unreadable_marker_check_keeps_rendering` |
| C7 | Interrupted job reported as `render_error` | `execution_interrupted` in ComfyUI history | User cancel → `canceled`; render limit → `timed_out` | ✅ |
| C8 | A canceled job shown as failed | Recorder reads the marker body | `canceled` wins over any failure; a finished image wins over cancel | ✅ `RecordCancel` |
| C9b | Cancel lands while the job is still pending inside ComfyUI (no history entry is ever written for it) | ComfyUI `/queue` no longer lists it and history is still empty after a second read | Confirmed stop, no kill | ✅ `test_cancel_of_a_job_still_pending_inside_comfy_…` |
| C9 | Restart after the kill fails | `_launch_comfy` raises | Rest of the call fails `renderer_stopped`; nothing re-run | ✅ |
| C10 | Cancel during publish while storage fails (`stage_run` publish failure) | Saved cancel in Supabase (`render_cancels`), read by `settle_failed` and the recorder | Settles **canceled**, not `storage_unavailable`; the publish-failure stop is create-only and never overwrites the user's marker | ✅ closed by D1 (§11) |
| C11 | A cancel lands in the first second, before the submit function claims the task | The claim reads `render_cancels` under the queue lock | No GPU starts; reservation settles canceled (`render_cancel_reserved`) | ✅ closed by D1 (§11); Modal boot after a pre-start call cancel ❔ P7 (o) |
| B1 (review 2026-12-13) | A canceled/failed image of a batch is reported only when the whole call returns (delivery watches the manifest only) | GPU writes `ended.json` per image; delivery reads it next to the manifest | Image settles at once, batch continues | ✅ closed by D2 (§11) |
| B2 (review 2026-12-13) | The fallback relaunches ComfyUI even when no image is left | `needs_restart` flag | Restart only before the next image that renders | ✅ closed by D3 (§11) |

**Review 2026-12-13 ([closure plan](P3-CLOSURE-PLAN.md#1-c10-and-c11)):** C10 and C11 are our own gaps, not platform limits (one cancel record in the queue database closes both; C10 also needs `stage_run`'s stop write made create-only). One platform unknown is left for P7 (o).

The render limit now uses the same confirmed stop (C4 applies to `timed_out` too): before, it sent `/interrupt` and moved on without knowing whether ComfyUI stopped.

### 10c. N1: can a queued request wait forever? (owner question)

**Before this fix: yes, in two ways** (found by reading the code; confirmed by offline tests that fail on the old code):
1. `pool_full` counted every unsettled accepted row. A row left unsettled (stuck recorder, reconciler down) kept its pool "full" forever, so every start limit behind it stayed paused.
2. At the submit path's 2,200 s backstop the task was recorded as lost, but its Modal call **stayed queued**: it could start later, render and leave an image nobody recorded.

**Now:**
- A row counts as busy only until Modal's own call limit (2,100 s, `GPU_CALL_LIMIT_SECONDS`, tested equal to the render app's timeout) after its GPU accepted it.
- The pause has a last-resort end, `POOL_WAIT_BACKSTOP_SECONDS` = 2,200 s (the existing follow time, beyond the call limit), on both the submit path and the reconciler. Then the start limit decides: abort first, look once more, stop the call, `gpu_unavailable`, never re-run.
- A task a GPU *did* accept is never recorded as lost at the backstop; the reconciler records it when its call ends.
- Residual: Modal's order inside a pool is undocumented (N3). Under continuous load one input could still be starved until the backstop; it then fails with a clear reason.

### 10d. P3 readiness assessment (2026-12-13)

| Area | State | Evidence |
|---|---|---|
| Failure modes F0–F28, X1–X7 | 🟢 each has detection, a code and a test or stated reason | §3–§8 |
| Single path (5 owner changes) | 🟢 built + offline; 🟠 not deployed | §9, full gate |
| Cancellation O1 | 🟢 built + offline; 🟠 not deployed | §10a–b |
| N1 busy-pool wait | 🟢 bounded, offline | §10c |
| Duplicate prevention, no re-runs | 🟢 unchanged claim; cancel never re-runs | `StartFailureClaims`, cancel tests |
| Modal decisions R1/R6/R7 | 🟢 final (R1 off, R6 accepted, R7 = O1) | §9d |
| Live proof | 🟠 waits for P7: deploy + migration + checks (a)–(q) | [P7 list](SINGLE-PATH-RENDER-DESIGN.md#p7-qualification) |
| Unknowns | ❔ $30 limit behaviour (N2), Modal order (N3), stop times and GPU memory after a stop (C4, C5), hook overhead | P7 |
| Owner step | 🟠 sign-in check with the owner's account | HANDOFF |

**Assessment (superseded by §11):** P3's engineering work is complete offline. Nothing left in P3 can be proved without a GPU. P3 can close once P7 runs (a)–(q) and the owner's sign-in check is done. Perceived Performance Engineering remains the next dedicated programme after Reliability Engineering.

## 11. D1–D3 implemented (2026-12-13)

Owner decisions D1–D5 (2026-12-13). **All offline; nothing deployed; $0.** Full gate 644 tests OK (was 610), Node 33/33.

### 11a. D1: Supabase-backed cancellation

State lives in the existing Supabase render queue ([`render-cancel.sql`](../../model-infra/render-cancel.sql), applied at P7 before the deploy). Order: **save → R2 marker → Modal call cancel**. The user sees `cancel.state`: `requested` → `confirmed` | `finished_first` | `not_applied`.

| # | Failure (injected) | Detection | Handling | Test |
|---|---|---|---|---|
| D1-1 | Supabase down when the user cancels | DB error on save | Cancel refused with an error; nothing written to R2; no Modal call | ✅ `test_supabase_down_refuses_the_cancel…` |
| D1-2 | R2 down after the save | `_deliver_cancel` → `pending` | "Stop requested" (saved); reconciler delivers the marker later; Modal call left alone (no proof it is unused) | ✅ `test_r2_down_keeps_the_saved_cancel…` |
| D1-3 | Modal call cancel fails | Exception on `_cancel_call` | Saved cancel stands; GPU stops from the marker | ✅ `test_modal_cancel_failure_never_undoes…` |
| D1-4 | A system stop marker existed first (412) | Create-only PUT refused + body check | Cancel marked `superseded`; the system stop decides the outcome | ✅ `test_a_system_stop_first_supersedes…` |
| D1-5 | R2 loses a marker | Modal-call decision reads Supabase, not R2 | Call still cancelled when every image is canceled | ✅ `test_modal_call_cancelled_from_the_saved_state…` |
| D1-6 | Cancel before the GPU claim (C11) | Claim reads `canceled_tasks` | No spawn; `render_cancel_reserved` | ✅ `test_C11_…` (×2) |
| D1-7 | Storage down + cancel (C10) | `settle_failed` and recorder read Supabase | Settles canceled | ✅ `test_C10_…` (×2), recorder test |
| D1-8 | Cancel status lookup fails | `cancel_state_unknown` log | Treated as not canceled (outcome from the GPU) — never re-runs | ✅ by construction; logged |
| D1-9 | Settled task / other owner | Queue check | `settled` (no-op) / refused | ✅ |
| D1-10 | Requested vs confirmed view | `jobs.cancel` + outcome | `requested`, `confirmed`, `finished_first` | ✅ `test_D1_status_…` (×2) |

**Supabase outage (unchanged limit, disclosed):** the API checks every session in Supabase, so during an outage nothing can be canceled or started. A render already running keeps going and is recorded when the database returns.

### 11b. D2: per-image batch status

The GPU writes `renders/<task>/ended.json` the moment an image ends without an image (canceled, failed, not started); delivery reads it next to the manifest. Best effort: if that write fails (`end_note_skipped`), the image settles when the call returns, as before. Removed by `cleanup`. Tests: `test_D2_…` (×3).

### 11c. D3: restart only when needed

After the kill fallback, `needs_restart` is set; ComfyUI starts again only before the next image that renders (`comfy_restarted` logs its seconds). No restart when the rest is canceled or nothing is left. Tests: `test_D3_…` (×2), updated fallback test.

### 11d. P3 closure assessment

| Area | State |
|---|---|
| Engineering (F0–F28, X1–X7, C1–C11, B1–B2, N1, D1–D3) | 🟢 complete offline, fault-injected |
| Live qualification | 🟠 pending → [P7 acceptance criteria](P7-ACCEPTANCE.md) |
| Unknowns for P7 | ❔ stop times, GPU memory after a stop, hook cost, Modal boot after a pre-start cancel, $30 limit (N2), Modal order (N3) |

**P3 = engineering complete, live qualification pending** (owner D5). Every live requirement is in [P7-ACCEPTANCE](P7-ACCEPTANCE.md).
