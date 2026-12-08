# Authentication and backend readiness — active checklist

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Account specification](ACCOUNT-SETTINGS.md) | [Live evidence](AUTH-LIVE-QUALIFICATION.md)

Updated 2026-12-07. This checklist supersedes older checkpoint next-step lists; historical evidence remains intact.

| Item | State |
|---|---|
| Supabase identity boundary, own-session RPC, read-only ASGI API | Implemented; live qualified |
| Email/password signup, confirmation on WANDA, sign-in, refresh, logout | Live qualified |
| TOTP enroll, challenge on fresh login, removal | Live qualified |
| Native and authenticated cross-account record/action isolation | Live qualified; native file isolation passed; positive private media and revoked-bearer denial live qualified; second-bearer endpoint denial pending |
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
- [ ] B1 — Authenticated generation, editing, recovery, batch and private media delivery: local API implementation, offline integration, live CPU/denial preflight, and positive authenticated GPU/R2 path passed. Final second-bearer media isolation, interrupted-job recovery and production transport qualification remain open; keep production mutation/media routes disabled.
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

## B1 authenticated creative and media API — 2026-12-07

[ASGI implementation](../../model-infra/auth_api.py) · [Offline integration tests](../../model-infra/test_auth_creative_api.py)

| Capability | Evidence |
|---|---|
| Generation, editing and batch | Real creative resolver and action/batch contract exercised through ASGI with simulated provider/native inference |
| Duplicate protection and recovery | Stable-key duplicate returns original result; changed input rejected; uncertain reservation never replayed |
| Ownership | Verified identity mapped server-side to native owner; foreign action, run and media denied |
| Image delivery | Bearer-protected GET endpoint, native owner-scoped archive read, strict image filename/MIME/base64/signature and byte bound, no-store/nosniff; no public R2 URL |
| Release status | Local QA only; real authenticated inference and media delivery not yet qualified |

The existing read API remains the default. An explicit server-side qualification user UUID list (RENDERLAB_AUTH_QUALIFICATION_USERS) enables app_run/app_recover and GET /v1/media/{run_id}/{filename} for those users only. Qualification origins must be loopback; the operator must bind the QA server to loopback, never publicly deploy it. Native app keys, resolver, batch lifecycle, archive acknowledgments and file ownership remain authoritative. The action body is bounded at 16 MiB and media at 32 MiB; these are qualification transport bounds, not product usage limits. Supported media: PNG, JPEG and WebP. Client must fetch media with Authorization and render bytes using a local object URL; a naked image URL does not authenticate.

The QA call waits on the existing native single writer; one mutation per API process at a time, 409 on contention. A failed/uncertain mutation returns sanitized 502; inspect the original key and use app_recover only for recovery, never automatically resubmit. This is not a production asynchronous job API. Production still needs a durable nonblocking submission/status design, disconnect/timeout qualification, operational concurrency safeguards, and private transfer optimization. Native batch cancellation and delete remain outside this authenticated allowlist. Live previews are not exposed.

Offline result: nine new integration tests passed, all 170 Python regressions passed, eight creative apps validated. Simulated provider, inference and archived bytes are not proof of live R2 or GPU work. No deployed service changed, no GPU job or actual user media created, no frontend or credentials modified. Dedicated QA inbox exists but the earlier fresh-password automated login was blocked by the tool. Next: qualify real authorized bearer submissions, actual generation/edit/batch and archived bytes with exact stable-key journals, cross-account and revoked-token denial; inspect and clean only owned synthetic evidence. Do not enable production mutations before the live gate.


## B1 live preflight — 2026-12-07

Owner authorized live end-to-end qualification. The dedicated QA alias is confirmed, but the execution tool blocked the normal password sign-in command before execution. Did not retry via a different credential path or substitute a synthetic identity for live authentication.

| Check | Result |
|---|---|
| Configured ASGI health | HTTP 200 |
| Anonymous and invalid bearer for run, recover and media | Six HTTP 401 denials using real provider configuration |
| Live native app catalog | Eight apps |
| Native CPU generation validation | fibo-generate, lite, single |
| Native CPU edit validation | fibo-edit-1, lite, single reference |
| Native CPU batch validation | fibo-generate, lite, two outputs requested |
| Native CPU inspection | No action record or history entry created |
| Live authenticated GPU execution and R2 media delivery | Blocked before positive authentication |

