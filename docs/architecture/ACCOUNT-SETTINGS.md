# Account settings — backend specification

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Existing app contract](APP-ABSTRACTION.md)

**Status: Authentication foundation and read-only ASGI API implemented; own-session RPC deployed — 2026-12-07.** Live signup, desktop email confirmation, password/session lifecycle, two-account access and TOTP challenge passed; live cross-account record/action denial passed; authenticated media delivery, generation and production deployment remain unqualified. See [latest live evidence and deferred email improvements](AUTH-LIVE-QUALIFICATION.md). Account features and external Stitch integration remain pending.

| Section | Required features |
|---|---|
| Profile | Upload/replace/remove avatar, edit display name, change email with verification |
| Security | Set/change password, two-factor authentication, single-use recovery codes |
| Connected accounts | Link/unlink Google; protect last usable sign-in method |
| Devices and sessions | Current device, active sessions, last activity, revoke individual sessions, sign out everywhere |
| Privacy and data | Request and download personal data export |
| Danger zone | Permanently delete account and associated data |

Preferences and storage are separate. No subscriptions, billing, credits, paid plans, upgrades or usage limits.

## Authentication and security

- Sign-up, sign-in, sign-out, email verification, verified email change, password reset and recovery.
- Google OAuth with server-side assertion validation, PKCE/state/nonce as applicable. Explicit authenticated linking; no silent linking via unverified email.
- Prefer managed authentication and MFA primitives. Proposed MFA: authenticator-app TOTP; recovery codes random, hashed, single-use, rate-limited, shown once and atomically replaced. Verify provider capability first. OAuth-only accounts must work without passwords.
- Recent authentication for sensitive changes, MFA/recovery codes, identity linking/unlinking, global revocation, export and deletion. Security events and notifications for new-device login and sensitive changes. Generic unauthenticated recovery responses.
- Secure session transport and rotation, redirect allowlist, CSRF protection for cookie sessions, rate limiting, input validation, owner checks, consistent safe errors; never log credentials or tokens. Define expiration and actual revocation latency.

## Ownership and logical records

The authenticated server boundary must derive immutable internal owner scope from validated identity, not browser input. Preserve trusted native Modal history_action owner/key, durable reservations, cancellation, duplicate protection, R2 verification and recovery. Never expose privileged Modal/R2 credentials. Audit historical owner mapping before migration; never automatically reassign data.

| Record | Logical fields |
|---|---|
| Profile | Immutable user ID, display name, private avatar ref, timestamps; email from identity authority |
| Identity | User ID, provider, unique provider subject; provider-managed credentials |
| Session | Session ID, user ID, safe device label, creation/last-seen/expiry/revocation, provider reference |
| Security event | User ID, type, time, minimal safe metadata; no secrets |
| Export request | ID, owner, state, timestamps, private artifact ref, expiry, retry/error |
| Deletion request | ID, owner, state, timestamps, cleanup checkpoints, retry/error |

Logical requirements, not physical schema. Reuse provider-native records, enforce default-deny owner-scoped access and server-only privileged mutations. Validate avatar type/content/size; private objects and short-lived authorized URLs; clean replaced avatars.

## Server operations (proposed, not frozen routes)

Profile read/update and avatar upload/finalize/remove; email change and password change/reset; MFA enroll/verify/disable and recovery-code regeneration; identity list/link/unlink; session list/revoke/revoke-all; security event history; export request/status/download; deletion request/status. All must enforce appropriate authentication, ownership, reauthentication, validation and safe errors. Reconcile actual service contracts before coding.

## Export and account deletion

Export profile/account information and owner-scoped application metadata/media according to a final manifest. Exclude secrets and other owners' data. Durable asynchronous generation, verified private artifact, expiring authorized download and expiry cleanup.

Deletion: confirm irreversible scope and reauthenticate; durably register request, block new work, revoke sessions, settle or safely cancel active jobs, enumerate owner data, remove verified eligible R2 objects and application records, remove provider identity, verify cleanup. Idempotent retries and resumable checkpoints across services. Preserve guarded/uncertain history safeguards; unresolved work remains blocked/pending, never reported deleted. Do not delete shared models or other owners' resources. Define backup and minimal audit retention before launch.

## Implementation sequence and tests

