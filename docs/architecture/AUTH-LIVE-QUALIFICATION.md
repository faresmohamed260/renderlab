# Authentication live qualification — 2026-12-07

[Account specification](ACCOUNT-SETTINGS.md) | [Handoff](../../HANDOFF.md)

## Results

Owner completed manual QA in Brave on WANDA using two accounts, the real Supabase project and the existing read-only RenderLab API connected to native Modal history.

| Check | Evidence | Result |
|---|---|---|
| Self-service signup | Owner completed signup; two confirmed accounts in Supabase | Pass |
| Resend confirmation delivery | Owner received confirmation email | Pass on desktop |
| Confirmation callback | Local callback 303, result 200, subsequent sign-in 200 | Pass on WANDA |
| Distinct authenticated users | Two accounts, two active sessions belonging to distinct users | Pass |
| Native catalog/history | Both accounts returned HTTP 200 for both actions | Pass |
| Caller-selected owner | Both requests HTTP 400 | Pass |
| Actual foreign-record retrieval | No foreign record GET exercised | Pending |
| TOTP enrollment | One verified MFA factor, one AAL2 session | Pass |
| Access after MFA verification | HTTP 200 | Pass |
| Previous password-only access | HTTP 403 | Pass |
| Sign out of MFA account | Old session HTTP 401 | Pass |
| Fresh login before MFA | HTTP 403 | Pass |
| Fresh login after authenticator challenge | HTTP 200; AAL2 session confirmed | Pass |
| Old password-only session after challenge | HTTP 403 | Pass |

At this checkpoint two active sessions and one verified authenticator remain. Test-account cleanup is not authorized; retain accounts. Test factor removal and final sign-out checks remain pending. Keep the temporary local QA server and callback until those tests finish, then remove the exact temporary redirect without disturbing production URLs. No GPU, production API deployment, or Stitch changes. No credentials, tokens, emails, authenticator secrets or private response bodies recorded here.

## Deferred production email work

Owner explicitly requested a later Resend email improvement pass. The confirmation email worked on WANDA but its link did not open on the phone. The temporary QA loopback callback is a likely explanation; the precise phone error has not been independently inspected.

- Reuse existing Resend SMTP and preserve mandatory email confirmation.
- Replace the QA-only redirect with the approved publicly reachable HTTPS production confirmation/recovery destination and test cross-device verification (including Android).
- Review branded confirmation, resend, password recovery, email change and security notification templates and delivery behavior.
- Verify callback safety, link expiry/reuse, rate limits and actual delivery before production launch.

Remaining auth gates at that checkpoint: live foreign-record denial using distinct owned records, final factor removal/sign-out, password recovery, production email qualification, Google/Apple OAuth and production runtime integration. Do not enable generation mutations until qualified.

## Final QA closeout

Owner removed the test factor and signed out of both accounts. Browser results and server logs confirm factor removal/restored session HTTP 200, then both logout revocation checks HTTP 401. Supabase confirms two retained accounts, zero active sessions and zero MFA factors. An initial incorrect-password attempt during the two-account test was correctly rejected, followed by successful sign-in. The exact temporary localhost redirect was removed via the dashboard; the original site URL and both existing production redirects were preserved. The loopback QA server was stopped and port 8769 verified closed. No production API deployed. Actual cross-owner record denial, password recovery, production Resend/mobile confirmation, Google/Apple and deployment remain open.

## Real-record isolation qualification — preparation

Owner authorized real cross-account qualification. Both retained QA owners had empty native history before this pass. Two small synthetic remove-background jobs were submitted through the existing native creative app contract, one per owner, with distinct stable keys. Both settled successfully; native GET and app_get matched each owned record, and R2 output bytes matched manifest SHA-256. Native cross-owner list, get, app_get and file checks passed in both directions. No existing records modified. The local journal at B:/homelab/renderlab-inference/auth-runtime/isolation-records.json tracks exact owner/key/run/file/call identities; do not replay these jobs. The loopback-only browser QA now tests actual owned and foreign records/action keys with real authenticated sessions, then signs out both. Browser qualification pending owner manual sign-in. No public API deployment, new redirects, provider setting changes or UI integration. After qualification, remove only the two verified synthetic archives through native deletion and verify absence; preserve any ambiguous archive.

## Real-record isolation — passed

Owner signed into both QA accounts in Brave and completed the authenticated real-record test. Browser results independently inspected: both accounts listed exactly their own record, retrieved their own record and action, received null for the other account's record and action, and rejected caller-supplied foreign owner. All checks passed in both directions. Server logs confirmed ten read actions HTTP 200, two forged-owner requests HTTP 400, both final old-token checks HTTP 401, and account A still HTTP 200 after account B signed out. Supabase confirmed zero active sessions. Native file isolation was already verified during fixture preparation; authenticated API file delivery remains disabled and is not claimed qualified. The two exact journaled synthetic archives were removed through the native deletion contract; each record and file returned null, each app action reported deleted, and both histories returned empty. QA server stopped; port 8769 has zero listeners. Both owner-created accounts retained. No existing media modified, no production API deployment, no Stitch changes.