The CPU catalog/validation checks used a separate synthetic owner through the existing trusted native interface; they do not demonstrate authenticated HTTP-to-GPU execution. No GPU work was submitted and no accounts or archive media were changed. Four accounts retained, zero active sessions, zero local QA listeners. Both existing Modal deployments remain deployed; zero inference containers, one idle history CPU container observed at closeout (normal provider lifecycle). No production deployment or Stitch changes.

Next positive qualification requires an authorized ordinary QA session. Use exact stable keys journaled before dispatch: generate a small FIBO Lite image, read and verify archived output, use that image as the single reference for edit, run a two-image batch, verify manifest/checksum and owner-scoped media access, reject foreign and revoked sessions, prove duplicate and recovery behavior without replay, then clean only the exact verified synthetic QA archives. Use the existing dedicated QA identity when supported; do not reset the primary user or work around tool restrictions. The nonblocking production API design can proceed independently, but B1 release gate remains open.


## B1 manual sign-in QA preparation

Owner elected to finish live qualification rather than defer it. Temporary loopback-only browser harness prepared in existing Brave tab using the current ASGI API, real provider, and native Modal writer. Only the dedicated alias and earlier synthetic email/password test UUIDs are enabled; no primary personal identity mutation. User enters credentials directly in the browser SDK. Dedicated-alias recovery option requires the owner to receive and enter the code and choose a new password; if used, the old DPAPI password is stale and must not be reused. No automated sign-in workaround.

After manual sign-in, suite checks live verified owner, empty history, catalog and fresh stable keys, rejects forged owner, validates and submits one FIBO Lite generation, reads archived bytes and matches manifest SHA-256/size, checks duplicate and terminal recovery against the original run/job, edits the generated output, verifies original-byte preservation, runs a two-image batch and checks all four archived outputs. Revokes the session and checks old-token denial. Optional second synthetic-account manual login checks foreign actions, runs and media without more GPU work. Server-generated keys and append-only fsynced dispatch/result journal, outside repository, guard against replay of uncertain requests; current journal b1-journal-27db3a1ae6c44c43aa20d5a7f6da9b65.jsonl. Browser must remain open. No credentials, tokens or media written to logs.

Preflight: syntax checks, HTTP 200 assets, anonymous 401, loopback listener and visible browser controls verified. No positive session or GPU result claimed at preparation checkpoint. Actual interrupted-job recovery remains a separate qualification from terminal recovery. Next: inspect browser results and journal after owner signs in, qualify second-owner denial if not completed, clean only exact verified synthetic archives, close QA server and record cloud/app/session state. No production deployment or Stitch change.

B1 manual QA follow-up: owner confirmed earlier synthetic account email changed. Exact Supabase lookup verified unchanged allowed UUID, confirmed email and no enrolled MFA. Local browser email allowlist/prefill corrected, recovery controls hidden; no password reset. Existing stable-key journal still preparation-only at correction. Browser ready for manual sign-in.


## B1 live GPU and R2 qualification — 2026-12-07

Manual sign-in to the earlier verified synthetic QA account succeeded after correcting its stale email address in the browser harness. No password reset or account mutation. The authenticated session matched its original immutable owner, native catalog returned eight apps, initial history was empty, forged owner rejected HTTP 400, three stable keys fresh, and live route validation passed.

| Case | Result | Run ID |
|---|---|---|
| FIBO Lite generation | Succeeded; verified archive | 20261207-173336170-f5f8 |
| FIBO Lite edit from generated output | Succeeded; exact original input SHA-256 preserved | 20261207-173519736-926f |
| Batch child 1 | Succeeded; verified archive | 20261207-173653497-80a9 |
| Batch child 2 | Succeeded; verified archive | 20261207-173712319-10bf |