1. Audit existing owner mapping, history/storage contracts; choose auth provider/session strategy and migration; verify Google OAuth prerequisites, email delivery, MFA/recovery support.
2. Auth lifecycle and trusted owner boundary: cross-owner denial, invalid/expired tokens and caller owner override rejection.
3. Profile and avatar: invalid uploads, email conflicts, verification and unauthorized access.
4. MFA, linked identities, sessions and alerts: replay prevention, last-method protection, rate limits, OAuth-only accounts, revocation enforcement.
5. Export/deletion: expired links, partial-failure retries, concurrent jobs, cross-owner denial, blocked guarded actions and end-to-end cleanup.
6. Integrate the external Stitch UI after backend qualification; test all controls and loading/error/empty states and destructive confirmations.

Open decisions: runtime server boundary, registration policy, MFA/recovery implementation, session TTL/inactivity policy, email delivery, export manifest/retention and deletion/backup policy. Supabase Auth is the selected foundation candidate, using the existing project; no production configuration was changed.

## Auth-first foundation (2026-12-07)

[Server-only identity adapter](../../model-infra/auth_boundary.py) | [Offline tests](../../model-infra/test_auth_boundary.py)

- Existing managed RenderLab Supabase project (eu-west-1) is healthy. Read-only audit: zero public tables, users, sessions and identities. Email auth/signup enabled with verification; anonymous, Google and Apple sign-in disabled. Security advisor returned no lints. No schema or user data changed.
- Use the provider's authenticated user endpoint with a publishable key, exact bearer, fixed project HTTPS origin, no redirects, bounded response and timeout. Reject invalid, anonymous, unverified, expired or cross-project identity, and require AAL2 for enrolled MFA. Never trust client-supplied owner or editable metadata.
- Owner format: supabase:<project-ref>:<immutable user UUID>. Preserve existing native owner scopes; never automatically assign historical archives to the first sign-in. Stable action keys and existing app resolver remain authoritative.
- Strict allowlist for app catalog, validation, submission, inspection, recovery and scoped history reads. Legacy native submission, arbitrary graph/owner overrides and deletion are not exposed. No public endpoint implemented yet.
- Mandatory server-side session callback: parameterized SQL checks session ID and user ID, expiry, assurance, banned/deleted user, verified MFA and excludes delegated OAuth client sessions. Missing session and lookup outage fail closed. The initial restricted direct database-login proposal is superseded by the caller-scoped RPC below. No runtime database password, admin API key, or general Auth table access is needed.
- Verified offline with 12 targeted auth tests, all 151 Python regressions (including those 12), 22 Node regressions and seven workflow manifests; documentation validation passed. Live provider rejected a malformed signed-token-shaped bearer and live SQL returned false for a nonexistent synthetic session. No positive sign-in or real token test yet. No account, SMTP, Google/Apple OAuth, MFA enrollment or recovery codes provisioned.
- Provider documentation: [user sessions](https://supabase.com/docs/guides/auth/sessions), [MFA](https://supabase.com/docs/guides/auth/auth-mfa), [identity linking](https://supabase.com/docs/guides/auth/auth-identity-linking). Native TOTP and linking supported; application recovery-code implementation and individual session management require further capability verification. Platform account recovery codes are not evidence of app-user support.

## Runtime API and own-session qualification — 2026-12-07 (historical checkpoint)

[ASGI API factory](../../model-infra/auth_api.py) · [API tests](../../model-infra/test_auth_api.py) · [Initial applied SQL](../../model-infra/auth-session-reader.sql) · [Current applied RPC SQL](../../model-infra/auth-own-session-rpc.sql) · [Runtime dependency pins](../../tools/requirements-auth.txt)

- FastAPI runtime: GET /health (liveness only), GET /v1/session, POST /v1/actions. Explicit HTTPS/loopback origin allowlist; no cookie credentials, no caching, strict JSON and bounded body; safe errors. Only app_catalog, app_validate, app_get, list, get and batch_get are enabled. Generation, recovery, file download, delete and other mutations stay disabled until qualification. Existing native owner and action protections remain authoritative. No public runtime deployed.
- Supabase migration 20261207125301 created a private session checker and restricted reader role. Tool blocked use of the encrypted database credential; role was returned to NOLOGIN, password cleared, unused local encrypted file removed. Superseding migration 20261207130914 uses the same verified caller bearer through an authenticated-only zero-argument public SECURITY INVOKER RPC, with a private SECURITY DEFINER implementation bound to auth.uid(), session_id and assurance claims. It returns a boolean only; public and anonymous execution are revoked, private schema is not exposed to the Data API, and the runtime never uses database or service-role credentials. The retired reader role has no login or function/schema access.
- Verified on live project: anonymous public RPC HTTP 401; private schema HTTP 406; malformed bearer HTTP 401. SQL transaction with simulated JWT claims and authenticated role returned false for missing session, cross-owner target and assurance mismatch. Verified grants: authenticated has only the required function/schema access, not auth.users or auth.sessions reads; anon/service_role/retired reader have no function access. Security advisor: zero findings.
- Dashboard created two exact, auto-confirmed synthetic example.com test accounts (no email delivered). The live sign-in tool call was blocked before execution. Both were removed by exact UUID/email; users, identities and sessions verified zero. No actual successful access token, refresh, sign-out revocation latency or MFA enrollment qualified. The live database denial tests are not positive real-token qualification.
- Offline security and ASGI tests: 22 passed, included in 161 Python regression tests; 22 Node tests, eight creative app manifests, seven workflows and all documentation checks passed. No production inference or Stitch changes, no GPU work, no runtime deployment.
- Runtime configuration (server only): RENDERLAB_SUPABASE_REF, RENDERLAB_SUPABASE_PUBLISHABLE_KEY, RENDERLAB_AUTH_ALLOWED_ORIGINS, existing server-side Modal credentials. Install tools/requirements-auth.txt; from model-infra use `python -m uvicorn auth_api:build_runtime --factory --host 127.0.0.1` for an explicitly authorized local qualification. Do not expose publicly yet. Deployment runtime/host, origin, registration policy, email delivery and positive live-token tests are unresolved. Supabase session existence establishes explicit sign-out revocation per provider docs; expiry/inactivity settings and revocation latency require live testing. The free project does not have Pro-only lifetime/inactivity controls.

**Next gate at that checkpoint:** perform positive two-user live token and refresh/logout/MFA tests through an authorized ordinary sign-in flow, qualify native CPU catalog/history ownership without GPU, configure SMTP and approved OAuth client IDs/secrets/redirects. Only then enable generation/recovery and wire Stitch. Apple/Google provisioning requires actual provider credentials and approved domains; do not invent these or change email verification policy to force a test.


## Manual live password and session qualification — 2026-12-07

Owner manually signed in, refreshed, and signed out in Brave using a temporary test page bound exclusively to 127.0.0.1:8769. The browser sent credentials directly to Supabase HTTPS; the read-only local API used the real provider and native Modal history service. No credential, access token, refresh token, private response payload or user email was collected for this record. Evidence from sequential local server HTTP status logs and aggregate Supabase counts:

| Check | Observed | Outcome |
|---|---|---|
| Anonymous session | GET /v1/session 401 | Pass |
| Password sign-in and live session | GET /v1/session 200; verified account with sign-in and active session | Pass |
| Catalog | POST /v1/actions 200 | Pass |
| Owner-scoped history | POST /v1/actions 200 | Pass |
| Caller-selected owner | POST /v1/actions 400 | Pass |
| Session refresh | Subsequent GET /v1/session 200 after owner clicked refresh | Pass |
| Sign-out and old bearer rejection | Subsequent GET /v1/session 401; zero active sessions | Pass |

This is a single-account qualification, not proof of live cross-account isolation or the MFA lifecycle. The owner-created test account remains; no user data deleted. The test harness is local-only under the existing WANDA homelab auth-runtime directory; no retired frontend reintroduced and no production deployment. Session refresh identity equality was checked in the browser code; server status logs independently confirm the refreshed request succeeded, but do not record user IDs or the browser's equality assertion. The previously recorded 161 Python and 22 Node offline tests remain historical evidence; this pass changed documentation only.

**Next:** two-account live isolation and MFA enrollment/challenge qualification; SMTP/actual email confirmation and approved social providers; production origin/runtime, then qualified generation/recovery integration. Do not enable mutations prematurely.


## Self-service signup and two-account qualification — 2026-12-07

The owner explicitly included signup in the auth milestone. Live Auth settings confirmed email signup enabled, email confirmation required, anonymous/Google/Apple disabled. Dashboard audit confirmed existing custom Resend SMTP enabled with RenderLab sender, the signup template uses the provider confirmation URL, and authenticator-app TOTP is already enabled (one factor per user; AAL1 challenge timeout enabled). SMTP delivery itself is not yet qualified. Do not provision a second SMTP service or change the existing sender/secret. Do not turn off email confirmation to make testing pass.

Production integration contract (provider-managed, no duplicate password database):

| User action | Supabase client operation | Application behavior |
|---|---|---|
| Create account | signUp with email/password and allowlisted confirmation redirect | Show generic check-inbox state; do not admit an unverified account or claim delivery from request acceptance alone. |
| Resend confirmation | resend with signup type | Respect provider rate limits; avoid account enumeration. |
| Confirm email | Provider verification link, then approved PKCE callback | Validate the callback, exchange the authorization code with its original verifier where applicable, then verify server session. No arbitrary next URL. |
| Sign in | signInWithPassword | Hold session securely; require verified identity and active own-session RPC at the backend. |
| MFA challenge | mfa.listFactors and challengeAndVerify | Require successful AAL2 backend verification for accounts with a verified factor; password-only session must not access application data. |
| Enroll/remove MFA | mfa.enroll, challengeAndVerify, unenroll, refreshSession | Protect sensitive settings with recent-auth and AAL2 policy; do not log QR, secret or code. Recovery-code lifecycle remains separate. |
| Reset forgotten password | resetPasswordForEmail, approved PKCE recovery callback, updateUser | Generic request response, verified recovery/session context, password update and session policy; not yet qualified. |
| Refresh/logout | refreshSession, signOut | Verify session after refresh, reject old bearer after sign-out. |

Temporary QA harness outside the repository at B:/homelab/renderlab-inference/auth-runtime serves only 127.0.0.1:8769; separate client instances for A and B with in-memory sessions, pinned Supabase JS 2.120.0 and lockfile (npm audit: 0 vulnerabilities). Existing browser tab refreshed and controls verified. Real signup uses PKCE request; exact local redirect http://127.0.0.1:8769/confirmed was added to the Supabase allowlist for the test only; original production Site URL and two existing redirects preserved. Confirmation template, SMTP, MFA and other provider settings unchanged. QA callback discards code by redirecting to a fixed local result page and requires manual password login to prove email confirmation. This is not the eventual production PKCE callback; no credential/code/query logged. Synthetic callback tested, path-only logs confirmed, assets HTTP 200, anonymous backend HTTP 401.

Pending owner manual steps: sign in to A, create B using an inbox the owner controls, receive/click confirmation and sign in to B, compare distinct verified user IDs and real native reads, reject each supplied foreign owner, check cross-account records only if available, enroll/test TOTP on B, re-login and challenge, remove QA factor if requested, sign out both. No production mutations or new auth account created by this setup pass. Do not mark two-account record isolation passed merely from two empty lists. After the tests, remove the exact temporary redirect and stop the local QA process; preserve the existing owner-created accounts unless asked to delete. Social sign-in and production runtime remain pending. Reference [password authentication](https://supabase.com/docs/guides/auth/passwords), [SMTP](https://supabase.com/docs/guides/auth/auth-smtp), [MFA](https://supabase.com/docs/guides/auth/auth-mfa/totp).

Google OAuth live existing-account sign-in and automatic verified-email continuity are now qualified; see [latest Google evidence](AUTH-LIVE-QUALIFICATION.md#google-oauth--existing-account-qualification-2026-12-07). New Google-only signup and explicit manual linking/unlinking remain separate qualification gates.

**Owner decision (2026-12-07):** Apple sign-in is out of scope, not a deferred requirement. Supported methods are verified email/password and Google OAuth. Apple remains disabled; no Apple developer account, credentials, UI option, or qualification work is required. Historical checkpoints describing earlier provider plans are retained as history.

New Google-only signup and QA manual unlink/relink are now live-tested; production manual linking remains disabled until server-side safeguards/direct API behavior are qualified. [Latest evidence](AUTH-LIVE-QUALIFICATION.md#google-account-lifecycle--live-result-2026-12-07).

The authoritative remaining-work list is [AUTH-READINESS.md](AUTH-READINESS.md), including explicit production manual-linking release gate A7.
