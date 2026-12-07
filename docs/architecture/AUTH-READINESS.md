# Authentication and backend readiness — active checklist

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Account specification](ACCOUNT-SETTINGS.md) | [Live evidence](AUTH-LIVE-QUALIFICATION.md)

Updated 2026-12-07. This checklist supersedes older checkpoint next-step lists; historical evidence remains intact.

| Item | State |
|---|---|
| Supabase identity boundary, own-session RPC, read-only ASGI API | Implemented; live qualified |
| Email/password signup, confirmation on WANDA, sign-in, refresh, logout | Live qualified |
| TOTP enroll, challenge on fresh login, removal | Live qualified |
| Native and authenticated cross-account record/action isolation | Live qualified; native file isolation passed, API media delivery not yet enabled |
| Google signup, PKCE sign-in, automatic verified-email continuity | Live qualified |
| Google manual unlink/relink | QA passed only; production disabled |
| Apple sign-in | Removed by owner |
| QA archive and redirect cleanup | Complete; three retained test accounts, zero active sessions at last closeout |

## Active to-do list

- [ ] E1 — Resend and password recovery: qualify actual recovery, password change, old-password denial, session revocation, replay denial; cross-device confirmation/recovery and production callback readiness.
- [ ] E2 — Authentication email production integration: verify custom SMTP/sender and delivery, mobile/desktop rendering, notification templates, tracking behavior, recovery and confirmation destinations, expiry/rate limits and security notifications. Existing site returns placeholder at / and HTTP 404 at /auth/confirm and /settings/password; do not claim mobile links fixed until deployed and tested.
- [ ] A7 — **Manual linking is disabled until production security safeguards are finalized.** Keep Supabase manual linking disabled and do not expose the production account-link controls until recent authentication and AAL2 when enrolled are enforced, at least one genuinely usable method is retained (including Google-only accounts), direct provider API bypass behavior and concurrency are checked, cross-owner/duplicate-link attacks are rejected, and security event/notification plus re-login/revocation are qualified. Local QA guard is not a production authorization boundary.
- [ ] A8 — Google+MFA combination and production OAuth callback qualification.
- [ ] A9 — Remaining account settings: profile/avatar, secure email/password change, recovery codes, devices/sessions, export/deletion and audit notifications; see account specification.
- [ ] B1 — Authenticated generation, recovery, batch and private media delivery; prove owner isolation and no unauthorized GPU work.
- [ ] B2 — Production runtime/origin/deployment qualification, then Stitch integration.
- [ ] B3 — Storage transfer and thumbnail/cache optimization; benchmark before adoption.

Do not enable unqualified mutations or restore retired frontend code. Preserve the existing Resend and Google credentials, mandatory email confirmation and Google/email-only provider scope.

## E1 preparation — 2026-12-07

Existing Resend SMTP and branded templates preserved. Dashboard confirms password-change, email-change, identity link/unlink and MFA added/removed notifications enabled; phone notification disabled. Public site is an under-development placeholder, with confirmation and password settings routes returning 404. Existing recovery email used a token-hash link to that route. Added one-time code fallback to the existing recovery template via dashboard; save verified. [Original](email-templates/recovery-original.html) and [updated recovery template](email-templates/recovery.html) contain placeholders only. Existing subject, brand, link and SMTP unchanged. No new redirect, no production frontend deployment. Signup confirmation template remains unchanged; add cross-device confirmation fallback and qualify future production HTTPS routes separately.

Temporary local QA page running on 127.0.0.1:8769; verified HTTP 200 assets, anonymous session 401 and browser controls. Uses pinned SDK and direct provider requests; owner must choose an existing verified email/password QA account with real inbox. Checks original identity, recovery code, unchanged owner, password update, global signout, old-token/old-password denial, new-password login and code replay denial. Actual email receipt/code verification/password reset still pending owner manual test. No passwords, codes or tokens logged; no account changed yet. Stop local server after qualification.