Four distinct real GPU jobs succeeded across three stable action keys. Same-key generation duplicate returned exactly the original run/job, and terminal app_recover preserved that identity. Five authenticated media downloads returned HTTP 200 (four outputs and one edit input); browser completed generation, editing, batch and archive checks. Independent trusted native read-back verified every file's exact manifest size, SHA-256 and valid image bytes, including generation-to-edit original equality. Native second-owner requests for all three actions, four runs, five files, batch and list denied/hidden. This is separate from a second live bearer HTTP test: optional second-account browser check was not performed. Session sign-out confirmed by HTTP 401 for old session token and media fetch; four Supabase accounts retained, zero active sessions. No aesthetic-quality claim or interruption simulation.

Cleanup: verified the exact four synthetic run IDs comprised the QA owner's entire history, deleted generation and edit individually and batch through its parent, verified all four get results and five file references absent, empty owner history and three deleted app-action tombstones retained. QA server stopped; zero loopback listeners. Both Modal deployments preserved. Final app/container check: no inference containers; one history CPU container still settling its normal lifecycle. No public deployment or Stitch changes. Local journal b1-journal-27db3a1ae6c44c43aa20d5a7f6da9b65.jsonl, b1-verified-archive-evidence.json and b1-cleanup-evidence.json retained outside repository; never replay these keys.

Next: implement durable nonblocking submission/status API with safe retry/timeout semantics. Keep B1 remaining second-bearer media isolation and actual interrupted-job recovery as explicit release gates, alongside nonblocking production job transport and cancellation/deletion integration. Production mutations/media remain disabled by default. A7 manual linking and E2 production email gates remain open.


## B2 — Nonblocking job API, local qualification

[Receipt implementation](../../model-infra/async_jobs.py) · [ASGI routes](../../model-infra/auth_api.py) · [Regression tests](../../model-infra/test_async_jobs.py)

| Operation | HTTP contract |
|---|---|
| Submit | POST /v1/jobs with stable key and creative request; 202 receipt before inference completes, 200 for an already settled same-key action |
| Poll | GET /v1/jobs/{job_id}; owner-scoped receipt status, native status and run IDs; no wait for inference |
| Recover | POST /v1/jobs/{job_id}/recover with a separate stable recovery key; invokes only native app_recover for the original action |
| Results | Existing authenticated app_get/get and private media routes after completion |

An opt-in server-side JobStore persists receipt intent before Modal spawn, then records the private call ID. SQLite uses transactions, unique owner/action keys, synchronous FULL and append-only attempt identities; client gets an opaque job ID, never a Modal ID, bearer, prompt or media. Same-key retry returns the existing job; changed payload is 409. A lost or crashed dispatch remains submission_unknown/needs_recovery, never another app_run. Explicit recovery is idempotent per recovery key, cannot target another owner, and cannot overwrite an earlier attempt. A 60-second dispatch grace period and nine-hour observation window mark uncertainty, not failure or cancellation. No autonomous retry. Native creative reservation, execution, recovery and archive verification remain authoritative. The receipt is a last-observed status snapshot, not a substitute for current native history. No invented progress percentages.

QA transport requires configured UUID allowlist and absolute private RENDERLAB_AUTH_JOB_DB path; synchronous mutation routes are disabled when job transport is configured. Read-only default remains. SQLite is a single durable filesystem qualification store, not a distributed production database. Production hosting, persistent storage/backup, cross-instance receipt consistency, receipt retention, nonblocking catalog/history reads under writer contention, operational capacity and cancellation/delete controls still need qualification. No deployment or production route enabled.

Ten new CPU-only tests passed (restart persistence, concurrent duplicate, changed payload, owner isolation, revocation, disabled legacy mutation, ambiguous spawn/crash, recovery identity, result expiry/pending, batch summaries, no prompt persistence). Full suite passed 179 Python tests before the final additional long-pending test; final targeted suite 10/10. Live Modal read-only CPU spawn accepted in 2.515/4.062 seconds; actual SDK raised built-in TimeoutError for an unfinished zero-wait poll. Corrected adapter to distinguish exact built-in/SDK timeout from expired/function timeout subclasses. Original second saved receipt reattached and polled twice successfully without another submission; first read-only call receipt was not retained. No GPU submission by these checks.

