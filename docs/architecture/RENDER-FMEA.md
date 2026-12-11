# Render lifecycle FMEA (2026-12-12)

Owner standard (2026-12-12, [AGENTS.md](../../AGENTS.md)): every failure mode gets a real detection mechanism, a named error, diagnostics and verified handling. Timeouts are last-resort backstops only. Never auto-rerun a generation.

**Status legend:**
- ✅ handled and verified by fault injection
- 🟡 handled, not yet fault-injected
- 🔵 fixed and verified offline (fault-injection layer A, GPU/Modal stubbed); live layers B/C still pending, so **not resolved**
- 🔴 confirmed gap (code evidence)
- ❔ unknown or not detectable (stated why)

**Evidence levels:** `code` = read in this repository; `doc` = official provider documentation; `sdk` = installed provider source (Modal 1.7.0); `measured` = recorded live runs (cited).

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
| A pending call raises the builtin `TimeoutError` whether it is still waiting for a container or already running; the two cannot be told apart | sdk `modal/_functions.py:282-284` |
| Timeout → `FunctionTimeoutError`; Modal internal failure → `InternalFailure`; user exception → that exception; container failure → `FunctionCallError`/`RemoteError`; cancel → status TERMINATED (→ `RemoteError`); expired → `OutputExpiredError` | sdk `modal/_utils/function_utils.py:549-600`, `exception.py` |
| Function timeout excludes scheduling time; per attempt; a separate `startup_timeout` covers container start | doc modal.com/docs/guide/timeouts |
| A deployed app retries crashed inputs indefinitely (crash-loop backoff); preemption restarts the same input; `nonpreemptible` is not available for GPU functions | doc modal.com/docs/guide/retries, /preemption |
| `get_call_graph()` is best-effort, not real-time; `InputStatus.PENDING` does not distinguish queued from running | doc modal.com/docs/reference/modal.call_graph; sdk `modal/types.py:141` |
| Call results are kept 7 days | doc modal.com/docs/guide/job-queue |
| R2: create-only PutObject `If-None-Match: *` supported (412 on conflict); strong read-after-write consistency | doc developers.cloudflare.com/r2/api/s3/api, /reference/consistency |
| Gemini: 400 invalid request, 403 permission, 404 model, 429 rate/quota, 500 internal, 503 overloaded, 504 deadline exceeded; no documented default deadline | doc ai.google.dev (troubleshooting, api-errors) |
| ComfyUI: `execution_error`, `execution_interrupted` (node_id, node_type), `execution_success`; `/history` error shape **not documented**: must be verified against the pinned ComfyUI source | doc docs.comfy.org comms_messages/routes |

## 3. Failure-mode matrix

Columns: ID, failure mode, effect today (evidence), status, detection (signal), handling, code → message, verification.

### S1–S3 request, job record, dispatch

| ID | Failure mode | Today (evidence) | Status | Detection | Handling | Code → message | Verify |
|---|---|---|---|---|---|---|---|
| F1 | Invalid/expired sign-in | 401 before any state (`auth_api.py`) | 🟡 | JWT/session check | reject, no state | HTTP 401 | API test with bad/revoked token |
| F2 | Postgres unreachable at submit | exception → HTTP 5xx; no job row | 🟡 | psycopg `OperationalError` (5 s connect) | reject; nothing started | `database_unavailable` → "Our database isn't responding. Try again in a minute." | block DB host (iptables) during submit |
| F3 | API process dies after `dispatching` row, before spawn | phase `dispatching` forever until a status read; auto-check after 60 s (`async_jobs.py:239`) | 🔴 | row in `dispatching` with no receipt + API boot ID differs | reconcile on API start: mark these `uncertain`, check immediately | `server_restarted` → "The server restarted while starting your render. Try again." (if the check finds nothing) | kill API between insert and spawn |
| F4 | Writer socket down at spawn | spawn raises → `uncertain` (`async_jobs.py:223`) → generic | 🔴 | connection refused on socket | immediate check (nothing reached the writer, so state is provable: no reservation) | `server_unavailable` → "The render server is not running. Try again in a minute." | stop writer, submit |
| F5 | Writer restarted mid-job | journal answers "Call lost in a writer restart" immediately (`oracle_host.py:136`), but shown as generic `not_confirmed` | 🔴 | journal file `running:true` after restart | immediate evidence check (R2 manifest / history); deliver image if it exists | `server_restarted` → "The server restarted during your render. Try again." | restart writer during S6, S9, S11 |
| F6 | Job poll can't reach writer (socket error) | `uncertain` → generic | 🔴 | socket error type | keep `running`, retry read on next poll (a read, not a re-run); alert if persistent | — (transient) | stop writer briefly during polling |

