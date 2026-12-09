# A9 live session — runbook

[Dashboard](../README.md) | [Checklist](AUTH-READINESS.md) | [Handoff](../../HANDOFF.md) | [Host setup pattern](PROTECTED-HOST-SETUP.md)

**Status (2026-12-09): 🟢 Session complete. All tests passed except T8 (deliberately deferred). See [results](AUTH-READINESS.md#a9-live-session---2026-12-09).** A9 is fully built (parts 1, 2, 3a, 3b). This single session proves it with real sign-ins, real Storage and R2 calls, and one real account deletion. Completing it moves A9 to 🟢, giving **12/15**.

```mermaid
flowchart LR
  P[🔧 Prep<br/>agent, no owner] --> S[🔑 Setup<br/>owner, ~10 min]
  S --> D[🚀 Deploy<br/>agent, owner approves]
  D --> T[🧪 Test flows<br/>owner signs in, agent verifies]
  T --> X[🗑️ Throw-away purge<br/>agent]
  X --> C[🧹 Closeout<br/>agent]
```

## 1. Prep — agent, before the session ✅ done 2026-12-09

| # | Item | Result |
|---|---|---|
| P1 | `POST /v1/account/exports/{id}/link` on the trusted host (presigning moved to the worker app; see O3) ([auth_api.py](../../model-infra/auth_api.py)). It confirms the caller's own export is `ready` and unexpired using their own token (`renderlab_exports()`), derives the file path from the verified identity, and presigns a link that never outlives the 7-day expiry. A locked or signed-out account is refused. | 🟢 [7 offline tests](../../model-infra/test_export_link.py); 55 auth/worker tests pass |
| P2 | Loopback QA page `auth-runtime/a9_account_qa.{py,html,js}` (outside Git), port 8770. It has one button per flow T1–T10 and uses the publishable key only. Passwords and codes are typed by the owner and never stored or logged; the journal records event names only. With `--host`, it creates one temporary Modal proxy token in memory, forwards only the export-link call and revokes the token on exit. | 🟢 loads, no console errors; wrong host and unsigned log posts refused (403); relay stopped |
| P3 | Re-ran the part 3a rolled-back suite against the current functions. | 🟢 39/39 |
| P4 | Baseline in `auth-runtime/a9-baseline.json`: 4 users, 5 identities, 0 sessions, 0 factors, 0 storage objects, 0 profiles, 0 codes, 0 deletion requests, 0 exports, 7 job receipts, 5 security events, worker role cannot log in; Modal 3 apps, 0 containers. | 🟢 recorded |

## 2. Setup ✅ complete 2026-12-09

Secret values never go in chat, Git or the QA page.

| # | Owner action | Why |
|---|---|---|
| O1 | ✅ **Done 2026-12-09 (owner).** Supabase secret key `renderlab_account_worker` is in Modal secret `renderlab-account-worker` (`RENDERLAB_SUPABASE_SECRET_KEY`). Read-only preflight from Modal passed: key format, Storage API accepted it, avatars bucket private, DB login as the worker, R2 presign, history function found. Temporary apps were stopped with 0 tasks. | Lets the worker remove profile photos through the Storage API |
| O2 | ✅ **Done 2026-12-09 (agent, owner-approved).** `renderlab_account_worker` can now log in (connection limit 3, 15 s statement timeout). The random 48-character password was generated on this PC, stored DPAPI-encrypted (`auth-runtime/account-worker-credential.dpapi`) and saved in Modal secret **`renderlab-account-worker-db`** (DSN + pinned CA). Only its SCRAM hash was sent to the database; the password never appeared in chat, Git or logs. Login probe over the pooler (verify-full) passed; the role was refused on `auth.users`, `storage.objects`, deletion/job tables and user RPCs. | Database access limited to the worker steps only |
| O3 | ✅ **No longer needed (2026-12-09).** Download links are now presigned inside the worker app (`export_download_link`, which already holds the R2 secret). The host calls it after its ownership check and holds no R2 key. | — |
| O4 | ✅ **Merged into O1.** The project reference is in code (not a secret), and the database part is in `renderlab-account-worker-db`. | — |

The database DSN is already stored in `renderlab-account-worker-db`; nothing to copy.

## 3. Deploy ✅ done 2026-12-09 (owner: "Yes, deploy now")

| # | Deploy | Check |
|---|---|---|
| D1 | ✅ `renderlab-history` redeployed with `account_purge` / `account_runs`. | 🟢 `list` answers; `account_runs` for an unknown owner returns `[]`; an unknown action, an extra envelope field and a bad owner are all refused |
| D2 | ✅ `renderlab-account-worker` deployed (was cron every 15 min; daily at 02:40 UTC since 2026-12-09, v2; 1 container, no web endpoint). | 🟢 manual pass returned `{deletions: [], exports: [], expired: 0}`; DB role check passed inside the pass |
| D3 | ✅ `renderlab-auth-qualification` redeployed with the download endpoint (`RENDERLAB_EXPORT_LINKS=worker`; no R2 key on the host). **Before T6/T7, owner:** Supabase → Authentication → URL Configuration → add `http://localhost:8770/**` as a temporary redirect URL (remove at closeout). | 🟢 anonymous `/health` and download-link calls refused (401). An authorized health check runs at session start through the QA relay |

## 4. Test flows — owner signs in, agent verifies the database after each

Use the existing test accounts (all test-only). The owner types every password and 2-step code; the agent never does.

| # | Flow | Owner does | Expected | Agent verifies |
|---|---|---|---|---|
| T1 | Sign in (email + password) | Sign in | Session active | `signed_in` event, 1 session |
| T2 | Turn on 2-step, create backup codes | Scan the QR code, enter a code | 10 codes shown once | 10 hashed codes, `mfa_enabled` |
| T3 | Use a backup code | Sign in, choose "use backup code" | Signed in; 2-step removed, other devices out | 0 factors; all codes removed with 2-step (trigger `record_factor_change`); reused code refused; events recorded. ✅ 2026-12-09 |
| T4 | Devices | Sign in on a second browser; revoke it | Second browser signed out at once | Session gone |
| T5 | Profile name and photo | Set a name, upload PNG, replace, remove | Owner-only signed URL works; others get 403 | 1 object, then 0 |
| T6 | Email change | Change email; confirm in **both** inboxes | New email active, alert email received | `email_changed` |
| T7 | Password change | Change right after signing in, then change again using the emailed reauthentication code | Both paths work; alert email received | `password_changed` ×2 |
| T8 | "Require current password" (still off) | Turn on only if T7 and the forgot-password reset both work | Reset still works | Setting recorded |
| T9 | Export | Request export; then run one manual worker pass (daily schedule); download | Zip opens: `account.json`, photo, history | `ready`, link expires ≤ 7 days |
| T10 | Delete and cancel | Request deletion, then cancel | Locked at once, then unlocked | Request gone, both events |

## 5. Throw-away purge — agent

| # | Step | Expected |
|---|---|---|
| X1 | Owner creates **one** throw-away account (or picks an existing test account they agree to lose). | Named explicitly in the journal |
| X2 | Owner requests deletion from the QA page. | Locked; other devices out |
| X3 | Agent moves only that account's request back 8 days (test-only admin step, logged). | `purge_after` passed |
| X4 | Next worker pass: history, photo and export files removed, account deleted. | Account, identities, sessions, events, profile, exports gone; other accounts untouched |

## 6. Safety and rollback

- Stop the worker: `modal app stop renderlab-account-worker`, then `ALTER ROLE renderlab_account_worker NOLOGIN`. Nothing else depends on it.
- The history change is additive; if D1 misbehaves, redeploy the previous commit.
- Never force an unsettled job, never resubmit, and never touch the 7 existing job receipts.
- If any check fails, stop and record it; do not change data to make it pass.

## 7. Closeout — agent

Record in the handoff and the [checklist](AUTH-READINESS.md): final Modal app/container list; stop the QA server; remove the temporary redirect while keeping the 2 production redirects; revoke the extra sessions; final users/sessions/objects/exports counts; advisor result; journal path. Then move A9 to 🟢 (12/15). Next milestones: B3 → B2 → E2.

## Decisions

| Decision | Outcome |
|---|---|
| Worker credential (O2) | ✅ Agent created it (owner: "you create it") |
| History purge proof (X4) | ✅ **Free option** (agent decided at owner's request, 2026-12-09): purge a test account with **no** jobs. No paid GPU run. Job deletion itself is covered by the existing qualified safe delete paths (B1a) and the offline purge tests. |
| When | Owner's choice, after O1; about 45–60 min with the owner present for T1–T10 |