Temporary loopback nonblocking QA server ready in existing Brave tab. Exact earlier synthetic UUID, one preplanned stable action key, no password reset. Browser manual login will run one real FIBO Lite image, same-key retry, changed-payload conflict, blocked legacy mutation, poll, private archive checksum, terminal recovery and revoked-session denial. Runtime assets HTTP 200; anonymous submit/poll 401; zero receipts at preflight. Local async-b1-plan.json and async-b1-receipts.sqlite3 outside repo; keep original keys. Positive live nonblocking GPU result pending manual sign-in. Afterward verify exact native job/receipt and archive, clean synthetic output and stop only this QA listener. Actual restart during running live job, second live bearer isolation and interrupted-job recovery remain release gates.

Nonblocking live QA follow-up: manual password sign-in and exact identity passed, backend session check HTTP 503 stopped before any job receipt or GPU work. Session revoked; zero active sessions. Health and unauthenticated provider/RPC probes recovered, RPC grants intact, exact failure cause not established. Local QA read-only 503 retries bounded to two; no automatic mutation retry, stable key unchanged. Manual sign-in required again.

## B2 live nonblocking submission result

Positive live test passed: submit 202 acknowledged in 4.99s, observed pending polling before success, same-key duplicate reused receipt, changed payload 409, old synchronous mutation 400, anonymous status 401. SQLite has one job and one settled successful run attempt; no duplicate execution. Fresh process reattached original receipt and original Modal call, terminal recovery returned same result without dispatch. Native independent archive verification passed for run 20261207-184747399-1169 (512x512 PNG, 268516 bytes, exact SHA-256/size). Temporary 503s during catalog and status calls recovered on safe retries; browser image retrieval later returned 503 and stopped remaining browser checks. Browser session revocation passed. Exact cause of intermittent provider availability failures not established. Retain existing job/archive for resume-only verification; no additional GPU generation. Updated local QA page with existing job ID, bounded media read retries and idempotent terminal recovery; browser reload verified. Remaining positive media HTTP, revoked receipt/media checks, cleanup and live in-flight restart are not claimed complete. Evidence retained in async-b1-verified-evidence.json outside repository. No production deployment.

## B2 live nonblocking qualification closeout

Resume-only browser test completed against existing job 91544df713184fbba4cf6e305d3646b0 and run 20261207-184747399-1169. Verified exact authenticated owner, existing receipt restored, original successful run preserved, anonymous receipt lookup 401, authenticated archive HTTP 200 with size and SHA-256 matching, terminal recovery HTTP 200 with same job/run, native action matches. Old bearer denied on session, receipt and media (all 401). Exactly one job and one settled execution attempt; no additional GPU work. Supabase four retained users and zero sessions. Independent native cleanup verified exact owner/action fingerprint and archive hash, deleted only synthetic run, verified absent get/file, deleted app action and empty QA history. Local historical receipt and evidence retained; no live availability claim after deletion. Loopback server stopped. Modal deployments unchanged, zero inference containers and one history CPU container at closeout. No frontend changes or production enablement.

Local nonblocking happy path now live qualified, including post-completion receipt reopening. Do not conflate this with actual process restart during a pending job, production durable store/hosting, positive live second-bearer isolation, interruption recovery, or cancellation/delete API qualification. Intermittent provider 503 root cause remains unconfirmed and production reliability needs qualification. Next: production-compatible receipt persistence and hosting design, then in-flight restart and remaining release gates. No manual action required now.

## B2 shared receipt persistence and protected hosting preparation

| Component | Status |
|---|---|
| Private managed PostgreSQL schema | Applied and verified |
| Shared Python adapter | Implemented; offline tests passed |
| Restricted application-role login | Intentionally disabled; live TLS connection pending |
| CPU-only Modal ASGI host | Source scaffold, import verified; not deployed |
| Public API and Stitch integration | Disabled/pending release gates |

