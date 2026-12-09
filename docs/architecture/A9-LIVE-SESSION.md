# A9 live session — runbook

[Dashboard](../README.md) | [Checklist](AUTH-READINESS.md) | [Handoff](../../HANDOFF.md) | [Host setup pattern](PROTECTED-HOST-SETUP.md)

**Status (2026-12-09): 📝 Planned, not run.** A9 is fully built (parts 1, 2, 3a, 3b). This single session proves it with real sign-ins, real Storage and R2 calls, and one real account deletion. Completing it moves A9 to 🟢, giving **12/15**.

```mermaid
flowchart LR
  P[🔧 Prep<br/>agent, no owner] --> S[🔑 Setup<br/>owner, ~10 min]
  S --> D[🚀 Deploy<br/>agent, owner approves]
  D --> T[🧪 Test flows<br/>owner signs in, agent verifies]
  T --> X[🗑️ Throw-away purge<br/>agent]
  X --> C[🧹 Closeout<br/>agent]
```

## 1. Prep — agent, before the session (no owner needed)

| # | Item | Done when |
|---|---|---|
| P1 | Export download endpoint on the trusted host: check ownership through the user's own `renderlab_exports()` (ready and not expired), then return a presigned R2 link that never outlives the 7-day expiry. | Offline tests pass |
| P2 | Loopback QA page `a9_account_qa` (same pattern as A7/A8, outside Git under `auth-runtime`). It uses the publishable key only, has one button per flow below and writes a journal. | Page loads on `127.0.0.1`, no secrets in it |
| P3 | Re-run the part 3a rolled-back suite (39 checks) against the current functions. | 39/39 |
| P4 | Pre-flight: Modal app/container list, Supabase advisor, user/session/object counts recorded as the "before" baseline. | Baseline in journal |

## 2. Setup — owner (~10 min)

Secret values never go in chat, Git or the QA page.

| # | Owner action | Why |
|---|---|---|
| O1 | Supabase dashboard → **API keys** → create a new **secret key** named `renderlab-account-worker`. | Lets the worker remove profile photos through the Storage API (SQL deletes are blocked) |
| O2 | Approve the worker role credential. **Either** the agent rotates `renderlab_account_worker` to LOGIN with a generated password stored DPAPI-encrypted under `auth-runtime` (the job-writer pattern), **or** you set it in the SQL editor. | Database access limited to the worker steps only |
| O3 | [Modal Secrets](https://modal.com/secrets), environment `main`: create **`renderlab-account-worker`** with `RENDERLAB_SUPABASE_REF`, `RENDERLAB_SUPABASE_SECRET_KEY`, `RENDERLAB_ACCOUNT_WORKER_DSN`, `RENDERLAB_ACCOUNT_WORKER_DB_CA_PEM` (the same project CA as the auth host). | The worker reads these at run time |

DSN format (placeholder, not a secret): `host=aws-1-eu-west-1.pooler.supabase.com port=5432 dbname=postgres user=renderlab_account_worker.rashyleshocuvpgcooxy password=… sslmode=verify-full`.

## 3. Deploy — agent, with the owner's go-ahead

| # | Deploy | Check |
|---|---|---|
| D1 | `renderlab-history` with `account_purge` / `account_runs` (an additive change; existing actions are unchanged). | Existing `list`/`get` still answer; unknown actions still refused |
| D2 | `renderlab-account-worker` (cron every 15 min, 1 container, no web endpoint). | One manual pass returns an empty summary; DB role check passes |
| D3 | Protected auth host with the P1 download endpoint and the temporary localhost redirect for the QA page. | Anonymous access denied |

## 4. Test flows — owner signs in, agent verifies the database after each

Use the existing test accounts (all test-only). The owner types every password and 2-step code; the agent never does.

| # | Flow | Owner does | Expected | Agent verifies |
|---|---|---|---|---|
| T1 | Sign in (email + password) | Sign in | Session active | `signed_in` event, 1 session |
| T2 | Turn on 2-step, create backup codes | Scan the QR code, enter a code | 10 codes shown once | 10 hashed codes, `mfa_enabled` |
| T3 | Use a backup code | Sign in, choose "use backup code" | Signed in; 2-step removed, other devices out | 9 left / 0 factors, event recorded |
| T4 | Devices | Sign in on a second browser; revoke it | Second browser signed out at once | Session gone |
| T5 | Profile name and photo | Set a name, upload PNG, replace, remove | Owner-only signed URL works; others get 403 | 1 object, then 0 |
| T6 | Email change | Change email; confirm in **both** inboxes | New email active, alert email received | `email_changed` |
| T7 | Password change | Change right after signing in, then change again using the emailed reauthentication code | Both paths work; alert email received | `password_changed` ×2 |
| T8 | "Require current password" (still off) | Turn on only if T7 and the forgot-password reset both work | Reset still works | Setting recorded |
| T9 | Export | Request export; wait ≤ 15 min; download | Zip opens: `account.json`, photo, history | `ready`, link expires ≤ 7 days |
| T10 | Delete and cancel | Request deletion, then cancel | Locked at once, then unlocked | Request gone, both events |

## 5. Throw-away purge — agent

| # | Step | Expected |
|---|---|---|
| X1 | Owner creates **one** throw-away account (or picks an existing test account they agree to lose). | Named explicitly in the journal |
| X2 | Owner requests deletion from the QA page. | Locked; other devices out |
| X3 | Agent moves only that account's request back 8 days (test-only admin step, logged). | `purge_after` passed |
| X4 | Next worker pass: history, photo and export files removed, account deleted. | Account, identities, sessions, events, profile, exports gone; other accounts untouched |

## 6. Safety and rollback

- Stop the worker: `modal app stop renderlab-account-worker`, then set the role back to NOLOGIN. Nothing else depends on it.
- The history change is additive; if D1 misbehaves, redeploy the previous commit.
- Never force an unsettled job, never resubmit, and never touch the 7 existing job receipts.
- If any check fails, stop and record it; do not change data to make it pass.

## 7. Closeout — agent

Record in the handoff and the [checklist](AUTH-READINESS.md): final Modal app/container list; stop the QA server; remove the temporary redirect while keeping the 2 production redirects; revoke the extra sessions; final users/sessions/objects/exports counts; advisor result; journal path. Then move A9 to 🟢 (12/15). Next milestones: B3 → B2 → E2.

## Decisions needed from the owner

| Decision | Options |
|---|---|
| Worker credential (O2) | Agent rotates it into DPAPI storage **or** you set it yourself |
| History purge proof (X4) | Purge an account with **no** jobs (free) **or** first run one small GPU job for it (paid, a few cents) to prove job deletion end to end |
| When | Any time; about 45–60 min with you present for T1–T10 |
