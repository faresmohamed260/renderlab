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

**Evidence files:** offline [`test_fault_injection.py`](../../model-infra/test_fault_injection.py) (41 tests), [`test_async_jobs.py`](../../model-infra/test_async_jobs.py) (F4/F6), [`failures.test.ts`](../../workflow-registry/test/failures.test.ts) (F9-F11); live [`evidence-fmea-live-oracle.json`](evidence-fmea-live-oracle.json) (10/10, [`fault_check.py`](../../deploy/oracle/fault_check.py)); provider probe [`evidence-fmea-modal-probe.json`](evidence-fmea-modal-probe.json).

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
| Modal list prices (2026-12-12): "Nvidia A10" $0.000275/s (the page does not list A10G separately), CPU $0.0000131/core/s, memory $0.00000222/GiB/s, no minimum time per container | doc modal.com/pricing |

## 3. Failure-mode matrix

Columns: ID, failure mode, handling now (evidence), status, detection, code → message, verification.

### S1–S3 request, job record, dispatch

| ID | Failure mode | Handling now | Status | Detection | Code | Verified by |
|---|---|---|---|---|---|---|
| F1 | Invalid/expired sign-in | 401 before any state | 🟡 | JWT + session row | HTTP 401 | existing `test_auth_api` |
| F2 | Postgres unreachable | job endpoints answer 503 with the named code (`auth_api.unavailable`), nothing started | ✅ | psycopg `OperationalError`/`InterfaceError` | `database_unavailable` | offline `JobStoreFaults`; live: real psycopg error from an unreachable host |
| F3 | API dies after the `dispatching` row, before the writer call | existing auto-check: after 60 s the server asks the writer; nothing found → `not_confirmed`. No API-start reconciliation built: it would only shorten ~2 min and cannot prove more | 🟡 | `dispatching` with no receipt ≥ 60 s | `not_confirmed` | existing `test_async_jobs` (crash before receipt); kill-API test not run |
| F4 | Writer not reachable at submit | no connection made (`httpx.ConnectError`, missing socket, refused) ⇒ nothing was sent ⇒ failed at once, never resubmitted; a read timeout stays `uncertain` (may have been delivered) | ✅ | exception class (`async_jobs.unreachable`) | `server_unavailable` | offline 2 job-store tests; live: real `ConnectError` from a missing socket classified |
| F5 | Writer restarted mid-job | on boot the writer (`history_app.reconcile_boot`) takes over everything the old process owned: unpublished direct tasks closed + GPU wait aborted; published ones released to the dispatcher (recorded from evidence); reservations with no run → failed `server_restarted`; dispatcher kicked | ✅ | `render_tasks.owner_boot` ≠ current boot ID; reservation older than boot with no run | `server_restarted` | offline `BootRecovery`; **live: seeded dead-boot task closed + aborted 14 s after a real writer restart** |
| F6 | Job poll cannot reach the writer | transport error = unknown, job stays `running` and is read again (a read, never a re-run) until the 600 s window | ✅ | `async_jobs.transport_failure` | — | offline job-store test; live: real error class classified |

### S4–S7 reserve, GPU claim, prompt, publish

