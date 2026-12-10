# Enterprise pattern gap audit - 2026-12-09

[Checklist](AUTH-READINESS.md) | [Operations runbook](OPERATIONS-RUNBOOK.md) | [Batch hardening](BATCH-HARDENING.md)

**To-do mapping (owner OK 2026-12-09):** gap 1 → P1 · gap 2 → P4 · gap 4 → P3 · gap 5 → P5 (feeds U1) · gap 6 → B3 · gap 7 → P2 · backups → P6 · P1 comes before U3/U4. See the [active to-do list](AUTH-READINESS.md#active-to-do-list).

Owner request: audit the current implementation against seven standard large-system patterns and list what is missing. This is an audit only: no options, no changes. Evidence is source as of commit `fcbf3fb` plus today's production runs.

| # | Ideal | RenderLab today | Verdict |
|---|---|---|---|
| 1 | Reads never wait behind work | Job **receipts** are read from Postgres (concurrent). Everything else, including library list, run details, form validation, catalog and every picture, goes through `renderlab-history.history_action`: **1 container, no concurrency**, held for a whole render | 🔴 Missing |
| 2 | Job queue + workers that scale | Submit answers at once (202) and spawns a Modal call, which acts as a queue. Workers are capped: history **1**, GPU **1** (ComfyUI queue), API 4. No scaling on queue depth | 🟠 Partial |
| 3 | Never do a job twice | Idempotency at three layers: receipt key (Postgres), app-action reservation, GPU claim. Never auto-replays; ambiguous jobs require recover | 🟢 Have |
| 4 | Fast detection of a dead worker | No heartbeat or lease. A dead GPU is noticed when its call errors, or by a replacement GPU writing `worker_interrupted` at startup, or after the 9-hour poll window. No timeout scaled to the expected render length | 🟠 Partial |
| 5 | Live progress from worker events | Since today: 4 coarse stages derived from committed files, read when the app polls. No events/push, no in-render percentage | 🟠 Partial |
| 6 | Images straight from storage/CDN | Pictures are stored privately in R2, but served R2 → history writer (Node subprocess) → base64 → API → browser, capped at 32 MB. No private short-lived links, no CDN | 🔴 Missing (B3, design proposed 2026-12-10) |
| 7 | Alerts and observability | Modal logs only. No metrics, error-rate/latency tracking, queue-depth or stuck-job alerts. Local status dashboard is manual and checks deploy state, not live health | 🔴 Missing |

## Details and evidence

### 1 · Reads behind the single writer 🔴

- `model-infra/history_app.py:177-179`: `history_action` has `max_containers=1`, no `@modal.concurrent`; its docstring says all actions serialize on one writer.
- `model-infra/history_app.py:314`: every action starts a Node subprocess (`history-service.ts`), so even a read pays process start-up.
- `model-infra/auth_api.py` `invoke()`: catalog, validate, list, get, media all call `history_action.remote`.
- `workflow-registry/server/history-service.ts:41`: library list returns up to 300 runs in one response; no paging for library content (receipts do page).
- Not yet measured live with two users.

### 2 · Queue and scaling 🟠

- Have: immediate 202 + durable receipt (`async_jobs.py submit`), Modal spawn as the hand-off.
- Missing: explicit queue visibility (length, wait time, position), worker scaling beyond one GPU and one writer (`modal_app.py:155` GPU `max_containers=1`).
- Consequence today: renders take turns; the wait is now shown honestly as `queued`, but its length is unknown to the user.

### 3 · Idempotency 🟢

- `async_jobs.py submit` (owner + key unique, fingerprint conflict 409), `creative_execution.py` app-action reservation committed before work, `gateway.py submit` GPU claim before forwarding. Live-proven 2026-12-09: same key → same job, no second render.

### 4 · Dead-worker detection 🟠

- `scratch_lifecycle.py:85`: a **replacement** GPU marks unfinished accepted jobs `worker_interrupted`, so detection depends on a new GPU starting.
- `async_jobs.py:16`: a job still `submitted` is only declared uncertain after 9 hours.
- Missing: worker heartbeat/lease, a per-job deadline based on expected duration, detection while no new GPU starts. Proven only for a controlled stop after output existed ([batch hardening](BATCH-HARDENING.md)).

### 5 · Progress 🟠

- `job_progress.py` (live-verified 2026-12-09): queued / preparing / generating / saving + usual time, from file times.
- Missing: worker-emitted events, push to the browser (polling only), step-level progress inside a render, a measured `queued` duration.

### 6 · Image delivery 🔴

- `history-service.ts:43-45` returns file bytes as base64; `auth_api.py decode_media` re-decodes and streams. Every picture view occupies the single writer (gap 1).
- Missing: private short-lived links straight from R2, CDN caching, thumbnails/sizes. Tracked as B3 (on hold).

### 7 · Alerts and observability 🔴

- No alerting anywhere (API 5xx, stuck jobs, account-worker failures, GPU errors). No metrics or request tracing. Supabase auth alert emails are for users, not operations.
- `tools/status_data.py` reads git/CI/Modal app lists on demand; it does not check API health or job states.

## Also observed (outside the seven)

| Item | Note |
|---|---|
| Database plan | Supabase Free: no point-in-time recovery for receipts/accounts |
| History metadata | Lives in Modal Volume JSON files, not a database; listing scans files (`creative_execution.py _run` globs `runs/*/meta.json`) |