Reuses the existing managed Supabase project (Postgres 17), rather than adding a database provider or running a public service on WANDA. [Schema](../../model-infra/job-receipts-postgres.sql), [adapter](../../model-infra/postgres_jobs.py), [tests](../../model-infra/test_postgres_jobs.py), [protected host](../../model-infra/auth_host.py). New private renderlab_jobs schema has jobs, attempts and schema_version tables, unique owner/action and operation keys, indexed latest attempts, RLS on all three tables. Dedicated renderlab_job_writer is NOLOGIN, NOINHERIT, no superuser, no role/database creation, no bypass RLS. Anon/authenticated/service_role have no schema access or receipt privileges. Writer has explicit read/insert and mutable attempt-column updates only, no deletion or job identity updates. Verified actual grants and role attributes. Managed migration renderlab_private_job_receipts applied successfully. SQL smoke test under management role exercised advisory transaction lock, receipt insertion/transitions and both duplicate constraints in a rolled-back transaction; final jobs/attempts counts zero. Attempt to assume writer role denied by management connection, so do not claim actual application-role query execution. No credentials provisioned and no unrelated schema or auth settings changed. Role connection and concurrent real multi-process execution require subsequent qualification.

PostgresJobStore shares the existing receipt state machine, using parameterized SQL, short serialized advisory-lock transactions, commit before external dispatch, same owner/key fingerprint and immutable native writer. PostgreSQL uses schema version 1; no automatic runtime DDL. TLS verify-full, pinned CA, exact configured direct or shared session-pooler host, expected dedicated role and port 5432, actual current_user check, connection/lock/statement timeouts. The production candidate is separate CPU-only Modal ASGI hosting with proxy authentication required; existing inference/history remain authoritative. Protected host definition imports locally; no image build, new Modal app, secret, proxy credential, endpoint or DNS change. Browser must never receive Modal proxy credentials, DSN or private receipt. Public hosting architecture and secure browser-to-API admission remain separate review.

Five new adapter tests passed; all 185 Python regressions passed, eight creative apps valid, pip check clean. PostgreSQL driver pin psycopg[binary]==3.3.9. Live database migration and permission audit are not a real client/driver or failover test. Supabase security advisor now reports one independent warning: leaked-password protection disabled. Track separately; assess plan support and enable only with explicit auth configuration review. See https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection . Existing four users and zero sessions retained.

Next: securely provision dedicated login secret and pinned CA through approved operator path, qualify real shared-store TLS connection and multi-process concurrent duplicate/restart behavior with synthetic receipts, deploy only protected qualification host after authorization, then run an actual pending-job API interruption test. Keep production mutations/media gated. Remaining second-bearer isolation, interrupted native recovery, cancellation/deletion, provider 503 reliability, email links and manual-linking safeguards unchanged. No manual user action needed in this preparation checkpoint; secure secret provisioning may require owner input if approved tooling cannot perform it.


## B2 live shared PostgreSQL receipt qualification

The dedicated renderlab_job_writer LOGIN credential was provisioned through the project's database role dashboard, generated locally using the OS cryptographic RNG and retained only in WANDA user-scope DPAPI storage. No personal account, QA login password, or administrator credential reset. The Supabase root CA was obtained from the project dashboard; TLS hostname/certificate verification is mandatory. The initial pooler connection failed with ENOTFOUND because aws-0-eu-west-1 was the wrong tenant endpoint. The actual dashboard session pooler is aws-1-eu-west-1.pooler.supabase.com:5432. Corrected the endpoint, not the password; restricted-role connection passed with sslmode=verify-full, database version 170006 and current_user renderlab_job_writer. No TLS downgrade or privileged-role substitution. No global SSL-enforcement toggle change.

[Repeatable qualification script](../../model-infra/qualification/qualify_shared_receipts.py) exercises the real managed database and restricted driver connection using synthetic transport and non-user owner UUIDs. Two simultaneous independent Python processes shared one stable key and returned one durable job ID; exactly one synthetic spawn marker and one attempt. A third fresh process observed the pending receipt, reused the same key without dispatch, rejected changed inputs, denied foreign status/recovery, settled the original receipt and confirmed terminal recovery without dispatch. Restricted-role SQL attempts to delete an attempt, update job ownership, update attempt identity or read auth.users were denied, using savepoints to avoid effects. This proves actual cross-process receipt persistence and concurrency on the managed PostgreSQL database, not an actual pending Modal GPU interruption or deployment failover. No GPU, R2 or account changes. Administrator cleanup verified exact synthetic owner/key/job/receipt and single-row counts before deleting the test attempt and job under the advisory lock. Final jobs=0, attempts=0, four users, zero active sessions; dedicated role login enabled with restricted permissions. Local verification plan/evidence retained outside the repo under shared-receipt-qualification-20261207.