### S4–S7 reserve, GPU claim, prompt, publish

| ID | Failure mode | Today (evidence) | Status | Detection | Handling | Code → message | Verify |
|---|---|---|---|---|---|---|---|
| F7 | Reserve fails (history/disk) | exception → falls back to existing path or raises (`history_app.py:953-959`) | 🔴 unclassified | exception from `app_reserve` | fail job, nothing started | `server_error` + diagnostic | inject exception in reserve |
| F8 | Modal spawn fails (API/auth/quota) | deferred to queue (`history_app.py:~983`) | 🟡 | Modal exception type (`AuthError`, `ResourceExhaustedError`, …) | queue path; if queue also cannot start: named error | `gpu_unavailable` → "Could not get a GPU. Try again in a minute." | Modal token revoked in a test env (not possible in one-setup without breaking prod: **mock only**) |
| F9 | Prompt server down/unreachable | `_prestage` failure → writer prepares instead (`:1004`); writer calls the same server; error reason lost | 🔴 | connection error / HTTP status from prompt server | fail with reason; abort published-wait GPUs (abort marker) | `prompt_unavailable` → "The prompt writer is unavailable. Try again." | stop renderlab-prep |
| F10 | Gemini error (429/503/504/400/403) | reason lost (same path) | 🔴 | Gemini HTTP status relayed by the prompt server | fail with the mapped reason; never retried by us beyond the documented SDK behaviour | 429 `prompt_busy` → "The prompt writer is busy. Try again in a minute."; 503/504/500 `prompt_unavailable`; 400 `prompt_rejected` → "This prompt can't be written. Change it and try again."; 403/404 `server_error` + owner alert | stub prompt server returning each status |
| F11 | Prompt slow | client waits up to 300 s (`renderlab.ts:56`) while the GPU waits up to 300 s (`DIRECT_WAIT`) | 🔴 | elapsed vs measured prompt-time distribution | backstop only; value derived from the measured distribution (to measure: current evidence is one run, 17.3 s, DIRECT-RENDER-PATH.md) | `prompt_timeout` → "The prompt writer took too long. Try again." | delay stub |
| F12 | Publish to R2 fails | `render_direct_start` raises → abort + raise (`:1010-1020`) → generic | 🔴 unclassified | R2 HTTP status | fail; abort GPU wait | `storage_unavailable` → "Storage isn't responding. Try again." | R2 PUT fault injection (signer stub) |
| F13 | Request never published, GPU waits out `DIRECT_WAIT` | worker returns `not_started` → waiter maps to `lost` → **"GPU stopped"** (`history_app.py:1031`, `render_record`) | 🔵 2026-12-12 | worker result `not_started` | waiter writes `failure.json` `not_published` (GPU reason wins if present); upstream-specific codes come with F9–F12 | `not_published` → "Your request didn't reach the GPU. Try again." | `test_fault_injection.RecorderFaults` (3 tests) |

### S8–S10 GPU wait, render, deliver

