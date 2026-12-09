# Production operations runbook (B2)

[Checklist](AUTH-READINESS.md) | [Protected host setup](PROTECTED-HOST-SETUP.md) | [Batch hardening](BATCH-HARDENING.md) | [A9 live session](A9-LIVE-SESSION.md)

What to do when something goes wrong in production. Written 2026-12-09 from the code (`model-infra/async_jobs.py`, `postgres_jobs.py`, `auth_api.py`, `account_worker.py`) and live evidence. **Rule zero: never resubmit, never force, never edit job rows to make something "work".** Uncertain is a valid answer; inspect first.

![Managed architecture](../visuals/system-overview.svg)

## Who does what

| Action | Who |
|---|---|
| Inspect (Modal app/container lists, logs, read-only SQL, API status) | 🟢 Agent, any time |
| Owner-scoped recover / delete through the API | 🟢 The signed-in owner of the job (the UI, or a QA page they sign in to) |
| Stop or redeploy `renderlab-api`, `renderlab-account-worker`, inference or history | 🟠 Owner go-ahead first. Agents never stop production deployments on their own |
| Rotate a secret, change Supabase Auth settings, re-enable sign-ups | 🔴 Owner only (sign-ups stay off until the owner declares RenderLab finished) |

## Production pieces

| Piece | Modal app / place | Healthy looks like |
|---|---|---|
| Public API | `renderlab-api` (`ap-yeEa0SsoMaaHyUPzuKJrvw`) | `GET /health` → 200; 0–4 containers, scale to 0 after 60 s idle |
| Job receipts | Supabase Postgres `renderlab_jobs.jobs` + `attempts` (role `renderlab_job_writer`) | Every job has a latest attempt; nothing stuck in `dispatching` |
| GPU work | `renderlab-inference` | 0 containers when idle |
| History / archive | `renderlab-history` (+ verified R2 archive) | 0–1 containers |
| Account deletions + exports | `renderlab-account-worker`, daily 02:40 UTC, max 200 items/pass | Pass summary `{deletions, exports, expired}`, no errors |
| Sign-in | Supabase Auth, sign-ups **off** | Existing users sign in; new sign-up → 422 `signup_disabled` |

## Job states (what the API shows)

| Status | Means | Do |
|---|---|---|
| `submitted` | Dispatched, waiting. Polled for up to **9 h** (native timeout is 8 h) | Wait. Polling is safe and never re-runs |
| `succeeded` · `failed` · `canceled` · `partial` · `deleted` | Settled | Nothing. Owner may delete a settled job |
| `submission_unknown` | Intent saved, but the dispatch never confirmed (process died mid-call) | Wait ≥ 60 s, then owner-scoped **recover** (below). Never submit again |
| `needs_recovery` | Dispatch or poll failed, or 9 h passed without an answer; work may still have committed | Owner-scoped **recover** |
| HTTP 409 "Action key already used with different inputs" | Same key, changed request | Expected protection. Use a new key only for a genuinely new request |
| HTTP 503 "retry only with the original action key" | Receipt store unreachable | Retry the **same** key later. Same key = same job, never a second one |

**Recover** = `POST /v1/jobs/{id}/recover {"key": "<new stable recovery key>"}` by the job's owner. It calls `app_recover`, which inspects the original reservation and archive. It **never** calls `app_run`. Reusing the same recovery key is idempotent. Refused while the original is still `submitted` (poll instead) or within 60 s of an unconfirmed dispatch.

## Progress stages

`GET /v1/jobs/{id}` on a `submitted` job adds a read-only `progress` hint (source: `model-infra/job_progress.py`, approved by the owner 2026-12-09). It never wakes a GPU, never calls the history writer, never writes; if it cannot be read the receipt answer is returned without it.

```json
"progress": {"stage": "generating", "stageSince": "2026-12-09T17:16:11+00:00", "typicalSeconds": 46, "batch": null}
```

| Stage | Derived from | Usual time (`typicalSeconds`) | Example wording |
|---|---|---|---|
| `queued` | App action not yet reserved (history writer busy with another render) | — (depends on the render ahead) | "Waiting for the render ahead of yours to finish" |
| `preparing` | App action reserved, no accepted GPU claim | 45 s (observed cold start, 2026-12-09) | "Preparing your inputs and starting a GPU · usually under a minute" |
| `generating` | Accepted GPU claim, no terminal receipt | Warm GPU time per workflow/variant (A5) + 32 s cold model load (observed) | "Generating · usually about 46 s" |
| `saving` | Terminal GPU receipt, archive not yet settled | 10 s (observed) | "Saving to your library" |