Next: securely configure the proxy-protected CPU Modal host using the qualified DSN and pinned CA (separate secret), qualify its hosted runtime and proxy boundary, then perform a real in-flight API interruption test with one stable GPU action. Do not expose proxy credentials or DSN to the browser; public production routes still disabled. No hosted deployment or Modal secret created in this checkpoint. Other release gates remain open: second live bearer isolation, interrupted native recovery, cancellation/deletion, provider 503 reliability, production email links and manual account-linking safeguards. No manual user action needed for shared-store qualification.


## B2 protected host configuration — 2026-12-08

The previously qualified shared database and existing Modal inference/history apps are unchanged. Prepared the protected CPU host for a server-to-server qualification deployment. Added startup validation requiring explicit valid QA UUIDs, the shared PostgreSQL DSN, explicit database host, bounded CA PEM and no browser origins whatsoever; rejects local receipt DB fallback. Modal proxy authentication remains mandatory. Five new host configuration tests passed; all 190 Python regression tests passed, eight creative apps validated, zero documentation errors.

Blocker: the operator tool rejected transfer of the existing database service credential into Modal's named secret store. Initial preparation also found the local QA config contains only the publishable key, not a URL property; corrected that nonsecret assumption, but no remote secret was created. Do not bypass the tool restriction, print credentials or move them into source. Verified Modal secret list and app list: qualification secret absent, only the two existing inference/history deployments. No host build or runtime/proxy HTTP qualification claimed, no GPU work or public API enablement.

Owner/operator must provision the new Modal Secret in environment main using the [operator runbook](PROTECTED-HOST-SETUP.md). Afterward, verify its existence without reading values, deploy only the proxy-protected qualification app and test authorized health versus unauthenticated denial. Installed Modal 1.4.2 lacks the newer modal curl/workspace CLI commands; qualify a compatible trusted server-side proxy client separately, never place proxy credentials in the browser. Then perform real pending-GPU interruption/restart and second-bearer tests. Production release gates remain unchanged.


## Protected Modal host deployment — 2026-12-08

Owner manually provisioned the dedicated Modal secret. Verified secret metadata without reading its values. Deployed proxy-protected CPU qualification app renderlab-auth-qualification (ap-7zjrDIIuwLCEG8tY6iCVu9) in main; initial Windows console encoding issue fixed with UTF-8 output. Image pip check passed. No changes to inference/history, public API, DNS or Stitch. Anonymous HTTP health, session and job-status requests returned 401 before and after corrective redeployment. Protected deployment remains at zero running containers.

The installed server SDK remains pinned at 1.4.2; isolated operator CLI venv uses 1.7.0. Experimental modal curl against the web-function endpoint returned missing proxy credentials (401). Two newly created temporary proxy tokens (second explicitly scoped to main) were rejected; the scoped attempt reported invalid credentials. Both tokens revoked in finally blocks. Do not claim successful authorized HTTP request, bypass proxy authorization, or loop on the same failed approach. Root cause not yet established. Next investigate supported Modal web-function proxy-token authentication and provider diagnostics; no user login or GPU submission before positive proxy access.

Independent one-off read-only CPU configuration probe (qualify_protected_host.py, same dependency image and named secret, no HTTP endpoint) initially failed at PostgreSQL CA-file loading. Confirmed original dashboard CA DER SHA-256 locally; added strict PEM whitespace normalization that accepts only one certificate matching the exact approved fingerprint. No TLS downgrade or replacement trust root. Updated probe passed actual cloud PostgreSQL verify-full connection as renderlab_job_writer, schema/receipt counts zero, ASGI construction and invalid bearer denial. Corrected host redeployed successfully. This is cloud startup/configuration evidence, not successful authenticated HTTP invocation. The ephemeral probes stopped. User need not repaste the secret. Certificate rotation requires approved fingerprint update. No GPU or media work. Remaining: authorized proxy HTTP health/application checks, real in-flight restart, second-bearer isolation, interrupted recovery, production admission/reliability/cancellation/delete. Public production remains disabled.