Remaining auth work: password recovery, production Resend/mobile email qualification, Google and Apple OAuth, authenticated generation/media integration and production deployment.

## Google OAuth — existing account qualification (2026-12-07)

Reused existing RenderLab Google Cloud project. Owner created dedicated RenderLab Supabase Web OAuth client with existing production origin and exact Supabase auth callback, and transferred its secret directly to Supabase. Google provider enabled; live authorize redirect to Google with correct callback verified. Existing verified email signup policy preserved. Owner authorized removal of failed Firebase experiment credentials: two auto-created OAuth clients (Android/web), two auto-created Firebase API keys (Android/browser) and Firebase Admin SDK service account removed; credential inventory verified new OAuth client and RenderLab-VGL API key/service account retained. Cloud project, Firebase registrations/data and other enabled APIs not removed or fully audited. No credentials recorded.

Temporary local QA harness used PKCE, tab-scoped code verifier, memory-only sessions and path/status-only logs. Owner completed Google sign-in and logout in Brave. All nine browser checks passed: anonymous denied, PKCE exchange, active session, Google identity, native catalog/history, forged owner denial, logout, old token revocation. Logs confirm session 200, both native reads 200, forged owner 400, final session 401. Supabase confirms two users unchanged, one Google identity linked to an existing email account with original user ID, zero active sessions. Automatic verified-email account continuity passed; new Google-only signup, explicit manual link/unlink, Google MFA combination and production callback remain untested. Exact temporary /oauth redirect removed; original site URL and two existing redirects preserved. Local QA server stopped. No production UI/API deployment. Remaining: Apple sign-in, deferred Resend/password recovery, account management link/unlink policy, authenticated generation/media and production runtime.

## Provider scope decision

Owner explicitly excluded Apple authentication on 2026-12-07. Email/password and Google are the supported sign-in methods. Apple stays disabled; prior references to Apple in historical checkpoints are superseded. Remaining Google-only signup and manual link/unlink tests, password recovery and production Resend/mobile qualification, authenticated generation/media and deployment remain open.

## Google account lifecycle — QA preparation

Baseline: two verified QA users, zero sessions, one existing Google+email linked account. Supabase manual linking was disabled; enabled temporarily for explicitly owner-authorized lifecycle QA, and re-added exact localhost /oauth callback. No other provider, nonce, anonymous or email-confirmation settings changed. Restore manual linking to disabled and remove the exact temporary redirect at QA closeout.

Loopback-only QA harness now supports signup with an unused Google identity, verifies the new Google-only owner and native catalog/history, then sign-out. Existing QA account disconnect/reconnect requires recent successful password login (five-minute local proof), verified email identity, at least two identities and explicit confirmation; after removing Google, same-owner password/session and local last-identity guard are checked. Explicit linkIdentity PKCE callback checks original user ID and both identities. Sign-out is global for the chosen QA account, not Google. No browser-stored bearer tokens, passwords or codes in server logs; only pending flow verifier and nonsecret expected owner in tab storage across redirects. Assets/callback HTTP 200, anonymous 401, syntax validation and no callback query logging passed. Browser page opened in existing Brave tab.

This harness is not a production linking authorization boundary. Last-method guard is client-side QA only; provider documents minimum two linked identities for unlinking. Production needs server-enforced recent-auth/usable-method policy and verification of direct provider API behavior before manual linking is enabled. No destructive last-identity test on a Google-only account. New signup, explicit unlink/relink and final logout remain pending manual QA. No new user or link mutations performed by setup; retain the QA accounts.

## Google account lifecycle — live result (2026-12-07)

Owner completed new Google signup, password-authenticated disconnect and explicit Google reconnect, and both logout steps. Supabase confirms three users (one new verified Google-only account), two Google identities, one email+Google account and the original owner still linked, zero active sessions. Status logs show new callback, verified session 200, both native reads 200, logout 401, original password session and post-disconnect session 200, reconnect callback/session 200 and final logout 401. Browser final results independently inspected: PKCE exchange, matching owner, manual relink preserving original owner and both identities, and session revocation all passed. Earlier signup/disconnect UI results were replaced by navigation; aggregate DB state, owner report and status logs corroborate the lifecycle. Last-method guard is local QA, not verified server-side by attempting destructive unlink. Google+MFA combination and production callback still unqualified.

Restored manual linking to disabled and removed exact temporary /oauth redirect; dashboard confirmed original site URL and both production redirects preserved. Local QA server stopped, port 8769 zero listeners. All three accounts retained. No deployment or changes to Stitch. Production manual linking must remain disabled until usable-method/recent-auth enforcement and direct provider API behavior are qualified. Next: password recovery and deferred Resend/mobile email work, then authenticated generation/media and deployment. Apple excluded.

## Password recovery — live qualified

All 18 checks passed after a corrected input-validation attempt, including actual Resend-delivered code, same-owner password reset, old password denial, global session revocation, new-password login and replay denial. Three verified accounts retained; zero sessions and MFA factors; local server stopped. Production link and enrolled-MFA recovery qualification remain pending. [Detailed evidence and active checklist](AUTH-READINESS.md#e1-live-recovery-result--2026-12-07).