**Live watch 2026-12-09** (job `23548f1e…`, Lite, warm-ish GPU): `preparing` from 17:57:46 (~1 min 17 s), then **no stage for ~40 s while generating** (bug: Modal `listdir` reports a missing receipt as `modal.exception.NotFoundError`, not `FileNotFoundError`, so the reader errored and the hint was dropped as designed), then `saving` from 17:59:03, done 17:59:14. Fixed in source + test (`test_listdir_not_found_means_missing`), verified read-only against the live volume.

**Live watch round 2 2026-12-09** (after redeploy @ f962b37, job `0df50659…`): 🟢 `preparing` 18:05:43 (32 s; usual 45) → `generating` 18:06:15 (34 s; usual 46) → `saving` 18:06:49 (~11 s; usual 10) → succeeded 18:07:05. All stages in order, 0 polls without progress. Total ~80 s.

Batches add `batch: {done, total}`; the stage is that of the first unfinished image. "Slow" in the UI = more than 2× `typicalSeconds` since `stageSince`; with no usual time, show the stage without a slow message. Typical values are single measurements: refine as production timings accumulate.

## Playbooks

### 1 · API down or erroring

1. `curl <api>/health`. 200 = API fine, look further down. No answer or 5xx → continue.
2. `modal app list` and `modal container list`: is `renderlab-api` deployed? Containers crash-looping?
3. `modal app logs renderlab-api`: startup refuses on a bad secret (missing key, wrong ref/key shape, bad CA PEM). If so → [playbook 5](#5--secret-or-database-credential-problem).
4. Fix forward: redeploy from clean `main` (`PYTHONUTF8=1 modal deploy model-infra/production_host.py`, **owner go-ahead**). To roll back, redeploy the last good commit the same way.
5. Jobs already submitted are safe: their receipts are in Postgres and GPU work continues without the API.

### 2 · A job looks stuck

1. Ask the owner for the job ID (or list via API as that owner). Read-only SQL, no owner data needed:
   ```sql
   SELECT seq, operation, phase, native_status, to_timestamp(created)
   FROM renderlab_jobs.attempts WHERE job_id = '<job id>' ORDER BY seq;
   ```
2. `phase = submitted` and under 9 h → it is still running or queued. Check `modal container list` for `renderlab-inference`. **Wait.**
3. `phase = dispatching` for over 60 s, or `phase = uncertain` → owner runs **recover** once with a fresh stable key, then polls.
4. Recover settles `succeeded` → outputs were archived; nothing lost. Settles `failed`/`canceled` → tell the owner; they may submit a new request (their decision, new key).
5. Still uncertain after recover → stop and record evidence (journal, attempt rows, Modal logs). Do not delete the job, do not edit rows.

### 3 · GPU worker died mid-job

- Proven behaviour ([batch hardening](BATCH-HARDENING.md)): a controlled GPU container stop during an admitted batch recovered the same run via `app_recover`; skipped batch children were never dispatched.
- Do: let polling reach `needs_recovery` (or settle), then playbook 2 step 3.
- Not proven: abrupt host loss before any output exists. Treat as uncertain; recover, never re-run.

### 4 · Stop a batch

- Owner calls `POST /v1/jobs/{id}/cancel {}` while the batch is `submitted`. Answer 202 `stop_requested`, `confirmed: false`: future children are skipped, an already-admitted GPU child finishes and is kept.
- Poll until `partial`. ⚪ Not yet live-tested on the production API (qualified on the protected host).

### 5 · Secret or database credential problem

1. Agent checks names only: `modal secret list`; `Secret.from_name("renderlab-api-production-config", required_keys=[…5 keys…]).hydrate()`. Never read values.
2. Owner fixes the secret ([setup](PROTECTED-HOST-SETUP.md#production-secret-b2-owner-only), helper `tools/copy-production-secret-value.ps1`), then redeploy (owner go-ahead).
3. Suspected leak of the job-writer password → owner rotates only the dedicated role `renderlab_job_writer`, updates the secret, redeploys. Never reset a personal, QA or admin password for this.
4. Emergency cut-off of database writes: `ALTER ROLE renderlab_job_writer NOLOGIN` (owner). The API then answers 503 and accepts no new jobs; existing receipts stay intact.

### 6 · Account worker problem (deletions / exports)

- Symptom: deletion stays pending, or an export never becomes ready. The daily pass handles at most 200 of each.
- Inspect: `modal app logs renderlab-account-worker`; the export row's state/error; the deletion steps recorded by `record_deletion_step`.
- A deletion finishes only when all three steps succeed (history purge, avatar, exports). Each pass repeats those idempotent steps and records any error per step; a purge that finds unsettled runs records "N runs need inspection" and leaves the account pending. Settle those runs (playbook 2) first.
- One manual pass (owner go-ahead): run `account_worker_pass` once. Safe to repeat.
- Emergency stop: `modal app stop renderlab-account-worker`, then `ALTER ROLE renderlab_account_worker NOLOGIN` (owner). Accounts pending deletion stay locked (they cannot sign in), so nothing is exposed while it is stopped.

### 7 · Suspected abuse or a compromised account

- Sign-ups are already off. Owner bans the user in Supabase Auth. The API checks every request against `renderlab_session_active` (not banned, not deleted, session alive), so access ends on the next request.
- Owner can revoke that user's sessions in the Supabase dashboard; the same check refuses old tokens (live-proven: signed-out tokens → 401).
- Their existing jobs stay owner-scoped; do not delete them without the owner's decision.

### 8 · Emergency shutdown of the public API

Owner only: `modal app stop renderlab-api`. Effects: all `/v1` calls fail; submitted GPU work continues and settles into receipts; nothing is lost. Bring back with a redeploy from `main`, then rerun the anonymous [live checks](AUTH-READINESS.md#b2-production-api-live-checks---2026-12-09).


## Website and email-link page

`https://renderlab.faresuniform.uk` is Vercel project `renderlab` (team `faresmohamedsalah10-1681`). It serves only a static "Under development" page and, since 2026-12-09, the temporary email-link page `/auth/confirm`.

| Item | Value |
|---|---|
| Source | [site/](../../site/vercel.json) in main (copy also on branch `maintenance/placeholder-20261209`) |
| Live deployment | `dpl_97JfNFzebR7VVLjXSX7JHqBqu9m8` (promoted 2026-12-09) |
| Roll back to | `dpl_834qJpuC54yFW7S8h4txo1Cc2EX2` (placeholder only) — promote it in Vercel |
| How to deploy | Git pushes are cancelled by the project; upload the `site/` files as a preview deployment, check it, redeploy with target production, then promote |
| Page behaviour | Reads `token_hash` + `type`, removes them from the address bar, verifies only after the user clicks **Confirm**; recovery asks for a new password (15+ chars) then signs out everywhere; tokens never stored |
| Headers on `/auth/*` | `no-store`, `no-referrer`, frame deny, CSP: own scripts only, connects only to Supabase |
| Live-checked | Page, headers, fake link, and a [real reset email](AUTH-READINESS.md#e2-email-link-page-live-test---2026-12-09) end to end (2026-12-09) |

## After any incident

1. Modal closeout: app list + container list; stop only exact, owned, obsolete **ephemeral** apps.
2. Record in the handoff: what happened, evidence (attempt rows, logs, journal paths), what was and wasn't verified.
3. Never claim a recovery that was not observed settling.

## Not yet covered

| Gap | Status |
|---|---|
| Production batch stop live check | 🟢 passed 2026-12-09 ([evidence](AUTH-READINESS.md#b2-production-batch-stop---2026-12-09)) |
| Production media delivery at scale (signed links / CDN) | ⚪ [B3](AUTH-READINESS.md#active-to-do-list) (on hold) |
| Automated alerting on API 5xx / stuck jobs | ⚪ [P2](AUTH-READINESS.md#active-to-do-list); inspection is manual until then |
| Abrupt GPU host loss before output | 🟠 handled as uncertain + recover; not live-proven → [P3](AUTH-READINESS.md#active-to-do-list) |
| One history writer (`renderlab-history`, max 1 container, no concurrency) holds for a whole render, so other users' library reads and new renders queue behind it | 🟠 found 2026-12-09 while building stages; not yet measured with two users. Shown honestly as `queued` → [P1/P4](AUTH-READINESS.md#active-to-do-list) |

## Library index (P1)

- Rows in `renderlab_library.runs` are a copy; the history volume is the truth. Rebuild any time: `history_action({"action":"library_reconcile"})` (also daily 03:10 UTC via `library_reconcile_daily`).
- If the index is down, the API falls back to the writer automatically (slower, still correct).
- Writer login: Modal secret `renderlab-library-db`; rotate with `auth-runtime/library_writer_credential.py` (outside Git). [Evidence](P1-LIBRARY-INDEX.md)
