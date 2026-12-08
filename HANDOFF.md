# RenderLab — living handoff

[Dashboard](docs/README.md) | [Engineering instructions](AGENTS.md) | [Visual library](docs/visuals/README.md)

## Current checkpoint - 2026-12-08

B1b partial qualification: removed only the two obsolete, untracked deletion interruption source/test files; B1a already passed via the separate scoped storage-marker procedure. The current creative-contract GPU worker interruption passed live: exact accepted worker stopped, replacement observed, original native job and run recovered as failed with worker_interrupted, no outputs, matching failed archive acknowledgment, foreign-owner denial and no replacement generation. Added read-only qualification transport with four-attempt bounded retries; seven targeted tests and all 233 Python regressions passed. Three normal Modal deployments and zero containers at closeout. No host, schema, account or frontend changes. B1b remains open for actual hosted bounded retry and distinct-key queue/reconnect verification. Next: manual QA sign-in, submit two distinct synthetic keys once, verify both pending before settlement, reconnect by original receipt IDs and verify attempt counts and private archives. [Evidence](docs/architecture/AUTH-READINESS.md#b1b-live-worker-interruption-and-offline-transport---2026-12-08).

B1b live queue/reconnect QA prepared: loopback 127.0.0.1:8769, Python/JS syntax, protected health 200, application/proxy anonymous 401 and page assets 200 verified. Existing designated QA account must sign in normally and click Sign in & verify queue. No dispatch intent yet. Relay uses the committed bounded GET helper and distinct stable keys; it deliberately discards one real GET response, restores IDs from the durable journal and never automatically repeats a POST. Next inspect results and database attempts; revoke exact temporary token and stop matching relay; no deletion. [Preparation](docs/architecture/AUTH-READINESS.md#b1b-hosted-queue-and-reconnect-qa-prepared).

Owner requested concise visual status and a complete to-do list. Reorganized the authoritative checklist into A/B/E workstreams with all 15 milestone statuses and explicit remaining execution order; no scope change. Queue journal still preparation-only (ready, no dispatch); no new live test or runtime change. Next action remains the designated QA sign-in and queue/reconnect verification.

### Prior checkpoints

**Roadmap item 2 (B1a) complete.** The second QA account was denied deletion with the image and receipt intact. The owner recovered the interrupted deletion on the original receipt. Native tombstones, an empty R2 prefix, unchanged unrelated archives and receipts, and one generation attempt were verified live. Cancellation-only v9 restored, zero sessions, temporary tokens and relays cleaned. Work stopped at B1a. [Final qualification evidence](docs/architecture/AUTH-READINESS.md#b1a-final-live-qualification).

B1a remaining checks: fresh single fixture 6a8d4c2e80bf452b942858c0f64bf4a0 verified, logout/relay/token cleanup passed. Four offline interruption harness tests passed; experimental source/test remain local and uncommitted. Tool safety block prevented scoped interruption preparation; no new deployment or deletion. Second-bearer denial and interrupted-delete recovery still open. No manual operation requested; use supported qualification path only. [Checkpoint](docs/architecture/AUTH-READINESS.md#b1a-remaining-live-checks-fresh-fixture-checkpoint---2026-12-08).

B1a live single/batch deletion passed: exactly three fresh images removed, two settled deletion attempts, stable-key retries, native tombstones, R2 empty prefixes and media 404 independently verified. Earlier receipts unchanged, retained archives present, no generation replay, zero sessions. Relay/token cleanup passed. Cancellation-only protected v7 confirmed by no-change deployment from committed source; health/anonymous checks passed. B1a remains open for live second-bearer deletion denial and actual interrupted-deletion recovery; no manual action for closeout. [Live deletion evidence](docs/architecture/AUTH-READINESS.md#b1a-scoped-deletion-live-results-and-closeout---2026-12-08).

B1a scoped deletion QA deployed: protected v6 confirmed via deployment history following Windows encoding error and missing retry output; no duplicate deployment. All services idle beforehand. Exact two verified fresh receipt IDs only; earlier retained archives excluded. Loopback relay and Brave page ready, health/anonymous denial and assets passed. Owner must sign in and explicitly click **Sign in & delete three test images**. No deletion claimed yet. Next verify test evidence, exact archive absence, isolation and retry, clean relay/token, restore cancellation-only protected host. [Scoped QA evidence](docs/architecture/AUTH-READINESS.md#b1a-scoped-deletion-qa-deployed---2026-12-08).

B1a fresh fixtures verified: one single and two batch images, all private output checksums passed, original receipts unchanged, two new settled attempts (four total), zero active sessions. Matching relay stopped and exact temporary proxy revoked. No deletion or deployment changes. Next scope only receipts e2a57bef802348cc827899b9dcfb3e12 and 382ff1125d514da39fe2c481548beb78 for controlled hosted deletion; earlier blocked cleanup excluded. [Fixture evidence](docs/architecture/AUTH-READINESS.md#b1a-fresh-deletion-fixtures-verified---2026-12-08).

B1a fresh fixture QA prepared: latest d4dfa9e CI/CodeQL passed, Modal initially idle. Corrected pre-dispatch SDK startup mismatch using existing operator SDK; no runtime dependency changes. Loopback relay ready, protected health/anonymous probes and page assets passed; Brave opened. Owner must sign in with existing QA password to create and verify one single plus two batch images. No deletion enabled, no fixture success claimed, earlier archives untouched. Next inspect exact fresh receipt/manifest and journal outcomes; revoke temporary proxy and stop relay at closeout. [Preparation evidence](docs/architecture/AUTH-READINESS.md#b1a-fresh-deletion-fixture-qa-prepared---2026-12-08).

B1a started: tightened API receipt settlement to verify complete deletion tombstones and original run identities, added exact receipt-ID scope to protected-host qualification mode, and verified 19 targeted tests / 226 Python regressions offline. Prior documentation commit CI and CodeQL passed. No live configuration, database, GPU, or archive changes; deployed deletion remains disabled. Next: authorized fresh synthetic single and batch fixtures, then restricted hosted deletion qualification; do not touch earlier blocked cleanup. [Preflight and test procedure](docs/architecture/AUTH-READINESS.md#b1a-hosted-deletion-preflight-hardening---2026-12-08).

Prior documentation reconciliation checkpoint:

Owner authorized starting the audit recommendation with documentation reconciliation. The [single authoritative release checklist](docs/architecture/AUTH-READINESS.md) defines remaining work. **Next: B1a controlled hosted archive deletion qualification**, subject to existing live test/authorization safeguards. Protected host permits batch cancellation but not deletion; public production and Stitch integration remain pending. No generation quotas, billing, credits, subscriptions or Apple sign-in.

Audit baseline 7fe923c: clean local/remote main, 222 Python + 22 Node regressions passed, seven workflows and 471 documentation links / 24 SVGs validated, GitHub regression and CodeQL successful, zero open CodeQL/Dependabot alerts, three deployed Modal apps and zero active containers at inspection. Stale summary claims corrected: second-bearer isolation, protected deployment, receipt v2, authenticated generation/media, A4 integration, QA account count/retained archives, quota removal and worker interruption scope. No runtime logic, database, archive, GPU or deployment changes. Historical evidence preserved. No fresh cloud/GPU qualification claimed.

## Historical checkpoints

All sections below record prior observations, not active next-step instructions. Quota qualification was canceled by owner decision; older quota tests do not authorize quotas. Consult the current checklist above.

## Owner decision — generation usage quotas removed

Removed the proposed hourly, per-owner pending and global pending-job limits from source and protected API deployment, including the quota configuration switch and quota HTTP 429 path. No generation usage quotas without explicit owner approval. Native worker serialization and internal resource safeguards remain; no change to cancellation, idempotency, isolation or verified partial settlement. Ten revised offline submission tests and all 222 Python regressions passed; hosted health and anonymous denial probes passed. No GPU jobs submitted or archives changed. Earlier quota tests below are historical only; global/hourly quota qualification is canceled. Next controlled archive deletion qualification and remaining release gates. [Evidence](docs/architecture/AUTH-READINESS.md#owner-decision--no-generation-usage-quotas-2026-12-08).

## Hosted admission and batch stop — live qualification passed

Historical quota-specific results only: superseded by the 2026-12-08 no-generation-quotas decision. Non-quota receipt and cancellation evidence remains valid.

Actual protected batch submission 202, same-key receipt reuse, changed input 409, owner capacity 429 (no rejected receipt), owner pagination passed. Native immutable stop marker committed while first child admitted; one successful child, two skipped with no claims, terminal partial HTTP 200 and exact run ID. Two total jobs/attempts, zero sessions; logout session/list/receipt 401. Temporary relay/token removed. Existing archives retained, deletion still disabled. Global/hourly admission only offline qualified; next controlled deletion qualification and remaining release gates. [Evidence](docs/architecture/AUTH-READINESS.md#hosted-admission-and-batch-cancellation--live-qualification-passed). No manual owner action.

## Hosted admission and batch stop — QA prepared

Historical quota-specific results only: superseded by the 2026-12-08 no-generation-quotas decision. Non-quota receipt and cancellation evidence remains valid.

Verified terminal partial batches now release capacity; ambiguous partials remain unresolved. Cancellation-only protected mode added; deletion disabled. All 223 Python regressions passed. Native history and protected API redeployed while idle, inference unchanged. Existing Brave page ready for manual first QA sign-in and one three-image synthetic batch, same-key/409/429/pagination checks, durable cancellation and partial settlement, logout denial. No dispatch yet. Temporary scoped proxy token journaled for cleanup. Retain previous archives; no live deletion or public release. [Evidence](docs/architecture/AUTH-READINESS.md#hosted-admission-and-batch-cancellation--live-qa-prepared).

## Receipt schema v2 — live migration qualified

Isolated PostgreSQL 17.12 v1-to-v2 migration passed; original receipt retained, deletion attempt lifecycle accepted, privileges unchanged. Protected API redeployed with v1/v2-compatible adapter before live migration. Supabase migration renderlab_receipt_management_v2 (20261208162734) applied, version 2 confirmed; original one settled job/attempt unchanged, zero sessions. Post-migration live protected health 200 and app/proxy anonymous 401; temporary token revoked. Security advisors only existing leaked-password warning. Admission and management still disabled on hosted API; native history deployment unchanged. No live cancellation/deletion or GPU generation. Next controlled admission/native management qualification. [Evidence](docs/architecture/AUTH-READINESS.md#receipt-schema-v2--live-migration-and-compatibility-qualified). No owner action required.

## Production job management — offline foundation

Added gated batch stop and asynchronous deletion receipt routes. Native cancellation validates persisted creative route and only stops future batch children; single-image cancellation unsupported. Native deletion verifies action fingerprint, terminal/ack or batch child evidence and tombstone; durable operation-key retries never rerun generation. Prepared schema v2 migration, not applied; new host guard prohibits management until qualification. Thirteen new tests and all 219 Python regressions passed. No live cancellation/deletion, schema migration, hosted redeployment or Stitch change. Next controlled migration/native management qualification, partial capacity classification and transient handling. Prior blocked archive cleanup remains retained. [Evidence](docs/architecture/AUTH-READINESS.md#production-job-management--cancellation-and-deletion-foundation). No owner action needed.

## Production admission and receipt management — foundation

Historical quota-specific results only: superseded by the 2026-12-08 no-generation-quotas decision. Non-quota receipt and cancellation evidence remains valid.

Added shared-transaction opt-in qualification limits (proposed 1 unresolved per owner, 4 globally, 12 new per owner/hour), HTTP 429 without dispatch, same-key retry before admission, and owner-scoped paginated GET /v1/jobs. Nine new offline tests passed; live restricted PostgreSQL read-only list/cursor/admission checks passed; original one job/attempt unchanged. Full 206 Python regressions passed. Limits are unapproved production defaults and remain disabled on existing deployed host. Partial/uncertain receipts deliberately retain capacity; final classification and resolution still pending. Next: safe cancellation and deletion management, hosted qualification, transient handling and remaining production gates. [Evidence](docs/architecture/AUTH-READINESS.md#production-admission-and-job-management--receipt-foundation). No manual action or production changes.

## Native creative GPU interruption retry

Fresh isolated job accepted; worker isolation guard rejected stop, and same-job recheck found terminal success. No worker stop or replay. Exact 1536x1024 archive verified (815626 bytes), terminal recovery and foreign isolation passed. New bounded in-job isolation wait with strict pending/claim/epoch checks passed six offline tests; five recovery-evidence tests passed. Actual current creative-path interruption still open; prior native interruption/recovery evidence valid. Both recent synthetic archives retained. [Evidence](docs/architecture/AUTH-READINESS.md#native-creative-gpu-interruption-retry--2026-12-08). Avoid repeated paid retries this checkpoint; next independent production admission/job management work. No owner action or production changes.

## Native GPU interruption — current creative-contract attempt

Prior live native worker termination/replacement and failed same-job settlement are qualified in model-infra/QUALIFICATION.md. New guarded creative-contract harness attempted one valid synthetic job after an offline out-of-range steps correction. Job accepted but pre-stop guard exited without stop intent or acknowledgment; exact cause unrecorded. Original generation completed, exact archive checksum/size and same-key terminal recovery passed; no replay, no deletion, synthetic evidence retained. Current creative-path actual interruption remains pending; added explicit stop-guard diagnostics. [Evidence](docs/architecture/AUTH-READINESS.md#native-gpu-interruption-qualification--current-creative-contract-attempt). No manual action, no production or frontend changes.

## Hosted second-account isolation — passed

Live second QA identity/catalog positive; foreign history/action/run hidden, receipt/recovery/private media 404, forged owner 400, revoked session/receipt/media 401. Exactly one original settled job and attempt, zero sessions, four accounts. Temporary relay stopped and proxy token revoked; no GPU containers observed. Retain earlier synthetic archive because deletion was blocked. [Evidence](docs/architecture/AUTH-READINESS.md#hosted-second-bearer-isolation--passed-2026-12-08). Next native interrupted-job recovery, then production admission and management gates; no manual action at this checkpoint.

## Hosted second-account isolation — manual QA prepared

Retained exact synthetic archive/receipt from hosted restart; no new GPU generation. Verified dedicated second alias and zero sessions, one job/attempt. Separate loopback relay ready in existing Brave tab; protected startup probes passed and new temporary proxy token journaled. Owner manual sign-in to dedicated QA alias required (existing QA password, no reset). Checks live foreign action/run/list/receipt/recovery/media denial, forged owner rejection and revoked access. Do not claim positive isolation before sign-in. Revoke relay token and stop listener afterward; retained archive cleanup still blocked, no bypass. [Test details](docs/architecture/AUTH-READINESS.md#hosted-second-bearer-isolation-qa-prepared--2026-12-08).

## Hosted API restart — qualification passed

Resume-only manual QA verified replacement hosted API container, original PostgreSQL receipt/run, private archive checksum and revoked session/receipt/media denial. Exactly one settled job/attempt; zero sessions, four retained users. Temporary relay stopped, all test proxy tokens revoked. Exact synthetic archive cleanup blocked by tool, read-only native check confirms retained succeeded run; preserve for second-bearer check or approved cleanup. No public deployment or Stitch changes. Initial post-stop non-JSON transport failure remains recorded; seamless client retry not yet qualified. [Closeout](docs/architecture/AUTH-READINESS.md#b2-hosted-api-restart-qualification-closeout--2026-12-08). Next: second-bearer isolation, native interrupted-job recovery and production admission/management gates. No manual action required for this checkpoint.

## Hosted API interruption — original GPU job survived

One verified authenticated hosted submit returned 202 in 5.64s. Pending receipt and inference container observed, exact protected API container stopped. Immediate post-stop non-JSON response stopped browser harness; HTTP status not recorded. Original native GPU job succeeded; fresh restricted shared PostgreSQL client restored/settled original Modal receipt, terminal recovery no dispatch, one attempt, exact 1024x1024 archive SHA-256/628422-byte size verified. Zero sessions after first attempt. No new generation. Old relay stopped/token revoked; resume-only relay ready in Brave with new scoped temporary token, bounded read retries and no generation/restart operation. Positive replacement-container authenticated HTTP receipt/media and revoked-bearer checks pending manual sign-in; retain exact archive until verification, then clean and revoke relay token. [Evidence](docs/architecture/AUTH-READINESS.md#b2-actual-hosted-api-interruption--gpu-and-receipt-survived). Production disabled; no frontend changes.

## Protected HTTP gate passed; hosted restart QA ready

Actual protected Modal HTTP health 200 using scoped temporary proxy token and documented combined bearer; separate-header request reaches app session guard 401; anonymous proxy 401. Previous failed token auth cause unconfirmed. Probe token revoked. Local fixed-destination relay startup initially failed separate-header health, token revoked; corrected sequence (confirmed scope, combined health then separate-header session) passed. Existing Brave QA page ready; owner sign-in required for single planned GPU job and exact protected API container restart, same-receipt and private archive checks. Local relay holds temporary scoped proxy token in memory, journal records metadata ID for cleanup. No GPU dispatch yet; never replace an uncertain key. [Details](docs/architecture/AUTH-READINESS.md#b2-protected-http-qualification-and-pending-restart-preparation--2026-12-08). Revoke relay token and stop relay after test; inspect database/native/archive evidence before cleanup. Public production and Stitch unchanged.

## Protected Modal deployment — 2026-12-08

Owner secret exists; protected qualification app deployed and corrective redeploy verified; anonymous HTTP health/session/job probes all 401. Cloud read-only CPU probe using same image and secret initially hit malformed CA file, fixed with strict whitespace-only PEM normalization and approved dashboard DER fingerprint; actual restricted-role TLS/database, ASGI construction and invalid bearer denial passed, zero receipt rows. Both ephemeral proxy tokens revoked after 401; modal curl also rejected. Positive authorized HTTP remains blocked at Modal proxy, not proven application runtime through HTTP. Existing inference/history untouched, zero containers, no GPU work/public API/Stitch changes. Next diagnose proxy authentication, then actual in-flight restart. No manual database action required. [Evidence](docs/architecture/AUTH-READINESS.md#protected-modal-host-deployment--2026-12-08).

## Protected host configuration — 2026-12-08

Startup hardened to server-to-server only (no browser origins), valid QA UUIDs, shared DB only, explicit host and bounded CA. Five new host guard tests and all 190 Python regressions passed. Secret provisioning blocked by tool; verified no new secret or deployed app, existing inference/history unchanged. Operator must create the named secret via approved credential handling, using [runbook](docs/architecture/PROTECTED-HOST-SETUP.md). No public deployment or GPU job. Next protected host runtime/proxy check, then real pending-GPU restart. Do not bypass credential-transfer restriction.

## Shared PostgreSQL live qualification — passed

Restricted database service credential provisioned through dashboard, encrypted locally; dashboard CA retained. Initial ENOTFOUND resolved by using actual project session pooler aws-1-eu-west-1 rather than aws-0. Existing credential unchanged; verified TLS and exact dedicated database role. Live independent processes shared one job and one attempt, fresh process restored pending receipt, duplicate/change/foreign/terminal recovery tests passed using synthetic transport. Restricted role denied deletion, identity changes and auth.users access. Exact synthetic database rows cleaned; zero jobs/attempts, four users, zero sessions. No GPU or public deployment. [Evidence and next gate](docs/architecture/AUTH-READINESS.md#b2-live-shared-postgresql-receipt-qualification). Next: configure and qualify protected CPU Modal host, then real in-flight restart. Production disabled; no owner action needed yet.

## Shared production-compatible receipt persistence — prepared

Applied and audited private Supabase job receipt schema version 1, with restricted NOLOGIN service role and no browser-role access. Real SQL rollback smoke test and grant checks passed; zero receipt rows remain. Added PostgreSQL adapter sharing existing receipt state machine, five adapter tests and proxy-protected CPU Modal hosting candidate (import verified only). All 185 Python regressions passed; no live runtime DB connection, credentials or public deployment. Management SQL could not assume restricted role; actual role login/TLS and multi-process DB tests pending. Security advisor warns leaked-password protection disabled; track separately, no auth policy change. Four users retained, zero sessions. [Evidence and next gate](docs/architecture/AUTH-READINESS.md#b2-shared-receipt-persistence-and-protected-hosting-preparation). Next: secure credential provisioning, actual shared store qualification, protected hosting and live in-flight restart. No manual action required yet.

## Nonblocking live QA — happy path and cleanup complete

Owner resumed manual verification of the same job. Browser confirmed original durable receipt and GPU result, private media HTTP 200, exact size/SHA-256, terminal recovery same receipt/run, native action match. Logout verified old session, job receipt and media all HTTP 401. Exactly one job and one settled execution attempt across the full test; no additional generation. Four accounts retained, zero active sessions. Exact synthetic run deleted after owner/action/hash/manifest verification, native archive absent, history empty and native deletion tombstone retained. Historical local receipt and evidence retained outside repo; receipt is last-observed success, not current archive availability. QA server stopped, zero listeners. Both existing Modal deployments retained; no inference containers, one history CPU container observed at closeout. Earlier intermittent HTTP 503s resolved on resume; cause unconfirmed. [Readiness evidence](docs/architecture/AUTH-READINESS.md#b2-live-nonblocking-qualification-closeout). Next: production receipt storage/hosting and in-flight restart qualification; second-bearer isolation, interrupted-job recovery, cancellation/deletion integration and provider availability remain release gates. No production deployment or Stitch changes. No owner action required for this checkpoint.

## Nonblocking QA — live submission and polling passed

Manual QA sign-in succeeded. Temporary 503s on catalog and receipt poll recovered with bounded read-only retries. Browser received initial HTTP 202 in 4.99 seconds; duplicate returned same receipt, changed input 409, legacy mutation 400, anonymous poll 401, multiple pending polls 202 followed by terminal 200. Exactly one durable job and one native execution attempt; real FIBO Lite generation succeeded. Independent fresh process reopened the same settled receipt, polled its original Modal call, terminal recovery returned the original receipt without a dispatch, and native archive read verified the 512x512 PNG (268516 bytes) against manifest SHA-256. The browser media request hit HTTP 503 before download; browser signout and old-session denial passed, but this attempt's authenticated image download and revoked-job/media checks remain pending. Existing verified archive is intentionally retained for those checks; do not submit a replacement or delete it yet. Local resume-only page is ready in Brave, with bounded read retries for media and same-key terminal recovery. Next: manual sign-in to verify existing receipt and image, then clean exact synthetic record and stop QA server. No production changes.

## Nonblocking QA session-check retry

Owner password sign-in matched exact verified QA identity, but server session validation returned HTTP 503 before submission. Signout and old-session denial passed, zero durable jobs/attempts, four accounts and zero sessions. Provider health 200, anonymous auth/RPC denial 401, live RPC exists and authenticated role has execute privilege; Python provider invalid-bearer probe 401. Exact source of transient 503 unconfirmed. Temporary browser harness now retries read-only 503 checks at most twice on same session; no mutation retries or production auth policy changes. Original plan/key retained; browser refreshed and ready for another manual sign-in, no password reset.

## Nonblocking job API — local QA prepared

Implemented durable SQLite receipt journal and authenticated submit/poll/recover routes using existing Modal spawn and native writer. Ten new targeted tests passed; full 179 Python regression suite passed before final additional test. Real read-only CPU spawn/poll uncovered built-in TimeoutError behavior; fixed and reattached original saved receipt successfully. No GPU work in this turn before manual sign-in. Browser page ready for one real generation using existing QA account (no reset); zero receipts, anonymous submit/poll denied, loopback only. Production remains disabled; durable hosting/store, live restart, foreign bearer, interrupted recovery and cancellation/delete remain gates. [Contract and evidence](docs/architecture/AUTH-READINESS.md#b2--nonblocking-job-api-local-qualification). Next: owner signs in, inspect exact receipt/run, verify archive and close QA.

## B1 live GPU and archive qualification — 2026-12-07

Manual verified QA sign-in succeeded without password reset. Four distinct real FIBO Lite GPU jobs: generation, edit using generated output, two batch children. All five authenticated archive downloads and independent size/SHA-256 checks passed; edit original exact match. Duplicate generation and terminal recovery retained original run/job. Native foreign-owner action/run/file/batch/list isolation passed; second live bearer endpoint isolation and interrupted recovery not exercised. Old bearer session/media 401; four accounts retained, zero active sessions. Exact synthetic runs deleted (batch via parent), five media references absent, action tombstones preserved, empty QA history, loopback server stopped. Existing Modal deployments preserved, no inference containers, one settling history CPU container at final check. No production or Stitch changes. [Evidence and remaining gates](docs/architecture/AUTH-READINESS.md#b1-live-gpu-and-r2-qualification--2026-12-07). Next: durable nonblocking submission/status API; production enablement remains gated.

## B1 verified QA address correction

Owner clarified that the earlier verified synthetic account now uses a different email address and requested no password reset. Exact database lookup confirms unchanged synthetic UUID, verified email identity and no verified MFA factor. Corrected the temporary browser allowlist and prefilled address to match the current verified account; server UUID allowlist and original prepared stable keys unchanged. Hid the recovery controls. Browser reload and ready state verified; no password changes or dispatches. Owner may use the current RenderLab password directly. Previous address mismatch was a stale local test-page assumption, not an invalid Supabase account.

## B1 manual login follow-up — 2026-12-07

Browser results show recovery request accepted but sign-in stopped at the local QA email allowlist because a different email was entered. Journal contains preparation only, no dispatch or result; zero Supabase sessions, four users retained. No GPU jobs or account changes verified. Existing QA server and original stable keys retained. Next: complete manual code/password reset for the dedicated alias or sign in to the earlier synthetic account using its exact email. No replay or deployment.

## B1 manual login test prepared

Owner chose manual login to finish B1. Loopback QA page ready in existing Brave tab, dedicated alias or earlier synthetic account, optional manual alias password recovery. Browser suite runs generation, edit from generated source, two-image batch, archive byte checks, duplicate/terminal recovery, session revocation and optional second-user media isolation. Stable-key journal prepared, no positive results claimed before owner action. [Test details and next gate](docs/architecture/AUTH-READINESS.md#b1-manual-sign-in-qa-preparation). No production deployment or Stitch changes.

## B1 live preflight — 2026-12-07

Real-provider ASGI health and six anonymous/invalid bearer denials passed. Live native catalog (eight apps) and CPU route validations for FIBO Lite generation, one-reference edit and two-image batch passed; no new native records. Automated dedicated-QA password sign-in was blocked before execution by the tool. No GPU jobs, positive live bearer qualification, R2 media qualification, account changes, or frontend/deployment changes. Four retained accounts, zero sessions, zero local QA listeners. Two existing Modal deployments retained, zero GPU containers and one idle history CPU container at closeout. [Evidence and exact next action](docs/architecture/AUTH-READINESS.md#b1-live-preflight--2026-12-07). Keep production mutations disabled; continue independent nonblocking API design if positive sign-in remains unavailable.

## B1 authenticated creative API — 2026-12-07

Implemented opt-in local QA generation/editing/batch/recovery and private image retrieval in auth_api.py, using existing native owner, action and archive contracts. Read-only default retained; qualification user allowlist and loopback origins required. Nine new offline integration tests and all 170 Python regressions passed. Simulated inference/media only; no cloud GPU, production deployment, or frontend changes. Live bearer-to-GPU/R2 qualification, nonblocking production job transport and cancellation/deletion integration remain pending. [B1 evidence and next gate](docs/architecture/AUTH-READINESS.md#b1-authenticated-creative-and-media-api--2026-12-07).

## E2 automated email QA — 2026-12-07

Owner approved dedicated test inbox workflow. New Gmail plus-alias account created, real branded signup mail retrieved, unconfirmed login denied, email code verification/same-owner session and replay denial passed, session revoked. Four users retained, primary Google-linked identity preserved, zero sessions. Local-only DPAPI QA credential and account descriptor retained outside repository. Fresh-password/native-read follow-up blocked by tool; no claim of phone rendering or production link qualification. QA server stopped. [Current checklist](docs/architecture/AUTH-READINESS.md#e2-signup-code-result-and-repeatable-qa-mailbox).

## E2 signup email preparation — 2026-12-07

Replaced default signup confirmation email with branded code-first template retaining the original link; original/current source saved. Existing Resend, confirmation policy and redirects unchanged. Local phone-to-desktop signup code and resend QA ready; owner manual test pending. Public confirmation/recovery and logo routes return 404, so production delivery/rendering/link gates remain open. No frontend deployment. [Current checklist](docs/architecture/AUTH-READINESS.md#e2-preparation--signup-email-and-cross-device-confirmation-2026-12-07).

## Google account lifecycle — live qualified

New verified Google-only signup and native reads passed; explicit disconnect/relink exercise preserved original owner and both identities; logout checks passed, three accounts retained and zero active sessions. Temporary manual linking disabled again, localhost redirect removed, QA server stopped. Production manual linking safeguards/direct API behavior and Google+MFA combination remain unqualified. Next: password recovery and deferred Resend/mobile improvements, then authenticated generation/media. Apple excluded. [Evidence](docs/architecture/AUTH-LIVE-QUALIFICATION.md#google-account-lifecycle--live-result-2026-12-07).

## Google lifecycle QA preparation — 2026-12-07

Local signup/link/unlink QA ready in Brave. Baseline two users, zero sessions, one linked Google identity. Temporary manual linking enabled and exact localhost OAuth redirect added; restore both on closeout. Password proof and local last-method guard protect the existing QA unlink/relink exercise, not a production authorization policy. Await owner manual tests. [QA evidence](docs/architecture/AUTH-LIVE-QUALIFICATION.md#google-account-lifecycle--qa-preparation).

## Google OAuth qualification — 2026-12-07

Google provider enabled and live PKCE sign-in with existing verified email account passed all nine browser checks. Existing owner UUID preserved, user count unchanged, zero active sessions after logout. Old Firebase experiment credentials removed with owner authorization (two OAuth clients, two API keys, Admin SDK service account); VGL credentials and new Supabase OAuth client preserved. Temporary redirect removed, QA server stopped. New Google-only signup, manual link/unlink and production callback not yet qualified. See [live evidence](docs/architecture/AUTH-LIVE-QUALIFICATION.md#google-oauth--existing-account-qualification-2026-12-07). Next: Google-only signup and account linking/unlinking qualification, deferred Resend/password recovery, then authenticated generation/media. Apple sign-in explicitly removed from scope by owner.

## Cross-account real-record qualification — 2026-12-07

Two distinct synthetic BiRefNet archives created and verified in R2 for the two owner-approved QA accounts. Native list/get/app_get/file cross-owner checks passed in both directions. End-to-end real-token record and action isolation passed in both directions; both logout checks passed and zero active sessions confirmed. Both exact QA archives deleted through native service and absence verified; local harness stopped. Exact local journal: B:/homelab/renderlab-inference/auth-runtime/isolation-records.json (historical evidence; never replay). Authenticated media endpoint and generation remain unqualified. [Qualification](docs/architecture/AUTH-LIVE-QUALIFICATION.md).

## Live signup and MFA qualification — 2026-12-07

Self-service signup, desktop Resend confirmation, distinct authenticated accounts, both native catalog/history reads, forged owner rejection, TOTP enrollment and fresh-login MFA enforcement passed. Final factor removal and both logout revocation checks passed; zero active sessions and MFA factors. Temporary redirect removed and local QA server stopped. Live foreign-record denial remains pending. Owner deferred production Resend/mobile confirmation improvements. See [live qualification and deferred email work](docs/architecture/AUTH-LIVE-QUALIFICATION.md).

## Signup and MFA live test preparation — 2026-12-07

Owner explicitly requested signup included. Audited actual Supabase settings: self-service email signup and confirmation enabled; custom Resend SMTP already configured; signup confirmation template uses ConfirmationURL; TOTP enabled, one factor, AAL1 timeout on. Added only the exact temporary QA callback http://127.0.0.1:8769/confirmed to redirect allowlist, preserving original production URL and redirects. Expanded external loopback-only QA harness with pinned Supabase JS 2.120.0, two account slots, signup/resend, MFA enrollment/challenge/removal and owner spoof/record checks. Assets and callback HTTP checks passed, anonymous session 401, no callback query logged, npm audit zero findings. Existing Brave QA tab ready. Await owner manual signup/email verification and two-account/MFA tests; no positive results claimed yet. Remove temporary callback and stop harness after qualification. Existing SMTP credentials untouched; no production API or UI source changes. See [account spec](docs/architecture/ACCOUNT-SETTINGS.md#self-service-signup-and-two-account-qualification--2026-12-07).

## Live password/session qualification — 2026-12-07

Owner completed manual browser qualification on WANDA using the loopback-only QA page, the actual Supabase project, and the read-only ASGI factory connected to the real native Modal history service. Local HTTP evidence: unauthenticated session 401; signed-in session 200; app catalog and owner-scoped history each 200; supplied owner rejected 400; refreshed session 200; immediately after sign-out old token 401. Supabase confirmed one verified signed-in account and then zero active sessions. No password, bearer token or response contents recorded in qualification evidence. Test account retained (owner-created); do not delete without instruction. Positive single-user password/session/read-only API qualification passes. Two-user live isolation, actual MFA enrollment/challenge, email verification/delivery, social sign-in, mutations and production deployment remain unqualified. No GPU or Stitch changes. See [qualification](docs/architecture/ACCOUNT-SETTINGS.md#manual-live-password-and-session-qualification--2026-12-07).

**Next:** complete live two-user isolation and MFA checks, finalize approved origins/hosting and email/OAuth configuration, and qualify the authenticated generation flow before enabling it. Keep the native ownership and archive contracts authoritative.

## Auth runtime and own-session RPC — 2026-12-07 (historical checkpoint)

Added read-only FastAPI runtime, exact native action allowlist, no-cache/explicit origins, 22 offline auth/API tests; 161 Python and 22 Node regressions, manifest and documentation validation passed. Applied Supabase migrations 20261207125301 and 20261207130914; current session checks use verified caller bearer and own-session-only RPC, no direct DB login or admin credentials. Retired restricted DB role is NOLOGIN/password cleared, no access to functions/schema; unused local credential removed. Live unauthenticated RPC/invalid bearer/private-schema denials and simulated claim SQL denials passed; security advisor zero findings. Two auto-confirmed dashboard synthetic accounts were created and deleted by exact UUID/email; user/session/identity counts zero. Live password sign-in tool call blocked before execution, so positive real tokens, refresh/revoke and MFA unqualified. No runtime deployment or GPU work; no UI source restored. [Account spec and runtime qualification](docs/architecture/ACCOUNT-SETTINGS.md).

**Next gate:** authorized positive sign-in and live session qualification, native CPU catalog/history checks, actual email/OAuth configuration, then runtime deployment and first Stitch integration. Never enable unqualified mutation actions or bypass verification.

## Auth foundation — 2026-12-07 (historical checkpoint)

Owner authorized starting auth-first backend work. Added server-only model-infra/auth_boundary.py and offline tests: Supabase verified identity, immutable namespaced owner, strict native action mapping and mandatory session lookup. Existing RenderLab Supabase project is healthy, empty and has verified email signup enabled; Google/Apple disabled. Live invalid-token rejection and nonexistent-session SQL denial verified. All 151 Python regressions (12 new auth tests), 22 Node regressions, eight creative apps, seven workflows and documentation validation passed. No database, accounts, auth settings, external UI, deployment or GPU changes. Positive live sign-in not qualified. Next: choose runtime/registration/session policy, provision restricted session-reader credentials and synthetic test accounts, then qualify real sessions and expose the first authenticated app API. See [account spec](docs/architecture/ACCOUNT-SETTINGS.md).

## Account management planning — 2026-12-07

Owner is designing RenderLab externally in Google Stitch and requested [account settings backend requirements](docs/architecture/ACCOUNT-SETTINGS.md) for later implementation. Six UI sections, auth lifecycle, logical records, proposed operations, trusted ownership, export/deletion and acceptance gates are recorded. No UI source restored; no backend, database, provider, live data or deployment changes; no runtime tests. Google Stitch is the current UI design workspace; the earlier Freefield frontend adoption plan is superseded. The integration architecture and implementation remain unapproved.

**Account plan:** the initial owner-contract audit and provider selection are complete; remaining implementation gates are listed in the auth foundation above. Continue external UI design independently. No commercial features.

## Current baseline — 2026-12-07

**Owner direction:** continue the new UI in Google Stitch. The previous temporary playground and custom studio UI remain retired from the repository. Do not revive their implementation. Preserve the existing Freefield-derived backend; its frontend is not the integration target.

| Area | Current state |
|---|---|
| Modal image inference and CPU history | Retained; previous representative qualification unchanged |
| Registry | Seven executable image workflows, three model families |
| Creative apps | A1–A6 complete within documented representative scope; eight apps |
| Batch and archive | Existing durable identities, verification, recovery and cancellation retained |
| Frontend | External Google Stitch design in progress; repository integration not started |
| CI | Offline backend contracts/regressions only |

**Current backend milestone:** authentication and trusted owner boundary plus read-only ASGI API in source and own-session RPC deployed; single-user live password/session/read-only API qualification passed; two-user isolation, MFA, provider configuration and runtime deployment remain pending. Qualify sign-in and owner-isolated app/history access before wiring the first Stitch generation flow. Do not bypass ownership, archive verification or duplicate-action protections. Full account management and storage improvements can follow in independently qualified increments.

## Storage performance proposal — 2026-12-06

Owner requested saving the [storage and media-delivery recommendations](docs/architecture/STORAGE-PERFORMANCE.md). Documentation only: retain R2; prioritize direct authorized transfers, image derivatives, private caching, pagination and lazy loading; benchmark Local Uploads and GPU region alignment before adoption. No live storage, frontend, inference or provider configuration changed; no actual performance baseline or implementation audit performed. Editable visuals reconstruct the chat upload diagram, transfer-size comparison and static calculator example; the interactive calculator itself is not preserved. Next storage action, only if separately authorized: audit current contracts and establish baseline measurements before implementing changes. Current frontend direction is external Google Stitch; storage work remains separate.

## Owner decisions and roadmap

Personal non-commercial research/portfolio project. Modal-only inference; no RunPod/Vast/local GPU, custom quantization, billing, subscriptions or usage limits. Video/audio and other models deferred. Specialized template visual quality release gate remains open. No automatic playground startup (retired). Preserve data on B: and private credentials outside Git.

## Current backend access and source map

- [Infrastructure guide](model-infra/README.md) and [operator reference](model-infra/REFERENCE.md): existing renderlab-inference and renderlab-history deployments, trusted native actions, private R2 and Modal volumes. No live configuration changed during cleanup.
- [Registry](workflow-registry/README.md), [app abstraction](docs/architecture/APP-ABSTRACTION.md), [template contracts](docs/architecture/A6-TEMPLATES.md), [creative definitions](apps/creative/README.md).
- [A5 compatibility](docs/architecture/A5-QUALIFICATION.md), [batch hardening](docs/architecture/BATCH-HARDENING.md), [security remediation](docs/architecture/SECURITY-REMEDIATION.md), [image qualification follow-up](docs/architecture/IMAGE-QUALIFICATION-FOLLOWUP.md), [chronological native evidence](model-infra/QUALIFICATION.md).
- WANDA local Python 3.12: B:/homelab/renderlab-inference/security-venv/Scripts/python.exe. Use offline tools/check_regressions.py, registry npm test/validate/check:nodes. No cloud reruns in this cleanup.
- Headless qualification fixtures and legacy form validation tests moved to model-infra/qualification; A5/A6/batch script paths updated. Future A5 batch checks native committed run/job identity instead of retired client projection. Historical projection evidence remains historical. UI-specific browser/action-journal tests and frontend build removed.

## Continuity rule

Read current source and docs before work. Keep trusted action identity, owner scope, receipts and exact original/output checksums, single-writer archive, fail-closed reserved/uncertain records. Never replay ambiguous GPU submissions. Actual provider outage/physical loss remains unverified; do not force delete guarded lost work. Do not expose secrets.

Historical technical and UI records remain in [pre-cleanup commit](https://github.com/faresmohamed260/renderlab/tree/df0069f) and [prior handoff](https://github.com/faresmohamed260/renderlab/blob/df0069f/HANDOFF.md), not active instructions. Original design assets recoverable from Git history only. The initial repository cleanup did not alter external Stitch projects, running processes, cloud deployments, user media or storage. The subsequent owner-authorized local cleanup stopped the old loopback playground server and removed its generated files and retired design cache. Port 3300 has no listener. No cloud services or user media were changed.

## Cleanup verification

Final residual cleanup completed: retired local UI worktrees, obsolete dependency/build caches and 88 local artifacts removed; stale provenance, documentation and operator terminology corrected. The maintenance checkout and all 38 recovery-journal files remain deliberately preserved. All offline regression suites, 22 Node tests, eight creative app manifests, seven workflows, fourteen node definitions and documentation checks passed. At that cleanup checkpoint, no frontend listener, integration or live service changes. External Stitch projects and historical Git objects remain outside the local/repository cleanup scope. See [cleanup record](docs/architecture/FRONTEND-RETIREMENT.md).
