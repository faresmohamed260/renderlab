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

- [x] E1 — Resend code-based password recovery: live recovery, password change, old-password denial, session revocation and replay denial passed. Production link/cross-device confirmation and recovery UI remain E2 release gates.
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

## E1 live recovery result — 2026-12-07

Owner completed recovery QA in Brave using a retained verified email/password QA account. Independently inspected browser results: all 18 checks passed after one initial input-validation rejection (original-password match/distinct new-password guard), followed by corrected submission. Recovery email accepted and code received/verified, same owner confirmed, password update succeeded, global signout succeeded, old original and recovery tokens returned 401, old password rejected, new password signed in to same owner, new session returned 200 then 401 after signout, used recovery code rejected. Server status-only logs corroborate original/recovery/new session acceptance and revocation; Supabase confirms three verified accounts, zero active sessions and zero MFA factors. Password changed only on the selected QA account. No credentials or codes recorded. Local QA server stopped and port 8769 closed; no temporary redirect was needed. Device used to read email was not independently verified. Production password reset links and confirmation routes still return 404 at last probe; do not claim mobile production links, recovery with enrolled MFA, notification delivery, or full E2 qualification passed. Keep A7 manual linking disabled pending production safeguards. Next: E2 email integration preparation and qualification, then authenticated generation/media.

## E2 preparation — signup email and cross-device confirmation (2026-12-07)

Dashboard inspection: signup confirmation was still the default unbranded link-only template. Replaced it with a RenderLab dark branded, responsive, table-based code-first email retaining the existing provider ConfirmationURL. Subject changed from Confirm your email address to Confirm your RenderLab email. No externally loaded logo in the new template: the existing public logo URL /renderlab-mark.svg returns 404, along with /auth/confirm and /settings/password. Original and revised signup sources are retained as [rollback](email-templates/signup-original.html) and [current](email-templates/signup.html); source uses template placeholders only. Save and dashboard preview verified. Existing Resend SMTP, mandatory email confirmation, OAuth settings and redirect allowlist unchanged. Relevant security-notification toggles (password/email changed, identity linked/removed, MFA added/removed) verified enabled; actual notification delivery not independently qualified.

Local loopback-only signup QA is running in existing Brave tab, with pinned SDK, explicit new email/alias, signup confirmation gate, password login denial before confirmation, optional resend with local 60-second minimum, code verification, same-owner authenticated native reads, fresh password login, signout and replay rejection. No new redirect needed and no test account created by preparation. Asset responses 200, anonymous session 401, syntax checks and browser controls verified. Owner manual phone/email test pending. Baseline three verified accounts and zero sessions. Stop local server and record results after qualification.

Production E2 release gates remain open: implement the actual Stitch signup/recovery code screens; preserve exact HTTPS callback destinations on the approved domain; use purpose-bound one-time verification with an explicit user action to avoid automatic link-scanner consumption, fixed internal redirects only, no credential/query logging, no third-party scripts on confirmation routes, no-cache and no-referrer; test expiry/replay/resend limits and account enumeration behavior. Google OAuth retains separate PKCE callback semantics. Verify Resend sending-domain status, authentication DNS, tracking/link rewriting disabled for auth mail, actual mobile/desktop inbox rendering, and security notification delivery. Publish a supported HTTPS brand asset or use text branding consistently; do not switch live link targets to nonexistent routes. Production site remains placeholder and no public frontend deployment or DNS changes were made. A7 stays disabled.

## E2 signup code result and repeatable QA mailbox

Owner authorized use of their Gmail inbox for RenderLab-specific QA and requested reducing manual testing. Dedicated Gmail plus-alias chosen instead of deleting/recreating the primary Google-linked user, preserving immutable owner identity. Exact alias and locally generated QA password metadata are maintained only outside the repository in the WANDA auth-runtime directory; password encrypted with Windows user-scope DPAPI. Restrict mailbox access to exact QA recipient, RenderLab subject and the current test message. No personal email addresses, passwords, tokens or codes in repository evidence.

Automated public signup accepted with confirmation required; Gmail connector found the newly delivered branded email to the exact alias; unconfirmed password sign-in denied. Actual signup verification code was accepted and authenticated backend session matched the new owner; logout and old-token denial passed; code replay rejected. Supabase confirms four total retained users, new alias verified, primary user preserved, zero active sessions. Fresh-password login/native read follow-up was blocked by the execution tool before running and remains unqualified for this new alias; previous manual account tests remain valid. This proves email delivery and device-independent code confirmation via API/Gmail, not physical phone rendering or production callback correctness. No resend, security-notification delivery, tracking/DNS or enrolled-MFA recovery qualification claimed. Temporary QA server stopped; no public deployment, redirect changes or account deletion. Keep E2 production email gates and A7 manual-linking safeguards open.

Reuse the dedicated test account for allowed future QA and fresh aliases for new signup tests. Before any reset/deletion, verify the exact QA owner and native history/archive state; never reset the primary Google-linked identity or remove other user data. Tool access limitations still apply; do not bypass blocked actions.