| ID | Failure mode | Today (evidence) | Status | Detection | Handling | Code → message | Verify |
|---|---|---|---|---|---|---|---|
| F14 | No GPU capacity (container never starts) | invisible: pending = running (sdk); Modal timeout excludes scheduling; waiter loops up to `DIRECT_WAIT_SECONDS+1900` | 🔴 | **own state**: worker writes `renders/<task>/accepted.json` on method entry; absent ⇒ no container has the task | after a backstop derived from measured start times (to measure), cancel the call (`FunctionCall.cancel`, never re-run) | `gpu_unavailable` | spawn against a pool with max 0 containers (fault env) |
| F15 | Container fails to start (image/snapshot) | `FunctionCallError`/`RemoteError` or crash-loop retries | 🔴 | exception type on `get`; crash loop → no `accepted.json` | cancel; fail | `gpu_start_failed` → "The GPU failed to start. Try again." | worker `@enter` raising (stub) |
| F16 | GPU crash / preemption mid-render | Modal re-runs input; `started.json` guard returns `gpu_stopped` (built) | 🟡 | re-run sees another worker's `started.json` | fail, no re-render | `gpu_stopped` | kill container mid-render (**live GPU, owner OK needed**) |
| F17 | ComfyUI node error | `render_error` + node type (built) | 🟡 | `/history` status (shape to verify on pinned ComfyUI) | fail | `render_error` | invalid graph value on a stub/real ComfyUI |
| F18 | Render over pool limit | `/interrupt` + `timed_out` (built; limits FIBO 60 s, Kandinsky/BiRefNet 30 s from KANDINSKY-IMAGESR.md table, single runs) | 🟡 | elapsed vs pool limit | interrupt; fail | `timed_out` | limit 1 s in a fault env |
| F19 | No output files | `no_output` (built) | 🟡 | empty output dir | fail | `no_output` | graph without save node (stub) |
| F20 | R2 write fails on the GPU (outputs/manifest) | exception → `render_error` (batch) or call failure → `lost` → "GPU stopped" | 🔵 2026-12-12 | `StorageError` from worker `_put` (status or network) | `_render_or_fail` → failed result + note (`render_pool_app.py`) | `storage_unavailable` → "Storage isn't responding, so the image couldn't be saved. Try again." | `test_fault_injection.WorkerFaults` (3 tests) |
| F21 | Two workers finish the same task (re-run race after a false crash) | `started.json` guard is check-then-write (not atomic) | 🔴 race | R2 create-only `If-None-Match: *` on `started.json` and `manifest.json` (doc) | the loser stops; only one manifest can exist | — | concurrent stub writers against R2 |
| F22 | Waiter loses Modal connection while polling | `get` exception → `None` → `lost` → "GPU stopped" (`history_app.py:1085`) | 🔵 2026-12-12 | `_transport_error()` (OSError, Modal ConnectionError/ServiceError/InternalError/ClientClosed, raw gRPC) vs real results (sdk `_process_result`) | keep waiting; R2 manifest still decides; also in the dispatcher poll | — (logged `gpu_poll_unreachable`) | `test_fault_injection.WaiterFaults` (3 tests); layer B (block Modal from Oracle) pending |
| F23 | Modal hard timeout (2100 s) | `FunctionTimeoutError` → `lost` | 🟡 backstop | exception type | fail | `timed_out` | function timeout 5 s in a fault env |

### S11–S12 record, return