| ID | Failure mode | Handling now | Status | Detection | Code | Verified by |
|---|---|---|---|---|---|---|
| F7 | Reserve fails | nothing reserved by the direct path ⇒ the existing path decides (it reserves or reports); nothing started twice | 🟡 | exception from `app_reserve` | via existing path | code review only |
| F8 | Modal spawn fails | claimed slot handed to the queue path; a half-made call is cancelled (`_cancel_call`) | 🟡 | Modal exception | queue decides | mock only (revoking the token would break the one setup) |
| F9 | Prompt server unreachable | the error carries `prompt_unavailable` / `prompt_timeout` from the client (Node) through the child protocol (`ChildError.code`) to `render_fail`; unpublished images aborted + their GPU calls cancelled | 🔵 | fetch error / abort | `prompt_unavailable`, `prompt_timeout` | offline Node + Python tests; live needs a submit (starts a GPU): plan G9 |
| F10 | Gemini error | prompt server maps the VGL diagnostic to a code (`preparation.prompt_code`), returns `{error, code}`; relayed as F9 | 🔵 | Gemini status/type relayed | 429 `prompt_busy`; 5xx/timeout `prompt_unavailable`; 400/filtered `prompt_rejected`; 401/403/404/not configured `prompt_setup`; else `prompt_failed` | offline mapping tests; live needs real Gemini errors (paid): plan G2 notes |
| F11 | Prompt slow | 300 s client backstop unchanged (no distribution measured yet: few samples 12-17 s) | 🔵 backstop | elapsed | `prompt_timeout` | offline; measurement: plan G2 |
| F12 | Publish/staging write to R2 fails | `StorageError` → `render_fail`: unpublished requests aborted, run settled with the reason, GPU call cancelled; `queue_run` publish failure passes `storage_unavailable`, enqueue failure `database_unavailable` | ✅ | R2 status / network error | `storage_unavailable` | offline `RenderFailFaults`, `render_stage` tests; live: unreachable R2 host classified |
| F13 | Request never published, GPU waited | waiter note `not_published`, create-only (the GPU's own reason wins) | ✅ | worker result `not_started` | `not_published` | offline `RecorderFaults`; live: create-only note on real R2 (first cause kept) |

### S8–S10 GPU wait, render, deliver

| ID | Failure mode | Handling now | Status | Detection | Code | Verified by |
|---|---|---|---|---|---|---|
| F14 | No GPU capacity / never starts | worker writes `renders/<task>/accepted.json` first thing; waiter records stages `claimed → gpu_accepted → rendering → recorded` on the task row; per-pool `start_limit_seconds` (abort, re-check, cancel) is **off until measured** (plan G1) | 🔵 | absence of `accepted.json` (Modal cannot tell queued from running: probe) | `gpu_unavailable` | offline `WaiterFaults` (stages, limit, last-moment accept, limit off) |
| F15 | Container fails to start | crash loop = no `accepted.json` ⇒ same as F14 (cannot be told apart from no capacity, so one code); explicit call results map by type | 🔵 | as F14; `FunctionCallError` → `internal_error`, `InternalFailure`/`RemoteError` → `gpu_stopped` | `gpu_unavailable` | offline; live: plan G4 |
| F16 | GPU crash mid-render; Modal re-runs it | atomic claim: `started.json` is a create-only PUT; the re-run loses, reports `gpu_stopped` (interrupted) and never calls ComfyUI | 🔵 | 412 on the claim + other worker in the body | `gpu_stopped` | offline (real `_render` with ComfyUI stubbed); live claim race on R2; kill test: plan G3 |
| F17 | ComfyUI node error / out of memory | `comfy_failure`: OOM exception type → `gpu_out_of_memory`; else `render_error` + node type; `/prompt` 400 → node from `node_errors` | 🔵 | ComfyUI history status / 400 body (pinned source) | `render_error`, `gpu_out_of_memory` | offline; live: plan G5 |
| F18 | Render over pool limit | `/interrupt` + `timed_out` | 🟡 | elapsed vs pool limit | `timed_out` | live: plan G8 |
| F19 | No output files | `no_output` | 🟡 | empty output | `no_output` | existing |
| F20 | R2 fails on the GPU | `StorageError` from `_get`/`_put` → failed `storage_unavailable` (+ note); acceptance-marker failure → `storage_unavailable` without waiting | 🔵 | status / network error | `storage_unavailable` | offline `WorkerFaults`; live: plan G6 |
| F21 | Duplicate execution of one task | prevented, not just deduplicated: one atomic claim per task before any GPU work (see F16); the waiter note is create-only too | ✅ | create-only PUT result | — | offline 16-thread race + real `_render`; **live: 16 racing writers on R2 → 1 × 200, 15 × 412** |
| F22 | Waiter/dispatcher cannot reach Modal | transport errors keep waiting; R2 manifest still decides | 🔵 | `_transport_error` vs real results | — | offline; live (block Modal during a render) needs a GPU: plan G10 |
| F23 | Modal hard timeout | `FunctionTimeoutError` → `timed_out` in waiter and dispatcher | 🔵 backstop | exception type | `timed_out` | offline; live: plan G7 |

### S11–S12 record, return

| ID | Failure mode | Handling now | Status | Detection | Code | Verified by |
|---|---|---|---|---|---|---|
| F24 | Recording fails 3× | task released to the dispatcher at once (`release_direct`), recorded next pass from evidence; job stays in progress meanwhile (native `running`/`queued`/`archive_pending` keeps `running` up to the 2700 s backstop) | 🔵 | exception per attempt | — | offline `OwnershipFaults`; Postgres SQL live |
| F25 | Image saved, history write fails | ack missing ⇒ dispatcher records from R2 (existing) | 🟡 | ack absent, manifest present | — | existing |
| F26 | R2 temporary objects left behind | daily `render_orphans_daily` (04:10): deletes render objects of settled/canceled tasks exactly as the recorder would; objects with no task row are only counted (cannot prove unused) | 🔵 | ListObjectsV2 vs queue phase | — | offline (clean/active/unowned); live run on the real bucket (0 objects, so live deletion not exercised) |
| F27 | render_tasks stuck | P2 alert after 900 s; F5 boot recovery and F24 release remove the main causes | 🟡 | phase + age | — | existing |
| F28 | Writer journal write fails | history is authoritative: the job's auto-check reads `app_get` | 🟡 | journal error | — | existing |
| — | Unknown outcome (nobody observed why) | recorder says `not_confirmed`, never guesses "GPU stopped" | ✅ | no failure note | `not_confirmed` | offline `RecorderFaults`, `test_render_record` |

### Cross-cutting

| ID | Failure mode | Status | Handling |
|---|---|---|---|
| X1 | No correlation ID across logs | 🟠 | `render_worker.log_event` JSON lines with the task ID on every changed path (waiter, worker, dispatcher, boot recovery, reconciler); older prints elsewhere remain |
| X2 | Error reason not kept where it happened | ✅ | `render_tasks.stage/stage_at` (observed stage) and `error` (`{error, stage}`) written by the waiter, dispatcher and pre-GPU failure path; user sees the fixed message only; offline test `X2` |
| X3 | Disk full on Oracle | ✅ | alert when free space < 12 GiB = 48 writer threads × 256 MiB largest recording (derived from code limits); offline test; live alert run "all clear" (40 GiB free) |
| X4 | Clock skew between hosts | ❔ | each age compares one clock source; not audited further |
| X5 | GPU progressing forever inside ComfyUI | — | pool limit (F18) only |
| X6 | Input still running after `cancel()` | ❔ partly | probe: a cancelled running input stopped; not proven for every case; a late write is harmless (atomic claim, create-only notes) |

## 4. Fault-injection status

| Layer | What ran | Result |
|---|---|---|
| A. Offline | `test_fault_injection.py` 41, `test_async_jobs.py` (+3 F4/F6), `failures.test.ts` 4, updated unit tests; full CI gate | all pass (gate 469 + 89 registry/model suites; Node 30) |
| B. Live Oracle, no GPU | `deploy/oracle/fault_check.py`: R2 claim race, create-only notes, R2 listing + reconciler, Postgres SQL of the new queue methods, real httpx/psycopg/R2 error classes, **writer restart recovery** | 10/10 ([evidence](evidence-fmea-live-oracle.json)); 2 settled test rows (`owner = 'fmea-test'`) left in `render_tasks` for the owner to delete |
| C. Live GPU | not run | §6 plan, needs owner OK |

Not tested: F3 (killing the API mid-submit), F7, F8, F25, F27, F28 beyond existing tests; the Gemini error codes against real Gemini; anything in §6.

## 5. What changed (2026-12-12)

| Area | Change |
|---|---|
| Duplicate execution | atomic create-only claim (`started.json`), create-only waiter notes |
| GPU acceptance + lifecycle | `accepted.json`; stages on `render_tasks`; per-pool start limit (off until G1) |
| Restart recovery | writer boot ID ownership; boot reconciliation; immediate dispatcher handoff |
| Orphans | daily R2 reconciler; `accepted.json` included in cleanup |
| Classification | one code table (`render_worker.FAILURE_MESSAGES`, mirrored in `failures.ts`, parity-tested); prompt codes end to end; named storage, database, writer, restart codes; unknown = `not_confirmed` |
| Safety mechanisms kept | no-replay rule, uncertain slot hold, 60 s auto-check, all backstops unchanged |

## 6. Live GPU qualification plan (owner approval needed)

Cost per GPU-minute on the render worker (A10 $0.000275/s + 4 cores + 32 GiB at list prices): about **$0.024/min**; each new GPU also stays warm for the pool's keep-warm time (300 s ≈ $0.12) unless the test pool sets it lower. All renders use a manual prompt (no Gemini) unless stated. After every test: Modal app and container list closeout.

| # | Test | Purpose (FMEA) | Expected outcome | Est. cost |
|---|---|---|---|---|
| G1 | 10 cold + 10 warm single renders, log `accepted.json` delay | measure GPU acceptance time to set `start_limit_seconds` (F14/F15) | delay distribution recorded; limit set to a value derived from it (cited) | ≈ $1.00 |
| G2 | 20 prompt writes through the prompt server (no GPU) | prompt-time distribution for the F11 backstop | distribution recorded; backstop derived | GPU $0; Gemini: 20 calls on the owner's Gemini plan |
| G3 | stop the container mid-render (`modal container stop`) | F16: Modal re-runs the input; the claim blocks a second render | job fails `gpu_stopped`; one `started.json`; no second image | ≈ $0.15 |
| G4 | ephemeral copy whose `@enter` fails | F15: crash loop detected by no `accepted.json`, call cancelled | `gpu_unavailable` at the start limit; boots stop after cancel | ≈ $0.10 |
| G5 | graph with an invalid node value | F17 on real ComfyUI | `render_error` naming the node | ≈ $0.15 |
| G6 | ephemeral copy whose output upload fails | F20 on a real GPU | `storage_unavailable`, no stuck task | ≈ $0.15 |
| G7 | ephemeral copy with a 10 s function timeout | F23 | `timed_out` | ≈ $0.15 |
| G8 | pool render limit set to 1 s for one render | F18 interrupt | `timed_out`, ComfyUI interrupted | ≈ $0.15 |
| G9 | stop `renderlab-prep`, submit one render | F9 live: GPU started in parallel is aborted and cancelled | `prompt_unavailable`; call cancelled; 0 containers after | ≈ $0.15 |
| G10 | block Modal API from Oracle for 30 s during a render | F22 live | image still delivered; no false failure | ≈ $0.15 |
| G11 | 1 single + 1 batch of 4 (happy path) | regression check of the whole changed path | both succeed; stages `claimed → gpu_accepted → rendering → recorded` | ≈ $0.35 |

**Total ≈ $2.6 (upper bound ≈ $5 if cold starts and keep-warm run long).** G4, G6, G7 use temporary ephemeral apps (stopped by exact app ID afterwards); no production code gains test switches.
