# Authentication and backend readiness — active checklist

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Account specification](ACCOUNT-SETTINGS.md) | [Live evidence](AUTH-LIVE-QUALIFICATION.md)

Updated 2026-12-11. **Single authoritative current release checklist.** The historical evidence below is retained, not active instruction (it names QA accounts, Modal CPU apps and hosts that no longer exist). Stitch integration is not started.

## Current state

| Area | State |
|---|---|
| Setup | **One setup** (owner 2026-12-11): no production/QA/test split, no old path, only owner + agent, all data disposable. [Cleanup result](ONE-SETUP-CLEANUP.md) · [Stack](DEV-STACK.md) |
| Where it runs | Oracle (London, Always Free): API `https://79-72-92-247.sslip.io`, job writer, account worker (daily 02:40 UTC), prompt writer. Modal: only GPU render pools (`renderlab-render`, A10G, fibo-2 · kandinsky-imagesr-2 · birefnet). Supabase (accounts, jobs, library). Private R2 (media) |
| Apps and models | 8 creative apps, 7 workflows, 3 model families (A1–A6) |
| Accounts | 1 (the owner's, added in the Supabase dashboard 2026-12-11 after the wipe). Sign-ups off |
| Data | Empty: jobs, library, history files, media all wiped 2026-12-11 |
| Not yet seen | A real render (single + batch) through the Oracle setup |
| Stitch | External design workspace; integration not started |

## Active to-do list

A = core app features and account backend. B = infrastructure and reliability. E = email/auth integration. P = platform gaps from the [enterprise gap audit](ENTERPRISE-GAP-AUDIT.md) (owner 2026-12-09). U = UI features kept from the Stitch design audit (owner decisions 2026-12-09, [UI map](UI-BACKEND-MAP.md#owner-decisions-backend-missing-items-2026-12-09)). IDs identify workstreams, not execution order.

**19/34 milestones complete; 3 in progress; 12 remaining.** Milestone count, not effort estimate. 🟢 Complete · 🟠 In progress · ⚪ Remaining. Complete means verified within the documented scope, not public release.

| ID | Task | Status | Remaining order / acceptance |
|---|---|---|---|
| A1 | App architecture and schemas | 🟢 Complete | [A1–A6 evidence](APP-ABSTRACTION.md) |
| A2 | Creative app registrations | 🟢 Complete | Same evidence |
| A3 | Model/workflow routing | 🟢 Complete | Same evidence |
| A4 | Execution and history | 🟢 Complete | Same evidence |
| A5 | Live compatibility qualification | 🟢 Complete | Same evidence |
| A6 | App template system | 🟢 Complete | [Templates](A6-TEMPLATES.md) |
| A7 | Account linking | 🟢 Complete | Database guard live and qualified end to end through real Google link/unlink; manual linking enabled. [Final evidence](#a7-final-google-link-and-unlink-qualification---2026-12-08) |
| A8 | Google sign-in and MFA integration | 🟢 Complete | Google + TOTP live qualified: Google alone refused once 2-step is on, AAL2 allowed, MFA removal and account linking need AAL2. Production OAuth callback route moves to E2 (needs the frontend). [Evidence](#a8-google-and-mfa-live-qualification---2026-12-08) |
| A9 | Account settings and management | 🟢 Complete | **Live qualified 2026-12-09** ([session result](#a9-live-session---2026-12-09), [runbook](A9-LIVE-SESSION.md)): backup codes, devices, profile/photo, email and password change, export download, delete/cancel and a full purge. T8 (require current password) deliberately left off until `/auth/confirm` exists (E2). |
| B1a | Media deletion and recovery | 🟢 Complete | [Final live evidence](#b1a-final-live-qualification) |
| B1b | Execution reliability | 🟢 Complete | Worker interruption, live bounded retry and distinct-key queue/reconnect passed. Never auto-replay. [Final evidence](#b1b-final-live-queue-and-reconnect-qualification---2026-12-08) |
| B2 | Production API | 🟢 Complete | Now runs on Oracle (P7, 2026-12-11), same production rules. Originally live on Modal `renderlab-api` 2026-12-09: security review, sign-ups closed, boundary + signed-in checks, [recovery runbook](OPERATIONS-RUNBOOK.md), progress stages, [batch stop](#b2-production-batch-stop---2026-12-09). Image delivery moved to B3; restart proven on the protected host only. [Work list](#b2-production-api-work-list---2026-12-09). |
| B3 | Media performance | 🟢 Complete | Live 2026-12-10 ([evidence](B3-MEDIA-DELIVERY.md#signed-in-live-check---2026-12-10)): images straight from private R2 via 5-minute owner-only links, thumbnails/previews (backfilled), paging, 20 API containers, read-only API key (the API now signs links itself on Oracle). Signed-in two-account check passed (isolation, tamper/reuse refused, expiry, deletion removes thumbnails). Finding moved to P4: library list still 1.8–4.3 s from Egypt (server ~1 s: API in us-east, database in eu-west, ~0.4 s sign-in check per request). |
| B4 | Job history backup | 🟢 Complete | Live 2026-12-11 (owner OK): hourly packed copy of the job writer history to private R2 `backups/history/`, 30 days kept, `renderlab-backup.timer` on `renderlab-api`. Restore tested (3-file round trip byte-identical, test copy deleted). Backups cannot be signed as media links. [Server safety](SERVER-SAFETY.md) |
| B5 | Keep the Oracle servers out of "idle" | 🟢 Complete | **Closed 2026-12-20:** 7 days of keep-busy log with p95 CPU 22.8% on `renderlab-api` and 22.8% on `renderlab-prompt` (above the 20% idle line); backups fresh (30 min). Optional owner look at Oracle's own CPU graph stays in "Waiting on owner". History: Owner direction 2026-12-11: prevent Oracle reclaiming idle Always Free servers (CPU p95 < 20% over 7 days). `renderlab-keepbusy` on both servers: lowest-priority busy loop 15 min/hour, skipped when real work is busy, logs CPU each minute. First hour: p95 22.7% api / 23.0% prompt (48% counting hypervisor steal). Margin can't be raised: these servers cap our share at ~25% (2 threads: 24% ours, 73% steal). Oracle measures from inside the server (its `gomon` agent runs). Dashboard "Server safety" shows backup age + p95. [Server safety](SERVER-SAFETY.md) |
| E1 | Password recovery codes | 🟢 Complete | [Live evidence](#e1-live-recovery-result--2026-12-07) |
| E2 | Production email and Stitch integration | 🟠 In progress | 3 — Hosting decided 2026-12-11: static app on Vercel ([option A](WEB-APP-HOSTING.md)); not built. 🟢 temporary [`/auth/confirm` page](OPERATIONS-RUNBOOK.md#website-and-email-link-page) live 2026-12-09 (Confirm click, no libraries) · 🟢 [real reset email live-tested](#e2-email-link-page-live-test---2026-12-09) · ⏳ email styling incl. broken logo (`/renderlab-mark.svg` 404) — later stage, low priority (owner 2026-12-09) · ⚪ Stitch screens for every link state ([UI map](UI-BACKEND-MAP.md)) · ⚪ approved frontend, OAuth routes, mobile/desktop rendering, expiry/resend/replay, security notifications; end-to-end tests. |
| P1 | Library reads off the busy writer | 🟢 Complete | Done — Standard way (owner 2026-12-09): [library index in Postgres](P1-LIBRARY-INDEX.md) built from the history files by the single writer (outbox + daily rebuild); API reads rows; catalog/form checks on a parallel inspector. 🟢 code + offline tests · 🟢 live: table, writer login, deploy, first rebuild (111 runs) · 🟢 signed-in two-account timing: B's library answered 8× during A's render, slowest 1.84 s (idle 1.84–1.95 s), no fallback, B never saw A's image. Before U3/U4. Audit gap 1. |
| P2 | Alerts and monitoring | 🟢 Complete | Done 2026-12-11 — **Built 2026-12-11 (owner chose email via Resend):** `renderlab-alerts.timer` every 2 min on both servers ([alerts.py](../../deploy/oracle/alerts.py), tests in `tools/test_alerts.py`): services down/failed (API, job writer, prompt writer, Caddy, keep-busy, daily account pass, hourly backup, Arm retry), each server checks the other's health address, jobs/GPU renders stuck > 15 min or uncertain (need recovery), each failed/lost GPU render once. One email per change + "all clear" + reminder every 12 h; counts only, no prompts/owners/secrets. First live run: 0 problems on both servers. **Live 2026-12-11 19:3x UTC:** send-only key `RenderLab Oracle alerts` (domain mail.renderlab.faresuniform.uk) in `/etc/renderlab/alert.env` (root 600) on both servers; live test on each: keep-busy stopped → "1 problem" email, started → "all clear", all 4 accepted by Resend. Owner confirmed all 4 arrived. **API error/speed checks added:** last 10 min of the web front's request log (health checks excluded, ≥ 20 requests): ≥ 5 server errors and ≥ 5% → email; p95 > 2 s → email (Caddy log now group-readable 0640, checker in group `caddy`). Tests 8 OK; first run 0 problems on both servers. Original scope: Owner is told when an Oracle service (API, job writer, prompt writer, daily account pass) fails, jobs get stuck or need recovery, or a GPU render errors; the dashboard already shows Oracle API up/down; basic metrics (errors, latency, queue length). Absorbs runbook gap "no automatic alerts". Audit gap 7. |
| P3 | Fast dead-worker detection (Reliability Engineering) | 🟢 Complete (engineering; live qualification pending at P7) | **Closed 2026-12-13 (owner D5):** engineering complete offline — D1 Supabase-backed cancel (requested vs confirmed, Supabase/R2/Modal partial failures fault-injected), D2 per-image batch status, D3 restart only when needed; gate 644 + Node 33 ([FMEA §11](RENDER-FMEA.md#11-d1d3-implemented-2026-12-13)). Every live check, incl. your authenticated API test, is in [P7 acceptance](P7-ACCEPTANCE.md). History: **Plain-API version built + deployed 2026-12-11 (owner approved all 6; [audit](API-SIMPLICITY-AUDIT.md)):** heartbeat/watchdog removed; native signals only: Modal re-runs a crashed input → worker reports `gpu_stopped`; ComfyUI `/history` execution_error → `render_error` + node type; per-pool image limit (`render_pools.render_limit_seconds`, owner 2026-12-12: ~2.5× slowest measured: FIBO 60 s, Kandinsky 30 s, BiRefNet 30 s) → ComfyUI `/interrupt` + `timed_out`. Users see queued/running/succeeded/failed/canceled (+partial/deleted); failures carry `{code, message}` (fixed messages, never free text); unknown outcomes: server checks itself (app_recover, every 15 s, for 60 s) then `failed not_confirmed`; never a re-run. DB: `attempts.error`, `render_pools.render_limit_seconds` (additive). Tests: gate 425 + 89, registry 26. **FMEA 2026-12-12 (owner standard):** [RENDER-FMEA.md](RENDER-FMEA.md): 28 failure modes + 6 cross-cutting, each with evidence, detection, code and verification method; phase 1 fixed 3 confirmed misclassifications (F13, F20, F22; offline fault injection, deployed). **Phases 1–4 built + deployed 2026-12-12:** atomic task claim (no duplicate execution), GPU acceptance marker + stages, writer restart recovery, daily R2 orphan reconciler, named codes end to end (prompt, storage, database, writer, restart; unknown = not_confirmed), disk alert. Verified: 41 offline fault tests + gate; **live Oracle 10/10** (R2 claim race 1×200/15×412, real writer restart recovery). **Non-GPU qualification complete 2026-12-12:** F3, F7, F8 fault-tested; 4 more real gaps found and fixed (job nobody polls, reserve error after save, unmanifested R2 leftovers, journal write failure); claim-crash, partial-write and cleanup-safety tests; live run 2 8/8 (API killed mid-submit, live orphan deletion, alert email delivered + all clear) and Gemini errors 9/9 via the real SDK against a fake endpoint (no spend); every FMEA row has evidence or a stated reason; test rows deleted after export; gate 579. **Live GPU qualification 2026-12-12 ($0.86 of the $1.00 cap):** G1–G5 on A10G passed (crash mid-render → `gpu_stopped` at 89 s with no duplicate, render limit interrupt at 30.0 s, start limit fired at 121 s, prompt server down → `prompt_unavailable` in 8.6 s); found and fixed F11b (every batch failed silently on Oracle; batch 4/4 live after fix); fibo-2 start limit 120 s and render limit 80 s from measurement. [Results + review](RENDER-FMEA.md#7-final-engineering-review-of-the-render-lifecycle-2026-12-12). **F0 + X6 fixed 2026-12-12 (no GPU spend):** invalid requests rejected at submit and in the writer (`invalid_request` in 0.25–0.29 s live, was ~60 s `not_confirmed`; such jobs now delete); validator cached (12.8 ms p50 on Oracle); 1-slot pools terminate the container on cancel; new GPU container watchdog (every minute, graceful stops only, alerts the owner); Kandinsky/BiRefNet start limit 120 s (derived). **GPU run 2 done 2026-12-12 ($0.406 of the $0.40 cap, $0.006 over):** bounded record retry, "no record" = never started (tombstone), crash-loop breaker (`gpu_paused`), queue-path start limit; live: watchdog stopped a stray GPU (alert lost → fixed), Kandinsky render limit 30 → 115 s and BiRefNet start limit 120 → 280 s after both failed live, Kandinsky start 60 s, corrupt images refused at submit, Modal-blocked job recovered. [Run 2](RENDER-FMEA.md#6b-live-gpu-qualification-run-2-2026-12-12-owner-cap-040). **Final pass 2026-12-12 (no GPU spend):** fallback double-GPU fixed (render waits for the pool's booting warm-up), breaker half-open = one trial start, state-aware "no run" close (30 s instead of 45 min when no live owner), watchdog email delivered live from a synthetic event, spend guard [`gpu_budget.py`](../../tools/gpu_budget.py) (overrun = container time, not price), G7 live on CPU, F17 and F8 end to end offline; 3 more real defects found and fixed on the way (F8 unpublished hand-over, G7 reason dropped, alert subject). [Final pass](RENDER-FMEA.md#6c-p3-final-pass-2026-12-12-no-gpu-spend). **Owner decisions 2026-12-12:** Kandinsky start limit stays 60 s; remaining live GPU checks deferred to P7 (criteria + procedures kept); breaker unchanged (demand-driven); variable GPU start times accepted; container restarts and delayed stop after cancel on hold; sign-in check with the owner's own account. **Modal platform audit 2026-12-12 (no GPU):** [findings](MODAL-PLATFORM-AUDIT.md). **Round 2 (owner decisions):** R2 (per-call render limit), R3 (fresh/restored start label from Modal's own restore mechanics) and R4 (Modal pool counts in start-limit logs and the watchdog) built and tested offline, 9 new tests, not deployed (render app + writer go out together at P7); R5 already set by the owner ($30, promo credits only), audit corrected. Researched: R1 (recommend 280 s = longest pool start limit, not 256 s; Modal allows one value per class), R6 (no native way to stop restarts; keep fail-on-restart), R7 (full cancel lifecycle; **new defect M13**: on the 2-slot BiRefNet pool a cancel shuts the whole container down, stopping the other render, SDK-confirmed). **CPU probe 2026-12-12 (≤ $0.006 of the $0.05 cap, cleaned up):** native start-up limit restarts the start in a loop and never fails the call, so R1 recommendation reversed to *don't add*; pool counts confirmed per pool; M13 confirmed live (sync cancel re-runs the other render from scratch; async spares it). [Results](MODAL-PLATFORM-AUDIT.md#probe-results-2026-12-12-cpu-only). **Architecture assessment 2026-12-12 (no changes, no spend):** [assessment](MODAL-ARCHITECTURE-ASSESSMENT.md): keep Modal classes, R2, Postgres, claim, start limit, breaker, watchdog, alerts (real Modal gaps); our dispatcher/fallback path, `warm()` prewarm and GPU sharing duplicate Modal or cause defects (M13); ComfyUI death is not reported to Modal (missing `stop_fetching_inputs`). Recommended: A1 now (1 render per container + ComfyUI health; removes M13), A2 before P7 GPU qualification (one path, Modal holds overflow; needs owner decisions on cross-pool GPU budget and fair order). R1/R6/R7 on hold. **Single-path design 2026-12-12 (owner approved all 5 changes; offline only, no spend, not deployed):** [design](SINGLE-PATH-RENDER-DESIGN.md): 1 render per container (M13 gone), ComfyUI death retires the container (`stop_fetching_inputs`, `renderer_stopped`), one submit path (dispatcher, fallback, prewarm, hand-over, budget and fair order removed; Modal `max_containers` per pool), reconciler records only. FMEA [§9](RENDER-FMEA.md#9-single-path-reassessment-2026-12-12): 8 modes eliminated, new N1–N7 (N1 pool-full start-limit rule; N6 stuck-`dispatching` gap found and fixed). Code and tests −816 lines net; full gate passes. Migration [`render-queue-single-path.sql`](../../model-infra/render-queue-single-path.sql) + deploy + live checks (a)–(i) at P7. **Final Modal decisions 2026-12-13:** R1 not configured, R6 accepted, R7 = O1. [Cancel study](RENDER-CANCELLATION-STUDY.md). **O1 built 2026-12-13 (offline only, no spend, not deployed):** cancel at every stage incl. active inference, one image of a batch without stopping the others, finished images kept, ComfyUI's native targeted job cancel, warm reuse; if ComfyUI does not confirm, kill ComfyUI + retire container (fallback); reported `canceled`, never re-run; Kandinsky now stops mid-image via a module interrupt hook (`comfy_module_interrupt.py`); system stop markers create-only; API `{"image": n}`. **N1 checked:** could wait forever (stale busy rows; backstop left the Modal call queued) → fixed (busy rows expire at Modal's 2,100 s call limit; 2,200 s last-resort backstop = failed start). [FMEA §10](RENDER-FMEA.md#10-cancellation-o1-and-n1-review-2026-12-13): 11 new modes C1–C11; gate 610 incl. 34 cancel tests. **Readiness:** engineering complete offline; P3 closes after P7 checks (a)–(q) and the sign-in check ([§10d](RENDER-FMEA.md#10d-p3-readiness-assessment-2026-12-13)). **Closure plan 2026-12-13 (review only, $0):** [P3-CLOSURE-PLAN.md](P3-CLOSURE-PLAN.md): C10/C11 are our gaps (fix proposed), new gaps B1 (canceled batch image reported only at call end) and B2 (needless ComfyUI relaunch), hook overhead ~3 µs per layer call (CPU microbenchmark; ❔ live), P7 plan with costs (expected ≈ $0.89, worst ≈ $2.89), sign-in check never run → run once after the P7 deploy. **Left (needs owner):** decisions D1–D5. P3 stays open. Original scope: On the direct render path (GPU pools): detect a lost GPU/worker within about the expected render time (heartbeat/lease or deadline), not only when a new GPU starts or after 9 h; then recover, never replay. Absorbs runbook gap "GPU dies before any image exists" (qualify it). Follows B1b. Audit gap 4. |
| P4 | Queue visibility and scaling (100 users at once) | 🟠 In progress | 2 — Built and live: [GPU render pools](P4-PARALLEL-RENDERS.md) (one pool per model, up to 4 A10G, memory snapshots: GPU ready ~6 s), [direct render path](DIRECT-RENDER-PATH.md) for every render incl. batches on one GPU (batch of 3: images at 40/55/69 s), queue/progress stages, prompt writer on Oracle (1.7–5 s). Canary, QA routing and the old path are gone (one setup). **Left:** re-measure on the Oracle setup — the old numbers (load test 0 errors, end-to-end from Egypt 1.1–2.0 s 🔴) were against Modal US/EU entry points. Run the 100-user load test against the Oracle API (1 GB Always Free server; may need the Arm upgrade). **Run 1 2026-12-11 🔴:** p95 server time 6.3 / 6.7 s, 2 errors (cause: database trips queued on 2 connections). **Speed-up + run 2 🟢 server:** server p95 0.22 s library / 0.21 s status, 0 errors in 2,352; end-to-end from the owner's PC still ~2 s (the PC is the bottleneck: even Cloudflare thumbnails took 5 s). Arm server retry running every 5 min since 2026-12-11 18:55 UTC (owner added the API key; delete it once the server exists). Test data deleted. [Results + options](P4-SCALING.md#load-test-on-oracle---2026-12-11-100-sessions-2-test-accounts--50-60-s-reads-only-from-the-owners-pc-) (recommended: move the API to a free Arm A1 server) and time press-Generate → image (render timing waits until everything else is done, owner 2026-12-11). **Acceptance (owner 2026-12-10), p95 under 100 users:** library list < 0.5 s · thumbnail < 0.3 s · job status < 0.5 s · 0 errors. No user quotas (owner 2026-12-08). Audit gap 2. [Design](P4-SCALING.md) · [history](P4-PARALLEL-RENDERS.md) |
| P5 | Live progress events | ⚪ Remaining | 6 — Workers report their own steps (and in-render progress); browser gets updates without constant polling. Builds on the live progress stages; the same events feed U1 notifications. Audit gap 5. |
| P6 | Database backups | ⚪ Remaining (owner decision) | 8 — Point-in-time recovery for receipts and accounts; Supabase Free has none, needs a paid plan (owner's cost decision). Audit extra. |
| P7 | CPU work to an always-on server (Oracle) | 🟠 In progress | 18 — Owner direction 2026-12-11. Done: H0–H7 ([move plan](CPU-HOST-MOVE.md)): two Always Free AMD Micro servers in London (`renderlab-api`: API + job writer + account worker; `renderlab-prompt`: prompt writer, private), HTTPS only, keys per service; switched live 2026-12-11 ([switch](CPU-HOST-MOVE.md#h7-switch---2026-12-11)). Then the [one setup cleanup](ONE-SETUP-CLEANUP.md): every render on the GPU pools, QA/canary/old path removed, Modal = `renderlab-render` only, test data and all accounts wiped. **Left (owner 2026-12-11: renders wait until everything else is done):** one single + one batch render, timed press-Generate → image. **Also at P7 (owner 2026-12-12):** deploy `renderlab-render`, the Oracle writer and the [single-path](SINGLE-PATH-RENDER-DESIGN.md) migration together (Modal audit R2/R3/R4 and the single path change the call signature and schema), run the [single-path and cancel checks (a)–(q)](SINGLE-PATH-RENDER-DESIGN.md#p7-qualification), then confirm live: per-call limit, fresh/restored labels vs Modal's dashboard icon, pool counts; plus the P3 items deferred to P7 ([criteria](RENDER-FMEA.md#7-final-engineering-review-of-the-render-lifecycle-2026-12-12)). Owner account exists. Later option: Arm A1 upgrade (London full). |
| U1 | Notifications | ⚪ Remaining | 7 — Uses P5 events. In-app bell (unread count, mark read, clear) plus browser push when the tab is in the background (permission asked, per-event switches in Preferences). Events: render finished/failed, batch stopped, export ready (also by email: exports are built once a day, so users may have left), deletion reminders. Needs a notification store and push subscriptions. |
| U2 | Standalone uploads | ⚪ Remaining | 9 — Upload images to the Library outside a job; private R2 storage, owner-only access, same type/size limits and deletion safeguards as job media. |
| U3 | Albums and favorites | ⚪ Remaining | 10 — Needs P1. Replaces folders. Named albums, one image in many albums, deleting an album never deletes images; favorite flag and filter. Needs the Stitch Library redesign. |
| U4 | Library search and sort | ⚪ Remaining | 11 — Needs P1. Server-side search (prompt, app, date, type) and sort with paging, owner-scoped. |
| U5 | Basic edit tools (no GPU) | ⚪ Remaining | 12 — In the Studio (Create and Edit), not a Library pop-up (owner 2026-12-09). In-browser crop, rotate, flip, resize and adjustments (brightness, contrast, exposure, saturation, warmth, sharpness). Save asks "Save as copy" or "Replace original"; replace keeps the original until the new file is verified and uses the protected deletion path. |
| U6 | Auto-select subject | ⚪ Remaining | 13 — Subject mask for Edit, reusing the existing BiRefNet model; mask-only result, no automatic replay. |
| U7 | Preferences | ⚪ Remaining | 14 — Studio defaults (size, image count, output format, last app) and notification settings (per event, push on/off). |
| U8 | Send feedback | ⚪ Remaining | 15 — Feedback form stored privately (owner-only read) with a copy emailed to the owner through the existing Resend sender. |
| U9 | Documentation link | ⚪ Remaining | 16 — Opens a separate docs site in a new tab; site and content are separate work. |
| U10 | Layers | ⚪ Remaining | 17 — Layers panel in Edit Image (owner 2026-12-09): each generated edit becomes a layer with its mask; visibility, opacity, order, image layers you can move/resize. Save flattens to one image through the U5 save path; no layered-document storage. |


## B2 production API work list - 2026-12-09

| Step | Status | Notes |
|---|---|---|
| Leaked-password warning | 🟢 Reviewed | Supabase only offers it on the Pro plan; the organisation is on Free and billing changes are out of scope. Accepted risk, mitigated by the 15-character minimum, recent-sign-in + emailed code for password change, and 2-step sign-in. Advisor still shows 1 WARN (expected). Revisit only if the owner moves to Pro. |
| Production domain and browser origins | 🟢 Decided | Owner 2026-12-09: keep **`https://renderlab.faresuniform.uk`** (same domain as before). Checked: DNS points to Vercel, which serves the "RenderLab — Under Development" placeholder (HTTP 200); `/auth/confirm` is still 404 (E2). Allowed browser origin for the API: exactly `https://renderlab.faresuniform.uk`; loopback stays for local QA only. Matches the Supabase Site URL already used in the email templates. |
| Production API mode | 🟢 Code + tests, **not deployed** | `create_app(production=True)` in [auth_api.py](../../model-infra/auth_api.py): every signed-in user admitted; creative work only through durable receipts (`/v1/jobs`, same-key never runs twice, no auto-replay); synchronous `app_run` stays closed; batch stop and job deletion on (B1a/B1b qualified); refuses QA lists, scoped deletion, loopback/HTTP origins. New [production_host.py](../../archive/model-infra/production_host.py): Modal app `renderlab-api`, public ASGI (no proxy auth, Supabase bearer only), origin fixed to `https://renderlab.faresuniform.uk`, publishable key only, same pinned DB CA, max 4 containers. QA host unchanged. [test_production_api.py](../../model-infra/test_production_api.py): 9 tests; 248 model-infra tests pass. |
| Production secret | 🟢 Created | Owner created `renderlab-api-production-config` (main) 2026-12-09 18:52. Agent check, names only: exists, all 5 required keys present; values never read. |
| Security review (code) | 🟢 Done, no blockers | See [B2 security review](#b2-public-endpoint-security-review---2026-12-09). |
| Deploy | 🟢 Live 2026-12-09 | Owner go-ahead ("Yes, deploy it"). `renderlab-api` (`ap-yeEa0SsoMaaHyUPzuKJrvw`) from clean main @ 87cdbdb, security venv modal 1.4.2. URL `https://faresmohamed260-main--renderlab-api-api.us-east.modal.run`. See [live checks](#b2-production-api-live-checks---2026-12-09). |
| Signed-in live checks | 🟢 Passed 2026-12-09 | Owner ran steps 1–3 on the local check page. See [signed-in results](#b2-signed-in-production-checks---2026-12-09). Batch stop not yet live-tested in production. |
| Production media delivery | ➡️ Moved to B3 | Owner 2026-12-09: image delivery is tracked in B3 (audit gap 6). Pictures work today through the API (live-proven); direct links/CDN are B3. |
| Operational recovery | 🟢 Runbook written 2026-12-09 | [Operations runbook](OPERATIONS-RUNBOOK.md): job states, API down, stuck job, GPU loss, batch stop, secret/DB credential, account worker, abuse, emergency shutdown. Uses existing `app_recover`, never replays. Written from code; not a drill. |
| Deployment qualification | 🟢 Passed 2026-12-09 | Health, anonymous denial, two-account isolation, submit/poll/media, delete, progress stages and [batch stop](#b2-production-batch-stop---2026-12-09) live on `renderlab-api`. API restart was proven on the protected host 2026-12-08 (same Postgres receipt store and code path); not repeated on `renderlab-api`. |

## B2 public endpoint security review - 2026-12-09

Code review of `production_host.py` + `auth_api.py` production mode + `auth_boundary.py`. No blockers.

| Area | Finding |
|---|---|
| 🟢 Sign-in | Every request: Supabase verifies the bearer (`/auth/v1/user`), then claims checked (issuer, subject, role, audience, expiry). Anonymous and unconfirmed-email accounts refused. 2-step users must be AAL2. |
| 🟢 Signed-out / locked accounts | `renderlab_session_active` per request: live session row, not banned, not deleted, and **no pending account deletion** (locked accounts refused). |
| 🟢 Ownership | Owner comes only from the verified identity (`native_request`), never the request. Jobs, recovery, cancel, delete, media and export links are owner-scoped (tests: foreign → 404). |
| 🟢 Duplicate/replay | Creative work only via durable receipts; same key never runs twice; changed payload 409; no automatic retry or replay. Synchronous `app_run` closed. |
| 🟢 Browser boundary | Origin allowlist exactly `https://renderlab.faresuniform.uk`; other origins 403; CORS without credentials; `no-store`, `nosniff`; generic error messages. |
| 🟢 Secrets | Host holds only the publishable key and the restricted job-writer role (pinned CA, verify-full). No R2 key, no Supabase secret key, no Modal proxy token in the browser. |
| 🟢 Input limits | Strict JSON (no duplicate keys/NaN), 16 MB body cap, strict run/file name patterns, image signature check on media. |
| 🟢 Cost exposure | **New sign-ups are off** (owner decision 2026-12-09, until the owner declares RenderLab finished), so only existing accounts can start GPU jobs. No usage quotas (owner decision 2026-12-08). |
| 🟠 Not yet live-tested | Unscoped own-job deletion in production (B1a was qualified with scoped synthetic jobs; same owner checks). Covered by the post-deploy live checks. |
| 🟠 Housekeeping | Temporary Supabase redirect `http://localhost:8770/**` still present (owner item). |

## B2 production API live checks - 2026-12-09

Anonymous/boundary checks against the deployed `renderlab-api`, no sign-in, no GPU work, no data changed:

| Check | Result |
|---|---|
| `GET /health` (first call started a container: startup config, pinned CA and secret validated) | 🟢 200 `{"status":"ok"}` |
| Anonymous `/v1/session`, `POST /v1/jobs`, media; invalid bearer | 🟢 401 "Authentication required" |
| Request from `https://evil.example` | 🟢 403 "Origin not allowed" |
| Preflight from `https://renderlab.faresuniform.uk` | 🟢 200, allow-origin exactly that site, GET/POST only, no credentials |
| Preflight from a foreign origin | 🟢 403 |
| Headers | 🟢 `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` |
| `/docs`, `/openapi.json` | 🟢 404 (not exposed) |

Modal afterwards: 5 deployed apps (inference, history, auth-qualification, account-worker, api); 1 idle API container from these checks (60 s scale-down); no GPU containers. Dashboard now treats `renderlab-api` as a normal app.

## B2 signed-in production checks - 2026-12-09

Owner signed in on the local check page (relay `auth-runtime/prod_b2_qa.py`, journal `prod-b2-journal.jsonl`). One GPU job only.

| Step | Result |
|---|---|
| 1 · Account A (`renderlab-qa`) | 🟢 Catalog + validation; one submit → 202 receipt `fda19363…`; same key again → same job (no second job); succeeded in ~2 min; own run readable; private PNG delivered (677,735 bytes, CORP same-origin); listed for owner |
| 2 · Account B (`+a9`) | 🟢 Job absent from list; receipt, recover, delete, image → 404; run and action hidden; forged owner → 400 |
| 3 · Account A deletes | 🟢 Delete 202 → status `deleted`; image 404; run hidden; repeat delete → 200 settled, no new work (first unscoped production deletion) |
| Sign-out | 🟢 After every step the old token was refused (401) |
| Database cross-check | 🟢 Exactly 1 job in the last hour, owned by account A; 2 attempt rows (run + delete) |
| Modal closeout | 🟢 5 deployed apps; 0 GPU containers; 1 idle API container scaling down; relay stopped |

## B2 production batch stop - 2026-12-09

Owner ran step 5 on the local check page (account A). One 3-image Lite batch, job `a432f2ce…`, submitted once.

| Check | Result |
|---|---|
| Batch accepted (202) | 🟢 18:54:36 UTC |
| First image on GPU before stop | 🟢 stage `generating`, 0/3 done (live progress) |
| Stop request | 🟢 202 `stop_requested`, not confirmed early |
| Batch settles | 🟢 `partial` in ~1 min |
| First image kept, rest skipped | 🟢 1 succeeded · 2 skipped |
| Skipped images never dispatched | 🟢 no job or run IDs |
| Receipt lists exactly the kept image | 🟢 |
| Kept image delivered | 🟢 PNG through `/v1/media` |

Closeout: relay stopped; Modal 5 deployed apps, 0 running containers. Test job kept in the QA account.

## E2 email-link page live test - 2026-12-09

Real password-reset email for the `+a9` test account (`548102c5…`, no 2-step). Not sent to `renderlab-qa@gmail.com`, which has no inbox we control.

| Check | Result |
|---|---|
| Email link target | 🟢 `https://renderlab.faresuniform.uk/auth/confirm?token_hash=…&type=recovery` |
| Owner opened it (Android Chrome), clicked Confirm | 🟢 verified 19:32:27 UTC (`signed_in` event) |
| New password saved | 🟢 19:33:10 UTC (`password_changed` event) |
| Signed out everywhere | 🟢 0 sessions, 0 live refresh tokens |
| Same link again | 🟢 refused (`403 otp_expired`) |
| Email logo | 🟠 `/renderlab-mark.svg` is 404 on the placeholder site; every branded email shows a broken image. Owner: email styling is low priority, later stage |

## Sign-ups closed - 2026-12-09

Owner decision: no new accounts until the owner declares RenderLab finished. Supabase → Authentication → Sign In / Providers → "Allow new users to sign up" **off** (saved, still off after reload; manual linking on, anonymous off, confirm email on: unchanged). Live check: `POST /auth/v1/signup` with an invented address → **422 `signup_disabled`** ("Signups not allowed for this instance"); database still 3 users, none created. This also blocks new Google accounts; existing accounts sign in as before (Supabase behaviour; not re-tested with a password). Re-enable only on the owner's word. UI: "Sign-ups are closed" state added to the [UI map](UI-BACKEND-MAP.md).

## Waiting on owner

Steps only the owner can take; each bullet shows on the dashboard as "Your move". Remove it when done.

- Perceived Performance: review the updated Stitch designs (progress, batch, cancel, skeletons, connection states) in [PERCEIVED-PERFORMANCE](PERCEIVED-PERFORMANCE.md#ui-designs-google-stitch) before any frontend work. At P7: turn off Supabase Realtime "Allow public access".
- P2 tidy-up (1 min, optional): request a password reset for yourself to confirm sign-in emails still arrive after narrowing the Supabase key; delete "RenderLab Modal production monitor" in Resend.
- B5 check (optional, 2 min; B5 closed 2026-12-20 on our own 7-day log): Oracle Console → Compute → Instances → `renderlab-api` (then `renderlab-prompt`) → Metrics → CPU utilization: tell the agent the peaks each hour (about 20–25% or about 45–50%). That shows which number Oracle counts.




## Planned programmes

Recorded on the owner's direction; not milestones yet.

| Programme | Starts when | Scope | Rules |
|---|---|---|---|
| Perceived Performance Engineering (owner 2026-12-12) | **In progress**: PP1–PP9 approved and final PP3–PP6 decisions made 2026-12-13; backend built offline and tested (full gate 683), PP6 Supabase Realtime built offline (migration at P7), Stitch designs updated for owner review; [source of truth](PERCEIVED-PERFORMANCE.md); live proof at P7 | Skeleton loading · progressive image reveal and blur-to-sharp · loading hints and informative microcopy · consistent user-feedback thresholds · stage-specific progress · non-blocking interactions · immediate visual acknowledgement of every action · graceful handling of slow backend steps | Same method and proof standard as [RENDER-FMEA](RENDER-FMEA.md). Feedback thresholds are independent of backend timeouts: when something takes longer than usual, tell the user without failing an active job. Never fabricate progress or misstate system state. |

## Paused work

Work stopped for an outside reason, shown on the dashboard. Remove the row when it resumes.

| Item | Since | Why | Resumes when |
|---|---|---|---|
| Stitch prompts C (Library viewer), D (Masking), E (Layers, U10) | 2026-12-09 | Stitch refused prompt C: daily credit limit for agent edits used up (F3, A–A4, W, B ran today). Nothing sent or changed. | After the P7 render check (Stitch's limit has reset; held back while the backend moved). Then run C, D, E one at a time with an audit after each ([UI map](UI-BACKEND-MAP.md)) |

### A9 live session - 2026-12-09

All owner tests passed on the deployed services (history, account worker, sign-in host). The owner signed in and typed every password and code; the agent checked the database after each step.

| Test | Result |
|---|---|
| T1 sign in | 🟢 1 session + `signed_in` |
| T2 2-step + 10 backup codes | 🟢 1 factor, aal2, 10 hashed codes |
| T3 backup code | 🟢 2-step removed, all codes cleared by design, reuse refused |
| T4 devices | 🟢 second browser signed out at once |
| T5 name + photo | 🟢 replace kept 1 file; signed-out visitor and public URL refused; remove → 0 files |
| T6 email change | 🟢 both confirmations → new address (links pasted, see gap below) |
| T7 password change | 🟢 recent sign-in and emailed code; under 15 chars and same password refused |
| T8 require current password | ⏸️ left off: reset links need `/auth/confirm` (E2) |
| T9 export | 🟢 built by worker, ready 7 days, downloaded via owner-checked host link, zip opens |
| T10 delete + cancel | 🟢 refused without a sign-in in the last 10 minutes; then locked at once and unlocked on cancel |
| X purge | 🟢 job-free test account (owner-approved) deleted by one worker pass: account, identities, sessions, events, profile, exports gone; other 3 accounts and 7 receipts unchanged |

**Gaps found:** email templates link to `renderlab.faresuniform.uk/auth/confirm`, which returns 404 (website retired) → owner pasted links into the QA page (`verifyOtp`). Must be built with E2. Alert emails (email/password changed) not confirmed by owner. A different signed-in user opening another's photo/export was covered by rolled-back and offline tests, not live.

**Closeout:** QA relay stopped; its temporary Modal proxy token was revoked manually after a forced stop (0 left). Leftover test sessions signed out. Final: 3 users, 4 identities, 0 sessions, 0 factors, 0 objects, 1 export (expires 2026-12-16), 0 deletions, 7 receipts. Modal: inference, history, auth-qualification, account-worker deployed; 1 idle worker container scaling down. Security advisor: only the existing "leaked password protection" warning. **Owner still to do:** remove the temporary redirect `http://localhost:8770/**`.

E1 code-based password recovery is complete in QA. E2 and final OAuth callback acceptance depend on actual frontend routes; preparatory backend work can precede integration. Immediate single-image cancellation is unsupported, not an implicitly approved feature. Historical native worker replacement and current creative-path interruption have passed; lost output is not regenerated. Existing authorization gates for paid or destructive live testing remain.

**Scope:** no generation quotas, credits, billing, subscriptions or Apple sign-in. Preserve Modal-only inference, private R2, Freefield-derived backend, existing Resend/Google credentials and mandatory email confirmation. Auth abuse protections and internal worker safeguards are distinct from generation quotas. No retired frontend restoration. Video/audio and model expansion are future scope.

## Historical qualification evidence

All subsequent sections are dated evidence, not active next-step instructions. Later checkpoints and owner decisions supersede earlier notes. In particular, all prior generation-quota qualification is historical and canceled.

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

Reuses the existing managed Supabase project (Postgres 17), rather than adding a database provider or running a public service on WANDA. [Schema](../../model-infra/job-receipts-postgres.sql), [adapter](../../model-infra/postgres_jobs.py), [tests](../../model-infra/test_postgres_jobs.py), [protected host](../../archive/model-infra/auth_host.py). New private renderlab_jobs schema has jobs, attempts and schema_version tables, unique owner/action and operation keys, indexed latest attempts, RLS on all three tables. Dedicated renderlab_job_writer is NOLOGIN, NOINHERIT, no superuser, no role/database creation, no bypass RLS. Anon/authenticated/service_role have no schema access or receipt privileges. Writer has explicit read/insert and mutable attempt-column updates only, no deletion or job identity updates. Verified actual grants and role attributes. Managed migration renderlab_private_job_receipts applied successfully. SQL smoke test under management role exercised advisory transaction lock, receipt insertion/transitions and both duplicate constraints in a rolled-back transaction; final jobs/attempts counts zero. Attempt to assume writer role denied by management connection, so do not claim actual application-role query execution. No credentials provisioned and no unrelated schema or auth settings changed. Role connection and concurrent real multi-process execution require subsequent qualification.

PostgresJobStore shares the existing receipt state machine, using parameterized SQL, short serialized advisory-lock transactions, commit before external dispatch, same owner/key fingerprint and immutable native writer. PostgreSQL uses schema version 1; no automatic runtime DDL. TLS verify-full, pinned CA, exact configured direct or shared session-pooler host, expected dedicated role and port 5432, actual current_user check, connection/lock/statement timeouts. The production candidate is separate CPU-only Modal ASGI hosting with proxy authentication required; existing inference/history remain authoritative. Protected host definition imports locally; no image build, new Modal app, secret, proxy credential, endpoint or DNS change. Browser must never receive Modal proxy credentials, DSN or private receipt. Public hosting architecture and secure browser-to-API admission remain separate review.

Five new adapter tests passed; all 185 Python regressions passed, eight creative apps valid, pip check clean. PostgreSQL driver pin psycopg[binary]==3.3.9. Live database migration and permission audit are not a real client/driver or failover test. Supabase security advisor now reports one independent warning: leaked-password protection disabled. Track separately; assess plan support and enable only with explicit auth configuration review. See https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection . Existing four users and zero sessions retained.

Next: securely provision dedicated login secret and pinned CA through approved operator path, qualify real shared-store TLS connection and multi-process concurrent duplicate/restart behavior with synthetic receipts, deploy only protected qualification host after authorization, then run an actual pending-job API interruption test. Keep production mutations/media gated. Remaining second-bearer isolation, interrupted native recovery, cancellation/deletion, provider 503 reliability, email links and manual-linking safeguards unchanged. No manual user action needed in this preparation checkpoint; secure secret provisioning may require owner input if approved tooling cannot perform it.


## B2 live shared PostgreSQL receipt qualification

The dedicated renderlab_job_writer LOGIN credential was provisioned through the project's database role dashboard, generated locally using the OS cryptographic RNG and retained only in WANDA user-scope DPAPI storage. No personal account, QA login password, or administrator credential reset. The Supabase root CA was obtained from the project dashboard; TLS hostname/certificate verification is mandatory. The initial pooler connection failed with ENOTFOUND because aws-0-eu-west-1 was the wrong tenant endpoint. The actual dashboard session pooler is aws-1-eu-west-1.pooler.supabase.com:5432. Corrected the endpoint, not the password; restricted-role connection passed with sslmode=verify-full, database version 170006 and current_user renderlab_job_writer. No TLS downgrade or privileged-role substitution. No global SSL-enforcement toggle change.

[Repeatable qualification script](../../archive/model-infra/qualification/qualify_shared_receipts.py) exercises the real managed database and restricted driver connection using synthetic transport and non-user owner UUIDs. Two simultaneous independent Python processes shared one stable key and returned one durable job ID; exactly one synthetic spawn marker and one attempt. A third fresh process observed the pending receipt, reused the same key without dispatch, rejected changed inputs, denied foreign status/recovery, settled the original receipt and confirmed terminal recovery without dispatch. Restricted-role SQL attempts to delete an attempt, update job ownership, update attempt identity or read auth.users were denied, using savepoints to avoid effects. This proves actual cross-process receipt persistence and concurrency on the managed PostgreSQL database, not an actual pending Modal GPU interruption or deployment failover. No GPU, R2 or account changes. Administrator cleanup verified exact synthetic owner/key/job/receipt and single-row counts before deleting the test attempt and job under the advisory lock. Final jobs=0, attempts=0, four users, zero active sessions; dedicated role login enabled with restricted permissions. Local verification plan/evidence retained outside the repo under shared-receipt-qualification-20261207.

Next: securely configure the proxy-protected CPU Modal host using the qualified DSN and pinned CA (separate secret), qualify its hosted runtime and proxy boundary, then perform a real in-flight API interruption test with one stable GPU action. Do not expose proxy credentials or DSN to the browser; public production routes still disabled. No hosted deployment or Modal secret created in this checkpoint. Other release gates remain open: second live bearer isolation, interrupted native recovery, cancellation/deletion, provider 503 reliability, production email links and manual account-linking safeguards. No manual user action needed for shared-store qualification.


## B2 protected host configuration — 2026-12-08

The previously qualified shared database and existing Modal inference/history apps are unchanged. Prepared the protected CPU host for a server-to-server qualification deployment. Added startup validation requiring explicit valid QA UUIDs, the shared PostgreSQL DSN, explicit database host, bounded CA PEM and no browser origins whatsoever; rejects local receipt DB fallback. Modal proxy authentication remains mandatory. Five new host configuration tests passed; all 190 Python regression tests passed, eight creative apps validated, zero documentation errors.

Blocker: the operator tool rejected transfer of the existing database service credential into Modal's named secret store. Initial preparation also found the local QA config contains only the publishable key, not a URL property; corrected that nonsecret assumption, but no remote secret was created. Do not bypass the tool restriction, print credentials or move them into source. Verified Modal secret list and app list: qualification secret absent, only the two existing inference/history deployments. No host build or runtime/proxy HTTP qualification claimed, no GPU work or public API enablement.

Owner/operator must provision the new Modal Secret in environment main using the [operator runbook](PROTECTED-HOST-SETUP.md). Afterward, verify its existence without reading values, deploy only the proxy-protected qualification app and test authorized health versus unauthenticated denial. Installed Modal 1.4.2 lacks the newer modal curl/workspace CLI commands; qualify a compatible trusted server-side proxy client separately, never place proxy credentials in the browser. Then perform real pending-GPU interruption/restart and second-bearer tests. Production release gates remain unchanged.


## Protected Modal host deployment — 2026-12-08

Owner manually provisioned the dedicated Modal secret. Verified secret metadata without reading its values. Deployed proxy-protected CPU qualification app renderlab-auth-qualification (ap-7zjrDIIuwLCEG8tY6iCVu9) in main; initial Windows console encoding issue fixed with UTF-8 output. Image pip check passed. No changes to inference/history, public API, DNS or Stitch. Anonymous HTTP health, session and job-status requests returned 401 before and after corrective redeployment. Protected deployment remains at zero running containers.

The installed server SDK remains pinned at 1.4.2; isolated operator CLI venv uses 1.7.0. Experimental modal curl against the web-function endpoint returned missing proxy credentials (401). Two newly created temporary proxy tokens (second explicitly scoped to main) were rejected; the scoped attempt reported invalid credentials. Both tokens revoked in finally blocks. Do not claim successful authorized HTTP request, bypass proxy authorization, or loop on the same failed approach. Root cause not yet established. Next investigate supported Modal web-function proxy-token authentication and provider diagnostics; no user login or GPU submission before positive proxy access.

Independent one-off read-only CPU configuration probe (qualify_protected_host.py, same dependency image and named secret, no HTTP endpoint) initially failed at PostgreSQL CA-file loading. Confirmed original dashboard CA DER SHA-256 locally; added strict PEM whitespace normalization that accepts only one certificate matching the exact approved fingerprint. No TLS downgrade or replacement trust root. Updated probe passed actual cloud PostgreSQL verify-full connection as renderlab_job_writer, schema/receipt counts zero, ASGI construction and invalid bearer denial. Corrected host redeployed successfully. This is cloud startup/configuration evidence, not successful authenticated HTTP invocation. The ephemeral probes stopped. User need not repaste the secret. Certificate rotation requires approved fingerprint update. No GPU or media work. Remaining: authorized proxy HTTP health/application checks, real in-flight restart, second-bearer isolation, interrupted recovery, production admission/reliability/cancellation/delete. Public production remains disabled.


## B2 protected HTTP qualification and pending restart preparation — 2026-12-08

Verified deployment ID and exact URL with the Modal SDK. Using the isolated operator SDK 1.7.0, created a fresh temporary proxy token, explicitly allowed main, verified its scoped metadata, and used the provider-documented combined Bearer format for /health (HTTP 200, application nosniff header). Separate Modal-Key/Modal-Secret headers with no application bearer then reached the ASGI session guard (HTTP 401, application nosniff header). Anonymous request denied at proxy (401). Revoked the temporary probe token. No credential value logged. See https://modal.com/docs/guide/webhook-proxy-auth . The earlier proxy failures' root cause remains unconfirmed; a new relay using separate headers immediately after token creation also failed the health guard and revoked its token. Reused the undispatched plan with explicit environment membership verification and combined health check before separate-header session check; all startup probes passed. Do not describe this as proof that token propagation caused the earlier errors.

Temporary loopback QA relay hosted_restart_qa.py running at 127.0.0.1:8769 in the isolated operator SDK environment; existing Brave tab displays hosted_restart.html and ready state. Fixed protected origin/destination and limited local operations only, exact verified QA user, no generic forwarding, no browser proxy credentials, no raw auth/body logging, no public endpoint change. The relay holds one newly created temporary main-scoped proxy token in process memory; token ID metadata is journaled for revocation at closeout. Plan hosted-restart-plan.json and append-only hosted-restart-journal.jsonl stored outside repo. Local script and JS syntax checks passed, planned FIBO Lite route validated offline, local assets HTTP 200. No dispatch intent or GPU job at preparation.

Owner manually signs in with existing QA password, no reset. Suite uses actual protected HTTPS session/catalog/history/validation and submit; one planned stable key, preflight empty QA history/no pre-existing inference container. A 202 pending receipt plus observed inference container is required before terminating only the exact protected qualification API container(s), not inference/history. Verify replacement container, same receipt and same-key retry, successful original GPU result, private media checksum, revoked-session/receipt/media denial. If the job finishes before interruption or any probe fails, do not claim pending restart or submit a replacement; inspect original journal and database receipt. Native GPU interruption itself is not exercised. On closeout independently verify exact native run and PostgreSQL attempt count, remove only qualified synthetic archive, preserve historical receipt/tombstone, revoke the relay proxy token (metadata ID from journal) and stop the matching loopback process. Remaining second-bearer and native interruption recovery, production admission/cancellation/deletion, 503 reliability, email/manual linking gates stay open. Public API and Stitch unchanged.


## B2 actual hosted API interruption — GPU and receipt survived

Manual QA sign-in passed on the protected HTTPS endpoint, catalog returned eight apps, initial history was empty and live route validation passed. One planned FIBO Lite 1024x1024 generation submitted with HTTP 202 in 5.64 seconds; durable job a8db8f4e71ac46d4acaafbf7997aae84. Pending receipt plus active inference container observed before interruption. Stopped exactly the qualification API container ta-01M9B3PHS9CPAYPRB411MZVZNR (stop acknowledged at 15:18:17 UTC). The first post-stop request returned a non-JSON response, causing local harness JSONDecodeError and ending its browser session. The exact HTTP status/body was not recorded; do not infer it. No second submission or native GPU interruption. Management SQL confirmed one persisted submitted attempt and zero active sessions. Native app_get then reported succeeded, exact original request hash, run 20261208-151810348-bdef and native job 20d86eec-eb0e-499a-a720-1c4fb51af732.

Independent fresh restricted PostgreSQL client using TLS verify-full reopened and settled the original Modal receipt to succeeded; terminal recovery returned the same result and attempt count remained one. Native get/file/list verified exact owner, action/run/job and only one synthetic record; valid 1024x1024 PNG, 628422 bytes, exact R2 SHA-256 and manifest size. This proves GPU completion and shared receipt durability across actual hosted API container termination; not yet positive authenticated HTTP receipt/media retrieval through a replacement container. Retain the exact archive for that final check.

Old loopback relay stopped and its temporary proxy token revoked using recorded metadata. New resume-only relay hosted_restart_resume.py uses the same original evidence and no app_run or container-stop operation, bounded read retries for transient gateway/non-JSON responses, exact job/run and replacement container check, private byte checksum and application-level revoked session/job/media denial. Startup proxy health and both anonymous guards passed; local assets 200, syntax checks passed and existing Brave page ready. New temporary scoped relay token held only in process memory; metadata ID journaled for cleanup. User must manually sign in again to verify existing result; no additional GPU job or password reset. After verification, revoke this token, stop only matching resume relay, verify zero sessions, delete exact synthetic archive via native contract and retain historical receipt/tombstone. Journal/evidence outside repo: hosted-restart-journal.jsonl and hosted-restart-verified-evidence.json. Public API, inference/history deployments and Stitch unchanged. Second-bearer isolation, actual native interrupted-job recovery and production gates remain open.


## B2 hosted API restart qualification closeout — 2026-12-08

Resume-only manual QA completed through the protected HTTPS API. Original job a8db8f4e71ac46d4acaafbf7997aae84 and run 20261208-151810348-bdef returned from replacement API container ta-01M9B41DPPTTSY86TWC051G29R, distinct from the terminated container. Verified authenticated owner, original native job, private image HTTP 200 and exact SHA-256/628422-byte manifest, and application-level HTTP 401 for revoked session, receipt and media. Database confirms exactly one job and one settled succeeded execution attempt; zero active sessions, four users. No further GPU submission. Actual hosted API interruption, durable receipt restoration and replacement HTTP retrieval now qualified. The initial non-JSON response immediately after termination remains a documented transient transport failure; transparent automatic client recovery is not yet qualified.

Cleanup: stopped matching loopback relay, revoked all temporary restart proxy tokens, verified zero listeners and no matching temporary tokens. Planned exact synthetic run deletion was blocked by the execution tool; did not bypass it. Read-only native check confirms original synthetic action still succeeded and archive retained. Keep exact QA image and historical receipt for remaining second-bearer isolation test or approved cleanup; do not treat it as user data or resubmit its action key. Existing three deployed apps retained, no inference containers at closeout; API container may settle normally. No production public access or Stitch changes. Remaining release gates: live second-bearer receipt/run/media denial, actual native interrupted-job recovery (distinct from API interruption), production admission and client transient failure handling, cancellation/deletion integration, E2 email links, manual account-linking safeguards. No additional owner action required for this checkpoint.


## Hosted second-bearer isolation QA prepared — 2026-12-08

Retained previous verified synthetic run and shared receipt are the target. Exact second dedicated QA alias UUID confirmed with verified email; zero active sessions, one retained job and one attempt before test. No account settings/passwords changed. Loopback fixed-destination relay hosted_isolation_qa.py, separate page and JS prepared outside repo; existing Brave tab ready. New temporary main-scoped proxy token held in process memory, metadata journaled for revocation. Combined health and separate-header application anonymous guard passed, anonymous proxy denied, local assets 200 and syntax checks passed. No GPU submission or deletion. Requires owner manual sign-in to the dedicated QA alias using its existing password (locally stored QA credential exists; no assistant automated password sign-in workaround or password reset).

Suite verifies exact second authenticated identity, positive catalog, own history excluding foreign run, foreign action/run hidden, foreign receipt/recovery/media application 404, owner override 400 and logout session/receipt/media 401. Recovery probe targets already-terminal foreign receipt and must be denied without dispatch. No app_run operation in harness. Only application responses count, not proxy errors. On closeout inspect journal and unchanged attempt count, revoke temporary relay token and stop exact local process. Keep prior synthetic archive until approved cleanup; earlier deletion blocked and must not be bypassed. Positive isolation tests pending actual second sign-in. Native interrupted-job recovery and other production gates unchanged.


## Hosted second-bearer isolation — passed 2026-12-08

Manual sign-in to the second verified dedicated QA alias completed successfully through the protected Modal HTTPS API. Positive exact identity and catalog checks passed; foreign run excluded from history, foreign app action and run returned null, receipt/recovery/media returned application HTTP 404, caller-supplied owner rejected HTTP 400. Logout verified application-level 401 on session, receipt and media. PostgreSQL confirms exactly one original settled successful run attempt and one job, zero sessions, four retained accounts; no additional generation or recovery dispatch. Stopped matching loopback relay and revoked its temporary proxy token; verified zero local listeners and no recorded temporary test tokens. No running inference containers observed. Prior synthetic archive and historical receipt remain intentionally retained because the previous cleanup attempt was blocked; do not bypass that restriction or replay the key. Live second-bearer gate complete. Next: native interrupted-job recovery, distinct from the already-qualified API container interruption, then production admission, bounded transient handling and cancellation/deletion integration. Production public API and Stitch unchanged; no further manual action required at this checkpoint.


## Native GPU interruption qualification — current creative-contract attempt

Prior actual deployed GPU worker interruption and same-job failed settlement are recorded in [native qualification](../../model-infra/QUALIFICATION.md), including replacement worker durable worker_interrupted receipt and matching archive acknowledgment; isolated abrupt ComfyUI process loss and committed-output archive recovery are also previously qualified. These are distinct from hosted API restart and do not guarantee successful image regeneration after GPU loss.

New [creative interruption harness](../../archive/model-infra/qualification/qualify_creative_interruption.py) journals one synthetic creative action before dispatch; requires idle services, empty scratch, exact accepted claim, exclusive epoch, a sole inference worker and nonterminal receipt before a container stop. First planned 12-step request was rejected by local validation before dispatch; corrected to supported 8 steps. One valid 1024x1024 Lite generation was accepted. The harness exited before stop intent/acknowledgment; exact pre-stop failure reason was not captured. No interruption was performed, and no second submission was attempted. Original native job 926a4d44-8f08-4af7-b9bb-9101735efbc0 succeeded, run 20261208-153755883-40c7. Native app_get matched original request hash and job; terminal app_recover returned same result, exact R2 PNG size 590048 bytes and SHA-256 verified, valid 1024x1024 image, foreign owner denied, one history entry for unique synthetic owner. Archive and journal retained; no deletion or replay. Added explicit pre-stop guard reason journaling for future run. Current creative-contract live GPU interruption/recovery test remains open; historical native worker evidence remains valid. No claim of uninterrupted current creative-path recovery or physical host failure testing. No protected API, account settings, production deployment or Stitch changes. No manual action needed for this checkpoint.


## Native creative GPU interruption retry — 2026-12-08

Confirmed idle Modal services and no scratch epoch before a fresh isolated synthetic test. Moved historical claim inspection ahead of dispatch (117 existing claims) and rechecked the full metadata index, fresh epoch and exact worker identity before any stop. One validated 1536x1024 FIBO Lite job was accepted, but the guard rejected worker isolation. The exact worker later matched the scratch marker; the original job was already terminal by the time a same-key recheck ran. No stop command was issued. Initial container ambiguity's cause is not confirmed (a temporary preparation container is a possibility). Original run 20261208-154405011-8c7e, native job 0355588f-16ed-4239-b396-38729826ac09: succeeded, exact 815626-byte R2 PNG manifest/SHA-256 verified, terminal same-key recovery and foreign owner denial passed, one native history entry for this isolated owner. No resubmission/deletion; both recent synthetic archives retained. Evidence creative-interruption-20261208-r2.jsonl outside repository.

Updated qualification harness now waits at most 20 seconds for the sole exact worker within the same accepted job; journals observed containers; checks terminal receipt, unchanged claim/index and scratch marker during and after the wait; refuses unrelated apps, ambiguous workers or changed evidence. Six new offline guard tests and five recovery-evidence tests passed. Updated guard not yet live tested. Current creative-contract actual worker interruption remains unqualified; prior native GPU worker loss and recovery evidence remains valid. Do not claim successful regeneration of lost output. Stop launching repeated paid tests for this checkpoint; proceed with independent production admission/job management work while tracking this outstanding live gate. No public API, account, or Stitch changes; no manual owner action needed.


## Production admission and job management — receipt foundation

**Historical test configuration, superseded by the owner's no-usage-quotas direction below.** Implemented opt-in admission policy in the shared receipt transaction, with proposed qualification limits of one unresolved job per owner, four unresolved jobs globally, and twelve newly admitted jobs per owner per rolling hour. These are engineering test defaults, not approved production quotas or a commercial entitlement. Duplicate exact-key requests return their original receipt before checking admission; changed input still conflicts. New requests over a limit return HTTP 429 without inserting a receipt or dispatching work. Unknown, pending, recoverable and partial results consume capacity rather than assuming safe completion. Explicit same-key recovery remains available even at capacity. Terminal status must be observed/settled to release a slot; partial batch classification, stale/ambiguous receipt resolution, resource-weighted admission, transport abuse/rate limiting and final capacity values remain release gates. Every participating API instance must share identical enabled policy settings and the same database. Existing deployed qualification host is unchanged; the new admission policy defaults off and can be enabled only for qualification with RENDERLAB_AUTH_ADMISSION_LIMITS=qualification.

Added authenticated GET /v1/jobs with default page size 20, maximum 50 and owner-bound before cursor. Stable ordering by creation time and job ID; list contains last-observed receipt snapshots, never automatically polls or spawns native work. No native call IDs, prompts, input bytes or foreign owner records are exposed. Invalid query or duplicate parameters rejected; foreign or missing cursor returns 404. Individual status remains the authoritative receipt refresh operation. Uses the existing restricted-role PostgreSQL schema without migration or permission changes; bounded listing uses a latest-attempt join instead of provider fan-out.

Nine new offline admission/listing tests passed, including shared SQLite transaction contention, owner/global/hourly limits, uncertain capacity retention, duplicate exact-key retry, revoked sessions, stable pagination and foreign cursor denial. Live TLS restricted-role PostgreSQL read-only checks passed for retained original receipt, empty second-account list, foreign cursor denial and admission SELECT queries; exactly one original job and attempt remained. No new receipt, GPU execution, archive deletion or database mutation. Full regression suite passed (206 Python tests, eight valid creative apps, zero documentation errors). Live concurrent quota enforcement on hosted instances, cancellation (batch stop semantics versus active single job), safe archive deletion/tombstone reconciliation, transient client handling and current creative-path worker interruption remain open. No production deployment or Stitch changes. No owner action required for this checkpoint.

[Receipt code](../../model-infra/async_jobs.py) | [API](../../model-infra/auth_api.py) | [Admission tests](../../model-infra/test_job_admission.py)


## Production job management — cancellation and deletion foundation

Implemented opt-in qualification routes POST /v1/jobs/{job_id}/cancel (empty JSON object) and POST /v1/jobs/{job_id}/delete (stable operation key). Both require the authoritative live session, exact qualification identity and owner-scoped receipt. Callers cannot provide a native run ID, owner, action fingerprint or provider call ID. Raw management actions remain unavailable through /v1/actions.

Cancellation is deliberately limited to stopping future children of an admitted pending batch. The separate native batch_cancel control call verifies the original committed creative owner/key/request hash, batch count and parent route before writing its existing immutable cancellation marker. A successful response means stop_requested, not confirmed cancellation; already admitted GPU work may finish. Single-image cancellation is unsupported and refused. Missing or unsettled native evidence is not reported as success. This change does not terminate GPU workers or force cancellation of Modal calls. Repeated requests target the same marker; actual batch cancellation and terminal/partial capacity release need live qualification.

Deletion is a separate asynchronous durable attempt tied to the original receipt and action fingerprint. Only settled eligible generation receipts (including partial, subject to native all-child preflight) can request deletion. Native app_delete resolves the original owned creative reservation; single-run deletion uses the existing terminal/ack checks and exact native run; batch deletion uses the parent and existing verified child preflight. A confirmed deletion requires the native tombstone, not a successful transport response alone. Interrupted single deletion retries require original committed terminal evidence; interrupted batches use existing native resume semantics. Same operation-key retries return the existing receipt. An uncertain deletion may be explicitly retried with a fresh deletion operation key after the grace window, never by rerunning generation. Normal recovery cannot dispatch over an unresolved deletion. Deleted action keys and receipt history are retained to prevent replay. No live archive deletion was executed.

Prepared [schema v2 migration](../../model-infra/job-receipts-postgres-v2.sql) to allow deletion attempts; not applied. New adapter accepts v1/v2 for read-only compatibility but requires v2 for management. Previously deployed adapter requires v1, so upgrade/quiesce old API instances before applying migration; verify exact constraint names, migration, privileges, and coordinated rollback plan before hosted qualification. No extra database privileges requested. Management defaults off and the hosted configuration explicitly refuses enabling it until live qualification. Native history deployment and API deployment are unchanged.

Thirteen additional offline tests passed (six API/receipt management, five native creative deletion/cancellation, one schema guard, one hosted guard); full suite 219 Python tests passed, eight creative apps valid, zero documentation errors. Initial schema test expected v2 rejection and was updated to the intended compatibility contract. Tests used fake native transport/local fixtures only. Next: qualify native/receipt schema changes under controlled conditions, test actual batch stop and deletion/recovery with approved synthetic resources, reconcile settled partial receipts and admission policy, then transient HTTP handling and production integration. Previously blocked archive cleanup remains blocked; do not bypass it. Current creative GPU interruption, email and manual-linking gates remain open. No public API, account, database schema, archive or Stitch changes; no owner action needed.

[Management tests](../../model-infra/test_job_management.py) | [Native creative actions](../../model-infra/creative_execution.py)


## Receipt schema v2 — live migration and compatibility qualified

Isolated PostgreSQL 17.12 in a disposable network-isolated Docker container, tmpfs only, no host data mounts or live credentials. Applied original v1 schema, created a synthetic dispatching run and settled it via the restricted writer, then applied v2. Initial fixture attempted direct terminal insertion and RLS correctly denied it; corrected fixture followed real dispatch/settle lifecycle. Migration preserved original row, accepted new deletion-attempt dispatch/settlement, rejected invalid operation; no writer DELETE/owner UPDATE or browser schema usage granted. Disposable containers stopped.

Live preflight confirmed v1, one original settled job/attempt, zero unresolved attempts, zero sessions, exact operation/version constraint names, restricted privileges. Deployed updated protected qualification host from d01a323 while native services idle, compatible with both v1/v2; live health 200, app anonymous 401, proxy anonymous 401. Temporary probe token revoked. Applied registered Supabase migration renderlab_receipt_management_v2 (20261208162734), with short lock/statement timeouts, existing advisory lock, schema/session/unresolved preconditions. No permission or account changes. Post-migration SQL verified v2, same one original settled succeeded run attempt, zero sessions, operation constraint run/recover/delete, writer cannot delete or rewrite owner, authenticated/anon/service_role cannot use private schema. Migration registry confirmed applied. Fresh actual protected HTTPS health 200, application anonymous 401 and proxy anonymous 401 after migration; temporary probe token revoked. Supabase security advisors returned only pre-existing leaked-password protection warning (see https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection).

Schema foundation is complete. Hosted admission and management remain disabled; native history deployment unchanged. No live cancellation, deletion, new GPU job, or archive mutation. Next: controlled hosted admission qualification, native management deployment/qualification with explicit synthetic resource boundaries, partial receipt classification and transient handling. Previously blocked deletion remains untouched. Production public access and Stitch unchanged. No owner action needed.


## Hosted admission and batch cancellation — live QA prepared

Historical quota-specific results only: superseded by the 2026-12-08 no-generation-quotas decision. Non-quota receipt and cancellation evidence remains valid.

Fixed partial-batch admission classification: only a native partial result with matching committed route, declared batch size, complete ordered terminal children, valid successful job/run identities, and undispatched skipped children is considered settled. Malformed or unresolved partial evidence remains capacity-blocking. Existing live receipt set contained only the original settled successful run before this upgrade. Added cancellation-only qualification mode, leaving deletion disabled at the protected host. Four additional offline tests and full 223 Python regressions passed, eight valid creative apps, zero documentation errors.

Historical deployment, superseded by the no-usage-quotas redeployment below. While services were idle, deployed updated native history and protected qualification API; inference deployment unchanged. Protected host then defaulted to qualification admission limits and cancellation-only management; no public deployment, no deletion route enabled. Temporary loopback relay hosted_admission_qa.py prepared at 127.0.0.1:8769, existing Brave tab ready, startup protected health 200 and app/proxy anonymous 401; local assets 200 and syntax checks passed. Relay token scoped to main and held only in memory; metadata recorded in hosted-admission-journal.jsonl for revocation. New plan hosted-admission-plan.json outside repo, no dispatch intent yet. One planned three-image FIBO Lite synthetic batch, validated offline (1536x1024, eight steps). Manual sign-in uses existing first QA account/password, no reset. Test checks original receipt listing, actual 202 submission, same-key receipt reuse, changed inputs 409, new-key admission 429, owner pagination, exact admitted child before requesting batch stop, durable cancellation marker, terminal partial result and skipped children, revoked session/list/receipt. Never replay uncertain submission or count a premature cancellation request as confirmed stop. Inspect database/native evidence and revoke relay token/stop exact local process afterward. Earlier retained QA archives untouched; deletion remains gated and previously blocked cleanup must not be bypassed. Live admission and cancellation still pending manual sign-in; global/hourly capacity stress qualification and actual native worker interruption remain open. No Stitch changes.


## Hosted admission and batch cancellation — live qualification passed

Historical quota-specific results only: superseded by the 2026-12-08 no-generation-quotas decision. Non-quota receipt and cancellation evidence remains valid.

Manual first QA sign-in succeeded on the protected host. Existing receipt listing and eight-app catalog passed. One three-image FIBO Lite batch (1536x1024, eight steps) validated and submitted HTTP 202; receipt cf914a93da274e8cb3673de7d7e861e0. Same-key submission returned the same receipt HTTP 202, changed input rejected HTTP 409, new action key rejected HTTP 429; stable two-page owner receipt listing verified. Independently verified no database row for the rejected action key. Native batch parent matched committed fingerprint; admitted first child 35f436cf-6d7f-439b-a5fc-949bdd88cf62 was observed pending before requesting stop. Protected cancellation returned HTTP 202 with requested=true and confirmed=false; immutable native marker verified. Original GPU child settled succeeded with run 20261208-164505596-83fd; remaining two children skipped with null run/job IDs and no native submission claims. Native parent partial and cancelRequested=true; original protected receipt settled HTTP 200 partial with exactly one run ID. Final receipt list passed. Revoked session/list/receipt returned application HTTP 401. Live database confirms two total jobs, two attempts (one original and one batch), batch attempt settled partial, rejected key absent, zero sessions. Loopback relay stopped and temporary admission proxy token revoked; no temporary listener/token remains. Both outputs retained, no deletion attempted. Per-owner admission and actual batch stop now live qualified; global/hourly limits only offline qualified. Single-image cancellation, hosted archive deletion, current creative worker interruption, transient client recovery, production integration, E2 email and manual account-linking safeguards remain open. Deletion disabled, production public access and Stitch unchanged. No manual owner action required.


## Owner decision — no generation usage quotas (2026-12-08)

The owner explicitly rejected assistant-proposed per-user, global pending-receipt and hourly generation limits. Removed the admission policy, its configuration switch, receipt-store hooks and quota-specific HTTP 429 path entirely; not just disabled by configuration. Independent action keys remain admissible even when another action is pending or uncertain. Same-key idempotency, changed-input conflict, ownership, durable dispatch intent, verified partial settlement, cancellation and private media protection are unchanged. The native single history writer serializes execution; existing internal GPU hold safety checks and provider resource constraints are not user usage quotas and remain unchanged. Do not introduce new generation quotas, credit systems, subscription restrictions or usage caps without explicit owner direction. Prior quota-test results are historical evidence only; global/hourly quota qualification is no longer a release gate.

Ten revised offline submission/listing tests passed, including multiple pending requests from the same owner, six independent owners, fifteen submissions in the same hour, concurrent distinct keys, ambiguous receipt isolation and same-key deduplication. Full suite 222 Python tests passed. Protected qualification API redeployed while services idle, health HTTP 200 with proxy authentication and anonymous application/proxy HTTP 401 verified; temporary probe token revoked. No new paid GPU jobs, database or archive changes, public release or Stitch changes. Live multi-job GPU throughput was not tested in this change. Cancellation-only qualification remains enabled, archive deletion remains disabled. Next: controlled archive deletion qualification and outstanding backend release gates, not usage quotas.


## B1a hosted deletion preflight hardening - 2026-12-08

The API previously trusted a native deleted status without independently validating the complete tombstone or matching its run IDs to the previous settled execution. Receipt settlement now requires an exact route, single-image deleted flag and empty media manifests, or complete terminal batch children with exact indexes/route and skipped-child invariants. It compares the run-ID set with the previous settled non-delete attempt, retains uncertainty on mismatch, and clears unverified native status. No generation replay.

A protected-host deletion qualification mode now requires an explicit server-only list of exact receipt IDs (RENDERLAB_AUTH_DELETION_JOB_IDS), not a wildcard or account-wide permission. The normal protected host remains cancellation-only; no live configuration changed. Ownership, verified session, stable deletion key and native fingerprint gates remain independent. This scope is for controlled testing only, not a product restriction.

19 targeted tests and 226 Python regressions passed offline; prior documentation commit's GitHub CI and CodeQL passed. No database mutation, deployment, GPU submission, or actual archive deletion in this checkpoint.

Next controlled live procedure (not yet performed):

1. With existing authorization gates satisfied, generate fresh designated synthetic single and batch fixtures through the protected API, journal exact owner, action/receipt/run IDs, fingerprint, archive manifest, checksum and baseline attempts. Do not target the retained archives whose cleanup was previously blocked.
2. Verify idle/isolated state, enable only the fresh exact receipt IDs in protected server configuration, verify anonymous, foreign-owner and non-target denial. Never pass proxy credentials to the browser.
3. Submit explicit deletion keys, poll original receipts, check same-key retry, exact tombstones and private archive absence independently. Test interruption only at a verified safe point; if isolation cannot be proved, record incomplete rather than force a failure.
4. Confirm no generation replay, unchanged unrelated archives/receipts, and expected attempt counts; restore cancellation-only mode, revoke temporary tokens, stop matching QA relay, verify live containers. No public release.

No manual action at this offline checkpoint. Fresh synthetic GPU fixture creation and destructive live qualification remain the next authorization/QA step.


## B1a fresh deletion fixture QA prepared - 2026-12-08

Latest preflight commit d4dfa9e GitHub regression and CodeQL succeeded; clean main, three deployed Modal apps and zero active containers before preparation. Loopback-only fixture relay and page prepared in existing WANDA auth-runtime directory (hosted_deletion_fixtures.py/.html/.js). First startup failed before any proxy token or dispatch because the pinned runtime SDK lacks Workspace; resumed the same prepared-only journal using the existing operator Modal SDK 1.6.4. No change to runtime dependency pins. Python and JS syntax verified. Relay bound to 127.0.0.1:8769, temporary main-scoped proxy token created and journaled for revocation, protected health 200 and both anonymous guards 401, page and both scripts HTTP 200. Brave opened the fixture page.

Owner must sign in normally using the existing designated QA account and current password; no automated password sign-in or reset. Suite journals fresh keys before dispatch, records baseline receipts, checks exact identity and catalog, generates a single synthetic FIBO Lite image and a separate two-image batch, verifies exact native run IDs and private archive sizes/checksums, and checks original receipts unchanged. No quota probe, deletion, container stop or public deployment in this stage. No fresh test image or successful sign-in claimed at preparation. Plan/journal: hosted-deletion-fixtures-plan.json and hosted-deletion-fixtures-journal.jsonl. Do not replay uncertain keys. After owner signs in, inspect actual outcomes, revoke exact temporary token and stop matching relay at closeout; only then consider scoped deletion qualification on fresh verified receipt IDs. Earlier blocked archive cleanup stays untouched.


## B1a fresh deletion fixtures verified - 2026-12-08

Normal owner QA sign-in succeeded. Protected API accepted two fresh action keys (HTTP 202 each), one single image and one two-image batch. Exact native run identities and all three private output byte sizes and SHA-256 checksums passed through authenticated media endpoints. Baseline receipts remained identical; no quota probes, duplicate submissions, cancellation, or deletion. Logout denied revoked bearer at application endpoints. Independent project-scoped Supabase read-only query confirmed four total jobs, four total attempts, each new receipt exactly one settled successful run attempt, zero sessions. Initial WANDA SQL connector pointed at a project without the receipt schema; explicit RenderLab project query succeeded without changes.

| Fixture | Receipt | Outputs | Verified bytes |
|---|---|---|---:|
| Single | e2a57bef802348cc827899b9dcfb3e12 | 20261208-171748099-5c4d | 576716 |
| Batch | 382ff1125d514da39fe2c481548beb78 | 20261208-171943889-fc29, 20261208-172021421-0d5f | 1259778 |

Matching fixture relay stopped; exact temporary proxy token revoked and absence verified; no loopback listener. Full fingerprints/manifests in hosted-deletion-fixtures-journal.jsonl, not in client or Git. All synthetic outputs retained. No hosted deletion enabled and no production changes. Next: isolated scope containing only the two exact fresh receipt IDs, normal authenticated deletion qualification, independent tombstone/archive absence checks, restoration of cancellation-only mode. Earlier retained archives remain outside scope.


## B1a scoped deletion QA deployed - 2026-12-08

All Modal containers idle before deployment. Exact previously verified synthetic receipt IDs only: e2a57bef802348cc827899b9dcfb3e12 and 382ff1125d514da39fe2c481548beb78. Temporary operator deployment source scoped_deletion_host.py uses committed host and API files with those two server-side IDs; no credentials in source. Initial Windows CLI encoding error did not publish a version; UTF-8 retry response was unavailable, but a fresh Modal deployment history check confirmed protected app v6 published at 19:28:12 Cairo time. No duplicate deploy; inference/history unchanged. Scoped test relay hosted_deletion_test.py and page/JS prepared outside repo, syntax validated. Loopback listener 127.0.0.1:8769; temporary main-scoped proxy journaled; protected health 200, application and proxy anonymous denial 401, HTML and scripts 200. Brave opened deletion test page. Owner must sign in normally and explicitly click the button to delete only the three disposable synthetic images. Earlier archives excluded. No deletion request or outcome claimed at this preparation checkpoint; authenticated scope/ownership checks remain pending. After test, independently inspect receipt attempts, actual archive absence and tombstones, revoke temporary proxy, stop matching relay, restore cancellation-only host; interruption/foreign-owner qualification remains open until evidenced.


## B1a scoped deletion live results and closeout - 2026-12-08

Normal QA sign-in and scoped non-target checks passed: both earlier receipts denied HTTP 404 before body validation. Verified all three fresh original output hashes and action fingerprints before deletion. Single and two-image batch each accepted HTTP 202 and settled deleted HTTP 200 with original run IDs. Same deletion key returned the original settled receipt; all three native run tombstones and batch parent/children verified, deleted history hidden, all three private media endpoints HTTP 404. Original receipts unchanged, no GPU execution. Logout denied the revoked bearer; exact relay stopped and temporary proxy revoked.

Independent CPU-only R2 list probe (Modal run ap-myiHeRob5sdEQ2kJbY6H6J) confirmed empty object listings for all three fresh run prefixes and the batch shared prefix. Both earlier retained run prefixes still contain one object each. Project-scoped Supabase query independently confirmed four jobs, six attempts (four original generation attempts and two settled deletion attempts), zero unrelated deletions and zero sessions. No duplicate dispatch or deletion retries created additional attempts.

Normal protected cancellation-only host restored as v7 at 19:33:45 Cairo time. Subsequent deployment from committed model-infra/auth_host.py returned no changes detected, independently confirming the current deployment matches the normal source without another version. Protected health HTTP 200; application and proxy anonymous denial HTTP 401. Temporary closeout token revoked and absence verified; fixture/test listeners closed. Inference and history deployments unchanged. No public release or general deletion enabled.

Remaining B1a acceptance criteria: live foreign-owner deletion denial using a second authenticated bearer, and actual controlled interruption/recovery during deletion. Offline guards and retry tests passed, but non-target denial is not the same as second-bearer ownership denial, and same-key retry after successful settlement is not interrupted-delete recovery. Do not mark B1a complete yet or reuse the deleted fixtures for a claim of interrupted deletion. Earlier blocked archive cleanup remains excluded. No manual action required for this closeout; next qualification needs a safe fresh test plan under existing authorization gates.


## B1a remaining live checks: fresh fixture checkpoint - 2026-12-08

Owner sign-in succeeded. One fresh disposable single image was generated and verified: receipt 6a8d4c2e80bf452b942858c0f64bf4a0, run 20261208-174056812-cd03, 591351-byte output with matching archive SHA-256. Original receipts unchanged; logout and revoked bearer denial passed. Matching relay closed and exact temporary proxy token revoked. No deletion request submitted for this fixture; no scoped interruption host deployed. Four offline harness tests passed; local experimental harness source/test are not released or committed. A combined operator action was blocked by tool safety checks; no claim of live second-bearer denial or interrupted-deletion recovery. Do not bypass the block. Normal cancellation-only API remains deployed. GPU was still active at final inspection; no worker stop issued. Retain exact fixture for a supported qualification path.


## B1a final live qualification

The disposable receipt was `6a8d4c2e80bf452b942858c0f64bf4a0`, run `20261208-174056812-cd03`. The protected v8 API enabled deletion only for that receipt. Native history and inference used their normal deployments.

| Live check | Evidence |
|---|---|
| Second account | The authenticated session identified the designated second QA user. Its delete request returned application HTTP 404. Both before and after the request, all five job rows and seven attempt rows had identical snapshot digests. Independent R2 reads returned 591351 bytes with SHA-256 `cadc0200b728199ee4c4b0df1a82fa80c5085360c9047b378cb272750de734e1`. Logout checks passed. |
| Controlled storage interruption | A temporary marker in the disposable run prefix sorted before the sole output. The owner submitted deletion through the protected API (HTTP 202). The native archive guard encountered the marker and stopped. PostgreSQL recorded an uncertain delete attempt. An independent volume read found durable `deleting` metadata with the original native job, owner, fingerprint and output manifest. |
| Recovery preconditions | The first operator inspection exited because Node interpreted the argument `inspect` as a debugger command. The browser signed out. A corrected CPU-only R2 probe verified the marker and intact original bytes, removed only the marker with its ETag precondition, and verified that the sole remaining object was the original output. |
| Recovery settlement | A fresh owner session read the interrupted receipt and independently rechecked the native deleting checkpoint. The owner submitted an explicit deletion recovery key on the same receipt. HTTP 202 settled to HTTP 200 deleted with the original run ID. Retrying the recovery key returned the identical receipt. Both the action and native run tombstones matched, inputs and outputs were empty, the deleted run was hidden, and private media returned 404. |
| Storage and database comparison | Independent R2 listing found the fixture prefix empty. All seven unrelated objects under `v1/` retained the same keys, sizes and ETags (inventory SHA-256 `e304bb6bf44cc55cf91835b110f263bca09d7f82836a5f18c8b8837530d5136a`). The five original job rows and all unrelated attempt rows matched their baseline digests. The total attempt count increased from seven to nine, both additions on the fixture: one interrupted deletion and one settled deletion. The fixture has exactly one generation attempt. |
| Closeout | Logout and revoked-session checks passed. Supabase reported zero sessions. The normal cancellation-only host was restored from repository source as v9. Authorized health returned 200 and both anonymous guards returned 401. All four temporary proxy tokens were verified absent, all three loopback listeners were closed, and temporary qualification scripts and marker flags were removed. Only the three normal Modal deployments remained active. Final inspection found zero active containers. |

**B1a complete.** The original interrupted attempt remains recorded as uncertain for audit. The later settled deletion on the same receipt is authoritative.

## B1b live worker interruption and offline transport - 2026-12-08

Cleanup verified both untracked deletion interruption files were experimental builders/tests, not referenced by tracked source and not used in the completed B1a storage-marker qualification. Removed only those two files; no tracked source or unrelated work removed.

| Check | Evidence |
|---|---|
| Isolation | Three deployed apps, no running containers at preflight. Unique journal creative-interruption-20261208-r3.jsonl, single dispatch intent; 123 prior claims unchanged at stop guard, fresh scratch epoch 8c0451b926284cc4b242905f26b0595a. |
| Actual stop | Exact accepted GPU worker ta-01M9BERX7XNBJ88F2MPB1A81YR isolated from other workers; stop intent and acknowledgment recorded. Initial operator response reported journal already existed; inspected that journal instead of dispatching again. Replacement ta-01M9BEV0Q5P0ERQZWZHA283NZR independently observed. |
| Same-job settlement | Native job 47ef783e-aedd-42a0-8310-b208411ffadb, run 20261208-183104610-5034. app_get and app_recover matched the original route, job and run. Durable failed receipt error worker_interrupted, zero outputs, matching failed history acknowledgment, same accepted claim and exactly one history entry for isolated synthetic owner. Foreign-owner action/run denied. No replacement generation or archive deletion. |
| Transport | New [read-only qualification helper](../../model-infra/contracts/read_transport.py) retries approved GET paths only, with four attempts, 0.5/1/2-second backoff and a caller-supplied finite network timeout. Gateway 502/503/504, interrupted network reads and invalid successful JSON recover within budget; application 4xx, proxy denial, redirects and certificate errors fail closed. No mutation replay, credentials or production-client integration. [Tests](../../model-infra/test_read_transport.py): seven passed, full suite 233 Python tests, eight apps valid, docs validated. |
| Closeout | Three normal Modal deployments retained, zero active containers at final inspection. Cancellation-only host unchanged, no account/schema/frontend changes. |

Actual current creative-contract worker interruption and safe same-job failed settlement are now qualified. This was a real cloud worker stop, not a host power-loss test; lost outputs were not regenerated. B1b is not complete: live authenticated two-distinct-key queue, reconnect, bounded transport recovery, exact receipt/attempt and archive checks still required. Do not move to A7 until that gate passes. No generation quotas, no automatic mutation retries.

## B1b hosted queue and reconnect QA prepared

The existing protected API remains cancellation-only. WANDA operator-only relay hosted_queue_reconnect.py, HTML and JS were prepared outside Git; syntax checks passed. It uses the committed read_transport helper, fresh HTTPS connections and the fixed protected destination. Loopback listener 127.0.0.1:8769, temporary main-scoped proxy token journaled for revocation; protected health HTTP 200, application and proxy anonymous HTTP 401, HTML and both scripts HTTP 200. Initial page has no dispatch intent. No automated password sign-in or password reset.

Owner must sign in normally with the designated QA account and explicitly start the two synthetic single-image submissions. The suite validates both before submitting each distinct stable key once, requires both fresh receipt IDs listed as submitted before polling, deliberately discards one actual authenticated GET response and verifies bounded same-ID read recovery, restores receipt IDs from the fsynced journal and reopens transport connections. This is controlled client-side lost-response injection, not a claim of an actual provider outage. Checks both exact native run fingerprints and private archive checksums, unchanged previous receipts, and revoked session/list/receipt access. No deletion or automatic mutation replay. Plan/journal outside Git: hosted-queue-reconnect-plan.json and hosted-queue-reconnect-journal.jsonl.

After owner test, independently verify exact native jobs, one generation attempt per receipt, original receipts unchanged, zero sessions; revoke the exact temporary proxy and stop only its relay, inspect Modal apps/containers. Do not dispatch additional work if any receipt is uncertain. B1b remains open until the live results are independently verified. No account/schema changes, production release or Stitch integration.

## B1b final live queue and reconnect qualification - 2026-12-08

Relay hosted_queue_reconnect.py (WANDA, outside Git) against protected host v9, designated QA user, two fresh stable keys. Owner signed in manually; the suite, logout and revoked checks ran automatically. Two earlier relay starts stopped before any dispatch (archived as attempt1/attempt2-undispatched; tokens revoked). The second start failed at the proxy health probe because the new proxy token was not yet active, so the relay now retries only that read-only health probe (bounded, 8 attempts). Ready at attempt 4.

| Check | Evidence |
|---|---|
| Admission | Catalog (8 apps) and both requests validated. Inference idle before dispatch. Each key POSTed exactly once: HTTP 202, receipts e06104daa45c4fd2b7994f53ef36a4f3 and f9168356530f49838a69c590a89e6d1c, both listed as submitted before polling. |
| Queue | One GPU worker: first run 20261208-203743539-eadc, second run 20261208-203850778-cbed started after the first settled. No quota or cap involved. |
| Live bounded retry | One real authenticated GET response deliberately discarded (HTTP 202 at the time). The committed read_transport helper recovered the same receipt on attempt 2. This is client-side lost-response injection, not a provider outage. |
| Reconnect | Receipt IDs restored from the fsynced journal over fresh HTTPS connections. Both receipts kept their original key and identity through settlement. No POST was repeated. |
| Settlement and archives | Both succeeded with one run each. Native run identity matched the request hash. Private media downloads matched manifest SHA-256: 808124 bytes (f8dfd9cd21e0…) and 703189 bytes (6ec5b998416c…). |
| Independent database check | Jobs 5 to 7, attempts 9 to 11. Each new job has exactly one run attempt, settled/succeeded. Digests of the 5 original jobs and 9 original attempts are unchanged. Zero auth sessions after logout. |
| Logout | Old bearer denied (application 401) for session, job list and receipt. |
| Closeout | Relay stopped. Exact temporary proxy token revoked and verified absent; no temporary RenderLab proxy tokens remain. Three normal Modal deployments, zero containers. Synthetic archives retained (no deletion in scope). |

**B1b complete.** Next in order: A7 account linking.

## A7 account-linking guard - 2026-12-08

**Design.** Supabase Auth (GoTrue) writes `auth.identities` itself, so a client calling the provider's link/unlink API directly would bypass any RenderLab API check. The guard therefore lives in the database: BEFORE INSERT/DELETE/UPDATE triggers on `auth.identities` ([migration](../../model-infra/account-linking-guard.sql), applied as `renderlab_account_linking_guard`). A link or unlink only succeeds with a matching grant from `public.renderlab_identity_grant`, which checks the caller's own verified JWT server-side.

| Safeguard | How it is enforced |
|---|---|
| Recent sign-in | Grant requires a server-recorded sign-in (`auth.mfa_amr_claims`) for this session within 10 minutes |
| AAL2 with MFA | Reuses `renderlab_private.session_active`: active, unexpired session; AAL claim must match the session; AAL2 required when a verified factor exists |
| Direct-provider bypass | Triggers reject any identity insert/delete without a matching, unexpired grant |
| Single use / concurrency | One outstanding grant per account (primary key), consumed atomically by the trigger, account row locked `FOR UPDATE`; a newer grant replaces an older one |
| Last usable method | Checked when granting **and** again in the delete trigger: OAuth identity, or email identity only with password + confirmed address |
| Ownership | Unlink grant only for the caller's own identity; identities cannot move between accounts (`user_id`/provider changes rejected); owner ID unchanged by linking |
| Revocation | A granted unlink deletes every other session of the account (refresh tokens cascade); RenderLab API session checks deny immediately |
| Notifications | Supabase "Sign-in method linked/removed" security emails confirmed **on**; private `renderlab_private.security_events` audit rows |
| Unchanged flows | Signup (first identity), same verified-email auto-linking, sign-in metadata updates and whole-account deletion still work |

**Live qualification.** [Suite](../../model-infra/contracts/account_linking_guard_test.sql) ran twice against the production database with synthetic users/sessions inside a transaction that always rolls back: dry run (migration + suite) and again after applying. **33/33 passed both times.** Post-run check: 4 users, 5 identities, 0 synthetic rows, triggers absent after dry run. Security advisor: only the existing leaked-password-protection warning. Offline: 9 invariant tests ([test_account_linking_guard.py](../../model-infra/test_account_linking_guard.py)); full regression suite passed.

**Not yet qualified.** A real GoTrue link/unlink through Google (proving GoTrue surfaces the trigger rejection cleanly and the granted path succeeds end to end). That needs an owner sign-in and a temporary localhost redirect. **Allow manual linking stays OFF** until that passes; enabling it is the A7 release step. Real two-transaction race was not exercised; serialization relies on the row lock and grant primary key.

## A7 final Google link and unlink qualification - 2026-12-08

Supabase "Allow manual linking" was enabled with the guard in place, plus the exact temporary redirect `http://localhost:8769/`. The owner signed in with Google once on the loopback QA page (`a7_link_qa.py` in WANDA auth-runtime, outside Git; PKCE; tab-scoped session storage cleared on sign-out; event-name-only journal). Account: the owner's email+Google account.

| Check | Result |
|---|---|
| Signed in as expected owner with email + Google | 🟢 |
| **Direct provider unlink without grant** | 🟢 Blocked. GoTrue returned the trigger error; the Postgres log shows `renderlab_link: identity unlink requires a recent RenderLab grant`; Google stayed linked |
| Unlink grant, then provider unlink | 🟢 Succeeded; email method kept; same owner |
| Link grant, then provider `linkIdentity` via Google | 🟢 Re-linked (GoTrue `identity_linked`) with the same Google provider ID and the same owner |
| Global logout | 🟢 Old access token no longer active (`renderlab_session_active` not true) |
| Independent database check | 4 users, 5 identities (same as before), 0 sessions. Events: unlink_granted, identity_unlinked, link_granted ×2, identity_linked_same_email |

**Notes.** The first re-link redirect did not load in the browser pane; the page resumed from the still-valid session and re-issued a link grant (journal `link_grant_reissued`), and the second redirect completed. The re-linked Google address equals the account's confirmed email, so the trigger used the same-verified-email branch (equivalent to provider auto-linking) and the link grant was not consumed; the leftover grant was deleted at closeout. The **different-email granted link** and **different-email bypass rejection** are proven only by the rolled-back database suite (cases 02, 09, 12), because no spare unlinked Google account exists. Supabase linked/removed security emails were enabled; inbox delivery was not inspected.

**Closeout.** QA server stopped (port 8769 closed). The temporary redirect was removed; the two production redirects are preserved and confirmed. Manual linking stays **enabled** as the A7 release (guarded). No account deleted. **A7 complete.** Next: A8 Google sign-in and MFA integration.

## A8 Google and MFA live qualification - 2026-12-08

The owner signed in with Google twice on a loopback QA page (`a8_mfa_qa.py` in WANDA auth-runtime, outside Git; PKCE; tab-scoped storage cleared at sign-out; event-name-only journal) using the owner's email+Google account, which had no factor beforehand. The page enrolled a **temporary** TOTP factor and computed codes in-page (RFC 6238, checked against the RFC test vector `287082`), so no phone was needed. The secret lived only in tab storage, and the factor was removed at the end. The access check used is `renderlab_session_active`, the same server-side check the protected host uses; the host's own AAL rule is covered offline in `test_auth_boundary.py`.

| Check | Result |
|---|---|
| Google login before 2-step: AAL1, access allowed | 🟢 |
| Test TOTP enrolled and verified → AAL2 session, access allowed | 🟢 |
| Pre-enrollment AAL1 token refused after enrollment | 🟢 |
| Fresh Google login with 2-step on lands at AAL1 (next level AAL2) | 🟢 |
| **Google login alone refused** | 🟢 |
| Account-link grant refused at AAL1 (`active session required`) | 🟢 |
| **2-step removal refused at AAL1** (Supabase log: `422: AAL2 required to unenroll verified factor`) | 🟢 |
| Google + TOTP → AAL2, access allowed | 🟢 |
| Account-link grant passes the session gate at AAL2 (stops at `provider already linked`) | 🟢 |
| Test 2-step removed at AAL2 | 🟢 |
| Global logout revokes the old token | 🟢 |

14/14 journal events passed. Independent closeout: 0 factors, 0 sessions, 4 users, 5 identities, 0 link grants. As in A7, the second Google redirect did not load in the in-app browser pane on the first try; the page resumed and completed on the retry. QA server stopped; the temporary `http://localhost:8769/` redirect was removed and the two production redirects preserved. MFA added/removed security emails are enabled; inbox delivery was not inspected. The production OAuth callback route on the real domain is part of **E2** (needs the approved frontend). **A8 complete.** Next: A9 account settings and management.

## A9 part 1 account security - 2026-12-09

**Owner decisions (2026-12-08):** account deletion = 7-day grace then permanent delete; data export = everything (profile, sign-in methods, security history, job history, original images) as a zip with a 7-day link; 10 one-time backup codes; security history kept 1 year.

Supabase Auth does not support recovery codes (its docs: "Recovery codes are not supported"), so RenderLab owns them. Migration `renderlab_account_security` ([reference copy](../../model-infra/account-security.sql)) adds:

| Feature | Behaviour | Status |
|---|---|---|
| Backup codes | 10 random 80-bit codes, shown once, only SHA-256 hashes stored, single use, regenerating replaces the set. Generating needs an AAL2 session signed in within 10 minutes. | 🟢 DB qualified |
| Using a backup code | From an AAL1 sign-in: removes the account's 2-step factors and every other session so the owner can sign in and set 2-step up again. 5 wrong codes lock code entry for 15 minutes (brute-force safeguard, not a usage limit). | 🟢 DB qualified |
| Devices | List own sessions (device, IP, signed-in, last active, this device); sign out one device or all others; RenderLab refuses a signed-out device immediately. | 🟢 DB qualified |
| Security history | Sign-ins, 2-step on/off, backup-code events, device sign-outs, account linking. Own history only; older than 1 year hidden and removed by a daily job (`renderlab-security-retention`, pg_cron, 03:17 UTC). | 🟢 DB qualified |

RPCs for the frontend (authenticated only): `renderlab_recovery_codes_generate`, `renderlab_recovery_code_use`, `renderlab_sessions`, `renderlab_session_revoke`, `renderlab_sessions_revoke_others`, `renderlab_security_events`. History triggers on `auth.sessions` and `auth.mfa_factors` swallow their own errors, so they can never block sign-in.

**Evidence:**
- [Rolled-back live suite](../../model-infra/contracts/account_security_test.sql): **32/32 passed** against the applied migration (dry run before applying: 30/32, where two checks read their own deletes in the same statement; the test was fixed, not the feature).
- [Offline invariants](../../model-infra/test_account_security.py): 9 tests in routine CI.
- Supabase security advisor: only the pre-existing leaked-password warning.
- Live state after: 4 users, 5 identities, 0 sessions, 0 factors, 0 codes, 0 synthetic users.

**Not yet shown:** a real GoTrue sign-in and a real authenticator through the new triggers and RPCs (planned for the A9 live session with the owner, together with parts 2–3). New-device login emails belong to E2.

## A9 part 2 profile, photo and email/password changes - 2026-12-09

Migrations `renderlab_account_profile` + `renderlab_account_profile_ascii_name_rule` ([reference copy](../../model-infra/account-profile.sql)).

| Feature | Behaviour | Status |
|---|---|---|
| Profile summary | `renderlab_profile()`: display name, email (always from Supabase Auth), pending new email, password set?, sign-in methods, 2-step on?, backup codes left, photo path, account created. | 🟢 DB qualified |
| Display name | `renderlab_profile_update(name)`: trimmed, spaces collapsed, 1–50 characters, any language/emoji; control, invisible and text-direction characters refused (stops look-alike names); empty clears. | 🟢 DB qualified |
| Profile photo | Private `avatars` bucket, PNG/JPEG/WebP only (no SVG), 2 MB max (enforced by the Storage service). One file per account at `<user id>/avatar`, so replacing overwrites (no orphans). Owner-only read/upload/replace/remove, and a 2-step account must be at AAL2. Shown via short-lived signed URLs. | 🟢 DB qualified |
| Email change | Supabase Auth `updateUser`; **secure email change ON** (confirm on old and new address); "email changed" alert email ON; recorded in history. | 🟢 settings checked |
| Password change | Supabase Auth `updateUser`; **secure password change turned ON 2026-12-09** (signed in within 24 h, otherwise emailed reauthentication code); "password changed" alert email ON; minimum length 15; recorded in history. | 🟢 settings set |
| History | `profile_updated`, `avatar_changed`, `avatar_removed`, `email_changed`, `password_changed` (triggers never block Auth/Storage). | 🟢 DB qualified |

**Evidence:**
- [Rolled-back live suite](../../model-infra/contracts/account_profile_test.sql): **33/33** against the applied migration (dry run 31/33: two checks read their own write in the same statement; the test was fixed).
- [Name-rule check](../../model-infra/contracts/account_profile_name_rule_test.sql): **11/11** (9 invisible/direction characters refused; Arabic/accents/emoji/apostrophe kept; 50 characters allowed).
- [Offline invariants](../../model-infra/test_account_profile.py): 9 tests in routine CI.
- Advisor: only the pre-existing leaked-password warning. Live state: 4 users, 5 identities, 0 sessions, 0 profiles, 0 storage objects, bucket private.

**Limits / not yet shown:**
- The Storage service checks the declared file type, not the bytes. A mislabelled file stays private to its owner and is only shown as an image. Server-side re-encoding is not built.
- "Require current password" is left **off** until the live session shows it does not block the forgotten-password reset.
- Leaked-password protection needs the Pro plan (not enabled; no plan change made).
- Real GoTrue/Storage calls (upload, email change, password change at AAL1 vs AAL2) are planned for the single A9 owner live session after part 3.
- Storage forbids SQL deletes, so photo removal at account deletion must go through the Storage API (part 3).

## A9 part 3a account deletion and data export (database) - 2026-12-09

Migration `renderlab_account_lifecycle` ([reference copy](../../model-infra/account-lifecycle.sql)). Owner decisions: 7-day grace then permanent delete; export everything as one zip behind a 7-day link.

| Feature | Behaviour | Status |
|---|---|---|
| Request deletion | `renderlab_account_deletion_request()`: signed in within 10 min (AAL2 with 2-step). Account is **locked at once**: every other device signed out, and `session_active` refuses the account everywhere (host jobs, account RPCs, photo). Asking again keeps the same date. | 🟢 DB qualified |
| Cancel | `renderlab_account_deletion_cancel()`: works from the locked account with a recent sign-in (AAL2 with 2-step), only until the purge starts. | 🟢 DB qualified |
| Status | `renderlab_account_deletion_status()` still works while locked. | 🟢 DB qualified |
| Purge (worker steps) | After 7 days: claim (resumes a purge stuck for 1 hour), record `history` / `storage` / `exports` cleanup steps, then finish. Finish is **refused** unless all three steps are confirmed, no photo or export file remains and **every job receipt is settled** (never forced). Then receipts and the Auth user are deleted; everything else cascades. | 🟢 DB qualified |
| Export request | `renderlab_export_request()` / `renderlab_exports()`: recent sign-in; repeat requests return the in-progress one (idempotency, not a quota). | 🟢 DB qualified |
| Export build (worker steps) | Claim, then complete only at the file's own path `exports/<user>/<export>.zip` with size + SHA-256; link valid exactly 7 days; hourly cron `renderlab-export-expiry` expires it; worker removes the file, then clears the reference. | 🟢 DB qualified |
| Account snapshot | Account, profile, photo info, sign-in methods, 2-step factors (no secrets), backup codes left (count only), devices, security history, job receipts. No password hash, TOTP secret, code hashes or tokens. | 🟢 DB qualified |
| Cleanup/export worker | Removes Modal history + R2 media, Storage photo, export files; builds the zip with original images. | 🟢 Deployed 2026-12-09; live export + purge passed |

**Evidence:**
- [Rolled-back live suite](../../model-infra/contracts/account_lifecycle_test.sql): **39/39** on the first run against the applied migration.
- [Offline invariants](../../model-infra/test_account_lifecycle.py): 9 tests in routine CI.
- Advisor: only the pre-existing leaked-password warning. Live after the run: 4 users, 0 sessions, 0 deletion requests, 0 exports, 7 job receipts (unchanged); cron jobs `renderlab-security-retention` and `renderlab-export-expiry`.

**Limits / not yet shown:**
- Worker functions are granted to **nobody** until part 3b provides a dedicated least-privilege worker role. Nothing purges or builds exports yet, so a request made now waits safely.
- Ambiguous (unsettled) jobs block the final deletion and need inspection; they are never resubmitted or force-deleted.
- Supabase Auth's own logs/backups follow Supabase retention, outside RenderLab's control.
- No real user flow yet: covered in the single A9 owner live session after part 3b.

## A9 part 3b cleanup and export worker - 2026-12-09

Source only: **not deployed and not run against real data yet.** Migration `renderlab_account_worker` is applied ([reference copy](../../model-infra/account-worker.sql)).

| Piece | Behaviour | Status |
|---|---|---|
| History purge ([account_purge.py](../../model-infra/account_purge.py)) | New `history_action` actions `account_purge` / `account_runs` (exact `{action, owner}` envelope, single writer). They find **every** run of the account (no 300-row cap) and delete only through the existing safe paths: native `delete` for runs, parent `batch_delete` for shared-batch children. Unsettled or unverified runs are reported as remaining, **never forced**; the step counts as done only when nothing live is left. Content-free tombstones stay so deleted actions cannot be replayed. Browser requests cannot reach these actions. | 🟢 offline |
| Worker ([account_worker.py](../../model-infra/account_worker.py)) | Deletion: history, then photo (Storage API), then export files, then finish (the database refuses unless all three steps are done and every job is settled). Export zip: `account.json`, each run's record + original inputs + outputs, profile photo, README. Uploaded to private R2 `v1/exports/…` with a payload-hash-checked PUT. Download links are presigned on demand and never outlive the 7-day expiry. Expired files are deleted. Errors stored as class names only. | 🟢 offline |
| Worker role | `renderlab_account_worker`: **NOLOGIN** until the owner provisions it; may only call the worker steps; no table access; cannot act as a user. | 🟢 12/12 live |
| Export guards | An account with a deletion request never gets an export: claim skips it, completion is refused (the worker deletes the uploaded file). | 🟢 12/12 live |
| Modal app ([account_worker_app.py](../../archive/model-infra/account_worker_app.py)) | `renderlab-account-worker`: one pass a day at 02:40 UTC (owner decision 2026-12-09; was every 15 min), drains up to 200 items per queue, max 1 container, no web endpoint. Exports are ready within 24 hours; deletions run on the first daily pass after the 7-day grace. Needs the `renderlab-account-worker` secret (role credential, pinned DB CA, Supabase secret key). | 🟢 deployed 2026-12-09 (v2, daily) |

**Evidence:**
- [Offline tests](../../model-infra/test_account_worker.py): 18, including the published AWS Signature V4 header and presigned-URL vectors, never-forced purge, batch-parent-only deletion, zip contents (no URLs, no path tricks) and refused-completion cleanup.
- [Rolled-back live suite](../../model-infra/contracts/account_worker_test.sql): **12/12** (role powers, grants, export guards, expiry listing).
- Advisor: only the pre-existing leaked-password warning.

**Owner live session (all of A9) needs:**
1. Provision the worker role credential and the `renderlab-account-worker` Modal secret (owner-held values; never in chat or Git).
2. Deploy the updated `renderlab-history` (adds `account_purge` / `account_runs`) and `renderlab-account-worker`.
3. Exercise for real: sign-in, backup codes, devices, profile photo, email/password change, export download, deletion request + cancel, and one full purge of a throw-away test account.

**Limits:** the export download endpoint on the trusted host (presign after an ownership check) is not wired yet; Storage API calls with the new `sb_secret_` key are untested; the part 3a suite was not re-run after the guard change (the 12 new checks cover the changed functions).