| ID | Failure mode | Today (evidence) | Status | Detection | Handling | Code → message | Verify |
|---|---|---|---|---|---|---|---|
| F24 | Recording fails 3× (writer/R2/DB) | gives up; dispatcher records after `DIRECT_OWNED_SECONDS` 2700 s (`render_queue.py:36`); job API meanwhile → `not_confirmed` | 🔴 inconsistent | exception per attempt | hand the task to the dispatcher **immediately** (mark it, don't wait 45 min); job keeps `running` while the dispatcher owns it | if it finally cannot record: `server_error` + alert | inject recorder exception |
| F25 | Image saved but history write fails | ack missing; R2 objects kept (cleanup only after ack) | 🟡 | ack absent with manifest present | dispatcher records from R2 evidence (existing) | — | inject Node child failure after materialize |
| F26 | R2 cleanup fails | best effort; objects remain | 🔴 orphan risk | periodic audit: R2 `renders/`, `staged/` prefixes with no open task | delete objects of settled tasks (reconciler) | — (internal) | delete fails in stub; run reconciler |
| F27 | render_tasks stuck (`dispatching`/`submitted`/`uncertain`) | P2 alert after 900 s (`alerts.py`); `uncertain` holds a GPU slot 3600 s (`render_queue.py:31`) | 🟡 | queue phase + age | reconcile with Modal call result and R2 evidence | — | insert stale rows; run dispatcher |
| F28 | Return lost (writer finished, journal write fails) | `CallStore.finish` failure → journal stays `running` → after a restart "lost" | 🔴 | journal write error | history is authoritative: job read checks `app_get` | — | disk-full injection on journal dir |

### Cross-cutting

| ID | Failure mode | Status | Handling |
|---|---|---|---|
| X1 | No correlation ID across API → writer → GPU logs (prints like `direct prestage skipped: X` carry no task/job ID) | 🟠 started: `render_worker.log_event` used on the changed paths; rest of the path pending | structured JSON log lines `{event, job, task, stage, code, detail}` everywhere on this path; task ID (`render_stage.task_for`) is the trace ID |
| X2 | Error reasons not persisted at the stage they happen | 🔴 | record `{stage, code, detail}` on the `render_tasks` row (diagnostics, owner-only) and the user-facing code on `attempts.error` |
| X3 | Disk full on Oracle (journal, history volume) | ❔ partially | P2 alerts check units/health only: add disk-space check (measured free space) |
| X4 | Clock skew between hosts | ❔ | all ages are measured on one host's monotonic clock except Postgres `created` (one clock source per comparison): to audit |
| X5 | Undetectable: a GPU that keeps writing progress but never finishes inside ComfyUI under the pool limit | — | covered by F18 limit only (backstop) |
| X6 | Undetectable: whether Modal will still run an input after `cancel()` returns (documented: "terminate its inputs without retrying"; not proven) | ❔ | R2 create-only manifest (F21) makes a late write harmless |

## 4. Fault-injection plan

| Layer | How | Covers | Cost |
|---|---|---|---|
| A. Local, GPU stubbed | `tools/fault_injection.py`: run `render_direct` / worker logic against an in-memory R2 + fake Modal call + fault switches | F4–F13, F18–F22, F24–F28 | none |
| B. Oracle, no GPU | stop/restart writer, prep server, block Postgres/R2 hosts briefly, during a stubbed job | F2–F6, F9, F12, F22 | none (one setup: done when idle, data disposable) |
| C. Live GPU | kill a container mid-render; pool with no capacity; real ComfyUI node error | F14–F17, F21, F23 | Modal credits: **needs owner OK** (rule: no renders until ready) |

Nothing is ✅ yet. 2026-12-12: F13, F20, F22 fixed and verified offline (layer A, 10 tests in `model-infra/test_fault_injection.py`, run by the CI gate). Layers B and C not run yet.

## 5. Build order

1. Classification core: one error taxonomy (`render_errors.py`) shared by worker, waiter, recorder, job API; fix F13/F20/F22 misclassification; named codes for F4–F12; structured log lines with the task ID (X1, X2).
2. GPU-start state (F14/F15): `accepted.json` marker; measure start-time distribution from existing `render_direct_seconds` logs before setting any backstop.
3. Integrity: create-only R2 writes (F21); immediate dispatcher handoff (F24); orphan reconciler (F26); API start-up reconciliation (F3); disk alert (X3).
4. Fault injection A + B for each row; C after owner OK.
