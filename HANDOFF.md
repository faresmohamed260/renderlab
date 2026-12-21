# RenderLab — living handoff

[Dashboard](docs/README.md) | [Engineering instructions](AGENTS.md) | [Visual library](docs/visuals/README.md)

## Current checkpoint - 2026-12-21

Nothing changed: B5 stays done, both servers still above the idle line (22.8% / 22.8%) and backups fresh. The daily check task is still running; you can delete "renderlab-b5-monitor".

Detail (2026-12-21, scheduled `renderlab-b5-monitor`, read-only, $0): `status_data.safety_check()` = ok: backup 8 min old; renderlab-api p95 CPU 22.8% over 7 days, renderlab-prompt p95 22.8% over 7 days. B5 already 🟢 Complete since 2026-12-20; no checklist change, no restarts. **Next action:** owner deletes scheduled task `renderlab-b5-monitor`; the dashboard "Server safety" check keeps watching.

### Earlier - 2026-12-20

B5 is done: both Oracle servers stayed above the idle line for 7 full days (22.8% / 22.8%); backups fresh. You can delete the scheduled task "renderlab-b5-monitor".

Detail (2026-12-20, scheduled `renderlab-b5-monitor`, read-only on servers, $0): `status_data.safety_check()` = ok: backup 30 min old; renderlab-api p95 CPU 22.8% over 7 days, renderlab-prompt p95 22.8% over 7 days (Oracle idle line 20%). B5 marked 🟢 Complete in [AUTH-READINESS](docs/architecture/AUTH-READINESS.md) (now 19/34), system map refreshed. No 2026-12-19 checkpoint exists (that run did not record one). No restarts needed; keep-busy and the hourly backup keep running as before. The Oracle Console CPU-graph look stays as an optional owner check. **Next action:** owner deletes scheduled task `renderlab-b5-monitor`; the dashboard "Server safety" check keeps watching backups and p95.

### Earlier - 2026-12-18

B5 day 7 not yet complete: both servers above the idle line (22.8% / 22.8%) with 6.6 of 7 days recorded; backups fresh.

Detail (2026-12-18, scheduled `renderlab-b5-monitor`, read-only, $0): `status_data.safety_check()` = warn (expected while the 7-day record builds): backup 7 min old; renderlab-api p95 CPU 22.8% over 6.6 days, renderlab-prompt p95 22.8% over 6.6 days (Oracle idle line 20%). B5 not closed: the task rule needs days >= 7 on both servers, so closeout moves to the next run (2026-12-19). The 2026-12-17 checkpoint below was left uncommitted by the previous run and is committed now. No restarts needed, nothing changed. **Next action:** next daily run closes B5 if both servers show 7 days above 20% and backups are fresh.

### Earlier - 2026-12-17

B5 day 6 of 7: both servers above the idle line (22.8% / 22.8%); backups fresh.

Detail (2026-12-17, scheduled `renderlab-b5-monitor`, read-only, $0): `status_data.safety_check()` = warn (expected while the 7-day record builds): backup 6 min old; renderlab-api p95 CPU 22.8% over 5.6 days, renderlab-prompt p95 22.8% over 5.6 days (Oracle idle line 20%). No restarts needed, nothing changed. **Next action:** keep monitoring daily; B5 can close on or after 2026-12-18 once both servers have 7 days above 20%.

### Earlier - 2026-12-16

B5 day 5 of 7: both servers above the idle line (22.8% / 22.8%); backups fresh.

Detail (2026-12-16, scheduled `renderlab-b5-monitor`, read-only, $0): `status_data.safety_check()` = warn (expected while the 7-day record builds): backup 10 min old; renderlab-api p95 CPU 22.8% over 4.6 days, renderlab-prompt p95 22.8% over 4.6 days (Oracle idle line 20%). No restarts needed, nothing changed. **Next action:** keep monitoring daily; B5 can close on or after 2026-12-18 once both servers have 7 days above 20%.

Previous (2026-12-15): B5 day 4 of 7: both servers above the idle line (22.8% / 22.9%); backups fresh.

Detail (2026-12-15, scheduled `renderlab-b5-monitor`, read-only, $0): `status_data.safety_check()` = warn (expected while the 7-day record builds): backup 9 min old; renderlab-api p95 CPU 22.8% over 3.6 days, renderlab-prompt p95 22.9% over 3.6 days (Oracle idle line 20%). No restarts needed, nothing changed. **Next action:** keep monitoring daily; B5 can close on or after 2026-12-18 once both servers have 7 days above 20%.

Previous (2026-12-14): B5 day 3 of 7: both servers above the idle line (22.8% / 22.9%); backups fresh.

Detail (2026-12-14, scheduled `renderlab-b5-monitor`, read-only, $0): `status_data.safety_check()` = warn (expected while the 7-day record builds): backup 6 min old; renderlab-api p95 CPU 22.8% over 2.6 days, renderlab-prompt p95 22.9% over 2.6 days (Oracle idle line 20%). No restarts needed, nothing changed. **Next action:** keep monitoring daily; B5 can close on or after 2026-12-18 once both servers have 7 days above 20%.

Live progress over Supabase Realtime is built and tested offline, and the Stitch designs now show real progress, batch, cancel, loading and connection states, ready for your review. $0.

Detail (2026-12-13, owner final PP decisions, $0, nothing deployed or applied): PP3/PP5 stay off until P7 data (no provisional numbers); PP4 wording approved; PP6 = Supabase Realtime Broadcast from the database on a private channel per user ([PP6](docs/architecture/PERCEIVED-PERFORMANCE.md#pp6-supabase-realtime)). Built: `progress_events.py` (payload v1, topic, `merge` rule), `RenderQueue(publish=…)` sending one per-image message inside each real state write behind a SAVEPOINT (failed send → `progress_event_skipped`, render unaffected), live waiting count from `_deliver`, `job_progress` now names each image's `task` and the `live` topic, `perceived.cancel_state`, migration `perceived-performance-realtime.sql` (SECURITY DEFINER `publish_progress`, writer-only; own-topic read-only RLS policy; **not applied**). Tests: `test_progress_realtime.py` 16 new; full gate 683 OK. Stitch: E1 design-system section + E2–E5 screen edits in the existing project, each snapshotted and audited (0 IDs/functions lost, 19/19 images kept, screen locally previewed and clicked through). P7 checklist gained step 0.1 Realtime migration + "Allow public access" OFF (owner), bundle list, PP-e…PP-h. Open (not decided): GET fallback rate while Realtime is down and how ETA/slow travel once enabled, both after P7 timings. Next: owner reviews the designs; no frontend work until approved.

Your Perceived Performance decisions are built into the backend and tested offline: progress now follows real render events, ETAs and "slower than usual" stay off until you pick the numbers, $0.

Detail (2026-12-13, owner PP1–PP9 decisions, $0, nothing deployed or applied): source of truth [PERCEIVED-PERFORMANCE.md](docs/architecture/PERCEIVED-PERFORMANCE.md). Built: `render_tasks.timeline` (first time of 9 lifecycle events, written inside existing writes), writer marks + `render_timeline` log + PP4 order check (`earlier_waiting`, `queue_count_drift`), `perceived.py` stage/segment/ETA/slow rules (ETA_POLICY **unset**), `render_progress.py` owner-scoped reads (confirmed earlier-waiting count, samples), `job_progress.py` rewritten (fixes G1/G2; per-image stage, step, waiting, imagesAhead, error), per-image cancel feedback, serial queue estimate removed (G3), library `sizes` for stable layout (PP9). Migration [`perceived-performance.sql`](model-infra/perceived-performance.sql) **not applied** (P7 step 0.1). PP6 research done from official docs (Supabase Realtime limits/auth, Caddy streaming, EventSource): recommendation keep adaptive polling, revisit Supabase Realtime Broadcast after P7 measurements. Tests: `test_perceived.py` 21 new (real SQL on SQLite, full `_render_direct` path, DB-failure cases), `test_job_progress` rewritten; full gate 666 OK (was 644), Node 33/33. Not verified: real Postgres grants, real GPU timelines, browser network tests (app not built). **Next action:** owner answers the 3 [decisions](docs/architecture/PERCEIVED-PERFORMANCE.md#owner-decisions-2026-12-13); then set ETA_POLICY offline; live proof at P7.

Queue position check done, nothing built, $0: Modal can't tell one job's place in line, but our own render records can show an exact "requests ahead of you" count without bringing back our own scheduler.

Detail (2026-12-13, docs only, no paid test): [PP4-QUEUE-POSITION.md](docs/architecture/PP4-QUEUE-POSITION.md). Modal SDK 1.7.0: `get_current_stats` per pool only (backlog/runners/running/headroom); `FunctionCall` has no position, `InputStatus.PENDING` = queued or running; official docs (scale, job-queue, Function, FunctionCall, timeouts) state no dispatch order (N3) and no freshness. Approaches A–F: recommend B (exact submitted-earlier count from `render_tasks`, grouped per call, cancels excluded via D1) + C (log out-of-order service to measure N3) + E (exact image position inside own batch) + D′ (Modal counts as drift alarm only); F = own dispatcher, rejected (scheduler). ETA as a range only from PP2/PP3 measurements. **Next action:** owner approves B/C/E/D′ + wording; then offline build.

All nine Perceived Performance proposals are now written up in detail for you to approve one by one; nothing was built or changed, $0.

Detail (2026-12-13, $0, docs only): [PERCEIVED-PERFORMANCE-PROPOSALS.md](docs/architecture/PERCEIVED-PERFORMANCE-PROPOSALS.md) — per proposal: current behaviour, problem, solution, before/after example, actual vs perceived impact, resources, complexity, verification, alternatives, recommendation; plus a coverage table for the whole journey (start-up, skeletons, instant feedback, blur-to-sharp, hints, delay thresholds, progress, background work, cancel feedback, library, slow network, reconnect). Scope widened (disclosed): PP6 adds slow network/reconnect, PP7 adds start-up/navigation/skeletons, PP9 adds library browsing. New evidence used: step previews upload every ≥0.4 s (`StepPreviews`), `POST /v1/jobs` idempotent by key, B3 media timings (2026-12-10, old Modal API). **Next action:** owner approves/rejects each PP (choices on PP3/PP4/PP5/PP6); then offline build only, PP1+PP2 first.

B5 day 2 of 7: both servers above the idle line (22.8% / 22.9%); backups fresh.

Detail (2026-12-13, scheduled `renderlab-b5-monitor`, read-only, $0): `status_data.safety_check()` = warn (expected while the 7-day record builds): backup 10 min old; renderlab-api p95 CPU 22.8% over 1.6 days, renderlab-prompt p95 22.9% over 1.6 days (Oracle idle line 20%). No restarts needed, nothing changed. **Next action:** keep monitoring daily; B5 can close on or after 2026-12-18 once both servers have 7 days above 20%.

P3 is closed as engineering complete (live check at P7), and the Perceived Performance investigation is ready for you: one real gap found (the progress stage would stay on "Preparing" for the whole render), nine proposals, nothing decided, $0.

Detail (2026-12-13, owner D1–D5, $0, nothing deployed): **D1** Supabase-backed cancel: `render_queue.render_cancels` (save → create-only R2 marker → Modal call cancel only when every image is canceled, from the saved state); claim reads saved cancels under the queue lock (`CanceledBeforeStart` → `render_cancel_reserved`, no GPU; C11 closed); `settle_failed`/recorder read the saved cancel (C10 closed); reconciler delivers undelivered markers; job view `cancel.state` requested/confirmed/finished_first/not_applied. Migration [`render-cancel.sql`](model-infra/render-cancel.sql) **not applied** (P7, before the deploy). **D2** GPU writes `renders/<task>/ended.json` per image ending without an image; delivery reads it (B1 closed). **D3** ComfyUI restarts only before the next rendering image (B2 closed). Tests: 21 new fault-injection/unit tests; full gate 644 OK (was 610), cancel suite 65 OK ×4 runs, Node 33/33, docs 0 errors. [FMEA §11](docs/architecture/RENDER-FMEA.md#11-d1d3-implemented-2026-12-13) · [P7 acceptance](docs/architecture/P7-ACCEPTANCE.md) (adds your authenticated API test after the deploy; spending authorized only when P7 begins, D4). Perceived Performance step 1: [investigation](docs/architecture/PERCEIVED-PERFORMANCE-INVESTIGATION.md): G1 `job_progress._single` reads legacy Modal `submission-keys` claims the single path never writes (confirmed by code, not seen live); G2 usual times from the old path; G3 queue wait assumes serial renders; G4 no baseline on the current setup. **Next action:** owner picks from PP1–PP9; then offline build only. Blockers: none for offline work; live checks wait for P7.

Correction: the proposed cancel record goes in our existing Supabase database, not a separate database on Oracle (my earlier wording was wrong); the plan now shows the full cancel flow and what happens when Supabase is down. Nothing implemented, $0. [Flow](docs/architecture/P3-CLOSURE-PLAN.md#1b-proposed-cancel-flow-corrected-2026-12-13).

Detail: `queue_db.py` = Supabase Postgres (`renderlab_jobs`, role `renderlab_render_queue`, TLS verify-full, advisory lock 726830094202); the API also checks every session in Supabase (`auth_api.py` LocalSupabaseIdentity + DB session check), so no cancel can be accepted during a Supabase outage; GPU containers hold only the R2 render secret. Proposal: cancel row saved first under the queue lock (claim checks it → no GPU start), then R2 create-only marker (reconciler re-writes a missing one), recorder settles from the Supabase row when R2 is down. **Next action:** owner decides D1–D5.

The P3 closure plan is ready for your review (nothing changed, $0): five decisions are waiting for you. It covers C10/C11 and two new batch-cancel gaps (all fixable offline), the P7 plan (about $0.89 expected, $2.89 worst case), and closing P3 without waiting for P7. [Plan](docs/architecture/P3-CLOSURE-PLAN.md).

Detail (2026-12-13, closure review, $0): code reading at `284a33a`. C10: `render_stage.stage_run` abort PUT is not create-only and `_settle_failed` always settles `interrupted`/`storage_unavailable` → a cancel shows as "Could not finish"; C11: `claim()` spawns without checking for a cancel; both fixable with a cancel record in the render-queue DB (not built). B1: `_deliver` returns only on a manifest or the whole call's result, so a canceled or failed batch image settles at call end. B2: `_stop_render` → `_kill_comfy` relaunches ComfyUI eagerly, even for the last image. Hook overhead: CPU microbenchmark (torch 2.5.1, local CPU, no model) +2.9–3.0 µs per module call ×2 runs; render impact estimated <1 %, ❔ until P7 (p). Kandinsky node `328b8a2`: no `except BaseException`; the two-GPU thread path is unused. Owner sign-in check: `/var/lib/renderlab/p3-auth-check.json` absent on renderlab-api (read-only SSH) → never run; run once after the P7 deploy. P7 cost model `p7cost.py` (scratchpad): rate $0.000398/s, expected $0.89, worst $2.89, cap $1.50 recommended. **Next action:** owner decides D1–D5; if D1–D3 = fix, implement offline before P7. Perceived Performance stays scheduled right after Reliability Engineering closes.

Cancel is built and tested offline (nothing deployed, no money spent): any image can now be stopped at any stage, even mid-render and one image inside a batch, and Kandinsky can now stop mid-image too. The busy-pool wait (N1) could wait forever; that is fixed. P3 is complete offline and closes after the P7 live checks.

Detail (2026-12-13, O1 + N1, $0): final Modal decisions R1 off / R6 accepted / R7 = O1. Worker (`render_pool_app.py`): user stop marker (`CANCEL_BODY`) checked before the request, before `/prompt` and every `CANCEL_CHECK_SECONDS` (1 s) while drawing → ComfyUI `/api/jobs/{id}/cancel` → confirm within `STOP_CONFIRM_SECONDS` (10 s, from G2b n=1) → else kill ComfyUI, `stop_fetching_inputs`, relaunch for the rest of the call; render limit uses the same stop; `render_stopped` logs seconds + `vram_free`/`vram_ready`. `comfy_module_interrupt.py` (new, installed in `custom_nodes`): ComfyUI's interrupt check before every PyTorch module call (lifts Kandinsky's between-images-only limit without touching the node). Writer: `cancel_render` (create-only marker, cancels an unused Modal call only), `batch_cancel(…, image)`, `_put_abort` create-only for all system stops, `canceled` outcome restored end to end (recorder: cancel wins over failure, finished image wins over cancel). API `POST /v1/jobs/{id}/cancel` `{}` or `{"image": n}`. N1: `pool_full` counts rows only within `GPU_CALL_LIMIT_SECONDS` 2,100; `POOL_WAIT_BACKSTOP_SECONDS` 2,200 on submit path + reconciler (abort, cancel, `gpu_unavailable`); accepted-at-backstop → reconciler (`DeliveryBackstop`). Tests: new `test_render_cancel.py` 34 (ComfyUI stand-in from pinned source), fault injection 138, queue 27, job management 11; gate 609 OK; Node 33/33. [FMEA §10](docs/architecture/RENDER-FMEA.md#10-cancellation-o1-and-n1-review-2026-12-13). **Not done / unknown:** not deployed; migration not applied; live checks (a)–(q) at P7 (stop times, VRAM after stop, reuse, hook overhead, Kandinsky mid-image live); residuals C10, C11, N3. **Next action:** P7 deploy + qualification when the owner authorizes it; owner sign-in check still open.

Your R1/R6/R7 decisions are recorded, and the cancel study is done without changing code or spending: stopping a running render is possible (ComfyUI and Modal both support it); it was our own earlier choice not to, and only Kandinsky can't stop mid-image. Your move: pick a cancel option (O0–O3).

Detail (2026-12-13, $0): R1 not configured, R6 accepted, R7 on hold ([FMEA §9d](docs/architecture/RENDER-FMEA.md#9d-r1-r6-r7-against-the-new-design)). [Cancellation study](docs/architecture/RENDER-CANCELLATION-STUDY.md) from source at pinned versions: ComfyUI `dea870e` (`/api/jobs/{id}/cancel` atomic targeted stop; flag checked per node and per layer op on `comfy.ops` models; cleared per job), Kandinsky node `328b8a2` (checks only between images), Modal 1.7.0 (`max_inputs=1` → per-input `InputCancellation`, container survives without terminate; cancel covers the whole batch call). Gap noted: `comfy_failure` would report an interrupted job as `render_error`. Recommended O1 (abort marker polled in the render loop → ComfyUI job cancel; terminate as backstop). Unknown until a GPU check: stop time per model, VRAM after interrupt, reuse, Modal terminate latency. **Next action:** owner picks O0–O3; sign-in check still open. P3 stays open.

## Earlier checkpoint - 2026-12-12

Single-path design built and tested offline, nothing deployed and no money spent: every model now renders one image per GPU, a crashed ComfyUI retires its GPU, there is one way to start a GPU (Modal holds the overflow), and the old queue, warm-up and budget code is gone. Your move: accept the R1/R6/R7 findings; deploy and live checks wait for P7.

Detail (2026-12-12, single path, $0): owner approved all 5 changes. [Design](docs/architecture/SINGLE-PATH-RENDER-DESIGN.md), [FMEA §9](docs/architecture/RENDER-FMEA.md#9-single-path-reassessment-2026-12-12). Code: `render_pool_app.py` one ComfyUI, `@modal.concurrent(max_inputs=1)`, `_comfy_ok` → `renderer_stopped` + `modal.experimental.stop_fetching_inputs()`, only `direct_batch`; `render_queue.py` no budget/plan/dispatch/enqueue/cancel/position, `pool_full`, reconciler also records stale `dispatching` (N6, found in review); `history_app.py` `render_dispatch` → `render_reconcile` (records only, never spawns), `_render_direct` the only GPU start (AST-tested), `_pool_worker` sets `max_containers=max_gpus`, N1 pool-full start-limit clock, cancel always terminates; `render_stage.stage_run` replaces `queue_run`; `app_run_queued`, `canceled` render outcome, warm notes, `stop` marker removed; `failures.ts` + `renderer_stopped`; alerts/fault_check/gpu_qual updated. Net −816 lines across code and tests. Tests: fault injection 136, queue 24, stage 19, worker 18; full gate passes. **Not done:** migration [`render-queue-single-path.sql`](model-infra/render-queue-single-path.sql) not applied; Modal/Oracle not deployed (P7, together); live checks (a)–(i) at P7; $30 limit behaviour unverified (N2). **Next action:** owner accepts or changes R1 (don't add), R6 (keep fail-on-restart), R7 (cancel as built) — [§9d](docs/architecture/RENDER-FMEA.md#9d-r1-r6-r7-against-the-new-design); sign-in check still open. P3 stays open; Perceived Performance programme stays planned.

Architecture review done, nothing changed: Modal itself is the right platform and the core safety parts stay, but our own GPU queue, the second (fallback) path, the warm-up trick and sharing one GPU between renders duplicate Modal or cause bugs; I recommend two simplification steps for your decision. [Assessment](docs/architecture/MODAL-ARCHITECTURE-ASSESSMENT.md). Evidence: Modal ComfyUI reference (last version `c7c0e3f9ac`, removed from modal-examples 2026-03-05 `1430ffe04a`, no reason given): `@app.cls`, ComfyUI subprocess in `@enter`, one ComfyUI server with `max_inputs=5`, health check → `modal.experimental.stop_fetching_inputs()`; job-queue guide (spawn + poll, 1M pending, 7-day results); Servers (503 from zero, no queue/retry, request lost on crash); Queue/Dict not durable. Ours: BiRefNet 2-slot = 1.2× on ~1 s renders vs 23–128 s boots; FIBO 22/23 GB; Kandinsky OOM at 2. Code gap: a ComfyUI process that dies after start is not detected (only `_wait_http` checks `proc.poll()`), container keeps taking renders until scaledown (code reading, not live). Recommended A1 (1 slot + health stop; removes M13) now, A2 (single GPU start path, Modal holds overflow, dispatcher → reconciler, drop `warm()`/warm-hold/F8 hand-over) before P7 qualification; A2 needs owner calls on cross-pool budget and fair order. Next action: owner reviews; R1/R6/R7 on hold; P3 sign-in check (command below).

CPU-only Modal probe done for under one cent and cleaned up: Modal's own start-up limit just restarts a stuck start in a loop (so I now advise not adding it), pool counts are accurate per pool, and the BiRefNet cancel bug is confirmed live. Probe `renderlab-audit-probe` 18:37–18:44 UTC, SDK 1.7.0, 0.125 CPU/128 MiB: E1 `startup_timeout=10` with a 60 s `@enter` → 11 starts in 115 s (≈ 11.4 s apart), 41 s back-off, 12th start; call PENDING, `get()` plain TimeoutError; after cancel no start in 45 s but backlog still 1. E2 pools `a`/`b` bound like production: a 1/1/1, b 0/0/0/0 throughout. E3 sync `max_inputs=2`: cancel x → container exit in 0.7 s, y re-run from scratch in a new container 5 s later; async: only x CancelledError, y finished in place. Cost: 16 containers, ≥ 142 recorded container-s, bound $0.0007–$0.0055 (image builds not included; Modal hourly billing for 18:00–19:00 UTC not yet published). Cleanup 18:45 UTC: 2 probe app IDs stopped (0 tasks), container list empty, Dict deleted, `renderlab-render` untouched. Code: only comments in `pool_stats_reading` refined (no behaviour change). [Evidence](docs/architecture/evidence-modal-audit-probe.json). Next action: owner decides R1 (agent: leave unset), M13 fix (agent: A), R6/R7 acceptance; runs the P3 sign-in check.

Modal round 2 done without spending: three approved improvements are built and tested (not deployed until P7), and the cancel study found one new bug where stopping one BiRefNet start can kill another BiRefNet render on the same GPU; your decisions are needed. R2: `Render` parameters are now only `pool`, `slots`; `limit` passed per call (`check_limit` 30–1800) by `_render_limit(pool)`. R3: `render_worker.boot_kind` from `MODAL_ENABLE_SNAP_RESTORE` + `MODAL_TASK_ID` vs the `snap=True` hook's task (SDK 1.7.0 restore rewrites the task ID) → `fresh/snapshot_created/restored/unknown` in attach log, `accepted.json`, writer `gpu_accepted`. R4: `_pool_stats` (`get_current_stats` on the bound pool) + `pool_stats_reading` (inference, labelled) in `gpu_start_limit` and the watchdog report; tests keep it offline (one accidental live read during testing returned 0/0/0/0 while idle: free, no container). Tests: render suite 196 OK incl. 9 new. R1: `startup_timeout` cannot vary per pool (`Cls.with_options` lacks it) → 280 s recommended (longest pool start limit; 256 s would cut BiRefNet). R6: no native prevention (docs: indefinite crash reschedule, GPU always preemptible). R7: SDK `_container_entrypoint.call_function` SIGINTs the whole container when cancelling a sync input with input concurrency → M13. R5: owner has $30 limit; audit corrected. Next action: owner decides R1 value, M13 fix (A), R6/R7, CPU probe OK; render app + writer deploy together at P7; owner runs the P3 sign-in check (command below).

Modal research done (no GPU, nothing changed): 2 real gaps in our setup and one unused Modal spending cap found; your review decides what to change. Your P3 decisions are recorded, P3 stays open, and Perceived Performance is on the roadmap for after Reliability. [Audit](docs/architecture/MODAL-PLATFORM-AUDIT.md): (1) `Render` has no `startup_timeout`, so Modal allows a 2,100 s start (SDK `startup_timeout or timeout`); (2) the per-image `limit` is a `modal.parameter`, so every limit change is a separate pool with fresh boot + new snapshots (measured G1/G3 47–57 s); (3) GPU snapshot is alpha, needs 2–3 snapshots per GPU type and is reset by every deploy, which fits today's unsnapshotted starts (suspected, unlabelled: we do not record restore vs boot); (4) `get_current_stats()` gives per-pool backlog/containers/running (FMEA §2 corrected); (5) Modal Workspace budget/spend limit exists, owner setting. Claim, start limit, breaker, watchdog, alerts confirmed necessary by Modal's own docs (indefinite crash re-runs, GPUs always preemptible, no native alerts). Next action: owner reviews R1–R5 + 2 on-hold items; owner runs the P3 sign-in check with their own account (`sudo systemd-run --quiet --wait --pty -p User=renderlab -p EnvironmentFile=/etc/renderlab/api.env /opt/renderlab/venv/bin/python /opt/renderlab/ops/p3_auth_check.py` on Oracle).

Confirmed by tests (no GPU): a GPU that fails to start ends the job as failed with a clear message, that job is never retried (also after several breaker pauses), and with no waiting requests no GPU ever starts. Nothing else changed; P3 still waits on your sign-in test and decision.

Detail (2026-12-12): new `StartFailureClaims` ×6 (real `_render_direct` + `_deliver` + recorder; 5 cooldown cycles; 6 idle half-open cycles; GPU start-point inventory) + TypeScript job test from shared fixture `model-infra/contracts/gpu_start_failure_chain.json`. Gate exit 0 (590), npm 33/0. Test-only change: nothing deployed. [Section](docs/architecture/RENDER-FMEA.md#6c-p3-final-pass-2026-12-12-no-gpu-spend).

P3 defects fixed without spending on GPUs: no more double GPU for one render, a real watchdog email arrived, and a spend guard now stops future test runs before they pass the cap. P3 still waits on you: the sign-in test, then accept or reject the remaining risks (my recommendation: close P3).

Detail (2026-12-12, P3 final pass, $0 GPU): (1) fallback double GPU: dispatcher holds a pool's render while its warm-up boots (`gpu-warm.d` notes written before the spawn; lost reply 10 s grace; delayed reply bounded by start limit; Modal error → requeue); found + fixed F8 hand-over starting a GPU before the request is published (publish gate). (2) synthetic `gpu-stop:` event → real alerts timer → Resend delivered 14:46:46 UTC (id in evidence), deduped next run; subject fixed. (3) 2,700 s = 300 s GPU wait + 1,800 s call limit + margin, only for a live owner; others close after 2 "no run" answers 30 s apart. (4) breaker half-open single trial with lease; concurrency tests. (5) bill 14:00 = 1,018 container-s at a real $1.43/h (assumed $1.49/h) → overrun was idle container time + 2nd G6 container; Modal bills full hours only → `tools/gpu_budget.py` worst-case admission. (6) G7 CPU-only live on Oracle (403 → `storage_unavailable`, 0 leftovers) and found + fixed the dropped reason; F17 cross-language chain; F8 end to end. Gate exit 0, npm 32/0; deployed to Oracle (health 200, all breakers closed). [Final pass](docs/architecture/RENDER-FMEA.md#6c-p3-final-pass-2026-12-12-no-gpu-spend), [evidence](docs/architecture/evidence-fmea-p3-final.json). Not GPU-verified: warm hold and half-open with real Modal timing, G7 on a GPU container, F17 with real ComfyUI to the job view, F8 exact branch. Next action (owner): same sign-in test command as below, then the P3 decision.

GPU checks done: the watchdog stopped a stray GPU live, two wrong time limits were found and fixed, and a broken GPU can no longer keep starting new GPUs; spend was $0.406 against the $0.40 cap ($0.006 over). P3 waits on you: one sign-in test with a test user you create, then accept or reject the remaining risks.

Detail (2026-12-12, P3 run 2): before spend: record retry bounded (30 → 900 s backoff; `no_history_run` closes only after two sightings and 45 min; SQL applied live), `NoHistoryRun` typed, writer tombstone on delete of a never-started action (late submit never runs), history `unreadable()` fails closed, follow backstop, watchdog pre-warm note (`gpu-warm.json`), crash-loop breaker (`render_pools.start_failures/paused_until`, 2 failures → 10 min pause, `gpu_paused`, alert condition), queue-path start limit (`_start_check`, `stop` marker; regression with F8's `abort` marker caught by test before it fired: 0 `direct_gpu_deferred` events). Crash probe: ~12 boots in ~80 s then Modal stops booting but the call stays pending; cancels change nothing. Live: breaker refusal 0.91 s/0 runs; Kandinsky 30 s render limit cut a cold heavy render (45.9 s) → 115 s; BiRefNet 127.9 s fresh boot failed the 120 s start limit → 280 s; Kandinsky start 60 s; watchdog stop 112.9 s, alert lost (report overwritten) → kept 24 h, dry-run verified; G6 Modal blocked 86 s → recovered, 2 containers for 1 render (cost defect, not fixed); corrupt PNG with valid CRCs reached GPU → full decode at submit, live `invalid_request` 0.66 s. Not run: G7, F17 live (budget). Cleanup: 18 jobs deleted, 13 task rows exported to [evidence](docs/architecture/evidence-fmea-gpu-qualification-2.json) and deleted, probe app `ap-fLhyntjYt4qTcOvLkrALAE` stopped, Dict deleted, `renderlab-render` only, 0 containers. [Run 2 + residuals](docs/architecture/RENDER-FMEA.md#6b-live-gpu-qualification-run-2-2026-12-12-owner-cap-040). Next action (owner): Supabase dashboard → Authentication → Users → Add user (auto-confirm, you type the password; sign-ups stay off), then on Oracle run `sudo systemd-run --quiet --wait --pty -p User=renderlab -p EnvironmentFile=/etc/renderlab/api.env /opt/renderlab/venv/bin/python /opt/renderlab/ops/p3_auth_check.py`; then accept/reject residuals. P4 not started.

Invalid settings are now rejected instantly with a clear message (was a 60-second "not confirmed"), such failed jobs can be deleted, and a new watchdog stops stray GPUs after a cancel; no GPU money spent. P3 stays open: a few checks still need a small GPU run (≈ $0.25) or your acceptance.

Detail (2026-12-12, F0/X6/remaining qualification, no GPU spend): F0 one validator (form manifests via `creative_routing.resolve`) in the API (HTTP 400 `invalid_request`) and the writer (`RequestRejected` → `invalid_request`); catalog cached by file fingerprint, 12.8 ms p50 / 62.8 ms p95 on Oracle (was 214–413 ms), prewarmed at API start. Live: 2 invalid jobs failed `invalid_request` in 0.25–0.29 s, 0 render tasks, then deleted. F0b missing writer record → `not_started`, deletable. X6: cancel terminates the container only for 1-slot pools (BiRefNet keeps graceful), new `render_gpu_watch_every` (writer schedule, 60 s) lists Modal containers of `renderlab-render` only, stops gracefully only containers unexplained on two passes (no open task, past keep-warm + start + 60 s, or started after the last activity), report `/var/lib/renderlab/gpu-watch.json` checked by alerts (stale/error/stop emails); live report fresh, 0 containers, 0 stops; Modal 1.7 CLI JSON shape bug found live and fixed. Kandinsky/BiRefNet start limit 120 s (derived from FIBO 56.7 s, not measured). F17 chain verified link by link offline. Latency write-up: [RENDER-FMEA §8](docs/architecture/RENDER-FMEA.md#8-time-limits-vs-when-the-user-sees-the-failure-2026-12-12). X6 Modal CPU probe: [`x6_probe.py`](model-infra/probes/x6_probe.py), [evidence](docs/architecture/evidence-fmea-x6-probe.json). Gate: 619 Python + 30 Node tests, docs 0 errors. **Next:** owner decides a ≤ $0.40 GPU run (G6, G7, F17 live, live watchdog stop, Kandinsky/BiRefNet start times) or accepts the residuals in [RENDER-FMEA §7](docs/architecture/RENDER-FMEA.md#7-final-engineering-review-of-the-render-lifecycle-2026-12-12).

GPU tests done for $0.86 (under the $1.00 cap): renders, crashes, time limits and clean-up all behaved correctly on the real GPU, and they caught one real bug (every multi-image batch was failing) that is now fixed. P3 stays open for 2 small fixes found by the tests.

Detail (2026-12-12, P3 live GPU qualification, owner-approved): G1 cold ×8 / warm ×3 / batch of 4 / heaviest allowed request, G2a node error, G2b render limit, G3 container stopped mid-render, G4 start failure (ephemeral GPU copy), G5 prompt server down: all expected outcomes; no duplicate execution (G3 re-run lost the claim). Fixed + deployed: F11b, `LocalVolume.read_file/batch_upload` missing on Oracle made every batch fail silently (`oracle_host.py`, `managed_batch.py` logs `batch_prepare_failed`, `history_app._direct_start` aborts at once); live batch 4/4 in 92 s. Thresholds from measurement (fibo-2): start limit 120 s (2 × 56.7 s snapshot-creation start; fired live at 121 s), render limit 80 s (2 × 36.4 s heaviest). Not run: G6 (Modal blocked) and G7 (wrong R2 secret on GPU), because the cap was at risk; F8/F20/F22 stay offline-qualified. New open gaps: F0 invalid request shows `not_confirmed` after ~60 s; X6 Modal starts/keeps booting containers after a cancel (no detection). Clean-up verified: 0 containers, only `renderlab-render` deployed (0 tasks), ephemeral app stopped, R2 temp objects 0 (reconciler cleaned 5 tasks), 23 tasks/35 attempts/17 jobs of the test owner exported then deleted, 0 open tasks, writer/API/prep active, alert emails delivered. Gate: 587 Python tests OK. Evidence: [RENDER-FMEA.md §6–§7](docs/architecture/RENDER-FMEA.md#7-final-engineering-review-of-the-render-lifecycle-2026-12-12), [evidence-fmea-gpu-qualification.json](docs/architecture/evidence-fmea-gpu-qualification.json). **Next action:** fix F0 (pass the writer's validation error through as `invalid_request`) and X6 (container watchdog), then decide whether G6/G7 (~$0.10) need a new spend OK before closing P3.

Every render failure check that needs no GPU is now done and passed, and 4 more hidden problems were found and fixed on the way. Only the GPU tests remain; the plan is cheaper now (about $0.40, never more than $1.00) and waits for your OK.

Detail (2026-12-12, P3 non-GPU qualification): new fixes, all deployed to Oracle and offline-tested: API job sweep (`JobStore.sweep`, `auth_api.start_job_sweep`, every 60 s, same check as a status read, never `app_run`) so a job nobody polls no longer shows `queued` forever (F3); `history_app._reserve_failed` fails a reservation that was saved before an error, at once with its reason (F7); the orphan reconciler also deletes every listed object of a settled task, incl. outputs no manifest names (F26); `CallStore.unsaved` keeps a reply whose journal write failed (F28); render-lifecycle log lines are JSON with the task ID (X1). Offline: `test_fault_injection.py` 59 (new DirectStartFaults F7/F8, ClaimCrashFaults, TransitionFaults, CleanupSafety, JournalFaults, CorrelationFaults), `test_async_jobs.py` 19; gate 579 OK. Live run 2 ([evidence](docs/architecture/evidence-fmea-live-oracle-2.json)): F3 seeded `dispatching` job settled by the real sweep to `not_confirmed`, 0 `app_run`; F26 live deletion (settled 6 objects gone, active/unowned kept); alert "1 problem" 08:06 and "all clear" 08:10 UTC delivered (Resend + Gmail); F1 401; X4 clocks synced. Prompt host: Gemini errors 9/9 through the real SDK against a fake endpoint, dummy key, no spend ([evidence](docs/architecture/evidence-fmea-prompt-errors.json)); SDK gives up within 0.1–2.1 s. Owner-authorized cleanup: 4 `fmea-test` render_tasks rows (2 from run 1, 2 from run 2) + 1 test job/2 attempts exported into the evidence file, then deleted (admin SQL; the writer role has no DELETE). FMEA rewritten with evidence per row and the revised GPU plan: [RENDER-FMEA.md](docs/architecture/RENDER-FMEA.md). Not done: any GPU test. Next action: owner decides on GPU plan G1–G7.

B5 day 1 of 7: both Oracle servers are above the idle line (api 22.7%, prompt 22.9%) and the job-history backup ran 8 min ago. Nothing for you to do.

Detail (2026-12-12, scheduled task renderlab-b5-monitor): `status_data.safety_check()` = warn (expected while the 7-day record builds): backup 8 min old; p95 CPU api 22.7% / prompt 22.9% over 0.6 of 7 days (needs > 20%). No service restarts needed. B5 can close on or after 2026-12-18. Unrelated uncommitted FMEA work in the tree was left untouched.

Render reliability work is built, deployed and tested without any GPU: no duplicate renders, recovery after a server restart, and a specific reason for every failure. Live tests on the server passed 10/10. The last step needs your OK: about $2.60 of GPU tests (plan in [RENDER-FMEA.md §6](docs/architecture/RENDER-FMEA.md#6-live-gpu-qualification-run-2026-12-12-owner-approved-cap-100)).

Detail (2026-12-12, P3 FMEA phases 1–4): atomic R2 claim per task (`started.json` create-only) so a Modal re-run never renders twice; `accepted.json` + `render_tasks.stage/stage_at/error/owner_boot` (Supabase migration `render_tasks_lifecycle_fmea` applied); per-pool `start_limit_seconds` added but OFF until measured (G1); writer boot ID ownership + `reconcile_boot` at writer start; `render_fail` writer action (reservation or unpublished run failed with the observed reason); immediate dispatcher handoff; daily `render_orphans_daily` 04:10; prompt codes end to end (prep server → Node → `ChildError` → job); job store: writer unreachable → `server_unavailable`, transport errors keep `running`; API 503 `database_unavailable`; recorder default `not_confirmed` (never a guessed `gpu_stopped`); disk alert < 12 GiB (48 × 256 MiB). Deployed: Oracle API+writer, prompt server (145.241.222.74), Modal `renderlab-render`; closeout: 1 app deployed (renderlab-render), 0 containers. Evidence: [live Oracle 10/10](docs/architecture/evidence-fmea-live-oracle.json); gate OK; Node 30/30. Cleanup exception: 2 settled `render_tasks` test rows (`owner = 'fmea-test'`) left for owner deletion (permanent delete needs your OK). Next: owner decision on GPU plan G1–G11.

Started the full failure analysis you asked for: every step of a render is mapped (28 failure modes), and the first 3 places where users would get a false "GPU stopped" message are fixed and deployed (fault-tested offline only so far). Nothing is marked resolved until it's tested live.

Detail: [RENDER-FMEA.md](docs/architecture/RENDER-FMEA.md) (lifecycle S1–S12, provider facts with sources incl. Modal SDK 1.7.0 source, matrix F1–F28 + X1–X6, fault-injection layers A/B/C, build order). Phase 1 fixes: F22 Modal unreachable while polling no longer ends the wait (`_transport_error`, waiter + dispatcher poll); F13 `not_started` → `not_published` note (GPU reason wins); F20 worker storage failure → `storage_unavailable` (`StorageError`, `_render_or_fail`). Structured `log_event` lines with the task ID on the changed paths. Message parity test (Python ↔ TS). Tests: `test_fault_injection.py` 10 OK; gate 435 + 89, registry 26, docs 0 errors. Deployed: renderlab-render (0 tasks), Oracle writer/API + failures.ts, health 200. Standard recorded in AGENTS.md + memory. Not done: F2–F12, F14–F15, F21, F24, F26–F28, X1 remainder, X3; layers B (Oracle, no GPU) and C (live GPU, needs owner OK). Credits: N/A (no billing exists).

No code changed: you rejected the fixed "no answer" timer, so I mapped every step that can fail to its own signal and named error; the build waits for your go-ahead.

Detail: [failure map](docs/architecture/API-SIMPLICITY-AUDIT.md#failure-map-every-step-names-its-own-error-proposal-owner-2026-12-12). Findings: writer restart is already detected immediately (oracle_host CallStore: "Call lost in a writer restart"), but shown as generic; the prompt client waits up to 300 s (workflow-registry/renderlab.ts AbortSignal.timeout(300000)) vs 17 s measured; a GPU that never starts waits silently (Modal timeouts count execution, not scheduling; native call-graph input status PENDING/INIT_FAILURE available); DB calls already bounded (5 s); errors from render_direct are not classified (all become uncertain → generic). Plan: classify errors at the job boundary into codes, bound each step from measured times, use Modal call-graph status for GPU start, internal_error + alert for anything unmapped; drop POLL_UNCERTAIN_AFTER as a user-facing rule.

No code changed: I explained the "job never answers" case (10-minute safety net) and proposed tying it to each job's size instead of a fixed number; waiting for your choice.

Detail: async_jobs POLL_UNCERTAIN_AFTER (600 s) applies only while the whole job call (reserve → prompt → GPU → record) returns neither a result nor an error, e.g. the Oracle writer restarts mid-job or a network call hangs. Every GPU failure already ends in seconds via its own signal. Longest normal job: batch of 4 FIBO at the 60 s limit + ~30 s prompt + ~40 s save/record ≈ 5 min. Proposal: per-job deadline = 2 min + images × pool limit (single FIBO 3 min, batch of 4 FIBO 6 min, single Kandinsky 2.5 min).

Time limits shortened as you asked: a stuck image now fails after 30–60 s depending on the model (was 5 min), and an unclear result is settled within about a minute (was 10 min).

Detail: limits = ~2.5× slowest measured GPU execution (KANDINSKY-IMAGESR.md table): fibo-2 60 s (Full 25.6 s), kandinsky-imagesr-2 30 s (10.9 s), birefnet 30 s (1.9 s, 30 s floor); default 60. async_jobs: AUTO_EVERY 15 s, RESOLVE_SECONDS 60, POLL_UNCERTAIN_AFTER 600 s. Live: Supabase migration renderlab_render_limits_measured (values verified), renderlab-render redeployed (0 tasks), Oracle writer/API updated + restarted (health 200 after start-up; one 502 during start-up only). Gate 425 + 89, docs 0 errors. Risk to watch in the live render test: a first render after a cold GPU start must finish within the limit (GPU snapshot should cover model loading). Backstops unchanged (Modal call 35 min).

The plain-API changes are built and live: a failed render now comes back as "failed" with a clear message (e.g. "The GPU stopped unexpectedly. Try again."), the custom heartbeat is gone, and nothing is ever retried automatically. The real GPU test waits with the other render tests.

Detail: worker (render_pool_app/render_worker): `_failed()` writes renders/<task>/failure.json {error, node_type?}: Modal re-run after crash → gpu_stopped; ComfyUI /history execution_error → render_error + node_type; per-pool `limit` param (render_pools.render_limit_seconds, default 300) → POST /interrupt + timed_out; no image → no_output. Recorder (render_record) reads the note (none + lost → gpu_stopped; manifest wins), passes `failure` to history (workflow-registry/server/failures.ts: fixed message per code). Job API (async_jobs): public statuses queued/running/succeeded/failed/canceled/partial/deleted, `error {code,message}` from attempts.error; nativeStatus removed; unknown outcomes auto-checked (app_recover key auto-<minute>, 10 min) then failed not_confirmed; unknown deletes → failed delete_not_confirmed; POLL_UNCERTAIN_AFTER 9 h → 1 h. auth_api 202 for queued/running. P3 heartbeat commit reverted in source. Deploy: Supabase migration renderlab_job_error_reason (attempts.error + grant, render_pools.render_limit_seconds; [SQL](model-infra/job-receipts-error.sql)); renderlab-render redeployed (0 tasks after); Oracle writer/API files + registry TS installed, services restarted, health 200, node module load verified. Tests: gate 425 + 89, registry 26, docs 0 errors. Next: owner OK for final live render tests (includes the GPU-stop check).

Audit done, no code changed: the API already has the right outer shape, but failures don't reach the user as a plain error message, and the new P3 heartbeat isn't needed because Modal already detects crashes. The fix list is waiting for your OK.

Detail: owner direction: plain API (authenticated request → output or error message), native Modal/ComfyUI signals, no auto-retry. Findings ([API-SIMPLICITY-AUDIT.md](docs/architecture/API-SIMPLICITY-AUDIT.md)): async_jobs.view() exposes submission_unknown/needs_recovery and has no error field; render_record LOST → interrupted → needs_recovery; Modal docs: deployed apps re-run crashed/preempted inputs indefinitely, timeout per attempt, nonpreemptible CPU-only; our started.json guard turns the re-run into interrupted (moved_after_interruption); ComfyUI execution_error reason dropped (render_failed). Recommendation: remove P3 heartbeat/watchdog (deployed but inert/harmless meanwhile), status set queued/running/succeeded/failed/canceled + {code,message}, Modal timeout ≈5× normal per model, server-side bounded resolution of uncertain starts. Next: owner decision.

Nothing changed in code: you said P3 is not enterprise level; I described what a user would actually see and proposed one automatic, safe retry on a fresh GPU, which needs your OK because it changes the "never re-run" rule.

Detail: today a lost render settles as interrupted (render_record LOST: anything without a complete manifest → interrupted, never re-run) and the studio shows a final error with "Try again as a new render" (UI-BACKEND-MAP). Perceived timeline for a crash ~20 s into a ~45 s render: preview freezes, ~70 s of nothing (crash) or ~5 min (stall), error, user clicks, ~60 s more → ~2.5–6 min plus a click. Proposal: heartbeat 5 s / dead ~20 s; stall threshold from the pool's measured step time (e.g. max(30 s, 10× median step)); on confirmed loss with no manifest: cancel old call, fence with attempt number in started.json, R2 conditional manifest write (If-None-Match, to verify) so only one attempt can save, retry once on a fresh GPU (snapshot ~6 s), progress stage "restarting on a fresh GPU"; second failure → clear error + owner alert (P2). ~1.2 min, no click. Next: owner decision (Waiting on owner).

P3 is built and deployed: a crashed or stuck GPU is now noticed in about 1–5 minutes instead of 35. Its real GPU test waits with the other render tests at the end.

Detail: render_worker.py: Heartbeat (alive.json per pending task every 10 s, done() before the manifest under a lock), Liveness (our clock only; lost after 60 s silence once a beat was seen; never judges old workers), Watchdog (300 s without ComfyUI events). render_pool_app.py: direct/direct_batch start/stop the heartbeat; _render passes beat, StepPreviews touches the watchdog on every websocket event, stalled → POST /interrupt → status failed render_stalled. history_app._deliver: checks alive.json every 10 s, on loss call.cancel() and returns None (outcome lost → render_record from R2 evidence; no spawn/enqueue in _deliver, test-enforced). render_record.cleanup also deletes alive.json (count 6 → 7). Tests: test_dead_worker.py 12 OK; gate 430 + 89, docs 0 errors. Deploy: Oracle files matched HEAD before copy; installed to writer/py and api with original owners/modes; writer + API restarted at 0 open renders/0 jobs; health 200, no errors. `MODAL_IMAGE_BUILDER_VERSION=2025.06 modal deploy render_pool_app.py` (5.8 s, image reused); Modal closeout: only renderlab-render deployed, 0 tasks, 0 containers. Not live-qualified (no GPU run by rule). Next unblocked: P5 live progress events (or E2 web app, which needs owner go-ahead + security review).

P2 alerts are complete: you get an email when a service breaks, jobs get stuck, a GPU render fails, or the API starts failing or gets slow (17/34).

Detail: owner confirmed all 4 test emails arrived. Added traffic_problems() to alerts.py (Caddy JSON access log tail 2 MB, last 600 s, /health excluded, MIN_REQ 20: errors ≥ 5 and ≥ 5% → api:errors; p95 > 2 s → api:slow; unreadable log → api:log). Caddyfile log `mode 0640` (deploy copy matched live md5 before the edit), access.log chmod 0640, renderlab-alerts SupplementaryGroups=caddy; caddy reloaded (active, 0 errors; the "permission denied" line came from `caddy validate` run as ubuntu), API 200. Tests 8 OK; first runs 0 problems on both servers. Still open (optional, owner): password-reset email check after narrowing the Supabase key; delete unused Resend monitor key. Next: P4 waits on Arm capacity; next unblocked item P3 (fast dead-worker detection).

Alerts now email you: both servers passed a live test (a problem email, then an "all clear" email from each). Please check the 4 emails arrived.

Detail: owner saved the alerts key to B:/homelab/renderlab-inference/oracle/resend-alerts.key (format checked, never printed); written with ALERT_FROM "RenderLab alerts <alerts@mail.renderlab.faresuniform.uk>" and ALERT_TO owner into /etc/renderlab/alert.env (root 600) on renderlab-api and renderlab-prompt via stdin. Live test per server: stop renderlab-keepbusy → run renderlab-alerts → "RenderLab: 1 problem" (keep-busy is inactive); start → "RenderLab: all clear"; state.json last_sent updated, 0 send failures, keep-busy active again, timers active. Arrival in the inbox not yet confirmed by owner. Next: owner confirms arrival + reset email after key narrowing; P2 left: latency/error metrics.

Nothing changed on the servers: you are narrowing the Supabase email key in place (renamed "RenderLab Supabase SMTP", send-only, domain mail.renderlab.faresuniform.uk); next is a reset-email check and a new Oracle alerts key.

Detail: owner screenshot: Resend lets access be lowered on an existing key (agent was wrong that it could not), so no Supabase password swap is needed. "Onboarding" (full access) edited to name RenderLab Supabase SMTP, Sending access, domain mail.renderlab.faresuniform.uk; S.A.G.A. keys already gone. Risk: if Supabase's sender address is on another domain, the domain limit would block sign-in emails, hence the reset-email check. Sending domain for alerts: mail.renderlab.faresuniform.uk (ALERT_FROM alerts@ that domain). Next: owner checks reset email + creates the Oracle alerts key file; agent writes alert.env on both servers and runs the live test.

Nothing changed: the Resend key Supabase uses is most likely "Onboarding" (full access, used 2 days ago); the plan is to replace it with a send-only key, check a reset email still arrives, then add a separate Oracle alerts key.

Detail: owner asked which key Supabase uses, to rename/narrow it and make a consistent Oracle key. Evidence: "Onboarding" (Full access) last used 2 days ago = the 2026-12-09 live reset-email test; "S.A.G.A. Supabase SMTP" last used 3 months ago (another project's era). Supabase never shows the SMTP password, so owner confirms in Resend Logs. Resend shows a key's value only once and (as far as known) access cannot be narrowed after creation, so replace instead of edit. Agent must not type keys into Supabase (owner does it). Unused candidates to delete after the swap: RenderLab Modal production monitor (never used), RenderLab Vercel production 2026-11-21 (never used; recreate when the web app is built), S.A.G.A. Setup / S.A.G.A. Supabase SMTP (3 months idle; only if the S.A.G.A. project is retired). Next: owner steps in AUTH-READINESS "Waiting on owner", then agent installs alert.env and runs the live alert test.

Nothing changed: your Resend account already has an unused "RenderLab Modal production monitor" key, but its full value isn't stored anywhere I can reach, so alerts still need the key file.

Detail: owner screenshot of Resend API keys: "RenderLab Modal production monitor" and "RenderLab Vercel production 2026-11-21" (both Sending access, created ~21 days ago, never used), plus older S.A.G.A. and Onboarding keys. No Modal secret holds a monitor key (modal secret list: r2, r2-read, r2-ren…, account…, huggin…, gemini; names only) and no repo/git reference to it; Resend shows only the prefix, never the full key. Options for owner: paste that key into B:/homelab/renderlab-inference/oracle/resend-alerts.key if they saved it, else create a new Sending-access key (and optionally delete the two unused RenderLab keys). Next: unchanged.

Nothing changed: yes, a Resend key already exists, but it is locked inside Supabase's email settings and not saved on the PC, so alerts still need a key file from you.

Detail: owner asked "don't we have one already in use?". The existing Resend key is Supabase Auth's SMTP password (sign-up/recovery emails); Supabase never shows it again and no resend key file exists under B:/homelab (searched by name, nothing read). Options: owner pastes that same key into the key file if they kept a copy, or creates a second send-only key (recommended: revoking one never breaks the other). Restored HANDOFF after a conversation rewind dropped the committed P2 paragraph. Next: unchanged (key file + domain, then live alert test).

Nothing changed: the status dashboard was opened in the app's browser; still waiting on your Resend key for alerts.

Detail: owner asked to start the dev server from .claude/launch.json (status-dashboard). The script reported the watched dashboard already running at http://127.0.0.1:8790 and exited 0; opened it in the built-in browser, content matches status_data (16/34, latest update = P2 alerts line). Next: unchanged (owner Resend key for P2; Arm retry continues).

Alerts are built and running on both servers; they start emailing you once you add one Resend key. Everything is healthy right now (0 problems).

Detail: owner said stick with Oracle and continue; P4 waits on Arm capacity (retry log: AD-1/AD-2 no capacity, AD-3 zone limit, every 5 min), so started P2. Owner chose email via Resend. deploy/oracle/alerts.py + renderlab-alerts.service/.timer (*:0/2) on renderlab-api (role api: units, local API health, prompt server liveness via 10.0.0.208:8080 any non-5xx, attempts via job DSN, render_tasks via queue DSN; CA from *_CA_PEM) and renderlab-prompt (role prompt: units, public API health). State /var/lib/renderlab-alerts/state.json, unchanged while no key so the first email still goes out. Fixed on the way: CA given as PEM (KeyError), job role has no render_tasks grant (InsufficientPrivilege) → queue role. Tests 5 OK. Next: owner saves Resend send-only key to B:/homelab/renderlab-inference/oracle/resend-alerts.key and names the domain; agent writes /etc/renderlab/alert.env (root 600; RESEND_API_KEY, ALERT_FROM alerts@<domain>, ALERT_TO owner) on both servers and runs a live test.

Research only, nothing changed: Northflank's free plan needs a card, allows 2 always-on programs of about half a core each, and says it is not for production, so it stays a backup idea.

Detail: read Northflank pricing tooltip ("A valid payment method is required to help prevent abuse"), billing docs (Developer Sandbox: 2 services, 2 jobs, 1 addon, 1 BYOC; card for all users; not for production) and quotas (free projects: no GPU, one active job run). Details added to WEB-APP-HOSTING.md. Arm retry still running. Next: owner's direction.

Research only, nothing changed: no free all-in-one host beats the Oracle servers; Northflank's free plan is the only always-on backup worth knowing.

Detail: owner asked for other free all-in-one options. Checked Northflank pricing page (Sandbox free: 2 services, 2 jobs, 1 DB, up to $20/mo resources, always on) in the built-in browser; web search for Render (sleeps 15 min), Railway (sleeps), Koyeb (conflicting: no free plan for new users vs free instance with card hold), Cloud Run (scale to zero, 240k vCPU-s), e2-micro (US only), Cloudflare Workers (10 ms CPU). Table in WEB-APP-HOSTING.md. Arm retry still running every 5 min. Next: owner's direction.

Research only, nothing changed: AWS Amplify's free plan could host the web app (like Vercel) but cannot run the API or job writer. The Arm-server retry keeps running.

Detail: owner paused work for research ("tell me about AWS Amplify"). Read the official pricing page in the built-in browser: Basic $0 (25 apps, 5 vCPU-h hosting compute, backend PostgreSQL 1 GB sleeping after 5 min, never bills), Pro $20, Pro Plus $45. Summary table added to WEB-APP-HOSTING.md. Arm retry first scheduled round 18:55 UTC: AD-1/AD-2 no capacity, AD-3 zone limit, exit OK. Next: owner's direction after research.

The Arm-server retry is now running by itself every 5 minutes. London is still sold out; it will create the free server as soon as Oracle has room.

Detail: owner added API key and pasted the config preview (IDs only); fingerprint matched the server key. /etc/renderlab/oci/config written (root 600, key_file /etc/renderlab/oci/key.pem). Dry run OK (Ubuntu 24.04 Minimal aarch64 2026.11.05, A1.Flex 2/12, 3 zones, subnet-20261211-1355). Real rounds: AD-1/AD-2 out of capacity, AD-3 LimitExceeded (no A1 allowance there), then 429 after back-to-back manual runs; arm_retry.py now skips zone-limit and stops the round on 429 (timer *:0/5). Log: /var/lib/renderlab-armretry/log.jsonl on renderlab-prompt. Next: when `created` appears, install the API there (setup scripts), switch the address, re-run the load test from a non-PC generator, then owner deletes the API key and OKs retiring renderlab-api.

The API is now about 30× faster under 100 users (server time 6.3 s → 0.2 s, 0 errors). The Arm-server retry job is ready and starts as soon as you add one Oracle API key.

Detail: profile showed DB trips (11 ms each, 3-4 per read) queued on a 2-connection pool, not CPU (token check 0.2 ms). async_jobs: read_statement() + _job_latest() (status = 1 statement; delete status keeps snapshot), list first page 1 statement; postgres_jobs: read_statement autocommit, POOL_SIZE 6. Tests +2; gate 419 + 75 OK. Deployed to /opt/renderlab/api (+ copies in writer/py; writer not restarted, it does not serve these reads), API restarted, health OK. Load test 2 (18:38 UTC, 2 re-created test accounts, 25 jobs each): server p95 0.22/0.21 s, 0/2,352 errors; end-to-end p95 2.2/2.0 s and R2 thumbnail 5.0 s with 25 timeouts = generator (owner PC) limited. Cleanup verified (1 user, 0 jobs/attempts, R2 object removed, tokens deleted). Arm retry: RSA key made on renderlab-prompt (/etc/renderlab/oci/key.pem, root 600, fingerprint 29:cc:1f:02:5c:61:92:ae:8f:a9:4c:40:f2:f2:61:95), arm_retry.py + renderlab-armretry.timer (*:0/5, ConditionPathExists config) enabled, oci 2.194.0 venv. Next: owner adds API key + pastes config preview; agent writes /etc/renderlab/oci/config, runs --dry-run, then the timer retries. P4 also needs an independent load generator for end-to-end numbers.

Oracle has no free Arm servers left in London right now (all 3 zones tried), so nothing was created; the API stays on the small server for now. You need to choose how we keep trying.

Detail: console create form, shape verified on review page each time (A1.Flex 2/12, Always Free-eligible, Ubuntu 24.04 Minimal aarch64). AD-1 and AD-2 returned "Out of capacity"; AD-3 offered no free shape for the image. Cancelled; instance list confirms no new instance. Options: (1) automatic retry every few minutes with the OCI CLI from an existing server or the PC, which needs an Oracle API key the owner creates (agent must not create credentials); (2) owner/agent retries by hand at quieter times; meanwhile (3) P4 option B, cheaper requests on the current server. Next: owner choice.

You chose to move the API to Oracle's free Arm server; it's waiting for you to sign in to the Oracle Console in the Claude browser pane.

Detail: no OCI CLI/config on the PC, so the console is the only route. Opened https://cloud.oracle.com in the built-in browser; session picker led to the password page (agent must not enter passwords). Plan after sign-in: VM.Standard.A1.Flex in London (try AD-1..3, verify Always Free + shape on review page each time; earlier E5 mistake), Ubuntu 24.04 aarch64, existing VCN/subnet, RenderLab SSH key; then run deploy/oracle setup + api/writer setup, backup + keep-busy units, switch sslip host/Caddy, re-run tools/load_test.py with 2 new disposable accounts (approved for the load test), then retire renderlab-api E2 Micro (owner OK before terminating).

The 100-user test failed on the small Oracle server: pages took about 8 seconds instead of under half a second, because the server only gets a quarter of a CPU. Test accounts and data are deleted; you need to choose the fix (recommended: move the API to Oracle's free Arm server).

Detail: owner OK'd 2 test accounts. Created via admin API + magic-link verify on renderlab-api (no passwords; tokens only in a local scratch file, deleted after). Seeded 25 settled jobs per account via SQL. New tools/load_test.py (+3 tests). Run 18:06 UTC, 100 sessions × 60 s: library p95 7.76 s (server 6.33), status p95 8.00 s (server 6.71), 2/1,152 status 503; thumbnail not measured (helper uploaded with a 3600 s link lifetime > signer max 900; local fix was not copied before the run). vmstat: us ~21%, st ~50%, id ~30%, free ≥ 99 MB, swap 0 = CPU cap, not memory; keep-busy idle at that time. Cleanup verified: Supabase 1 user, 0 jobs, 0 attempts; R2 test object removed; server /tmp clean. P4 options A (Arm A1, Always Free) / B (cheaper requests) / C (lower target) in P4-SCALING.md. Next: owner choice; no GPU used.

A daily check now watches the backups and the keep-busy job until B5 can close on 2026-12-18. The next item (P4 load test) is planned and needs your OK to create 2 throwaway test accounts.

Detail: scheduled task `renderlab-b5-monitor` (desktop app, daily ~10:00 local, saved in Auto mode; runs only while the app is open): runs status_data.safety_check, may restart keep-busy / start a backup once if bad, closes B5 in the checklist on/after 2026-12-18 if both servers have 7 days above 20%, writes a handoff line and commits. P4: old load-test script was never committed and the QA accounts were wiped, so plan written in P4-SCALING.md (2 admin-made test accounts + fake library entries, new tools/load_test.py, 100 sessions reads-only, watch 1 GB server, clean up). Next: owner yes/no on test accounts, then build and run the load test (no GPU).

B4 is done and B5 now shows on the dashboard; B5 completes on 2026-12-18 after 7 days above Oracle's idle line. Renders now come last on the list, as you asked.

Detail: owner "finish B4 and B5 next, we delay renders until everything else is done" (memory no-render-until-ready updated). B4 already complete. B5: oracle-cloud-agent 1.64 with gomon runs on both servers (Oracle reads CPU inside the VM); 2-thread test on prompt: ours 24%, steal 73% = same ceiling as 1 thread, so keep_busy unchanged (margin cannot be raised on E2.1.Micro). New dashboard check tools/status_data.safety_check (SSH, cached 5 min; also in status_data --live): backup last result + age, keep-busy p95 per server; verdict tests tools/test_safety_check.py. Live now: warn, backup 52 min ago, p95 api 22.7% / prompt 23.0%, 0.1 of 7 days. Owner item added: look at Oracle Console CPU graph to see whether steal counts. Order: B5 1 > P4 2 (no render timing) > E2 3 > P2 4 > P3 5 > P5 6 > U1 7 > P6 8 > U2-U10 9-17 > P7 18 (renders). Gate OK (418 + 75). Next: owner's console check; B5 closes 2026-12-18 if p95 stays above 20%; meanwhile start P4 load test (reads only, no GPU).

Both server-safety fixes are live: the job history is copied to R2 every hour (restore tested), and both Oracle servers now run a small scheduled job that keeps them out of Oracle's "idle" state.

Detail: owner approved gap 1 option A and changed gap 2 to prevention. New model-infra/history_backup.py (+7 tests) and deploy/oracle renderlab-backup.service/.timer (hourly, renderlab user, writer.env R2 key, keeps 30 days); first runs 16:51 and 17:02 UTC (history empty since the wipe). Restore test: synthetic 3-file tree backed up, --check same 3/3, restored byte-identical (diff), test copy deleted; one leftover synthetic copy (20261211-1741, from a failed first attempt) inspected and deleted; /tmp cleaned. New deploy/oracle/keep_busy.py (+4 tests in tools/) and renderlab-keepbusy.service on both servers (DynamicUser, Nice 19, CPUWeight 1, PrivateNetwork, 64M): 15 busy minutes per hour, skipped when real work >30%, per-minute CPU log, --report = 7-day p95. Measured: single thread 51% of 2 vCPU with 26% steal; first 52 samples p95 22.7% (48.4% incl steal) = thin margin; Oracle docs do not say if steal counts. Checklist: B4 complete, B5 in progress (needs 7 days), 16/34; order P7 1 > B5 2 > P4 3 > E2 4 > P2 5 > P3 6 > P5 7 > U1 8 > P6 9. Gate: 418 + 71 tests OK. Next: timed single + batch render (P7); check keep-busy report after 7 days (2026-12-18).

I laid out options for the 2 server-safety gaps: hourly history copies to R2, and fast detect-and-rebuild if Oracle takes back an idle server. Waiting for your pick; nothing built.

Detail: docs/architecture/SERVER-SAFETY.md (proposal). Oracle Always Free docs (read 2026-12-11): idle = over 7 days CPU p95 < 20% and network < 20% (memory < 20% only for A1); page does not say stop vs delete, nor that Pay As You Go removes the risk; 5 free volume backups total, scheduled backups not mentioned. Recommended: gap 1 option A (hourly packed history to private R2 backups/, 30 days, tested restore); gap 2 option A (alert in P2 + rebuild runbook from deploy/oracle scripts + backup, target < 1 h). Rejected: PAYG (owner rule: never upgrade Oracle to paid), artificial CPU load. Proposed new milestones B4 (backup) and B5 (server loss recovery) -> 15/34, needs owner OK. Next: owner decides; then the timed single + batch render (P7).

You chose option A: the web app will be a static app on Vercel that talks to the Oracle API. It's recorded; nothing is built yet.

Detail: owner "Option A". Recorded in WEB-APP-HOSTING.md (status decided), AGENTS.md (owner decision line), AUTH-READINESS E2 row, target-system.svg (hosting box now green "chosen"), visual index. Sub-recommendations (React+TS+Vite+Tailwind, api.renderlab.faresuniform.uk, Supabase JS + strict CSP, Vercel previews) are still recommendations, not decisions. Building/deploying needs separate owner go-ahead + security review. Still open from the target discussion: 2 gaps (no copy of job history; Oracle may reclaim idle free servers). Next: settle the 2 gaps or run the timed single + batch render (P7).

Vercel can't fully replace Oracle for free: the job writer and prompt writer need always-on processes with their own disk, which Vercel's free plan doesn't offer. I recommend Vercel for the web app and Oracle for the writers.

Detail: checked Vercel docs (functions/limitations, daemons, limits, cron usage, plans/hobby): Hobby functions max 300 s / 2 GB, no persistent disk (functions or daemons), monthly 4 CPU-hrs + 360 GB-hrs memory, 1M invocations, cron once a day ±59 min; daemons public beta, all plans, billed from the same memory pool per running hour. Verdict per job added to docs/architecture/WEB-APP-HOSTING.md: API possible (render waits ~40-70 s use memory pool), job writer red (rewrite + whole pool), prompt writer red (pool or cold start), daily account pass fits. Hobby commercial-use terms not confirmed from the docs pages read. Next: owner picks the hosting option; then the timed single + batch render (P7).

I compared 3 ways to host the web app and recommend a static app on Vercel that calls the Oracle API directly; nothing is chosen or built yet.

Detail: docs/architecture/WEB-APP-HOSTING.md (proposal). Checked today's setup: site/ on Vercel (maintenance + /auth/confirm, strict CSP), API on Oracle sslip.io with origin fixed to https://renderlab.faresuniform.uk. Options: A static React app on Vercel (recommended), B everything on Oracle (one server = single failure point), C Next.js server on Vercel (extra hop, against direct-path rule). Sub-recommendations for A: React+TS+Vite+Tailwind rebuilt from Stitch designs (no pasted Stitch HTML), API at api.renderlab.faresuniform.uk, Supabase JS with strict CSP, Vercel deploys from main with previews. Building/deploying needs owner approval + security review (AGENTS). Next: owner picks an option; then the timed single + batch render (P7).

We are discussing the finished-system target before testing; I listed 5 open points with a recommendation each. Nothing was changed.

Detail: points raised (agent recommendations, not decisions): (1) web app build/hosting: keep Vercel for the site, API on its own subdomain; owner approval + security review first. (2) Two gaps not on the checklist: job-writer history lives on one Oracle disk with no copy (proposal: nightly copy to R2), and Oracle may reclaim idle Always Free servers (proposal: covered by P2 alerts plus that copy). (3) Server size: measure in P4 before deciding on the Arm upgrade (API server now: 339 MB of 952 MB used, load 0.02, disk 10%). (4) Own API address: decide with the web app. (5) Order: P7 test, then P4, then the web app. Next: owner picks which points to settle; then the timed single + batch render (P7).

I drew what the finished system should be: today's live parts in green, what's left to build in orange, and your open decisions in grey. Nothing was changed.

Detail: new docs/visuals/target-system.svg (proposal, indexed in docs/visuals/README.md, linked from DEV-STACK.md), built only from the checklist and owner decisions. To build: web app (E2, U1-U10), push progress (P5), 100-user targets on Oracle (P4), alerts (P2), lost-GPU detection (P3). Owner decisions: frontend build/hosting (needs owner approval + security review), Arm server upgrade and own API address (only if needed), DB backups (paid plan, P6), opening sign-ups (when finished). Next: owner reviews; then the timed single + batch render (P7).

I listed everything RenderLab uses today on one page (servers, cloud services, versions) and found 4 small leftovers; nothing was changed or tested yet.

Detail: new docs/architecture/DEV-STACK.md, checked live: both Oracle servers (Ubuntu 24.04.5, Caddy 2.11.9, Python 3.12.3, pip versions), Modal (1 app, volumes), Supabase Postgres 17.6, repo pins and CI. Owner reported both "Your move" items done: account verified (1 confirmed user, created today); Supabase redirect removal is owner-reported (not readable via SQL). Both owner bullets removed. Leftovers flagged, not fixed: health placeholder unit/files, typer/click pins tied to Modal 1.4.2, huggingface-hub on Oracle, empty inference-state volume. Next: owner reviews the stack page; then the timed single + batch render (P7).

The to-do list now matches the new one setup: P7 (one test render) is first, then P4 re-measures speed on the Oracle servers; old QA and Modal wording is gone.

Detail: re-evaluated AUTH-READINESS against live state. Current-state table rewritten (Oracle + Modal GPU only, 0 accounts, data empty, real render not yet seen). Order now P7 1 > P4 2 > E2 3 > P2 4 > P3 5 > P5 7 > U1 8 > P6 9 (U2+ unchanged). P4 row shortened: built parts + left = re-measure on Oracle (100-user load test, press-Generate timing; old numbers were against Modal entry points). P7 row shortened to done/left. B2/B3 note the API now runs on Oracle; E1 "Complete (QA)" -> Complete; P2/P3 wording for Oracle services and the direct path. Paused Stitch row: limit has reset, resumes after the P7 render check. Added owner item: remove old test redirect localhost:8770 in Supabase URL config. Fixed duplicates (checkpoint.py had been applied twice because commit.sh also runs it). No milestone changed state (15/32). Next: owner adds an account, then timed single + batch render.

No change: you chose to add your account later, so the timed test render waits. It now shows as "Your move" on the dashboard.

Detail: owner answered "Later" to adding an account. Added a "Waiting on owner" bullet to AUTH-READINESS so the dashboard shows it. No code, server or cloud changes. Next: when the owner says the account exists, run one single + one batch render from it, timed press-Generate to image, then close P7.

RenderLab is now one setup: every render uses the GPU pools, the QA/test/old-path parts are gone, and all test data and accounts are wiped. Next: add your account in the Supabase dashboard, then we time one render and one batch.

Detail: owner "do steps 1-8" of docs/architecture/ONE-SETUP-CLEANUP.md (results table there). Code: RoutingTransport sends every app_run to render_wait; history_app Oracle-only (no legacy GPU URL, NO_DIRECT_GPU); auth_api.build_runtime production/Oracle-only (refuses QA users, deletion job lists, non-production modes); db_ca.py split out; oracle_api.py self-contained; writer isolation switch removed; modal_app.py = GPU image + model tools (+ object_info/validate_workflows run on demand). 56 files git-mv'd to archive/; model-infra/qualification -> model-infra/contracts; bridge -> tools/fibo_studio_bridge.py (any signed-in account, fresh journal; old one kept as studio-bridge.json.before-wipe-2026-12-11). Dashboard: Modal check expects only renderlab-render with 0 idle containers; QA relay check replaced by Oracle API health. Gate: 411+9+34+5+11+8 tests OK, 8 creative apps valid, docs 0 errors. Oracle: both module folders replaced with the current set (API has full set, imports verified), units updated, health 200, backlog 0, account worker --check OK. Modal: renderlab-inference stopped; deleted 9 secrets + volumes history-state, lab; kept r2-render, huggingface, r2, r2-read, gemini, account-worker (source for tools/oracle_push_secrets.py); inference-state emptied (kept: old-path reads still name it). Live: 1 deployed app, 0 containers. Data wiped (Supabase jobs/attempts/render_tasks/runs/derivatives, auth.users 3 -> 0 cascading account rows; Oracle history+calls+isolated copy; R2 52 objects; inference-state). Config kept: 3 render pools, budget, schema versions. Not verified: a real render (no account exists). Next: owner creates an account, then one single + one batch render from the owner's account, timed press-Generate to image.

I wrote an 8-step plan to turn RenderLab into one single production setup (no QA, canary or old path); step 1 fixes the broken renders. Nothing is changed yet.

Detail: owner direction 2026-12-11: no prod/QA/dev/test split, no old/new path, only owner + agent, all data disposable (memory one-environment). Plan: docs/architecture/ONE-SETUP-CLEANUP.md. Verified: all 8 creative apps resolve to fibo-2 / kandinsky-imagesr-2 / birefnet, all with render pools; render_wait direct path already handles batches (one GPU, measured 54.5 s). Live split points: auth_api.py RENDER_QUEUE_OWNERS/RoutingTransport + qualification users; history_app _legacy_gpu_url; production_host render_rollout; auth_host QA host; renderlab-api.service owner list; 43 qualification scripts. Next: owner OK for step 1 (code + tests + Oracle restart), then one real single render and one batch.

Problem found: since the switch, only the QA account's single renders can work; the other 2 accounts and all batches would fail until fixed.

Detail: found while explaining the two remaining Modal apps (read-only). auth_api routes only RENDERLAB_RENDER_QUEUE_OWNERS (QA 548102c5 only) single app runs to render_wait -> renderlab-render. All other app runs and batches go through history_action -> legacy GPU (renderlab-inference Inference.serve), which the Oracle writer has disabled (RENDERLAB_LEGACY_GPU_URL default legacy-gpu-disabled.invalid; MODAL_KEY/SECRET placeholders). auth.users = 3 (1 QA). No user render attempted since switch (unverified either way). Fix options for owner: (a) give the Oracle writer the real legacy GPU URL + Modal proxy token, restoring pre-switch behaviour; (b) list all accounts for the direct path (single runs only; batches still need (a)). Recorded as red gap in CPU-HOST-MOVE.md. Nothing changed.

Modal cleanup steps 1 and 2 are done: the old QA login app is stopped and the old test folders are deleted.

Detail: owner "Yes, do 1 and 2". modal app stop renderlab-auth-qualification -> stopped, 0 tasks (reversible: redeploy auth_host.py). renderlab-lab: listed first (exactly 7 dirs, all qualification-<32 hex>), deleted each with modal volume rm -r; volume now empty (volume kept: modal_app.py names it). Live Modal apps now 2: renderlab-render, renderlab-inference. Steps 3-4 (rollback-only secrets, leftovers) wait ~2 calm weeks on Oracle and need a new owner OK.

Nothing changed on Modal: I wrote a 4-step cleanup plan for you to approve step by step.

Detail: plan in docs/architecture/CPU-HOST-MOVE.md#modal-cleanup-plan-proposal-2026-12-11-nothing-done. Mapped Secret/Volume.from_name to source: live renderlab-inference still names renderlab-lab and renderlab-history-state volumes (so empty lab folders, do not delete volumes); inference-state holds claims read by the Oracle API (keep). Steps: 1 stop renderlab-auth-qualification (reversible, now); 2 empty 7 lab qualification folders (permanent, now); 3 delete 10 rollback-only secrets (after ~2 calm weeks); 4 drop rollback leftovers with a redeploy (builder 2025.06 rebuild). No deletion done; each step needs owner OK.

Nothing changed: I only looked through the Modal workspace (read-only) and summarized it for you.

Detail: Modal audit (owner request), environment main only. Apps live 3: renderlab-render (GPU render pools), renderlab-inference (model files tools, legacy GPU path, rollback prompt writer; warm count 0), renderlab-auth-qualification (old QA auth host; likely depends on the stopped Modal writer). Stopped 10: renderlab-history, renderlab-api, renderlab-account-worker (rollback-ready), 7x renderlab-oracle-key-handoff (one-off key transfers). 0 containers running. Volumes 4: renderlab-models (model weights), renderlab-inference-state (inputs/outputs/claims), renderlab-history-state (pre-switch history copy, now stale), renderlab-lab (old qualification scratch). 15 secrets (names only listed). No dicts/queues. Cleanup candidates (owner decision, none done): renderlab-auth-qualification, renderlab-lab, Modal-only secrets after the rollback window.

The unused prompt writer on Modal is no longer kept warm, so Modal now has no containers running while idle.

Detail: owner "Yes, stop it". Redeploy of renderlab-inference refused (client needs image builder 2025.06 = full image rebuild incl. GPU), so used Function.update_autoscaler(min_containers=0) on the live prepare_workflow instead; model-infra/modal_app.py now says min_containers=0 so the next deploy matches (comment: set 1 again for a Modal-writer rollback). modal container list: 0 active. Apps deployed: renderlab-render, renderlab-inference, renderlab-auth-qualification (all 0 tasks); history/api/account-worker stopped. Next: watch first real render through Oracle and the 02:40 UTC account pass.

The account worker (exports and deletions) now runs on Oracle too, once a day at 02:40 UTC; its Modal copy is stopped. Its first real run is tonight.

Detail: owner "Yes, move it". New model-infra/oracle_account_worker.py (same AccountWorker, history via WriterClient on the writer socket) + deploy/oracle/renderlab-account.{service,timer} (oneshot, sandboxed, Requires writer). Keys: tools/oracle_push_secrets.py --file account.env (new option; adds a9_worker_credential DSN + Modal-saved RENDERLAB_SUPABASE_SECRET_KEY) -> /etc/renderlab/account.env 7 keys root:renderlab 0640. --check: secret_key_format true, db_login_as_worker true, expired_export_files 0, writer_reachable true. Export links: auth_api RENDERLAB_EXPORT_SIGNING=local presigns with the API's read-only R2 key (test_export_link +1 test); API restarted, health 200. Timer next 2026-12-12 02:40 UTC. modal app stop renderlab-account-worker -> stopped 0 tasks. Modal now: renderlab-render, renderlab-inference, renderlab-auth-qualification deployed; history/api/account-worker stopped. check_regressions all OK. Not seen yet: a real pass / real export link. Next: stop prepare_workflow warm container (Modal credits), watch first real render.

RenderLab now runs its API, job writer and prompt writer on the free Oracle servers; Modal only renders. The old Modal job writer and API are stopped (rollback ready), and the first real render through Oracle has not happened yet.

Detail: P7 H7 (owner "Yes, switch (H7)"). Pre-check: no render tasks or job receipts in flight. modal app stop renderlab-history + renderlab-api (--yes) at 16:25:52; fresh history copy (124/214/210/28/4); Oracle writer un-isolated (queue + schedules on), API with RENDERLAB_RENDER_QUEUE_OWNERS=QA; live 16:27:51. library_reconcile 214 runs = 214 index rows (5c stub row gone). Catalog 8 apps; QA runs 2. Fibo Studio bridge repointed to Oracle API (catalog revision read via API at sign-in), running on 7875. Memory ~484 MB used. check_regressions all OK. Modal now: renderlab-render, renderlab-inference, renderlab-account-worker, renderlab-auth-qualification deployed; renderlab-history, renderlab-api stopped. Old isolated copy kept at /var/lib/renderlab/history-isolated-5c. Gaps: account worker still calls Modal history_action (stopped) -> export/deletion blocked until moved; prepare_workflow min_containers=1 still costs credits. Rollback steps in CPU-HOST-MOVE.md#h7-switch---2026-12-11. Next: watch first real render (journalctl -u renderlab-writer), move account worker to Oracle.

You chose to skip the real render test (H6), so that is recorded and nothing was rendered. The next step is the switch (H7), which needs your approval; the first real render through Oracle would happen then.

Detail: owner 2026-12-11 "no skip render tests" in reply to the H6 QA-render OK request. CPU-HOST-MOVE.md: H6 row skipped, new section listing what is verified without GPU, what is not (render queue path on Oracle, press-Generate -> image time) and the H7 prerequisites (write freeze + fresh copy, un-isolate Oracle writer and stop Modal dispatcher together, repoint site + account worker, Modal CPU apps stopped-ready for rollback). Memory no-render-until-ready updated. No code or server change this turn.

The Oracle setup passed your signed-in test (6 of 6), and the app list is now about twice as fast as on Modal; all of step H5 is done. The next step (H6) is the first real render on Oracle, which needs your OK because it uses Modal GPU credits.

Detail: P7 5c signed-in QA read check through the Oracle API with the local writer: session, job list (same 3 jobs), catalog revision identical vs Modal. Warm ms Oracle vs Modal: session ~513 vs ~625, jobs ~545 vs ~750, catalog ~594 vs ~1166. Report B:/homelab/renderlab-inference/p4-qualification/p7-5c-read-check.json. Check page stopped. Writer still isolated (no render queue, schedules off). Next: H6 QA canary = one real render through Oracle (needs un-isolating for the QA owner only or a fresh-copy switch rehearsal; owner OK for GPU credits per the no-render-until-ready rule), then H7 switch with write freeze + fresh history copy.

The job writer now also runs on the free Oracle server, kept separate from the live one, and gives the same answers as Modal; one QA sign-in from you is needed to check it through the API.

Detail: P7 5c. New model-infra/oracle_host.py (local stand-ins for Modal app/volume/calls, spawn results on disk, lost-not-rerun after restart, schedules table, WriterClient over Unix socket) + test_oracle_host.py; history_app.py Oracle mode (RENDERLAB_HOST=oracle: LocalApp/LocalVolume, image built only on Modal, _prep_url/_legacy_gpu_url); auth_api.py RENDERLAB_WRITER=local; async_jobs local receipts; job_progress local history reads. check_regressions all OK (426+). Deploy: renderlab-writer.service (isolated: queue login removed, schedules off), writer_setup.sh (Node 22.12.0 sha256-checked, npm ci), /opt/renderlab/writer/apps/creative layout; prompt server now private HTTPS via Caddy tls internal on 10.0.0.208:8080 (prep on 127.0.0.1:8081, CA at /etc/renderlab/prep-ca.crt, NODE_EXTRA_CA_CERTS). History snapshot copied read-only from Modal (3.2 MB, 27 s). writer_check.py: catalog revision same, QA list same (2), get identical; stub remove-background run -> lost in 6.0 s at GPU boundary (".invalid"), same key not re-run; QA stub left a lost row in shared library index + R2 input (disposable). Memory ~410 MB used. Oracle API now uses the local writer. Pending: owner QA sign-in at http://127.0.0.1:8775 (report p7-5c-read-check.json). Next: H6 QA canary, H7 switch with write freeze + fresh copy (owner approval).

The Oracle API passed the signed-in test (6 of 6) and answers a bit faster than Modal; nothing is waiting on you. Next is 5c, moving the job writer.

Detail: P7 5b signed-in QA read check (owner sign-in, no render/submit/delete): session, job list (same 3 jobs) and app catalog revision identical on Oracle and Modal. Warm ms Oracle vs Modal: session ~520 vs ~620, jobs ~540 vs ~730, catalog ~845 vs ~1175; first Oracle catalog call 4770 ms (first Modal SDK connection after start). Report: B:/homelab/renderlab-inference/p4-qualification/p7-5b-read-check.json. Owner note 2026-12-11: no real user data, all disposable test data (lowers 5c state-copy risk). Next: 5c job writer + state copy on renderlab-api, render still stubbed.

The API now also runs on the free Oracle server behind HTTPS; the live site still uses Modal. One step waits on you: sign in as the QA account on the check page (read only, no render).

Detail: P7 5b. model-infra/oracle_api.py (reuses production_host fixed rules + config validation, CA in RuntimeDirectory), deploy/oracle/{renderlab-api.service,api_setup.sh}; uvicorn 127.0.0.1:8000 behind Caddy, health placeholder disabled, 84 MB RSS, ~497 MB free. External checks: /health ok; session/jobs without or with bad token 401; CORS preflight production origin 200, other origin 403; Server header hidden. History calls still go to Modal renderlab-history with the Oracle Modal token. Pending: owner QA sign-in at http://127.0.0.1:8775 (model-infra/qualification/oracle_read_check.py: session, job list, app catalog on Oracle vs Modal, 3 timed calls each, no submit/render/delete; report B:/homelab/renderlab-inference/p4-qualification/p7-5b-read-check.json). Next: read the report, then 5c (job writer + state copy, owner OK first).

The prompt writer now runs kept loaded on the free Oracle server and the prompt step dropped from about 10.5 s to 1.7–5 s in tests (the rest is Gemini itself). Real users still use the old path until the switch.

Detail: P7 5a. Code: vgl_worker.py `--serve` kept-loaded mode (gateway patch once per process, shared sanitized errors), preparation.py `_KeptWorker` pool behind `RENDERLAB_VGL_KEPT` (off on Modal), preparation_contract.py processor cache (path+mtime) + `warm_processors()`, preparation_api.py warm hook behind `RENDERLAB_PREP_WARM=1`. check_regressions passed. Deploy: deploy/oracle/{prep_setup.sh,renderlab-prep.service,prep_check.py}; renderlab-prompt venv + bria-vgl 0.10.2, litellm 1.112.0, openai 3.62.2 (pip check clean); service on 10.0.0.208:8080 replaces the health placeholder. New Oracle-only RENDERLAB_INFERENCE_TOKEN (DPAPI auth-runtime/oracle-internal-token.dpapi) added via `oracle_push_secrets.py --add`. Test from renderlab-api (4 P0 prompts ×2): round 2 wall 2.11/3.57/4.98/1.67 s ≈ Gemini time; 401 without token; RAM 45+278 MB, 434 MB free. No GPU used. Next: 5b API on renderlab-api (render stubbed).

Noted your rule: tests skip the real GPU render until everything else works. I also planned the move in 3 steps, safest first: prompt writer, then the API, then the job writer (that last one copies saved data, so I'll ask you first). Nothing moved yet.

Detail: owner direction 2026-12-11 recorded in CPU-HOST-MOVE.md "Test rule" + memory no-render-until-ready. H5 design: history_app.py depends on Modal Volume renderlab-history-state (group commits), renderlab-inference-state (claims/receipts, also read by legacy GPU Inference), single-container history_action, Modal crons, Node child renderlab.ts calling RENDERLAB_PREP_URL/GPU URL; auth_api.py calls history via Modal SDK; account worker calls history_action. Phases 5a prompt writer (no GPU), 5b API (render stubbed), 5c writer + state copy with write freeze (owner OK). Next: 5a install fibo-2 prep deps (bria-vgl 0.10.2, litellm 1.112.0, openai 3.62.2) on renderlab-prompt, kept-loaded service, measure RAM + prompt time.

All service keys are now on the two free servers, locked so only the RenderLab services can read them, and your key file is deleted. Nothing real runs there yet; next I move the services across (H5), still without touching live users.

Detail: P7 H4 done. `tools/oracle_push_secrets.py --push --delete-owner-file`: 20/20 values OK (11 DPAPI/local, 7 from Modal via ephemeral handoff, 2 owner Modal token); installed api.env (11), writer.env (12), prompt.env (1) as root:renderlab 0640, SHA-256 verified; owner file shredded; `modal app list`: 0 handoff apps. Server check: key names only listed; ubuntu cannot read without sudo; new Modal token resolves `renderlab-history/history_inspect` as user renderlab. Next: H5 (API + writer + prompt writer on Oracle; history_app uses Modal Volumes `renderlab-history-state`/`renderlab-inference-state` and node 22 media tools, so H5 needs a design pass first), then H6 QA canary.

Your move is now just one Modal token: the old storage and Gemini keys saved in Modal are reused automatically, so 18 of 20 values are ready. Nothing copied to the servers yet.

Detail: tools/oracle_push_secrets.py gained a Modal step (ephemeral `renderlab-oracle-key-handoff` function with renderlab-r2, renderlab-r2-read, renderlab-gemini attached; returns values to process memory only; MODAL_IMAGE_BUILDER_VERSION=2025.06 needed by client 1.7.0). Check run: 7 keys from Modal OK (Gemini format rule relaxed: key style is not AIza), 11 local OK, conflict check owner-vs-Modal in place. Owner file trimmed to MODAL_TOKEN_ID/SECRET. Modal app list after run: no handoff app left. Next: owner pastes token → `--push --delete-owner-file` → H5.

Answered: the old R2 and Gemini keys saved in Modal can be reused. A one-off Modal job can hand them straight to the copy script without anyone seeing them; only a new Modal token would still be needed from you (waiting on your OK; no change yet).

Detail: `modal secret list` shows renderlab-r2, renderlab-r2-read, renderlab-gemini (+ renderlab-r2-render) in env main. Modal never displays values, but a function with the secret attached can read them at runtime and return them over Modal's encrypted channel to tools/oracle_push_secrets.py (memory only, never printed). Trade-off: same keys on Modal and Oracle (revoking one cuts both). No Modal SDK token exists in Modal secrets (history-edge holds proxy-auth MODAL_KEY/SECRET, not an SDK token), so a new `renderlab-oracle` token (≈1 min) is still needed.

Clarified: you don't need any keys memorized; each one is freshly created on its website and copied from the screen. I offered to open each page and click through it with you (no change yet).

Your move: a key file is ready on this PC for you to fill with 8 new keys (steps are inside it); I then copy them to the servers without showing them and delete the file.

Detail: owner chose "local file, you copy" for P7 H4. Template `B:/homelab/renderlab-inference/oracle/secrets/owner-keys.env` (folder ACL: this Windows user only). New `tools/oracle_push_secrets.py`: DB logins/CA/publishable key from DPAPI files in auth-runtime (decrypted in memory, never printed), owner keys from the file; per-service env files (api.env, writer.env, prompt.env) installed root:renderlab 0640 with SHA-256 verification; owner file shredded after verified push. Check-only run: 11 automatic OK, 9 owner keys missing except prefilled bucket name. Next: owner fills file → `--push --delete-owner-file` → H5.

The two free servers are locked down and set up: only secure web traffic and key-only login get in, and a test page answers over HTTPS. Nothing real runs on them yet; next we agree how the service keys get there.

Detail: P7 H2+H3 done. deploy/oracle/{harden.sh,setup.sh,Caddyfile,health.py,renderlab-health.service}. Oracle security list: +TCP 443 from 0.0.0.0/0, +TCP 8080 from 10.0.0.244/32. Host iptables (persisted): api +443, prompt +8080 from 10.0.0.244 only. sshd drop-in 00-renderlab.conf (no root, no X11/agent fwd, MaxAuthTries 3, AllowUsers ubuntu); rpcbind masked; journald 200M cap; unattended upgrades on (no auto reboot). Venv /opt/renderlab/venv (Python 3.12.3, requirements-auth pins, pip check clean), user `renderlab`, systemd sandboxed health service; Caddy 79-72-92-247.sslip.io TLS-ALPN only, Let's Encrypt cert obtained. First Caddy start failed (log file created as root by `caddy validate`), fixed + script updated. External port scan, root SSH refusal, api→prompt private health and reboot recovery (41 s) verified. Open: idle-reclaim risk before day 7 (2026-12-18) if no traffic; H4 secrets method needs owner.

Two free Oracle servers are up and I can log in to both; nothing has moved onto them yet. Next I do the security review, then set them up.

Detail: owner chose AMD Micros. Created `renderlab-api` and `renderlab-prompt`, both VM.Standard.E2.1.Micro "Always Free-eligible" (checked on review page; instance metadata confirms shape + UK-LONDON-1-AD-1), Ubuntu 24.04.5 Minimal, 45 GB disk, existing VCN/subnet, public IPv4, our ed25519 key. Added 2 GB /swapfile (fstab) on each: ~612–735 MB RAM available idle. Micro quota now 2/2. Oracle's cost panel lists boot volume at list price (€1.85/mo) without free allowance; 2×47 GB is within the 200 GB Always Free storage. Next: P7 H2 security review (ports 443 + SSH key only, firewall, updates, secrets storage), then H3 setup; measure prompt writer memory on the Micro before any cutover. (Previous commit ef74880 accidentally duplicated the "Answered" paragraph below; removed here.)

Answered: yes, Oracle's small always-free AMD servers are available now; I suggest starting on two of them and moving to the bigger Arm server when London has room (waiting on your OK; no change yet).

Detail: Always Free now = up to 2× VM.Standard.E2.1.Micro (AMD, 1/8 OCPU burstable to 1, 1 GB RAM, 0.48 Gbps), London AD-1 only (console warning). Proposed: micro 1 = API + job writer, micro 2 = prompt writer (litellm + Bria SDK kept loaded; memory fit unmeasured, add swap). Same Ubuntu 24.04; later move to A1 Arm (2 OCPU / 12 GB) when capacity frees. Google e2-micro free tier is US-only (far from the Ireland database), not better.

The mistaken paid server is deleted, with its disk; nothing paid is left in the Oracle account. Next you choose how we get the free Arm server.

Detail: owner OK'd termination. `renderlab-cpu` (VM.Standard.E5.Flex, AD-3) terminated with "permanently delete the attached boot volume"; instance list shows Terminated, boot volume `renderlab-cpu (Boot Volume)` Terminated (checked ~12:10 UTC). Remaining: VCN `vcn-20261211-1355` + public subnet (free networking, reused for the A1 server). Trial credit used: ~8 min of 1 OCPU E5 (not card). Next: owner picks A1 approach (retry / auto-retry script with owner-created API key / Pay As You Go).

I made a mistake creating the Oracle server: London had no free Arm servers, and the one I created is a paid type (AMD E5), now stopped; it used trial credit only. Your OK is needed to delete it.

Detail: owner signed in (Free Trial, home region UK South London) and asked the agent to finish setup. Created VCN `vcn-20261211-1355` + public subnet. VM.Standard.A1.Flex (2 OCPU / 12 GB, Ubuntu 24.04) failed "Out of capacity" in AD-1 and AD-2. Switching to AD-3 silently reset the shape to VM.Standard.E5.Flex (1 OCPU / 12 GB, not Always Free); the agent did not re-check the shape on the review page and created it (`renderlab-cpu`, ocid ...gte3h33n74dia, launched 11:57 UTC, ephemeral public IP 132.145.33.36). SSH with the RenderLab key works (Ubuntu 24.04.5, x86_64, AMD EPYC 9J14); E5 found via metadata, stopped via console ~12:05 UTC (trial credit, not card; boot volume within free 200 GB). Nothing installed. Next: owner OK to terminate it (permanent, server is empty); then get A1 capacity (retry later / other zone times), never a non-free shape. Lesson: verify shape on the review page after any change.

Answered your question: Oracle needs a card to verify you even for the free tier, but it isn't charged unless you upgrade (no change on our side).

Detail: card verification is required for Oracle Free Tier sign-up (temporary small hold, reversed; prepaid/virtual cards often refused). Stay on Free Tier, never upgrade. If no usable card: fall back to a no-card host (owner decision). P7 H1 still open.

You've started the Oracle sign-up; I explained the first form (no change on our side).

Detail: owner on Oracle sign-up "Account Information" (billing country, name, email). Guidance given: billing country = owner's real billing country (home region is picked later, London); own name/email; agent does not enter personal data, card or password. P7 H1 still open.

Oracle is picked and the move plan is ready; next you create the free Oracle account and one server (steps in the reply), then I take over.

Detail (2026-12-11): new milestone P7 ([CPU-HOST-MOVE.md](docs/architecture/CPU-HOST-MOVE.md), [visual](docs/visuals/cpu-host-move.svg)), checklist 15/32. Home region recommended UK South (London): database is Supabase eu-west-1 (Ireland, checked). SSH key made on WANDA at `B:/homelab/renderlab-inference/oracle/renderlab-oracle` (no passphrase, outside Git; first attempt got a PowerShell-quoted passphrase, deleted unused and recreated, verified). Public key only goes to the owner. Nothing moved; Modal unchanged. Next: owner H1 (account + A1 Ubuntu 24.04 server with the public key, send IP); then H2 security review.

New direction recorded: all CPU work moves off Modal to a free always-on host, and Modal only renders; waiting on you to pick the host (no code change yet).

Detail (2026-12-11): owner direction added to AGENTS.md (supersedes Modal-only for CPU work). Moves: API (`auth_api`/`production_host`), job writer/queue/delivery (`history_app` incl. `render_wait`/`_deliver`), prompt writing (`prepare_workflow`, Bria SDK + Gemini, kept loaded, which also delivers P1). Stays on Modal: `Render` (A10G, GPU snapshot), spawned by the Modal client with a token. Unchanged: Supabase, R2, ownership, no-replay. Options checked 2026-12-11 (secondary sources, to confirm on provider pages): Oracle Always Free Arm VM now 2 OCPU / 12 GB, always on, idle reclamation after 7 days of <20 % use, home region only, needs account with card; Koyeb free reportedly no sleep (small instance); Northflank Sandbox reportedly always on, "not for production"; Render/Railway free sleep. Next: owner picks host and creates the account; then security/contract review, migration plan, canary on QA.

You confirmed the Studio test page works; the slow part is prompt writing, and the fix (P1: keep the prompt writer loaded, about 6 s faster) is ready to build when you say go (no code change this turn).

Detail (2026-12-11): owner tested `fibo_studio_bridge.py` (signed-in renders work) and reports VGL writing is too slow. P0 evidence ([PROMPT-MODEL-PLAN.md](docs/architecture/PROMPT-MODEL-PLAN.md)): prompt step 10.1–10.9 s = Gemini 3.8–4.3 s + new Python process start-up 6.2–7.3 s on every request. Next: owner OK for P1 (long-lived Bria SDK worker in `prepare_workflow`, same model/prompts/output).

Your own Fibo 2.0 Studio page now runs on RenderLab's cloud for testing at http://127.0.0.1:7875: sign in as the QA account (panel, bottom right) and use Text to Image as usual.

Detail (2026-12-11): `model-infra/qualification/fibo_studio_bridge.py` serves `B:/ComfyUI/Fibo-2.0-Local/upstream/studio.html` unchanged (read at start, not copied into the repo) and answers its `/local/*` calls from the RenderLab API: Text to Image prompt/VGL, 1–4 images, size, seed/random, steps, negative prompt; each finished image appears on its own (Studio `images` list + `batch_image`), and step previews are replayed over the Studio's own preview socket (progress events + JPEG frames, its blur-to-sharp). Not wired: Edit, inspiration image, cancel, history, upscale, background removal (clear message). Token held in memory only; local only (127.0.0.1, Host/Origin checked); every submission journaled to `B:/homelab/renderlab-inference/p4-qualification/studio-bridge.json` for clean-up via app_delete. Checked: page loads, no console errors, Text to Image ready, unsigned Generate refused. Not yet checked: a real signed-in render through the bridge. The basic test page (8774) was stopped. Server runs in this session's background. Next: owner tests; then P1.

A local test page is running at http://127.0.0.1:8774: sign in as the QA account, press Generate and watch step previews and final images arrive with timings.

Detail (2026-12-11): `model-infra/qualification/p4_test_page.py` (local only, Host-checked, token forwarded not stored; create-image app, 1–4 images, polls the real API every 0.5 s; every submission journaled to `B:/homelab/renderlab-inference/p4-qualification/test-page.json` for clean-up via app_delete). Server running in the background of this session; stops when the session ends. Owner runs go into the QA account's history; not deleted automatically. Next: owner tests; then P1.

All three fixes are live for the test account: a batch now runs on one GPU, each image arrives on its own as soon as it's done, and a blurry-to-sharp step preview shows from 29 s. Images arrive at 40, 55 and 69 s.

Detail (2026-12-11, stage 3): migration `render_batch_one_gpu_step_previews` (`gpu_group`, `progress_step`, `progress_total`; API read grant on the 2 progress columns). `RenderQueue.admit_direct(group=...)` + `_occupying` count a group as one slot; `set_progress`. `Render.direct_batch` + `StepPreviews` (ComfyUI websocket, `--preview-method latent2rgb`, `preview.jpg` + `progress.json`, stopped before the manifest is written); history `_deliver` per image from R2 manifests; cleanup deletes the preview files; API `previews` entries `final: false, step, total`. Deployed render, history, API. Live QA `step-1.json` (cold snapshot rebuild, 80 s) and `step-batch-1.json` (steps from 29.1 s; finals 39.9/54.6/69.0 s; done 74.3 s), checksums OK, repeat-safe, deleted; 4 tasks settled succeeded, grouped, last step 4. Closeout: no ephemeral apps, nothing stopped. Not covered: warm single-image time, a person viewing the preview frames, offline test of `_deliver`. Next: owner OK for P1 (prompt worker kept loaded, ~6 s).

No changes: I confirmed that today a batch of 3 reaches the user all together at ~55 s, with no in-progress images. Next action is still your OK for P1.

Owner direction: only the time from pressing Generate to seeing the image counts. Today that is ~40 s for a batch of 3 (once a screen shows previews); the levers are ranked by seconds removed from that path.

Detail (2026-12-11): no code or cloud change. Ranked levers: P1 keep prompt worker loaded (~6 s), split the unexplained 2–6 s in `/prepare`, overlap the writer's save with prompt writing (~3–6 s, keeps "GPU never starts for an unsaved run"), faster render GPU test (unmeasured), and a screen that shows `previews` (without it the user waits for job done, ~55 s). Saved as memory `perceived-time-only`. Next action: owner OK to build P1.

Measured: Gemini itself takes only ~4 s; 6–7 s of the ~10.5 s prompt step is our own worker starting up for every request. Keeping it loaded should save ~6 s with no quality change.

Detail (2026-12-11, P0): `model-infra/qualification/measure_prompt_step.py` in ephemeral `renderlab-prompt-measure` (CPU, same SDK pins + Gemini secret, no render): production `write_vgl` 10.1–10.9 s; SDK Gemini time 3.8–4.3 s; new process importing litellm + bria-vgl 6.2–7.3 s. In-process token counts not captured (parameter check). First attempt crash-looped ~50 min at start-up without running (import guard bug), stopped; closeout: both measuring apps stopped, no ephemeral apps running, nothing else touched. P2 (own prompt GPU) now unlikely to beat ~4 s. Next action: owner OK to build P1 (long-lived Bria SDK worker in the preparation service). [P0 results](docs/architecture/PROMPT-MODEL-PLAN.md#p0-results---2026-12-11).

No changes: I explained how ComfyUI's repeat cache works and why it rarely speeds up real use. Prompt model plan P0–P2 is still waiting for your approval.

Detail (2026-12-11): answer only. ComfyUI caches node outputs in one container's memory (seen live: `direct-3`, 0.12 s); lost on scale-down, not shared between GPUs; misses whenever the Gemini prompt or seed differs. Possible follow-up: cache the written prompt (VGL) per owner for exact repeats. Next action: owner decides on P0–P2.

No changes: I explained the render steps and which ones could move into ComfyUI or the browser. Prompt model plan P0–P2 is still waiting for your approval.

Detail (2026-12-11): answer only, no code, Modal or database change. Options discussed: prompt model inside the render container on a larger GPU (fits [PROMPT-MODEL-PLAN.md](docs/architecture/PROMPT-MODEL-PLAN.md) P2 as a variant); preview/thumbnail files made by the render worker; browser-side upload resizing, instant form checks (server still re-checks) and a push connection instead of polling. Trusted steps (identity, ownership, checksum verification, archive, history) stay on the server; in-browser prompt models conflict with the no-local-inference rule. Next action: owner decides on P0–P2.

A plan to cut prompt writing time is ready for your approval: measure first, then test running Bria's prompt step on our own GPU instead of Gemini. Nothing was built or run.

Detail (2026-12-11): [PROMPT-MODEL-PLAN.md](docs/architecture/PROMPT-MODEL-PLAN.md) + [visual](docs/visuals/prompt-model-plan.svg). Found: `bria-vgl` 0.10.2 accepts any litellm model (Bria's prompts and schema kept); `briaai/FIBO-edit-vlm` (Qwen3-VL 4.4 B, card has no license, older FIBO schema); Bria prompt blocks CC BY-NC 4.0 like FIBO 2.0; FIBO 2.0 + 4 B model do not fit one A10G unquantized, so a separate prompt GPU. Steps P0 measure → P1 quick check (Gemini thinking level / warm worker) → P2 benchmark (ephemeral, owned) → P3 owner quality pick → P4 canary → P5 rollout. No GPU or Modal changes this turn. Next action: owner approves P0–P2.

Images now appear about 40 s after you press Generate, while saving to history finishes in the background (batch of 3 done at 54.5 s, was 68 s this morning). Prompt writing (~15 s) is now the biggest wait.

Detail (2026-12-11, stage 2): API `GET /v1/jobs/{id}` adds `previews` while a job runs (`library_index.render_previews`: owner from session, this job's key + batch child keys, `rendered` rows, output keys checked against the task, 300 s signed links via the existing read-only R2 key). Migration `render_previews_read_grant`: `renderlab_job_writer` SELECT on 6 `render_tasks` columns (no RLS on that table; API filters by owner). API redeployed (`MODAL_IMAGE_BUILDER_VERSION=2025.06`). Live QA `preview-1.json` (visible 39.2 s / done 43.9 s) and `preview-batch-1.json` (40.6/41.4/47.6 s / 54.5 s), preview bytes checksum-verified, repeat-safe, deleted. Not verified through a signed-in browser call (side app ran the same code, role and key). Closeout: side app `renderlab-preview-check` stopped; no tasks in flight; nothing else stopped. Next: owner decision on the on-GPU prompt model; frontend must show `previews`. [Stage 2](docs/architecture/DIRECT-RENDER-PATH.md#stage-2-images-before-history---2026-12-11).

The direct render path is live for the test account: a batch of 3 now takes 59.5 s (was 68 s), one image 45.6 s. It is still far from ~25 s because history saving remains on the path; removing it is the next step (stage 2).

Detail (2026-12-11): commits "Direct render path (single images)" and "Direct path for batches". `render_wait` reserves (writer `app_reserve`), claims GPU slots (`RenderQueue.admit_direct`, same capacity/budget rules, never jumps the queue) and starts `Render.direct` alongside prompt writing; writer `render_direct_start` saves the run(s) and publishes `request.json` only after the durable commit; each image is recorded as its GPU returns; dispatcher skips direct tasks for 45 min (sweeper only). `render_wait` and writer `min_containers=1` (cost note). Live QA: `direct-1..4.json`, `batch-9/10.json`, all verified, repeat-safe, deleted; `direct-3` invalid (ComfyUI cache; check now uses unique prompts). 10 tasks settled succeeded via direct path. Modal closeout: no ephemeral apps; 3 render containers in normal keep-warm; nothing stopped. Next action: owner decides on stage 2 (return before history; API job status + media from R2). [Results](docs/architecture/DIRECT-RENDER-PATH.md#stage-1-built-and-measured---2026-12-11).

The direct-path redesign is drafted for your approval: the user waits only on submit → prompt and GPU start together → render → link, estimated ~25 s (today 68 s). Nothing is built yet.

Detail (2026-12-11): [DIRECT-RENDER-PATH.md](docs/architecture/DIRECT-RENDER-PATH.md) and [diagram](docs/visuals/direct-render-path.svg). The design is traced from current code (auth_api RoutingTransport → render_wait → prepare → history_action → render_dispatch → Render.render → render_record). Target: submit in the API (ownership, validation, one unique task row, then spawn prompt and GPU at once). The GPU waits for the prompt call, claims the row, renders and marks it rendered. The client poll reads the row. The writer becomes an off-path history projector; the dispatcher becomes a sweeper (lost → uncertain, never replays). Owner decisions: (1) parallel Gemini now vs on-GPU prompt model later, (2) history lags the user view by seconds, (3) canary rollout then retire old chain. Next action: owner approves or changes the decisions, then build D1–D6.

No code changed: the owner set a new direction for rendering. The path the user waits on must be direct (input → GPU → output), and all bookkeeping must run in parallel.

Detail (2026-12-11): the owner rejected further tuning of the current chain (waiter → writer lock → Postgres queue → dispatcher → GPU → recorder → writer → waiter poll). Of the measured 68 s batch, the GPU work is about 14 s; the rest is hops. Only the ownership check and one durable action-identity write (O3 no-replay) stay on the path. History records, archive verification, batch bookkeeping and cleanup move off it. Next action: draft the redesign (current vs target diagram, safety mapping) for owner approval before building.

All five speed fixes are built and live: a batch of 3 images now takes 68 s (was 108 s). The render itself dropped to about 14 s; the remaining delay is start-up and hand-off gaps, listed for a next round.

Detail: commit "Speed fixes 1-5" (history_index.py identity index, writer scaledown 300 s, `_Follower` fast recording + 1 s polling, `Render.warm` + `_pool_worker` shared options, `render_warmup.py` FIBO lite warm-up before the GPU snapshot, prepare_workflow cpu 1 / min 1 / max 10 / scaledown 300). Deployed renderlab-render, renderlab-history, renderlab-inference with no task in flight. Live QA `batch-7.json` (75.8 s, snapshot creation) and `batch-8.json` (68.2 s): verified, repeat 1.4 s, deleted. Gaps: waiter cold start ~10 s, dispatcher start ~5 s, 1 of 3 renders landed on a new GPU (~15 s), duplicate recordings. Cost note: prompt service keeps 1 CPU container warm 24/7. Modal closeout: no ephemeral apps; nothing stopped. Next action: owner decides on the next round. [Results](docs/architecture/P4-PARALLEL-RENDERS.md#speed-fixes-15---2026-12-10).

Audit done: FIBO and ComfyUI are not the problem. The cloud runs the same model as your 3060 at the same speed; about 56 of the 88 seconds are hand-offs and saving around the render. Five fixes are proposed to reach about 25–30 s.

Detail: research and measurement only, no code change. Compared `B:/ComfyUI/Fibo-2.0-Local` (README, bench/RESULTS.md, Studio logs; `gemini-key.txt` not read) with batch-6 logs. Prepare function: cpu 0.5, max_containers 2, scaledown 15 s (also a 100-user limit). Visual: `docs/visuals/p4-batch-timeline-audit.svg`. [Audit](docs/architecture/P4-PARALLEL-RENDERS.md#inference-audit---2026-12-10). Next action: owner approves which fixes to build.

Clarified: FIBO is not reloaded for every render. It loads once on each new GPU; a batch of 3 uses 3 new GPUs, so it loads 3 times in parallel (~9 s), then stays loaded while the GPU is warm.

Detail: wording corrected in [fast GPU start](docs/architecture/P4-PARALLEL-RENDERS.md#fast-gpu-start---2026-12-10). No code change. Next action unchanged: owner choice on loading FIBO before the snapshot.

New GPUs now start in about 6 s instead of about 25 s, using Modal memory snapshots. A batch of 3 images now takes 88 s (was 108 s).

Detail: `render_pool_app.py` uses `enable_memory_snapshot` + GPU snapshot (alpha); ComfyUI boots in `@modal.enter(snap=True)`; secrets, slots and a per-container unique worker ID are set in `snap=False` (O3 safety; AST test). Live QA: `batch-5.json` (snapshot created, 124 s), `batch-6.json` (restored: queued 21:41:24 → restored 21:41:27 → ready 21:41:30; batch 88 s), all verified and deleted. No render was in flight at deploy. Modal closeout: no ephemeral apps; nothing stopped. Next action: owner choice (load FIBO before the snapshot to cut the ~21 s render, warm prompt preparation, faster saving). [Evidence](docs/architecture/P4-PARALLEL-RENDERS.md#fast-gpu-start---2026-12-10).

Compared RenderLab's render speed with Higgsfield, Kling, SeaArt and OpenArt: they keep models loaded on warm GPUs and start cold GPUs in seconds; we start cold every time. Ideal for a batch of 3 is about 20–30 s versus our 108 s.

Detail: research only, no code change. [Comparison](docs/architecture/P4-PARALLEL-RENDERS.md#speed-vs-other-image-apps---2026-12-10). Next action: owner picks a fix (snapshots, warm GPU, warm preparation, faster saving).

Nothing changed in code: I broke down where a batch's 108 s goes. The GPU work itself is about 21 s; most of the rest is a cold GPU start and saving/checking steps around it.

Detail (`batch-4.json` + render/history logs, start 21:04:11): prompt preparation ~18 s (waiter) · save + queue ~12 s · GPU containers boot ~21–26 s (cold, pool was empty) · render 20.7–21.9 s per image in parallel (includes loading text encoder/FIBO/VAE; 4 sampling steps at ~2.95 s/step) · recording 3 images ~15–20 s. Owner asked why a local RTX 3060 is faster: its model stays loaded and nothing is uploaded, archived or checksummed. Options pending owner choice: keep a GPU warm (costs idle GPU time), Modal memory snapshots, faster recording. Next action: owner picks.

Batches no longer block other users: preparing a batch now happens outside the shared writer, which cut its hold from 108 s to 7 s. A batch of 3 now finishes in about 2 minutes.

Detail: commits after c998dca: `prestage_batch` in the render waiter (shared preparation, pure) + repeat skip (no re-preparation once image 0 is queued). Live QA: `batch-3.json` (writer 8.7 s, repeat 30 s → fixed), `batch-4.json` (writer 7.4 s, preparation 18 s off-lock, whole batch 108 s, repeat 1.4 s), both hash-checked and deleted. Offline: 3 new tests; regression gate green. Per-image staging (~2.5 s each) still runs in the writer. Modal closeout: no ephemeral apps; history 4, render 3 (keep-warm, scale down), api 1; nothing stopped. Next action: owner choice (list real users on the new path, or longer writer idle window). [Evidence](docs/architecture/P4-PARALLEL-RENDERS.md#batches-on-the-render-queue---2026-12-10).

Batches (2–4 images) now render in parallel on the GPU pool: a live batch of 3 finished in 213 s, verified and deleted. One catch to fix next: preparing a batch blocks other users' saves for about 2 minutes.

Detail: commits 7aabb65 (build) and c998dca (routing fix after the first live attempt failed before any GPU work; that QA batch was deleted). Offline: 7 new tests, regression gate green. Live: `batch-2.json` pass (3 FIBO GPUs together, renders 22–29 s, hashes re-checked, repeat same parent 1.2 s, app_delete with render-queue proof). Cancel of queued batch images is tested offline only. Writer held 108 s for batch staging (shared prepare + 3 uploads under the lock) → next action: stage batches outside the writer like single-render prestage. Modal closeout: no ephemeral apps; render 3 (pool keep-warm, scales down), api 1, history 1; nothing stopped. [Evidence](docs/architecture/P4-PARALLEL-RENDERS.md#batches-on-the-render-queue---2026-12-10).

Writer measured over 12 live renders. Moving the clean-up out is a proven gain (about 0.9 s less per finished render). The biggest remaining delay is the first render after a quiet minute, which takes 5–18 s to start.

- **Per render (median):** start ~9 s (reload 0.43, work 5.44, save 1.58, after save 1.50); save a finished render ~4.2 s (0.47 / 1.81 / 1.01 / 0.88). Clean-up hand-off 0.06 s vs clean-up 0.94 s. [Chart + table](docs/architecture/P4-PARALLEL-RENDERS.md#writer-measurement---2026-12-10), visual `docs/visuals/p4-writer-phases.svg`.
- **Likely cause of slow first starts:** the writer container shuts down after 15 s idle (`scaledown_window=15`), so the warm worker is lost between bursts. Not yet proven.
- **Evidence:** journals `measure-1..4.json` (12/12 succeeded, repeat-safe, deleted); timing lines `writer_group`, `render_record_seconds`, `render_cleanup_*` in the renderlab-history logs.
- **Next:** test a longer writer idle window (small CPU-only idle cost) to confirm and fix slow first starts, or batches on the new path.

Writer measurement in progress: round 1 of 4 is done. Early result: handing the R2 clean-up off now costs the writer 0.06 s instead of ~1 s per finished render.

- **Round 1 (3 renders, `measure-1.json`, includes cold starts):** clean-up hand-off median 0.06 s; the clean-up itself, now in `render_cleanup`, takes 1.02 s. Recording item median 1.5 s, save 1.2 s, about 1.6 s still left after save per recording (not yet explained: library update / thumbnail spawn are candidates). Starts: first item 17 s (cold), save 3.1 s.
- **Running:** rounds 2–4 in the background on this PC (journals `measure-2..4.json`). Summary script in the session scratchpad. Final numbers and chart go into P4-PARALLEL-RENDERS.md when it finishes.

Cutting the post-save wait: the safe part is live (temporary-file clean-up no longer runs inside the writer). A broader attempt was reverted within the hour because it could touch saved history at the wrong moment; nothing was lost.

- **Try 1, reverted:** all follow-ups ran outside the writer lock. The library follow-up deletes a marker file on the history volume, so it overlapped the next group's reload/commit (live: extra commits, 6 s reload). 5/5 renders were still verified and deleted, and all 25 temp R2 objects are gone (`follow-ups-1.json`). Revert `bbc1c69`. Rule: anything that touches the history volume stays under the lock. (A mistyped local revert/amend was rejected by GitHub and reset locally; no force push.)
- **Try 2, live:** after the ack is durable, the writer spawns `render_cleanup` (R2 only, best effort, parallel deletes, manifest last) instead of 2 reads + ~5 deletes itself. Live: 3/3 renders verified and deleted, 15/15 temp objects gone (`follow-ups-2.json`). Tests pass, gate green.
- **Not proven:** the speed gain. One clean group left ~0.8 s after save (was 1.3–1.5 s), but other groups were dominated by an R2 slowdown (one history step 19 s). It needs a quieter multi-run measurement.
- **Next:** measure the writer over more runs, or batches on the new path. Modal: render 1 / history 1 / api 1 containers idling down; short-lived check apps closed; nothing stopped by me.

The history step of each render is now much faster: ~3 s → 0.4 s, verified live on 6 QA renders. The writer's remaining wait is mostly saving and the clean-up after saving, which is the next thing to cut.

- **Cause:** every history action started a new Node process and reloaded all TypeScript modules (~1.5–3 s). Compile cache didn't help.
- **Fix:** warm Node worker per container (`model-infra/history_child.py`) for actions that finish before replying (stage, prepare, settling recover, get/list/file/delete, library projection). The long old-path GPU run and job polling stay one-shot. Workers are retired on any failure and after 200 actions.
- **Evidence:** live QA ×2 (3 parallel renders each, verified, repeat-safe, deleted; `warm-child-1/2.json`): recording child 0.43 s (cold 1.27 s), staging 1.1–1.7 s (cold 3.9 s). Tests: Python 40/40, Node 25/25, gate green. New logs: `writer_group.reload/item_seconds`, `render_record_seconds`. [Details](docs/architecture/P4-PARALLEL-RENDERS.md#warm-history-worker---2026-12-10)
- **Next:** move post-commit follow-ups (~2 s/group: queue publish, R2 cleanup, library index) off the writer lock; batches on the new path. Modal: history 3 / render 1 containers idling down (deployed apps, scale to zero); nothing stopped by me.

Runs that never reached a GPU can now be deleted. The stuck QA test run was deleted live; runs that did reach a GPU keep the old, stricter rule.

- **Rule:** `app_delete` of a `lost` run with no job requires proof it never started: the GPU gateway's durable record says *refused*, or there is no gateway record and no render-queue row 15 min after the run was created. Then it is settled as "Could not start. Try again." (trusted path only; callers can't send the flag) and deleted normally. Anything with a job, an accepted/unsure gateway record or a live queue row is unchanged.
- **Correction:** the same-key `missing_asset` retry added in the previous step was removed before any live use (the gateway refuses any reused key); refusals simply fail cleanly.
- **Evidence:** Python 21/21, Node 19/19 + suite 25/25, gate green, history redeployed. Live: `p4-cancel-69f0…` `lost` → deleted, tombstone verified (journal `m4-cancel-1.json`). [Details](docs/architecture/P4-PARALLEL-RENDERS.md#old-path-422-investigation---2026-12-10)
- **Next:** batches on the new path; per-run History child (~3 s). No Modal work left running by me.

The old render path is not broken: the 422 was a one-off where the GPU container changed between uploading the image and starting the job. Such refusals now show "Could not start. Try again." and are retried once automatically, instead of getting stuck as "uncertain".

- **Evidence:** same request from this PC accepted (diagnostic job canceled immediately); through the writer afterwards: succeeded 48 s, checksums match, deleted (`old-path-1.json`). The refused job hit a container that started at 18:51:10 with no prepare/upload logged there → proxy 422, almost certainly `missing_asset` (body not recorded, inferred).
- **Fix (`workflow-registry/renderlab.ts`):** definite proxy refusals → failed "Could not start. Try again."; `missing_asset` → one retry with the same key (owner decision O3); key reuse / 429 / 5xx / network stay `lost`, never resubmitted; proxy code logged. Tests: Node history 19/19, suite 25/25; gate green; history redeployed. [Evidence](docs/architecture/P4-PARALLEL-RENDERS.md#old-path-422-investigation---2026-12-10)
- **Still open:** job-less failed/lost runs can't be deleted via `app_delete` (QA `p4-cancel-69f0…` stays `lost`). Batches on the new path. Modal: history 2, inference 1 (idle window after the check), api 1, render 0. Nothing stopped by me.

You can now cancel a render that is still waiting in the queue; renders that already started are never stopped and simply finish. Testing also found that the old fallback path refused a background-removal request, which needs a look.

- **Built:** `batch_cancel` → `render_cancel` (writer) → `cancel_queued` (only while `queued`) → history settles **canceled** (new `canceled_job`, trusted recorder only; stripped from callers) → ack + R2 cleanup. Waiter finishes a cut-off cancel. Tests: Python + Node (history 18/18), gate green.
- **Live (QA, API owner form):** queued → canceled in 11.2 s, never dispatched, receipt canceled, repeat harmless, deleted, R2 0 left (`m4-cancel-2.json`). Started → refused, finished `succeeded`, deleted (`m4-cancel-3.json`). [Evidence](docs/architecture/P4-PARALLEL-RENDERS.md#cancel-while-queued---2026-12-10)
- **🟠 Finding:** first attempt set the birefnet pool to 0 GPUs (= pool off → old path by design). The old GPU path answered HTTP 422; QA run `p4-cancel-69f0…` stays `lost` (no job, fail-closed; recover tried once, unchanged; not deleted or replayed). Old-path fallback for remove-background needs investigation.
- **Restored:** budget 4, all pools 4. Modal: history 4 (idle windows), render 1 (keep-warm), api 1, inference 0. Nothing stopped by me.

The signed-in check passed: your QA account's render went through the real API on the new parallel path and finished in 79 seconds, and the test run and its temporary files were cleaned up.

- **Evidence:** `m4-signed-in-1.json` (outside Git). Owner signed in as QA `548102c5…` on the local page; `POST /v1/jobs` 202; receipt `succeeded` 79 s; waiter prestaged, writer group of 1 (1 commit 0.85 s), birefnet pool; run job = derived task; 1 input + 1 output checksums match; `app_delete` → deleted; R2 0 objects left. [Evidence](docs/architecture/P4-PARALLEL-RENDERS.md#signed-in-rollout---2026-12-10)
- **Closeout:** local page stopped (port 8773 refuses), tab closed. Modal: history 4 tasks (writer/waiter/dispatcher idle windows), render 1 (keep-warm) plus 1 old render task shown "stopping" by Modal itself, api 1, others 0. Nothing stopped by me.
- **Still open for P4:** cancel of a still-queued render, batches on the new path, then widen the rollout list (owner decision).

The QA account is now on the new render path, and a hidden bug that would have kept every listed account off it is fixed; the signed-in check is waiting for you to sign in on the local test page.

- **Listed:** `renderlab-render-rollout` = QA `548102c5…`; API redeployed twice (health 200, anon 401).
- **Bug fixed:** API owners are `supabase:<project>:<account id>`; `RoutingTransport` compared bare IDs, so nobody would ever route. Now matches both forms; tests added; gate green.
- **Waiting on owner:** sign in as the QA account at http://127.0.0.1:8773 (built-in browser pane; [p4_signed_in_check.py](archive/model-infra/qualification/p4_signed_in_check.py), journal `m4-signed-in-1.json`, one submission max). Then: verify run (job = derived task, hashes, waiter/writer logs), delete via `app_delete`, R2 check, Modal closeout, stop the local page.

Group commit is live: the history writer now saves several waiting render starts or recordings together in one save, so each takes about 4.8–5.3 s instead of 7–9 s. Real users are still not on the new path.

- **How:** `history_action` takes up to 16 inputs at once, still one lock ([group_commit.py](model-infra/group_commit.py)). `app_run_queued` + `render_record` waiting together: 1 reload, 1 commit; queueing, R2 cleanup and library updates run only after that commit. Any path that may reach a GPU saves first. Group commit failure fails the whole group, publishes nothing.
- **Measured (QA `548102c5…`, 6 at once):** 5 starts in one group 23.8 s / 1 commit; 5 recordings 26.4 s / 1 commit (before: 2 and 4 commits each, ~5.4 s and ~9 s). 6/6 succeeded, verified, deleted; R2 0 left; queue wait avg 3.2 s; end to end 106–118 s. Gate: 358 + 9 + 34 + … Python OK. [Evidence](docs/architecture/P4-PARALLEL-RENDERS.md#group-commit---2026-12-10)
- **Modal closeout:** history 2 (writer + idle window), render 1 (GPU 5-min keep-warm, O1), api 1, others 0. No production deployment stopped.
- **Next (owner choice):** list the QA account for a signed-in check through the real API; or stage several runs per History child (~3 s/run left). Queued-cancel and batches still open.

Both fixes are done: finished renders now clean up their temporary files automatically, and preparing a render no longer waits in the single writer's line, so renders start within seconds of being queued. Saving each run is still one at a time (~7 s each).

- **Cleanup:** recorder deletes `v1/staged/<task>` + `v1/renders/<task>` after writing the proof (manifest last); retry after cleanup returns the saved run (no error, no re-ack). Live: 17/17 recorded tasks clean.
- **Off the writer:** waiters prepare + upload inputs in parallel; writer only reserves, saves the run, writes `request.json`, queues. Writer staging 3.0–3.7 s; total ~7 s/run (was 10–14 s).
- **Also fixed live:** dispatcher starved by recordings (queue wait 20–79 s → 0.1–5 s); "too many connections" on a 6-run burst (limit 4 → 12, waiters ≤ 6 containers, retries) — that burst left 1 QA action `reserved` (no run, nothing started, fail-closed, not replayed); repeat re-staging leak.
- **Live checks (QA `548102c5…`):** 6 at once ×2 after fixes: 12/12 succeeded, verified, deleted; end to end 125–129 s; repeat 1.7 s. R2: 0 objects left for 18 tasks (read-checked). [Evidence](docs/architecture/P4-PARALLEL-RENDERS.md#fixes-after-the-first-canary---2026-12-10)
- **Modal closeout:** api 1 (warm), history 1 (idle window), render 1 (GPU 5-min keep-warm, O1), others 0. No production deployment stopped.
- **Next (owner choice):** group commit to cut the ~7 s/run writer time, or list the QA account for a signed-in check through the real API. Queued-cancel and batches still open.

M4 (switch-over) is built and deployed: a test account's renders now go through the new queue and run in parallel on the GPU pools (3 at once, all checked and deleted). Real users still use the old path until you choose to switch them on.

- **What changed:** queue tables + own database login `renderlab_render_queue` (render tables only, 7/7 refusals); deployed `renderlab-history` (new `render_wait`, `render_dispatch`), `renderlab-render` (GPU pools, first deploy) and `renderlab-api` (routing; canary list secret `renderlab-render-rollout` is **empty**). Health 200, anonymous 401.
- **Live canary (QA `548102c5…`, direct call):** 3/3 succeeded, GPU part 48–68 s incl. cold start, repeat 0.48 s same run, deletion via normal path, dispatcher 3 started / 3 recorded / 0 uncertain, 15/15 R2 test objects confirmed gone. Journal `B:/homelab/renderlab-inference/p4-qualification/m4-canary-1.json`. [Evidence](docs/architecture/P4-PARALLEL-RENDERS.md#m4-build---2026-12-10)
- **Findings:** GPU pool app had never been deployed (first dispatcher passes stopped before marking anything; safe). Staging is serial on the writer (~10 s/run) — next bottleneck. Staged/render R2 objects are not yet removed after recording.
- **Modal closeout:** apps deployed: api 1 container (warm), history 1 container (idle window), render/inference/account-worker/auth-qualification 0. One temporary check app (mine, crash-looping on a missing module) stopped. No production deployment stopped.
- **Next:** remove staged/render objects after recording; move staging off the writer; queued-cancel; then owner decides when to list accounts (QA first, signed-in check needs owner sign-in).

M3 is done: finished renders from the new GPU pools are now saved to history by a "recorder" step, checked live with a real render (saved, verified, repeated safely, deleted). Nothing is connected to users yet; M4 (switch-over) is next.

- [M3 results](docs/architecture/P4-PARALLEL-RENDERS.md#m3-results---2026-12-10): recorder reuses the existing history writer; isolated live check all green; R2 and Modal clean.
- Next: M4 switch-over (API → queue, staged inputs, queue tables with their own role, recorder wired with queue checks). Needs a production deploy of the API/history apps: ask the owner before deploying.


Fixed a dashboard crash: the Modal health check failed when a test app had no name yet (seen during the GPU tests). The system map now also shows the new GPU render pools as "being built".

- `tools/status_data.py` `modal_check`: an unnamed app is shown by its ID instead of crashing; regression test `ModalCheckTests` in `tools/test_status_data.py`.
- `tools/architecture.py`: GPU row split into the live single worker and "GPU render pools · P4" (amber); [P4 diagram](docs/visuals/p4-parallel-renders.svg) relabelled from "proposal (not built)" to "accepted · being built", Kandinsky 1 render per GPU (measured).
- Next: M3 recorder.


Progress check only, nothing changed: the dashboard shows the M2 result, and both CI checks passed on the M2 commit (aa53b97). Next: M3 recorder.


The new GPU render pools work on real GPUs: 6 renders ran in parallel across 4 GPUs, a repeated request was not rendered twice, Kandinsky gets 1 render per GPU, and a GPU stopped mid-render is reported as interrupted instead of being re-run. Nothing is connected to users yet.

- [M2 results](docs/architecture/P4-PARALLEL-RENDERS.md#m2-results---2026-12-10). Found and fixed: ComfyUI repeat-cache (per-task output names) and Modal moving a stopped container's input even with retries=0 (start record guard, O3).
- Your R2 render key verified (bucket-scoped). Modal: all test runs stopped; only the warm API container.
- Next: M3 recorder (short steps that verify the manifest and write the run, library, thumbnails).

## Earlier checkpoint - 2026-12-10 (M0+M1)

Your R2 token form for the GPU workers is filled in correctly (Object Read & Write, renderlab-media only, forever, no IP filter); next you create it and save the Modal secret. Nothing else changed.


You opened Cloudflare's R2 API Tokens page; I pointed you to "Create Account API token" for the GPU workers' key. Nothing else changed.


You accepted O1–O3; the first two build steps are done offline: the old test scripts work with the new Modal version, and the new job queue with its fair, 4-GPU dispatcher is written and tested (nothing deployed or applied to the live database). Next you create one R2 key for the GPU workers.

- [Build progress](docs/architecture/P4-PARALLEL-RENDERS.md#build-progress): `render_queue.py` + 14 tests; `render-queue.sql` drafted, not applied; M0 key fixes (incl. dashboard). Gate OK.
- Waiting on owner: R2 token + Modal secret `renderlab-r2-render` (O2).
- Next: M2 GPU pool class (isolated) + Kandinsky measurement.

## Earlier checkpoint - 2026-12-10 (parallel-render design written)

The full parallel-render design is written: a job queue, a dispatcher that fills up to 4 GPUs fairly, one GPU pool per model, and a short recorder step; three small decisions are waiting for you. Nothing built or run.

- [Design](docs/architecture/P4-PARALLEL-RENDERS.md) + [diagram](docs/visuals/p4-parallel-renders.svg) (new, indexed). Build plan M0–M5 with proof per step.
- Owner decisions: O1 keep-warm 5 min, O2 dedicated worker R2 write key, O3 auto-retry only when nothing started.

## Earlier checkpoint - 2026-12-10 (GPU size/offload question)

You asked whether bigger models or memory-hungry workflows can use bigger GPUs or offload to normal memory like a local PC; answered in chat (both possible: bigger GPU type per pool is the standard default, offloading stays as a slower safety net). Nothing changed.

- Basis: [D8 / D10](docs/architecture/P4-SCALING.md#owner-direction---2026-12-10-after-the-gpu-test). Project rule kept: no custom quantization.
- Next: owner OK → full parallel-render design doc.

## Earlier checkpoint - 2026-12-10 (D10 pools per model)

You set the GPU rule: one GPU pool per model, with several renders at once allowed for small models; every workflow and app using the same model shares that model's GPUs. Nothing built or run.

- [D10 and pool map](docs/architecture/P4-SCALING.md#owner-direction---2026-12-10-after-the-gpu-test): FIBO pool (5 apps), Kandinsky ImageSR pool (2 apps), BiRefNet pool (1 app).
- Next: owner OK → full parallel-render design doc; measure Kandinsky renders-per-GPU.

## Earlier checkpoint - 2026-12-10 (GPU concurrency test)

The GPU test is done: one GPU should run one render at a time (two at once gave only 20% more for a small model and failed for FIBO, which fills the GPU's memory), and loading a big model takes 14–21 s, so jobs should go to GPUs that already have their model loaded.

- [Results](docs/architecture/P4-SCALING.md#gpu-test-one-a10g-1-render-vs-2-at-once---2026-12-10-d9). New opt-in script `model-infra/qualify_gpu_concurrency.py`. App `ap-WdUvTwH3UQ8aP3AAyBRw8b` stopped, 0 tasks; Modal now: renderlab-api 1 container only.
- Follow-up: update qualification scripts for Modal 1.7.0 JSON keys before their next run.
- Next: owner OK → full parallel-render design doc.

## Earlier checkpoint - 2026-12-10 (parallel-render direction)

You agreed the parallel-render direction (fair order across users, GPU type per model later, test two renders on one GPU first); before any test you asked whether this is standard enterprise practice, answered in chat. Nothing built or run.

- [Decisions D7–D9 and proposed shape](docs/architecture/P4-SCALING.md#owner-direction---2026-12-10-parallel-renders-discussion). Previous turn (owner asked for no changes) had no checkpoint; this one records it.
- Next: owner OK → 2-at-once GPU measurement, then the queue/dispatcher/worker design doc.

## Earlier checkpoint - 2026-12-10 (GPU hold lifted)

The API now takes requests in Europe (new address, about 126 ms per request from your PC) on the newer Modal version; running 4 GPUs at once turned out to need a redesign of how renders run, which is waiting for your OK.

- [Details](docs/architecture/P4-SCALING.md#gpu-hold-lifted---2026-12-10). Owner lifted the GPU hold; D4 = 4. Modal 1.7.0 pinned everywhere; API deployed as `api_eu` (routing eu-west, builder 2025.06); old us-east URL 404. Regression gate OK.
- Not changed: inference, history, account worker, auth host deployments (old images keep running; next deploys need `MODAL_IMAGE_BUILDER_VERSION=2025.06`). No GPU work run.
- Next: owner OK on the render redesign → implement + qualify (4 parallel small renders, interruption, load test with render sample).

## Earlier checkpoint - 2026-12-10 (P4 option B)

You chose to do the Modal upgrade for the European entry point together with the GPU work later; P4's non-GPU work is finished and the rest of P4 now waits for the GPU hold to lift.

- [Decision](docs/architecture/P4-SCALING.md#european-entry-point-modal-upgrade-check---2026-12-10): option B. API stays on Modal 1.4.2, us-east entry; server p95 meets targets.
- P4 remaining (all on hold): phases 5–6 (GPU), Modal 1.7.0 + image builder 2025.06, EU entry point, GPU requalification, load test rerun.
- Next active item: E2 (Stitch screens), then P2.

## Earlier checkpoint - 2026-12-10 (EU entry point check)

A European entry point exists in newer Modal and cuts each request from Egypt from about 257 ms to 107 ms (tested with a throwaway app, now stopped); upgrading needs your choice because it would rebuild the GPU image, and GPU work is on hold.

- [Findings and options A/B/C](docs/architecture/P4-SCALING.md#european-entry-point-modal-upgrade-check---2026-12-10). Probe `renderlab-p4-routing-probe` deployed with client 1.7.0 + builder 2025.06 (scratch venv), measured, stopped (`ap-5vcEZpLQe7aoGJG5R4ttbt`, 0 tasks). Modal now: 1 container (renderlab-api).
- No code or pins changed.


Load test run 2 had no errors, and the server now answers within the targets (list 0.21 s, status 0.35 s for 95% of requests); measured from your PC it is still 1.1–2.0 s, because requests enter Modal in the US and the test ran from one home PC.

- [Load test evidence](docs/architecture/P4-SCALING.md#load-test---2026-12-10-100-sessions-2-accounts--50-60-s-reads-only-from-the-owners-pc-in-egypt). 2,782 requests, 0 errors; API scaled to 4 containers.
- Closeout: relay stopped; ephemeral RTT check ended; Modal: api 4 containers (scaling down to 1 warm), history 1 container (scales down idle); nothing stopped.
- Next options: Modal client upgrade 1.4.2 → 1.7.0 for an EU entry point (dependency/security review), independent EU load generator; GPU phases on hold.

## Earlier checkpoint - 2026-12-10 (P4 load test run 1)

The first 100-user load test had no errors, but it missed the speed targets; the cause is fixed and deployed, and a second run is waiting for you.

- Run 1 (from owner PC, 100 sessions, 60 s): 2,687 requests, 0 errors. p95 list 1.56 s, status 1.25 s, thumbnail 1.45 s (p50 0.50 / 0.55 / 0.11). Server execution p50 ~0.36 s.
- Cause: about 8 database round trips per request (BEGIN/SET/COMMIT around single reads, separate session check) with only 2 connections per container, so requests queued for a connection. RTT EU→database measured 16 ms (ephemeral `renderlab-p4-rtt-check`, Amsterdam; ended).
- Fix (b04b386, deployed): single-statement reads with no transaction, session check one statement, status snapshot opened in one round trip, 8 requests per container (Modal adds containers sooner), `Server-Timing: app;dur=` header; load test now records server time separately.


P4's non-GPU speed work is live (safer database use, faster status checks, local sign-in check with instant sign-out, API in Europe with one warm server, place in line); the 100-user load test page is waiting for you to sign in.

- [P4 progress](docs/architecture/P4-SCALING.md#build-progress---2026-12-10). Migration `renderlab_api_session_check` applied; role limits job_writer 30, media_writer 4. History + API deployed (API region eu, min 1, max 6 × 16).
- GPU phases 5/6 on hold (owner). D1: instant sign-out kept via database session check (owner rejected 30 s).
- Relay step 8 (`/qa/h`) added (backups `.bak3`), relay running on 127.0.0.1:8772.
- Next: owner runs step 8; record p95 vs targets; stop relay; Modal closeout.

## Earlier checkpoint - 2026-12-10 (P4 design)

P4 has started with a design for your OK: eight measured bottlenecks, an eight-phase plan, and six decisions only you can make. Nothing has been built or changed yet.

- [P4 design](docs/architecture/P4-SCALING.md). New findings: Supabase Free max_connections 60 vs API potential 320 pooled connections (job writer role unlimited); every job status/list read takes the global advisory lock; JWKS is ES256 (local verification possible without secrets).
- Decisions D1–D6: sign-out delay, API region, warm container, GPU max N, load-test accounts, Supabase plan.
- Next: owner answers D1–D6, then phase 1 (connection budget) first.

## Earlier checkpoint - 2026-12-10 (B3 complete, P4 targets)

P4 now has clear speed targets you approved: library under 0.5 s, thumbnails under 0.3 s, status checks under 0.5 s, and 100 users at once with no errors.

- AUTH-READINESS P4 row: acceptance targets (p95 under a 100-user load test) and "enterprise-level = P4 + P2 + P5" recorded (owner 2026-12-10).


Nothing changed: you asked whether finishing P4 alone reaches enterprise-level performance. Mostly, but it also needs P2 (measuring and alerts) and P5 (live updates instead of polling), plus clear numeric targets that P4 does not state yet.

- Gaps outside P4: P2 provides the p95 measurements and alerts that prove the targets; P5 removes constant status polling (the biggest request source with 100 users); P3 is fast recovery (reliability, not speed). Render wait depends on the GPU count (owner cost decision in P4). Supabase Free plan connection/compute limits are untested at 100 users and may need a paid plan (owner cost).
- Proposed P4 acceptance targets (owner to confirm): library list p95 < 0.5 s, thumbnail p95 < 0.3 s, 100 simultaneous signed-in users with 0 errors, status checks p95 < 0.5 s.


Nothing changed: you asked whether image and library speed is now enterprise level. It isn't yet: images are close, the library list is not, and the gaps are recorded for P4.

- Images: thumbnail 0.33 s, original 1.36 s straight from R2, with no CDN edge cache (private links). Library list: 1.8–4.3 s from owner PC vs typical enterprise target p95 < 0.5 s.
- Causes confirmed in code: `SupabaseIdentity.authenticate` (auth_boundary.py) calls `/auth/v1/user` on every request (us-east API → eu-west Supabase, ~0.35–0.44 s; it also gives instant sign-out); API us-east vs DB eu-west; `min_containers=0` cold starts. No load test, p95 measurement or alerting yet.
- P4 candidates (need owner decisions): co-locate API region with DB; verify sign-in locally (JWT keys) with a short revocation check; one warm API container (cost); load test with p95 targets; monitoring.


B3 is complete: the signed-in check with two accounts passed, so images, thumbnails and private links are proven live; the library list is not faster yet, which moves to P4.

- Step G passed all checks (isolation, tamper/reuse 403, 5-minute expiry, delete removes thumbnail). Run 1 stopped on an over-strict test assertion before any change. [Evidence](docs/architecture/B3-MEDIA-DELIVERY.md#signed-in-live-check---2026-12-10)
- Finding: list 1.8–4.3 s from owner PC (was ~1.9 s); server ~1 s; API us-east vs DB eu-west + ~0.4 s sign-in check + cold starts. Recorded in P4.
- Check after 03:10 UTC reconcile: run 20261209-205701662-7a2f index row (now `deleting`) and its derivative row removed.
- Closeout: relay stopped; Modal 1 container (renderlab-api).
- Next: P4 (owner picks scope/GPU count) or E2 Stitch screens.

## Earlier checkpoint - 2026-12-10 (B3 live, awaiting signed-in check)

The B3 signed-in check page is open and waiting for you to sign in (step 7, no GPU work, about 6 minutes).

- Relay `auth-runtime/prod_b2_qa.py` step G (`/qa/g`) added (backups `.bak2`): links, thumbnail/original direct fetch, 302, tamper/reuse refusal, B isolation, paging, 5-minute expiry, deletion of the P1 test image removes its thumbnail. Relay running on 127.0.0.1:8772.


B3 is live: images now open through short-lived private links straight from storage, with thumbnails and paged library lists; one signed-in check with you remains.

- Owner created Object Read key → secret `renderlab-r2-read`. Ephemeral probe (stopped): signed GET 200 (2146 B webp), expired 403, PUT 403, DELETE 403.
- `renderlab-api` deployed (max_containers 20, read key, `r2_signing.py`). Smoke: anonymous `/v1/media` and `/v1/actions` 401.
- Modal closeout: apps inference/history/auth-qualification/account-worker 0 tasks, api 1; containers 1 (renderlab-api). Nothing stopped besides the ephemeral probe ending.
- Next: two-account signed-in check via the QA relay (owner signs in): links, cross-owner refusal, expiry, deletion, timing; then B3 🟢.

## Earlier checkpoint - 2026-12-10 (B3 thumbnails live)

Nothing changed: you are creating the read-only storage key, and the settings on your screen were checked as correct (Object Read only, renderlab-media only, no IP filter because Modal's addresses change).


Nothing changed: checked where the existing storage key is used. It is used only by the parts that must save or delete files, so no change is needed beyond adding the API's read-only key.

- `renderlab-r2` (Read & Write) is used by: `history_app.py` (writer archive and run deletion, `media_derive`), `account_worker_app.py` (exports and account deletion), and the opt-in `qualify_*` scripts. The API (`production_host.py`) never had it; it gets `renderlab-r2-read` only.


Nothing changed: you asked why we need a new storage key when one already exists. The existing `renderlab-r2` key is Read & Write and stays with the writer and account worker; the API gets its own Object Read key so it can't change or delete media.


Thumbnails are now live: the database change is in, and every existing image got a small preview; the API side waits only on your read-only storage key.

- Migration `library-index-v2.sql` applied (owner allowed the tool). Role `renderlab_media_writer` login created (DPAPI, probe all refusals OK), secret `renderlab-media-db`.
- History deployed; `library_reconcile` 112 runs; `media_derive` one run 5.9 s; `media_derive_sweep` 10 runs, 13 thumbs + 2 previews, 0 errors.
- Live fix: container lacked CA bundle for R2 → `r2_signing` uses pinned `certifi==2026.11.20` (history image).
- Modal: only renderlab-history containers running (scale down idle); nothing stopped.
- Next: owner creates read-only R2 key → secret `renderlab-r2-read`; then deploy API, live check (two accounts, link expiry, deletion, timing).

## Earlier checkpoint - 2026-12-10 (B3 built offline)

B3 is built and tested offline (direct image links, thumbnails, paging, faster database reads), and P4 now carries the 100-users-at-once goal; going live needs two things from you.

- Code: `r2_signing.py` (SigV4, AWS vectors pass), `library_index.py` (objects, paging, `MediaLinks`, `media_redirect`, connection reuse), `media_derive.py` + `media_derive`/`media_derive_sweep` (03:40 UTC), Node projection `objects`, API `/v1/media` 302 + `list` paging + links, API max_containers 20, `postgres_jobs` connection reuse. Gate OK, Node 23/23. [B3](docs/architecture/B3-MEDIA-DELIVERY.md)
- P4 row extended (parallel runners, GPU max containers, 100-user load test) per owner 2026-12-10.
- Blocked: agent `apply_migration` for `library-index-v2.sql` was denied by the permission check. Owner: approve it (or allow the tool) and create a read-only R2 token as Modal secret `renderlab-r2-read`.
- Prepared outside Git: `auth-runtime/media_writer_credential.py` (create/probe/modal-secret for `renderlab_media_writer`).
- Dashboard: new "Waiting on owner" section in AUTH-READINESS feeds "Your move" (parser + test), so owner-only steps show up.
- Next: after both, media login + secret, deploy history then API, reconcile, sweep backfill, live check.

## Earlier checkpoint - 2026-12-10 (B3 coupling/scale check)

I checked B3 and the whole system against "loosely coupled, scalable, 100 users at once": B3 passes after two tweaks, but 100 people rendering at the same time is blocked elsewhere (one writer and one GPU run renders strictly one at a time).

- B3 tweaks: links returned in the list response (one request per page, not per tile); thumbnails by a separate parallel function with its own table (not the single writer); API connection reuse and max containers 4 → 20. [Design](docs/architecture/B3-MEDIA-DELIVERY.md#100-users-at-once-whole-system-measured-config-2026-12-10)
- Found: `history_action` max_containers=1 without concurrency holds each render for the whole job; `Inference` max_containers=1 (A10G). 100 simultaneous renders → last waits ~75 min. Proposed home: P4 (parallel job runners, GPU max containers as an owner cost decision, 100-user load test).
- Next: owner OK on tweaked B3 and on extending P4.

## Earlier checkpoint - 2026-12-10 (B3 design proposed)

B3 is started: I wrote up the standard way to deliver images (signed direct links from storage, thumbnails, caching, paging) and it is waiting for your OK; nothing is built yet.

- [B3 design](docs/architecture/B3-MEDIA-DELIVERY.md): `/v1/media` keeps its checks but answers 302 to a 5-minute presigned R2 GET (owner check via the P1 index); new read-only R2 token for the API (owner creates it in Cloudflare); WebP thumb/preview written by the writer beside originals + backfill; `private, max-age=300`; cursor paging on `list`. Today: every image goes through the single writer as base64 (0.5 MB took 3.3 s).
- Next: owner OK on the design, then baseline measurements and step 2.

## Earlier checkpoint - 2026-12-10 (dashboard auto-start)

The dashboard now starts by itself when you log in, and the terminal window it had opened on your desktop is gone.

- Window: the watchdog launch had been handed to Windows Terminal, which showed a window; now launched through `conhost.exe --headless`, so no window. Verified 0 visible console windows.
- Auto-start (owner decision 2026-12-10, replacing the 2026-12-08 "no startup task" for the dashboard only): per-user logon scheduled task `RenderLab status dashboard` (no admin, limited, hidden, no browser tab); `status-dashboard.ps1 -RemoveAutoStart` removes it. Test: stopped the dashboard, ran the task → up in 7 s, no window.
- Next: E2 Stitch screens, then B3 (on hold) / P2.

## Earlier checkpoint - 2026-12-10 (dashboard watchdog)

The status dashboard is back and now looks after itself: if it stops or hangs it restarts within about 30 seconds, and an open tab reloads itself when its data goes stale.

- Cause: the server was still running but tied to the terminal window that started it, with no restart if it died or hung, and an open tab could sit on stale data after a sleep or dropped connection.
- Fix: `tools/status-dashboard.ps1` now starts a hidden watchdog detached via WMI (not tied to any window or agent session) that restarts Streamlit on exit or 3 failed `/_stcore/health` checks (log `B:/homelab/renderlab-inference/dashboard-logs`, `-Stop` to stop); the page carries a heartbeat and reloads when it is over 3 minutes old. Also fixed the Modal tile label ("3 deployed apps" → actual count, 5).
- Verified: killed Streamlit → back in 27 s on its own; forced a stale heartbeat → tab reloaded and showed fresh data. Status parser tests OK.
- Not covered: a PC reboot (no login/startup task, owner decision 2026-12-08); run the script once after rebooting.
- Next: E2 Stitch screens, then B3 (on hold) / P2.

## Earlier checkpoint - 2026-12-10 (P1 coupling question)

No change: answered whether P1 makes the system loosely coupled and scalable (reads yes; writes, images and visibility not yet; those are B3 and P2–P5).

- Still coupled: every submit/cancel/delete/recover, images (`/v1/media`), `app_get`/`batch_get` go through the single writer (`max_containers=1`). GPU workers already scale separately.
- Next: E2 Stitch screens, then B3 (on hold) / P2.

## Earlier checkpoint - 2026-12-09 (P1 complete)

P1 is complete: while account A rendered an image, account B's library kept opening in under 2 seconds, exactly as fast as when nothing was running.

- Timing test (relay step F, job `4698a250…`): idle 1.84–1.95 s; 8 samples during queued/preparing/generating/saving all 200, slowest list 1.84 s, catalog 1.88 s; A's new run listed at once; B never saw it; signed-out tokens refused. No fallback used. New run row projected at completion (112 rows). [Evidence](docs/architecture/P1-LIBRARY-INDEX.md)
- Closeout: relay stopped (backups `prod_b2_qa.*.bak` remain outside Git); 5 deployed apps, no ephemeral apps; 3 deployed-app containers scaling down.
- Next: E2 (Stitch screens for /auth/confirm), then B3 (on hold) / P2 alerts.

## Earlier checkpoint - 2026-12-09 (P1 timing relay ready)

The P1 timing test is ready for you: open http://127.0.0.1:8772 and run Step 6 with both account passwords.

- Relay `auth-runtime/prod_b2_qa.py` (outside Git) gained step F (`/qa/f`, plan key `timingKey`): signs in A and B in one form, A submits one small Lite image (durable key, intent/receipt journal, never resubmitted), B's `list` and `app_catalog` are timed every ~3 s until the render ends; pass = all answers 200, slowest list < 5 s, A's new image in A's library at once, B never sees it. Backups `*.bak` kept beside the files.
- Next: owner runs Step 6, then I check the journal, stop the relay and record the result.

## Earlier checkpoint - 2026-12-09 (P1 live)

P1 is live: the library index is in the database, filled with all 111 runs, and the API now reads the library from it instead of waiting on the busy writer.

- Applied migration `renderlab_library_index_v1`; writer login created (DPAPI pattern, probe refusals pass) and Modal secret `renderlab-library-db`; deployed `renderlab-history` (+`history_inspect`, daily rebuild 03:10 UTC) and `renderlab-api`; first rebuild 111 runs / 33 owners. Index matched the writer list for a real account. [Evidence](docs/architecture/P1-LIBRARY-INDEX.md)
- Closeout: 5 deployed apps, no ephemeral apps, 1 idle API container. Supabase advisor: nothing new.
- Not done: signed-in two-account timing (needs an owner sign-in and one small GPU render).
- Next: owner go-ahead for the timing test.

## Earlier checkpoint - 2026-12-09 (P1 code done, not deployed)

P1 is built and tested offline: the library will be read from a database index that the history writer keeps up to date, so it no longer waits behind renders; nothing is deployed yet.

- [P1 library index](docs/architecture/P1-LIBRARY-INDEX.md): `library-index.sql` (schema `renderlab_library`, writer role NOLOGIN, API SELECT only), `library_index.py`, writer outbox/drain/daily rebuild in `history_app.py`, Node `History.projection` + `library_project`, `history_inspect` (no volume, 4×8), API routing with fallback. Tests: new 9 Python + 1 Node; full regression gate OK; Node 23/23.
- Not done: apply migration, create writer login (DPAPI pattern like the account worker) and Modal secret `renderlab-library-db`, deploy `renderlab-history` + `renderlab-api`, run the rebuild once, live two-account timing (small GPU render).
- Next: owner go-ahead for those live steps.

## Earlier checkpoint - 2026-12-09 (P1 standard way chosen)

No change: you asked whether the reader design is enterprise practice; honest answer is it's a real pattern (read/write split) but a half-step, since big systems serve library reads from a database index, not by scanning files, so I recommended going to that standard instead.

- Assessment: proposed `history_read` = read-replica / CQRS-lite (legitimate), but still scans `runs/*/meta.json` on a Modal Volume and starts a Node process per request; no paging/search. Standard: owner-scoped library index rows in Postgres (Supabase, already used for job receipts), written by the single writer via a transactional outbox/projection and reconciled from the files (files stay the source of truth); API reads Postgres directly with paging; images via private links (B3). This is also what U3 albums and U4 search/sort need, so the file reader would be throwaway.
- Next: owner chooses: standard (database index) or the interim reader.

## Earlier checkpoint - 2026-12-09 (P1 design proposed)

P1 started: I studied how library reads work and proposed a design (a separate read-only library reader); waiting for your OK before building.

- Source facts: `history_action` (1 container, no concurrency, up to 8 h) serves `list`, `get`, `file`, `app_get`, `app_catalog`, `app_validate`, `batch_get`. These paths are pure reads (Node `History.list/get/file` read `meta.json` and R2; `AppActions.record/_result` and `BatchStore.get` read only; `acknowledge_archive` only acts on run/recover).
- Proposed: new `history_read` function in `renderlab-history`: same image and code, volume mounted **read-only**, reload before each request, allowlist of those 7 actions only, several containers (e.g. up to 4), no GPU. `auth_api` routes reads there; every write (`app_run`, recover, delete, account worker) stays on the single writer unchanged. Then: offline tests → deploy (owner go-ahead) → live two-account timing.
- Next: owner OK on the design.

## Earlier checkpoint - 2026-12-09 (email styling deferred)

Email styling (including the broken logo) is on the E2 list for a later stage, as you asked; nothing else changed.

- Owner 2026-12-09: email styling is low priority. Recorded in the E2 row as ⏳ later stage. Remaining E2 work: Stitch screens for every email-link state, then the approved app integration (needs separate owner authorization).
- Next: owner picks the next item (P1 library reads is the next active one; B3 on hold; Stitch C/D/E wait for the daily limit).

## Earlier checkpoint - 2026-12-09 (reset link verified)

The real reset email worked end to end: you clicked the link on your phone, set a new password, and every session was signed out; using the same link again is refused.

- Supabase (`548102c5…`): `signed_in` 19:32:27 → `password_changed` 19:33:10; 0 sessions, 0 live refresh tokens; replaying the token → 403 `otp_expired`. [Evidence](docs/architecture/AUTH-READINESS.md#e2-email-link-page-live-test---2026-12-09).
- Open: email logo `/renderlab-mark.svg` 404 (every branded email). Proposed fix: add the mark to `site/` and redeploy the placeholder.
- Next: owner OK for the logo fix; then remaining E2 work is the Stitch app screens/integration.

## Earlier checkpoint - 2026-12-09 (reset email sent)

A real password-reset email is waiting in your Gmail for the `+a9` test account; click its "Reset password" button and set a new password to finish the live test.

- Not sent to `renderlab-qa@gmail.com`: it is an inbox-less account (we don't control that mailbox). Used `faresmohamed260+a9@gmail.com` (`548102c5…`, no 2-step, delivers to the owner's Gmail). `/recover` 200 at 19:29 UTC; email arrived; link = `https://renderlab.faresuniform.uk/auth/confirm?token_hash=<56 hex>&type=recovery&next=/settings/password` (page ignores `next`).
- Finding: the email's logo `https://renderlab.faresuniform.uk/renderlab-mark.svg` is 404 since the site was retired (all branded emails show a broken image). Small fix: add the mark to `site/`.
- Next: owner clicks the link → Confirm → new password; then I check Supabase (recovery used, password updated, sessions revoked) and record.

## Earlier checkpoint - 2026-12-09 (confirm page live)

Email links work again: renderlab.faresuniform.uk/auth/confirm is now a small page with a Confirm button (password reset asks for the new password there), and the future UI plan now lists every screen it needs.

- Vercel `renderlab`: preview `dpl_HbV5UMtG…` checked (headers, files) → production `dpl_97JfNFze…` promoted. Live: `/auth/confirm` 200 with `no-store`, CSP, `no-referrer`, frame deny; root placeholder unchanged; fake link → "Link expired" via real Supabase call; no console errors. Rollback `dpl_834qJpuC…`. Source in `site/` + branch `maintenance/placeholder-20261209`. [Runbook section](docs/architecture/OPERATIONS-RUNBOOK.md#website-and-email-link-page).
- UI map: new 🔵 row "Email-link landing page" with all states (owner: future UI must cover it). E2 → 🟠 in progress.
- Not yet tested: a real email link end to end (needs a real reset/email-change email and the owner typing the new password).
- Next: owner live test (I send a reset email to the QA alias; owner clicks it and sets a password).

## Earlier checkpoint - 2026-12-09 (E2 options)

No change yet: you picked E2; the email links need a page on renderlab.faresuniform.uk, which today is only a Vercel "under development" placeholder, so I've asked how you want that page built before touching the site.

- Facts: Supabase emails link to `https://renderlab.faresuniform.uk/auth/confirm?token_hash=…&type=…`; Vercel returns 404. Placeholder source is not in this repo (Vercel project only). Sign-ups are closed, so today this blocks email change and reset-by-link for the 3 existing users. AGENTS.md: no frontend architecture choice or deploy without owner authorization.
- Recommended: tiny standalone confirm page (plain HTML, no libraries; user clicks "Confirm" so mail scanners can't use the link; calls Supabase verify directly; fixed redirect; no-cache) added to the existing placeholder site. Alternatives: wait for the full Stitch app, or switch emails to codes only.
- Next: owner chooses.

## Earlier checkpoint - 2026-12-09 (B2 complete)

B2 is complete: stopping a batch works live in production (1 image kept, 2 skipped and never started), so the production API milestone is done (13/31).

- Job `a432f2ce…`: stop pressed while the first image was generating; 202 stop_requested (unconfirmed), settled `partial`, parent 1 succeeded / 2 skipped with no job/run IDs, receipt runIds = kept image, PNG delivered. [Evidence](docs/architecture/AUTH-READINESS.md#b2-production-batch-stop---2026-12-09). Limitation: API restart proven on the protected host only.
- Closeout: relay stopped; Modal 5 deployed apps, 0 containers.
- Next: B3 is on hold, so next active item is E2 (`/auth/confirm`, production email) or P1 — owner picks.

## Earlier checkpoint - 2026-12-09 (batch-stop ready)

The batch-stop check (the last B2 item) is ready on the test page as step 5; it needs your sign-in and runs one small 3-image batch.

- Relay `prod_b2_qa.py` step 5 (`/qa/e`, key `batchKey`): submit a 3-image Lite batch once; watch progress until the first image is on the GPU (stage generating, 0 done); one cancel → 202 `stop_requested`, not confirmed; poll until `partial`; app_get parent: ≥1 succeeded, rest skipped with no job/run IDs; receipt runIds = kept images; kept image delivered. Never resubmits; reruns only watch. Anonymous checks 401 / invalid token refused; relay running in background.
- Next: owner runs step 5; record, Modal closeout, stop relay; if it passes, B2 → 🟢.

## Earlier checkpoint - 2026-12-09 (gaps on dashboard)

The audit gaps are now on your dashboard to-do list as six new "P" items (12/31 overall), each linked to the items it overlaps; image delivery joined B3.

- Checklist: P1 library reads (before U3/U4), P2 alerts, P3 dead-worker detection, P4 queue visibility/scaling, P5 progress events (feeds U1), P6 database backups (owner cost decision). B3 absorbs gap 6; B2 row refreshed (only the production batch-stop live check left); B2 "production media delivery" moved to B3. Order renumbered: B2 1 · B3 2 · E2 3 · P1–P5 4–8 · U1 9 · P6 10 · U2–U10 11–19.
- System map: new "Platform gaps" row (P1–P6); runbook gaps and the audit link to their P items.
- Next: B2 production batch-stop live check (owner sign-in + small GPU batch), then P1.

## Earlier checkpoint - 2026-12-09 (mapping proposal)

No change yet: you asked me to add the audit gaps to the dashboard to-do list and map them to existing items; I've proposed how and am waiting for your OK.

- Proposal: image delivery merges into B3; progress events tie to U1; library reads tie to U3/U4; new rows for the rest (reads off the writer, queue visibility/scaling, dead-worker detection, alerts, backups). The dashboard parser accepts any capital-letter ID, so a new group needs no dashboard code change. Milestone count would grow from 25.

## Earlier checkpoint - 2026-12-09 (gap audit)

Audit done against the seven standard patterns: we fully have "never do a job twice"; three are partial (queue/scaling, dead-worker detection, progress); three are missing (reads wait behind renders, images not served from storage, no alerts).

- Owner rejected all single-writer options and asked for an audit only. [Enterprise gap audit](docs/architecture/ENTERPRISE-GAP-AUDIT.md) with file evidence; linked from docs/README. No code changed.
- Also noted: Supabase Free has no point-in-time recovery; history metadata is files scanned by glob.
- Next: owner decides what to do with the gaps.

## Earlier checkpoint - 2026-12-09 (enterprise comparison)

No change: I explained how enterprise systems usually split this (fast API + database for reads, a job queue feeding workers, files from storage); RenderLab already has several of these pieces, and the main difference is that library data lives behind the single writer.

- Mapping given to owner: have — durable receipts in Postgres, idempotency keys, never-replay, R2 archive, owner scoping. Differ — history metadata in Modal Volume files behind one writer; media streamed through API→history; no worker lease/heartbeat (GPU loss detected by polling/timeouts); progress from file times, not worker events; no queue-depth alerts. Read path split (option B) is the step that moves toward the standard pattern. Awaiting owner direction.

## Earlier checkpoint - 2026-12-09 (single writer options)

No change: we're discussing the "one render at a time" finding; I recommend measuring it first, then letting library/media reads bypass the busy writer (renders would still take turns on the one GPU).

- Facts (source): `renderlab-history.history_action` max 1 container, no concurrency, holds for a whole render (~80 s now). Every `/v1/actions` read (catalog, validate, list, get) and every media fetch goes through it, so they wait behind any running render. GPU (`Inference`) is also max 1 container (ComfyUI queue, 64 inputs), so renders take turns anyway; that part is a cost decision (more GPUs), not a bug.
- Options put to owner: A keep (honest "queued"); B read path split (separate read-only history function, reload-only, several containers; writes stay single) ⭐; C/D restructure the writer (large, risky, no throughput gain with one GPU). First step: measure (account B opens the library during account A's render; one small GPU job).

## Earlier checkpoint - 2026-12-09 (stages live-verified)

Progress stages now work end to end on the live API: your second watch saw preparing, generating and saving in order, each close to its usual time, with no blank moments.

- Round 2 job `0df50659a59f47df9eb79fd6273cc0f1`: preparing 32 s (usual 45), generating 34 s (usual 46), saving ~11 s (usual 10), succeeded; 0 polls without progress; signed-out token refused afterwards. [Evidence](docs/architecture/OPERATIONS-RUNBOOK.md#progress-stages).
- Closeout: relay stopped; Modal 5 deployed apps; 1 inference + 1 API container in their idle windows (120 s / 60 s), production, not touched. This session ran 3 small Lite GPU jobs in production in total (fda19363 deleted; 23548f1e and 0df50659 kept in the QA account).
- Next: discuss the single history writer (one render at a time blocks others), then remaining gaps: production batch stop, alerts (dashboard health card), early GPU loss test.

## Earlier checkpoint - 2026-12-09 (stage fix deployed)

The stage fix is live on the production API; step 4 is ready for a second watch, which must now show "generating" with no blank moments.

- Owner go-ahead ("Yes, redeploy"): `renderlab-api` redeployed from clean main @ f962b37. Health 200, anonymous 401, foreign origin 403, preflight 200, openapi 404.
- Check page relay restarted (background). Step 4 round 2: new key `stagesKey2`, round-tagged journal events; passes only if stages are in order, "generating" is seen and no poll lacks progress. One more small Lite GPU job.
- Next: owner runs step 4; record, Modal closeout, stop relay; then the single history writer discussion.

## Earlier checkpoint - 2026-12-09 (stage bug found)

The live stage watch caught a bug: "preparing" and "saving" showed, but "generating" was blank for ~40 s; it is fixed and tested, waiting for your OK to redeploy.

- Owner ran step 4: job `23548f1e8dfb4a18b7012148b6051828` succeeded; seen preparing → saving, 8 polls with no progress during generation. Cause: Modal `Volume.listdir` raises `modal.exception.NotFoundError` for a missing path (checked live), not `FileNotFoundError`. Fix in `job_progress.VolumeReader.mtime` + new test; 259 model-infra tests OK; live read-only check returns None for a missing receipt.
- Relay stopped. Modal: 5 deployed apps; 1 `renderlab-inference` container still up shortly after the job (expected idle window; production, not touched) — recheck.
- Next: owner go-ahead to redeploy `renderlab-api`, then re-watch (needs a fresh stage key and one more small GPU job). Then single history writer discussion.

## Earlier checkpoint - 2026-12-09 (stages deployed)

Progress stages are live on the production API; the test page has a new step 4 for you to watch them on one real job.

- Owner go-ahead ("Yes, deploy it"): `renderlab-api` redeployed from clean main @ 55a6297. Re-check: health 200, anonymous 401, foreign origin 403, preflight 200, openapi 404.
- Check page `http://127.0.0.1:8772` (relay running in background): step 4 signs in account A, submits one Lite job with its own key (`stagesKey` in `prod-b2-plan.json`), records every distinct stage until done, requires the order queued → preparing → generating → saving (subset allowed). Never resubmits; rerun only watches. Anonymous checks: 401 / invalid token refused.
- Next: owner runs step 4; then record stages, Modal closeout, stop relay; then discuss the single history writer.

## Earlier checkpoint - 2026-12-09 (stages built)

Progress stages are built and tested (not deployed yet): a running job now reports "queued, preparing, generating or saving" with the usual time, and I found that one renderer at a time can make other users wait.

- New `model-infra/job_progress.py` (read-only Modal Volume API reads of the committed app record, GPU claim, receipt, batch parent; route cached). `async_jobs.JobStore.status` adds `progress` only for a pending `run`; any error drops the hint, never the receipt. Wired only in production (`build_runtime`), mounted in `production_host.py`. Typical times: A5 warm GPU seconds + observed cold numbers from production job fda19363 (claim→receipt 46 s, ~45 s preparing, ~10 s saving). Read-only volume check on live data confirmed paths and file times.
- Tests: `test_job_progress.py` 10 new; regression gate 258 model-infra tests OK. [Runbook stages](docs/architecture/OPERATIONS-RUNBOOK.md#progress-stages); UI map row now 🔵 (UI wording).
- Finding: `renderlab-history.history_action` is max 1 container without concurrency and holds for a whole render, so other users' library reads and renders queue behind it. Not measured with two users yet. Listed in the runbook gaps; needs owner discussion.
- Next: owner go-ahead to redeploy `renderlab-api` with stages, then a live check (one job, watch the stages). Then the single-writer discussion.

## Earlier checkpoint - 2026-12-09 (stage proposal)

You were right: a 10-minute "taking longer" message is far too slow and sounds clueless, so I replaced it with a proposal for informed progress (named stage + usual time); nothing built yet.

- Owner 2026-12-09 feedback (saved to memory). [UI map](docs/architecture/UI-BACKEND-MAP.md) row changed to 🟠 backend missing: job status only says `submitted`; proposal adds a coarse `stage` (waiting for GPU / warming up / generating / saving) plus per-app typical durations, "slow" = ~2× usual for that stage. Today's production Lite image: ~1 min 44 s from submit to done (cold start included).
- Not built: needs owner OK (backend contract change to job status, then Stitch wording).
- Next: owner decision on the stage proposal; then GPU worker loss topic.

## Earlier checkpoint - 2026-12-09 (job stuck review)

Second runbook gap ("job stuck") reviewed from the user's side: two more missing screens added to the UI to-do list ("taking longer than usual" and "couldn't confirm this render").

- Proposal recorded in the [UI map](docs/architecture/UI-BACKEND-MAP.md): the frontend calls recover automatically once when a job needs recovery (safe, never re-runs), so users never press a recover button. Nothing built; Stitch paused.
- Next: GPU worker loss (third runbook topic), then the three gaps.

## Earlier checkpoint - 2026-12-09 (API down review)

Walking through the runbook gaps one at a time; for "API down" I found two missing screens (an "unavailable" banner and a library load error), now on the UI to-do list.

- Owner asked how users perceive an API outage. Design covers in-flight renders ("Connection lost. Checking on your render…", no auto-retry) but has no app-wide outage message and no library load-failure state. Added both as 🔵 in the [UI map](docs/architecture/UI-BACKEND-MAP.md) for the next Stitch prompt (Stitch paused).
- Next: owner decides on these, then gap discussion continues (stuck job, GPU loss, batch stop, alerts).

## Earlier checkpoint - 2026-12-09 (gap options)

No change: I explained three runbook situations in more detail and proposed how to close its three gaps; waiting for your choice.

- Explained: API down, stuck job, GPU worker loss (proven case = controlled stop after output existed, BATCH-HARDENING run 20261203-192046148-0761).
- Proposed: (1) production batch-stop check (small 3-image Lite batch, owner sign-in); (2) local status-dashboard "production health" card (API health + stuck-job counts via read-only SQL; no new service, no login/startup task); (3) early-kill GPU test on the protected QA host, not production (owner go-ahead; one GPU job). Nothing built.

## Earlier checkpoint - 2026-12-09 (runbook)

The production recovery runbook is written: what to do when the API is down, a job is stuck, a GPU worker dies, a secret breaks, the account worker fails, or an account is abused.

- [docs/architecture/OPERATIONS-RUNBOOK.md](docs/architecture/OPERATIONS-RUNBOOK.md), linked from the docs dashboard and the B2 checklist row (now 🟢). Built from `async_jobs.py` (states, 9 h poll window, 60 s dispatch grace, recover never calls `app_run`), `auth_api.py`, `account_worker.py` and live evidence. One draft claim (worker "resumes from recorded step") was checked against code and corrected: each pass repeats idempotent steps; unsettled runs block a deletion.
- Paper runbook, not a drill. Gaps listed in it: production batch stop, B3 media, no automated alerting, abrupt host loss not live-proven.
- Next: B2 production batch stop live check (needs owner sign-in and a small GPU batch), then decide whether B2 can close with media delivery left to B3.

## Earlier checkpoint - 2026-12-09 (signed-in checks)

All signed-in production checks passed: one image was made and delivered privately, a second account could not see or touch it, and deleting it worked.

- [Results](docs/architecture/AUTH-READINESS.md#b2-signed-in-production-checks---2026-12-09): job `fda193639aaa472e9cafdecacdc6a229` (account A) succeeded in ~2 min; same key reused; B denied everywhere (404/hidden, forged owner 400); delete settled, image 404, repeat delete idempotent; signed-out tokens 401 after each step. DB: 1 job in the hour, 2 attempts (run + delete).
- Modal closeout: 5 deployed apps, 0 GPU containers, 1 idle API container (scale-down); relay stopped.
- B2 remaining: batch stop live check, operational recovery runbook, production media delivery (B3 on hold).
- Next: write the operational recovery runbook (no owner input needed), then the batch stop check.

## Earlier checkpoint - 2026-12-09 (check page ready)

The signed-in production test page is ready at http://127.0.0.1:8772; you sign in for three short steps (make one image, a second account can't see it, delete it).

- Relay `B:/homelab/renderlab-inference/auth-runtime/prod_b2_qa.py` + `prod_b2_qa.html/.js` (same pattern as the hosted QA relays; no proxy token, no token logging, loopback host/origin checks, opt-in `RENDERLAB_PROD_QA=1`). Plan `prod-b2-plan.json` holds one job key + one delete key; journal `prod-b2-journal.jsonl`.
- Offline/anonymous test: page, SDK, config 200; no auth 401; foreign origin/host 403; invalid token stopped at production session check before any job; step 2 refuses before step 1. Journal holds these test lines (no dispatch).
- Step 1 runs one small GPU job (create-image Lite, 1 image, 1024², 8 steps). Ambiguous submit → stop, never resubmit; re-running step 1 only polls.
- Relay is running in the background for the owner. Idle API container from earlier checks gone (0 containers).
- Next: owner runs steps 1–3; then record results, close Modal (apps/containers), stop relay. Batch stop and recovery runbook after.

## Earlier checkpoint - 2026-12-09 (API deployed)

The production API is live and every check that doesn't need a sign-in passed (signed-out refused, other websites refused, your site allowed); the signed-in checks are next and need you.

- Deployed with owner go-ahead: `renderlab-api` `ap-yeEa0SsoMaaHyUPzuKJrvw` from clean main @ 87cdbdb (modal 1.4.2, PYTHONUTF8=1). URL `https://faresmohamed260-main--renderlab-api-api.us-east.modal.run`.
- [Live checks](docs/architecture/AUTH-READINESS.md#b2-production-api-live-checks---2026-12-09): health 200; anonymous/invalid bearer 401; foreign origin 403; production-origin preflight 200 without credentials; foreign preflight 403; no-store/nosniff; docs 404.
- Modal: 5 deployed apps, 1 idle API container (scales down), 0 GPU containers. `tools/status_data.py` NORMAL_APPS += renderlab-api.
- Next: signed-in live checks with existing accounts (two-account isolation, one job + media, own-job delete, batch stop). Needs a small loopback QA page (production allows only the real site as origin, so the check runs server-side or from a page on that origin) — plan it with the owner. Then operational recovery runbook.

## Earlier checkpoint - 2026-12-09 (sign-ups closed)

New sign-ups are now off (your decision, until you say RenderLab is finished): a test sign-up was refused and no account was created; the production deploy is still waiting for your go.

- Supabase dashboard (owner's signed-in browser pane): "Allow new users to sign up" off, saved and confirmed after reload; other switches unchanged. First save attempt missed the button (ref click landed off-target); second save worked.
- Check: `/auth/v1/signup` → 422 `signup_disabled`; SQL: 3 users, 0 created in the last hour. [Evidence](docs/architecture/AUTH-READINESS.md#sign-ups-closed---2026-12-09). Security review cost row now 🟢.
- UI map: new 🔵 "Sign-ups are closed" state for the next Stitch prompt (Stitch paused until the daily limit resets).
- Next: owner go-ahead to deploy `renderlab-api`.

## Earlier checkpoint - 2026-12-09 (sign-up decision)

No change yet: you asked to turn off new sign-ups before the production deploy; I've confirmed my understanding and am waiting for your OK to flip it.

- Owner 2026-12-09: deploy on hold; first disable sign-up for new accounts (Supabase Auth "Allow new users to sign up" off), kept off until the owner declares RenderLab finished. Existing accounts keep signing in. Not changed yet (owner asked for confirmation first).
- Next: on OK, flip the switch, verify (setting off, a test sign-up attempt refused, existing sign-in unaffected), record it, then return to the deploy question.

## Earlier checkpoint - 2026-12-09 (ready to deploy)

The production secret is in place and the security review found no blockers; the public API is ready to deploy when you say go.

- Secret `renderlab-api-production-config` verified by name only: `modal secret list` shows it (created 18:52), and `Secret.from_name(..., required_keys=5 keys).hydrate()` passed. Values never read.
- [Security review](docs/architecture/AUTH-READINESS.md#b2-public-endpoint-security-review---2026-12-09): sign-in, locked/signed-out accounts, ownership, no replay, origin, secrets and input limits all fine. Owner awareness: open sign-up + no quotas = any confirmed account can start GPU jobs. Unscoped own-job deletion gets a live check after deploy.
- Next: owner go-ahead to deploy `renderlab-api` (production_host.py) from main, then live checks (health, anonymous 401, foreign origin 403, preflight, two accounts, one job, own-job delete).

## Earlier checkpoint - 2026-12-09 (helper fixed)

Fixed the copy helper for the database connection value (key 4); you can run it again.

- Owner hit `ConvertTo-SecureString: The input string ' ' was not in a correct format` on `-Field dsn`: the DPAPI hex file ends with CRLF. Helper now trims, decrypts with `ProtectedData.Unprotect` (CurrentUser) and handles UTF-16 or UTF-8 plaintext; prints only the shape (password length or "full connection string"). Optional `-Runtime` path for tests. Verified with synthetic DPAPI blobs in both encodings (correct libpq quoting); the real credential was not decrypted by the agent.
- Next: owner reruns `-Field dsn`, finishes the secret; agent checks it exists (metadata only).

## Earlier checkpoint - 2026-12-09 (secret guide)

Setup guide for the production secret is ready: five values in the Modal dashboard, with a helper that copies each one to the clipboard without showing it.

- New [owner steps](docs/architecture/PROTECTED-HOST-SETUP.md#production-secret-b2-owner-only) and `tools/copy-production-secret-value.ps1` (`-Field publishable|dsn|ca|clear`; Set-Clipboard only, never prints). Tested `publishable` and `clear` only; `dsn` decrypts the owner's DPAPI file and was not run by the agent.
- Next: owner creates `renderlab-api-production-config`; agent then checks it exists (metadata only), then security review, then deploy go-ahead. Recovery runbook can be written meanwhile.

## Earlier checkpoint - 2026-12-09 (production mode built)

The production version of the API is built and tested on this PC (any signed-in user, only from renderlab.faresuniform.uk); it is not live, and going live needs a Modal secret from you, a security review and your go-ahead.

- `auth_api.py`: `production=True` mode and `RENDERLAB_AUTH_MODE=production` runtime config with fail-closed guards. `production_host.py`: new Modal app `renderlab-api` (public ASGI, Supabase bearer only, fixed origin, publishable key only, pinned CA reused from `auth_host.normalize_ca_pem`). QA host `renderlab-auth-qualification` unchanged.
- Tests: new `test_production_api.py` (9: guards, any user submits via receipts, same-key no second dispatch, sync app_run closed, owner isolation incl. cancel/recover, media for signed-in users, anonymous 401, foreign origin 403, CORS preflight without credentials, host config/fixed settings, runtime refuses mixed config). check_regressions: 248 model-infra tests OK.
- No deploy, no secret, no cloud change.
- Next: operational recovery runbook (no owner input); owner creates the `renderlab-api-production-config` secret when ready; then security review and deploy go-ahead.

## Earlier checkpoint - 2026-12-09 (domain decided)

Decision recorded: the app stays on renderlab.faresuniform.uk, so B2 is unblocked; next is building a production mode for the API (code and offline tests only, no deploy).

- Owner 2026-12-09: production domain `https://renderlab.faresuniform.uk`. Read-only check: DNS → Vercel, placeholder page "RenderLab — Under Development" (200), `/auth/confirm` 404 (E2).
- Mapped QA-only gates in `auth_api.py` (creative actions, jobs, media limited to QA UUIDs; QA requires loopback origins) and `auth_host.py` (no browser origins, Modal proxy auth). Plan in the [B2 work list](docs/architecture/AUTH-READINESS.md#b2-production-api-work-list---2026-12-09).
- Next: implement production mode in a separate host with offline tests; any public deploy needs a separate owner go-ahead.

## Earlier checkpoint - 2026-12-09 (B2 blockers)

No change: explained what blocks B2 (only the production web address needs the owner; the recovery runbook can start now).

- Answer given from the [B2 work list](docs/architecture/AUTH-READINESS.md#b2-production-api-work-list---2026-12-09). No code, deploy or data changes.
- Next: owner gives the production web address; meanwhile write the operational recovery runbook.

## Earlier checkpoint - 2026-12-09 (export start reverted)

The "start my export now" code is removed again: you chose Option 2 (daily only), so exports stay on the once-a-day run; B2 continues with the leaked-password review done and the production web address next.

- Owner correction (2026-12-09): the on-demand export start was Option 1 and was built by mistake. Restored the six model-infra files to their state before ef5e842 (it was never deployed; the code stays in git history). Decision stands: exports and deletions only on the daily 02:40 UTC pass, UI copy "usually ready within 24 hours" is final.
- Kept from ef5e842: leaked-password review (Pro plan only, accepted), B2 work list.
- Next: owner gives the production web address (blocks B2 origins and E2); meanwhile write the operational recovery runbook.

## Earlier checkpoint - 2026-12-09 (B2 started)

Backend B2 has started: "start my export now" is built and tested (not deployed yet), and the leaked-password warning is reviewed (Pro-plan only, accepted for now); the Stitch pause now shows on the dashboard.

- Dashboard: new "Paused work" table in AUTH-READINESS, parsed by `status_data.parse_pauses` and shown as a blue ⏸️ card; test `test_paused_work_table` (9/9 dashboard tests). Commit 8a214df.
- B2 on-demand export: `auth_api.py` route `POST /v1/account/exports/{id}/start`, `auth_host.py` `RENDERLAB_EXPORT_START=worker`, `account_worker.py` `run_exports`, `account_worker_app.py` `export_pass` (exports only, 1 container). Tests: 4 route tests, wiring test, `test_run_exports_builds_exports_only`; 41 worker/export/API tests and check_regressions pass. Not deployed.
- Leaked-password protection: Supabase docs say Pro plan only; org plan is Free (read-only check). Recorded as accepted risk; no setting changed.
- Waiting on owner: production domain/origins (blocks the rest of B2 and E2) and a go-ahead to deploy `renderlab-account-worker` + `renderlab-auth-qualification` with the export start.
- Next: after the deploy OK, deploy both apps and check live (anonymous 401, own requested export wakes `export_pass`, worker builds it); then the operational recovery runbook (no owner input needed).

## Earlier checkpoint - 2026-12-09 (Stitch B verified)

Studio prompt B is done and checked (adjustments, undo/redo, before/after, saving, unsaved-edits warning, same tools in Edit Image); prompt C waits until tomorrow because Stitch's daily edit limit ran out.

- B hands-on (snapshot B-after): 10 sliders incl. new Highlights/Shadows/Vignette with values and reset icons; double-click resets; Ctrl+Z / Ctrl+Shift+Z undo/redo; "\\" holds before/after; vignette overlay follows the slider; Save offers "Save as copy" / "Replace original" and shows "Saved to Library"; switching images with unsaved edits asks "Discard your edits?" and Discard resets; Edit Image opens the same Basic Edit panel from its hover toolbar. verify2: 86/86 asset refs, no IDs or functions lost, 33 IDs and 9 functions added.
- Stitch refused prompt C: "Daily credit rate limit exceeded for conversational agent turns." Nothing was sent or changed (C-before snapshot only). Today used F3, A, A2, A3, A4, W, B.
- Next: when the limit resets, run C (prompts/C.txt via run-step.ps1, v2), audit, then D, then E (U10).

## Earlier checkpoint - 2026-12-09 (daily worker)

The account worker now runs once a day instead of every 15 minutes, and the app says exports take up to 24 hours; crop, rotate and resize in the Studio are done and verified.

- Owner decision (2026-12-09): option 2, daily. `account_worker_app.py`: `DAILY_SCHEDULE = "40 2 * * *"` (02:40 UTC), `run(max_items=200)`; new test `test_scheduled_daily_and_drains_queue`; 26 worker/export tests and check_regressions pass. Commit d07290b. Redeployed from main with the owner's go-ahead (security venv, modal 1.4.2; PYTHONUTF8=1 needed for the CLI's console output): same app `ap-LzoRbpIBOSnZQH6HkMI8qN`, history v2 at 16:43; one manual pass of the deployed function returned `{deletions: [], exports: [], expired: 0}`; live apps 4, containers 0 afterwards.
- UI accommodations: Stitch prompt W applied and verified (export "usually ready within 24 hours", "You can close this page…", Preferences "Export ready" note, button "Export in progress" while preparing; deletion text unchanged). Planned: U1 export-ready notification also by email. Docs updated: AUTH-READINESS (U1, worker row now deployed/daily), A9-LIVE-SESSION (D2, T9 needs a manual worker pass), UI-BACKEND-MAP.
- Stitch A series complete: A (crop/straighten/resize), A2 (rounding, 24 px handles, pointer events), A3 (transform order), A4 (root cause: progressiveReveal animation with fill-mode forwards held the transform, which also broke zoom/pan; class removed on animationend). Hands-on: rotate turns and fills the frame, flip mirrors, zoom scales, crop disabled without an image. 86/86 asset refs, no IDs or functions lost at every step.
- Next: Stitch prompt B (adjustments, history, save, Edit Image), then C, D, E (U10).

## Earlier checkpoint - 2026-12-09 (Stitch A in progress)

Prompt A (crop, rotate, resize) is in Stitch and mostly works; I'm fixing the last rotate bug. I also fixed a false dashboard warning and restarted your dashboard.

- Stitch runs go through the WANDA bridge v2 route (conversation_send_message, poll, file_get) with before/after snapshots in B:/homelab/renderlab-stitch-snapshots/2026-12-09-series (v1 download_file returned "service unavailable" this afternoon). Every step so far: 86/86 asset refs, no element IDs or functions lost.
- F3 (style leftovers) done. A applied: crop box with 8 handles, grid, dimming, ratios + swap, Apply/Cancel/Esc, clamped move/resize, straighten with auto-shrink, real size, upscale warning, output size by Save: all pass hands-on. A2 fixed rounding (5120 -> 3200), 24 px handles with resize cursors, pointer events. Rotate still wrong (picture not turned, off-centre): cause is translate(-50%,-50%) applied after rotate in applyStageZoom. A3 sent with the exact fix; also disables crop with no image.
- Dashboard: the server had stopped (no auto-start by owner choice); restarted detached. "Unexpected app renderlab-account-worker" was a stale expected-app list in tools/status_data.py; added the owner-approved D2 worker (ap-LzoRbpIBOSnZQH6HkMI8qN). 8 dashboard tests pass (run from tools/).
- Owner question: account worker runs every 15 min. Options given: hourly now (one-line change + redeploy), later daily + start-on-export-request with B2; no change without owner go-ahead.
- Next: audit A3, then B, C, D, E (U10).

## Earlier checkpoint - 2026-12-09 (v2 connector verified)

The new "Google Stitch v2" connector works, so the old Stitch connector can be removed.

- Owner-pasted result from a new Claude session: v2 connector project_get on projects/11783223975389654191 returned DESIGN_V2, private, owner, remixed; canvas_list returned the "RenderLab — Web App" SCREEN (screens/296e70ae18d741399da5fd3ff43fa7c6/index.html) and the DESIGN.md DESIGN_SYSTEM node. Matches my bridge results exactly; no errors.
- Removing the old connector loses nothing needed: the old route stays reachable through the WANDA bridge (-Endpoint v1), e.g. for v1 download_file full-HTML snapshots with embedded images.
- Next: small F3 for the style leftovers, then A, B, C, D, E (U10) one at a time via v2 with an audit after each.

## Earlier checkpoint - 2026-12-09 (v2 connector not visible)

I couldn't test the new "Google Stitch v2" connector yet: it isn't visible to this session, so the old Stitch connector should stay until it's confirmed.

- session_connectors_status and the account connector list show only "Google Stitch" (id 1a1148a7…, URL https://stitch.googleapis.com, 18 v1 tools). No v2 connector row, enabled or disabled.
- Likely causes: connectors attach when a session starts (this one predates it), or the new connector still needs sign-in / switching on in the composer's + menu.
- Next: owner switches it on or signs in, then a fresh session (or reconnect) runs read-only tests: tools list, project_get, canvas_list, conversation_list on 11783223975389654191.

## Earlier checkpoint - 2026-12-09 (GPT v2 fix confirmed)

GPT's Stitch fix is confirmed: everything on your PC now uses the route that can edit your project by default, and all checks passed.

- Verified in B:/homelab/stitch-mcp: Invoke-Stitch.ps1, sdk/mcp-stdio.mjs, Start-StitchTunnel.ps1 default to https://stitch.googleapis.com/mcp/v2; v1 only via -Endpoint v1 / STITCH_MCP_ENDPOINT=v1 / --endpoint=v1. Backups *.before-v2 for every changed file. tool-catalog.json regenerated (30 v2 tools); README-SDK.md explains V1 vs DESIGN_V2, polling and the misleading precondition error. HTTP timeout 600 s.
- Live read-only tests: bridge default lists 30 tools incl. conversation_send_message; canvas_list shows the Web App screen and DESIGN.md; conversation IDLE; v1 opt-in still lists 18 tools; node sdk/test-stdio.mjs passes; tunnel-client running, /healthz live, /readyz ready. Key scan of changed files and logs: no API key found.
- Still on the old route: the Stitch connector in Claude (claude.ai connector settings, owner-only). Not blocking: I use the bridge.
- Next: small F3 for the style leftovers, then A, B, C, D, E (U10) one at a time via v2 with an audit after each.

## Earlier checkpoint - 2026-12-09 (prompt F via v2)

Stitch edits now work in your original project: the old API route doesn't support canvas projects, the newer v2 route does, and style fix F is applied there with nothing lost.

- Cause: project 11783223975389654191 is a DESIGN_V2 canvas project (migrated). The v1 Stitch MCP endpoint (https://stitch.googleapis.com/mcp, used by the Claude connector and the WANDA bridge/SDK) can read it but answers "Precondition check failed" to edits. The v2 endpoint https://stitch.googleapis.com/mcp/v2 (same key) has canvas tools (canvas_list, file_get, conversation_send_message) and works. A plain update_project (title) via v1 succeeded, proving ownership was never the problem.
- The temporary copy project 9497661806649555325 was deleted on the owner's request (get_project now 404).
- Prompt F (plus the F2 leftovers) sent via v2 conversation_send_message with the screen and DESIGN.md nodes; edited in place. Audit vs the pre-sync snapshot: 90/90 images, all element IDs and script functions kept (scripts +20 chars). Fixed: Home grey cards/text, dropdown menu glass, viewer backdrop, 8px labels, 6px corners, warning/success colours. Leftovers: 17-19px titles in two Home rows, one album-menu 6px corner, several red shades.
- Owner asked for a GPT prompt to switch the Stitch MCP setup (B:/homelab/stitch-mcp SDK/tunnel, bridge) to v2; given in chat.
- Next: small F3 for the leftovers, then A, B, C, D, E (U10) one at a time via v2 with an audit after each.

## Earlier checkpoint - 2026-12-09 (link to copy project)

No change: I sent you the link to the new Stitch project (https://stitch.withgoogle.com/projects/9497661806649555325) and am waiting for your check before prompts A to E.

## Earlier checkpoint - 2026-12-09 (fresh Stitch project)

A fresh Stitch project works: I copied the Web App screen into it unchanged and ran style fix F myself; please look at it in Stitch before I start the edit-tool prompts A to E.

- New project 9497661806649555325 "RenderLab — Web App (API-editable)" (created through the API, not migrated) accepts edits. The old project 11783223975389654191 is untouched and stays as the reference.
- Copy check: downloaded copy is byte-identical to the original (11,454,240 chars, sha256 754b1d70…). Design System in the new project updated to the synced RenderLab DESIGN.md (Inter, cyan accent).
- Prompt F applied, result screen 249c86ca7c2045eea0080332c1fa2a07. Audit: all 90 images, every element ID and every script function kept; script code unchanged. Fixed: dropdown menu glass, 8px slot labels, viewer backdrop, Home card text and titles, status colours. Leftovers: Recent work cards built by script still grey, a few In progress thumbnail tiles, Generate/save buttons still 6px corners (script-rendered), viewer loading state.
- Follow-up F2 for those leftovers was sent but the call timed out; it may still land as a new screen. list_screens returns nothing for this project (API quirk), so it must be checked in the Stitch website or by the result id.
- Next: owner checks the new project; then F2 check, then A, B, C, D, E (U10) one at a time with an audit after each.

## Earlier checkpoint - 2026-12-09 (Stitch API refuses writes)

I couldn't run the Stitch prompts myself: Stitch's API can read this project but refuses every change to it, so prompt F is ready for you to paste instead.

- `edit_screens` with prompt F failed "Precondition check failed" through both the Stitch connector and the WANDA bridge (separate credential). Same error as every Design System write. Reads work; the owner's website edits work. Likely cause: the project is a migrated DESIGN_V2 remix ("MIGRATED COPY of RenderLab — Home (D6)"). Screen unchanged.
- Workflow for this project: I write each prompt and audit after it; the owner pastes it in the Stitch website. Order: F, then A, B, C, D, E (U10). [Prompt F](docs/architecture/UI-BACKEND-MAP.md#audit-web-app-vs-design-system-2026-12-09).
- Option to restore full API control: a fresh (non-migrated) Stitch project holding a copy of the screen; not done without the owner's OK because it moves the working canvas.

## Earlier checkpoint - 2026-12-09 (Design System audit)

The new Design System is in Stitch (I misread the API), and the screen audit against it is done: the screen mostly matches, and 6 small style differences are listed with a fix prompt ready.

- Owner screenshot (2026-12-09) shows the "DESIGN.md" Design System on the canvas with the full synced style; the old migrated one is deleted. The Stitch API still lists no Design System and refuses writes (API gap, not a missing system).
- Audit (read-only, screen unchanged since the edit-tools audit): ~95% on-system. Divergences: Home sections in an older grey style, dropdown menu colour, viewer backdrop, 8px slot labels, 6px corners on a few buttons, status colours without success/warning tokens. Google buttons and 4px key chips are intentional. [Details](docs/architecture/UI-BACKEND-MAP.md#audit-web-app-vs-design-system-2026-12-09).
- Next: on the owner's go-ahead, run prompt F (style consistency) in Stitch myself, re-audit, then A, B, C, D, E (U10) one at a time.

## Earlier checkpoint - 2026-12-09 (old Design System deleted)

The old Design System is gone, but the one you kept is probably the bare system I created (dark, Inter, 12px corners, cyan only), so the full style file still needs pasting in the Stitch website.

- Owner (2026-12-09) deleted the old migrated "Design System" and kept the new one seen in the project. API check afterwards: `list_design_systems` for the project returns nothing; project-scoped `create_design_system` still fails ("precondition"). The kept system is most likely the global asset `assets/18338448625760047786` created earlier with basic settings only; its full style text could not be written by API.
- Next: owner pastes `B:/homelab/renderlab-stitch-snapshots/2026-12-09-pre-sync/DESIGN.md` into that system in the Stitch website (or tells me to audit against the file now). Then audit the screen, report divergences, run prompts A-E/U10.

## Earlier checkpoint - 2026-12-09 (project blocks Design System writes)

Stitch blocks every Design System change in this project through its API, even for a brand-new system, so the style sync needs one step in the Stitch website.

- Owner chose "create a new system" (2026-12-09). `create_design_system` with the project ID failed ("precondition"); without a project ID it succeeded as a global asset `assets/18338448625760047786` "RenderLab (synced 2026-12-09)" (dark, Inter, 12px corners, cyan seed only). Updating it in the project returned "invalid argument". Together with the earlier five failures, every project-scoped Design System write fails, so the cause is this migrated (remixed, DESIGN_V2) project, not the payload. No delete tool exists for the extra global asset; it is harmless and unused. The screen and the original Design System are unchanged.
- Reference style is ready: `B:/homelab/renderlab-stitch-snapshots/2026-12-09-pre-sync/DESIGN.md`.
- Next: owner imports that DESIGN.md into the project's Design System in the Stitch website (or tells me to audit against the file now), then I audit the screen, report divergences, and run prompts A-E/U10.

## Earlier checkpoint - 2026-12-09 (Design System sync blocked)

Layers is now milestone U10 and I own the Stitch loop, but Stitch refused every attempt to update the Design System through its API, so the sync is paused until you choose how to apply it.

- Owner decisions (2026-12-09): layers → **U10** (flatten on save, no new backend); agents may run Stitch edits and Design System updates themselves, preserving the current screen style (AGENTS.md updated).
- Snapshot before any change: `B:/homelab/renderlab-stitch-snapshots/2026-12-09-pre-sync/` (web-app.html, old Design System tokens, new DESIGN.md). Kept outside the repo because Stitch exports stay out of active source.
- Style extracted from the live screen: near-black page with violet glow, dark glass panels rgba(16,20,29,0.75) + white/15 borders, single cyan #22d3ee accent with #001f25 text, 12px controls / 16px cards, Inter 11-14px UI. The old Design System still says slate #1e293b/#334155, 4px corners, 16px body, so it is badly out of date.
- Stitch API results: `update_design_system` returned "invalid argument" 3 times (full theme, minimal theme, alternate asset name); `upload_design_md` succeeded (DESIGN.md node node_1035061767344076979); `create_design_system_from_design_md` failed once (precondition) and timed out once; the Design System is unchanged. The screen was not touched.
- Next: owner chooses how to apply the DESIGN.md (Stitch UI import/paste, or a new separate design system created by API); then audit the screen against it, then prompts A-E/U10.

## Earlier checkpoint - 2026-12-09 (edit tools audit)

The new edit tools and viewer were audited hands-on and are mostly surface-level, so five smaller Stitch prompts (A-E) are ready to fix them one at a time.

- Read-only audit (design served locally on 127.0.0.1:8771 and clicked through; server stopped afterwards): crop has no crop box, rotate doesn't swap the frame, resize numbers do nothing, the Edit Image "Adjust" panel has no code, the viewer can't pan when zoomed, delete closes the viewer, and the mask is wiped when the stage resizes. Preferences and feedback dialog are now in the design. Details: [audit table](docs/architecture/UI-BACKEND-MAP.md#audit-studio-edit-tools-and-library-viewer-2026-12-09).
- Prompts: A crop/rotate/straighten/resize, B adjustments/history/saving + wire Edit Image, C viewer, D masking, E layers. E is new scope and waits for the owner's OK; it flattens on save, so it needs no backend beyond U5.
- Next: owner pastes [prompt A](docs/architecture/UI-BACKEND-MAP.md#prompt-a-crop-rotate-straighten-resize), I re-audit, then B, and so on. Owner decision pending: layers (E). Backend order unchanged.

## Earlier checkpoint - 2026-12-09 (edit tools to Studio)

Stitch built most of the Library/settings prompt, but put the basic edit tools in a Library pop-up; a new prompt moves them into the Studio and adds a Library image viewer.

- Re-audit (read-only, 2026-12-09): albums, favorites, meter removed, notification prompt and blocked state, docs link: done. Missing: Preferences page, feedback dialog, "can't be undone" confirmation. My item 5 never said where the tools go; that ambiguity was mine.
- Owner direction: basic edit tools belong in the Studio (Create and Edit); the Library needs an image viewer. Map updated (albums row, viewer row ⚪, edit tools row, storage meter row removed); U5 note updated.
- Next: owner pastes [the follow-up prompt](docs/architecture/UI-BACKEND-MAP.md#stitch-prompt-edit-tools-in-the-studio-library-viewer-settings-2026-12-09), then I re-audit. Backend order unchanged: B3 (on hold) → B2 → E2 → U1-U9.

## Earlier checkpoint - 2026-12-09 (U1-U9 plan)

Your decisions on the 9 design items are recorded: 9 new UI milestones (U1-U9) are in the plan, so the total is now 12/24, and a Stitch prompt for the Library albums, basic edit tools and settings is ready for you. Decisions ([UI map](docs/architecture/UI-BACKEND-MAP.md#owner-decisions-backend-missing-items-2026-12-09)): folders replaced by albums + favorites (U3, after research on Leonardo, Midjourney, Firefly, Freepik, Runway, Ideogram); notifications in-app + browser push (U1); storage meter removed from the design; standalone uploads (U2); search/sort (U4); basic non-GPU edit tools crop/rotate/flip/resize + adjustments with Save asking copy or replace (U5); auto-select subject (U6); Preferences = Studio defaults + notification settings (U7); feedback stored privately + emailed to owner (U8); Documentation opens a separate docs site (U9); templates gallery kept but deferred. Profile photo row was stale: already built and qualified in A9. Tooling: U workstream added to tools/status_data.py, dashboard columns follow the workstream count (AppTest render OK, 12 / 24), AGENTS.md now says X/N and A/B/E/U, architecture map box relabelled. Map now 🟢72 🟠8 🔵0 ⚪1. Next: owner pastes the [Library/edit/settings prompt](docs/architecture/UI-BACKEND-MAP.md#stitch-prompt-library-albums-edit-tools-and-settings-2026-12-09) into Stitch, then read-only re-audit; backend order stays B3 (on hold), B2, E2, then U1-U9.

## Earlier checkpoint - 2026-12-09 (no security history)

Decision recorded: RenderLab won't show a security history screen and will rely on email alerts plus the signed-in devices list, so the design is no longer missing anything the backend already supports. Map row changed to covered with the owner decision note; `renderlab_security_events` stays backend-only (1-year retention, no UI). Because alerts now carry this job, confirming that the alert emails (password, email, 2-step, Google link changes) actually arrive is more important; still an owner item. Map now 🟢71 🟠9 🔵0 ⚪1. The regression gate failed once on 87fe2dd because a status test required every map state to be present; fixed in 3a2ea7d (zero rows in a state is allowed) and the gate passed. Next: owner decisions on the 9 backend-missing design items; backend NOW stays B3 (on hold), then B2, then E2.

## Earlier checkpoint - 2026-12-09 (security history question)

No change: you asked whether a security history list is normally shown to users; answered in chat (common at large services, optional here). Backend `renderlab_security_events` already returns the owner's last events (sign-ins, 2-step, backup codes, sessions, email, password, profile; kept 1 year). Map stays 🟢70 🟠9 🔵1 ⚪1. Next: owner decides whether to add it in Stitch.

## Earlier checkpoint - 2026-12-09 (sign-in screens re-audit)

The sign-in, sign-up and password-reset screens are now in the Stitch design (all 10 items verified), so only one screen is still missing from the design: a security history list in Account settings. Read-only re-audit of screen node_296e70ae18d741399da5fd3ff43fa7c6: new auth shell views (sign in with incorrect-password and unconfirmed-email states, 2-step with backup-code warning and turn-back-on reminder toast, create account with 15-character and match checks, 6-digit email confirmation with 60 s resend, email-link page with explicit Confirm click plus expired/used state, neutral forgot-password message, new password with signed-out-everywhere result, Google signing-in and error states); menu Sign out now opens sign-in with "You've been signed out."; signing in to a deletion-pending account still goes to the locked screen. Integration note: the sign-in email field is prefilled with a demo address (clear at export). Map now 🟢70 🟠9 🔵1 ⚪1 in [UI-BACKEND-MAP](docs/architecture/UI-BACKEND-MAP.md). No Stitch edits by the agent. Next: optional Stitch prompt for security history; the 9 backend-missing items need owner decisions; backend NOW stays B3 (on hold), then B2, then E2.

## Earlier checkpoint - 2026-12-09 (sign-in prompt ready)

A Stitch prompt for the sign-in, sign-up and password-reset screens is ready for you to paste; nothing else changed. It is in [UI-BACKEND-MAP](docs/architecture/UI-BACKEND-MAP.md#stitch-prompt-sign-in-sign-up-and-reset-screens-2026-12-09) and covers the four UI-missing Auth rows plus the menu sign-out gap (10 items): sign in with errors and busy state, 2-step check with backup code (warns that a backup code turns 2-step off, matching T3), create account with 15-character checks, 6-digit email confirmation with 60 s resend countdown, email-link landing that needs an explicit Confirm click (E2 scanner rule), neutral forgot-password message (no account enumeration), new password then signed out everywhere (E1 behaviour), Google return and error, sign-out lands on sign-in. Map counts unchanged (🟢65 🟠9 🔵6 ⚪1) until the re-audit. No Stitch edits by the agent. Next: owner pastes the prompt, then read-only re-audit.

## Earlier checkpoint - 2026-12-09 (interaction states re-audit)

Both Stitch prompts landed: all 20 missing interaction states are now in the design, and only one small gap is left (menu Sign out shows a toast instead of going to the sign-in page). Read-only re-audit of screen node_296e70ae18d741399da5fd3ff43fa7c6: new panels (stage error cards, connection-lost state, library skeleton, email-pending notice, password email-code step, export preparing/ready/expired, Confirm it's you with 2-step and backup code, Session expired, Disable 2FA code dialog, full-page locked-account screen) plus script states (error toast variant, setButtonBusy spinners, batch Stop with kept count, Deleting overlay with failure toast, new-codes and Disconnect Google confirmations, fresh backup codes on enable). The in-settings Deletion scheduled card is gone. Map now 🟢65 🟠9 🔵6 ⚪1 in [UI-BACKEND-MAP](docs/architecture/UI-BACKEND-MAP.md). No Stitch edits by the agent. Next: owner continues in Stitch (sign-in/sign-up/reset screens are the largest remaining UI gap); backend NOW stays B3 (on hold), then B2, then E2.

## Earlier checkpoint - 2026-12-09 (interaction states audit)

Interaction states for the whole app are now on the dashboard map: 9 already exist in the design and 21 are missing, and two Stitch prompts for the missing ones are ready for you. Method: read-only extraction of the design's scripts (about 40 toasts, 1 generic dialog, hidden panels), compared with each backend flow. Biggest finding: after a deletion request the backend locks the account (only status/cancel work), but the design keeps the app usable, so the design needs a locked-account screen instead. Other gaps: error/success toast styles, busy buttons, a "Confirm it's you" dialog (10-minute sign-in rule plus 2-step), session expired, stage failure/stop/interrupted states, async library delete, email-change pending, the emailed password code, 2FA-off code prompt, Google disconnect refusal, export preparing/ready/expired. Map now: 45 covered, 9 backend missing, 26 UI missing. Prompts: [UI-BACKEND-MAP.md](docs/architecture/UI-BACKEND-MAP.md#stitch-prompts-interaction-states-2026-12-09). No milestone changed (12/15). Next: owner pastes prompt 1, then prompt 2, into Stitch; then I re-audit.

## Earlier checkpoint - 2026-12-09 (interaction gap confirmed)

Nothing changed: you asked whether the Account Settings audit covered interaction states (modals, confirmations, success/error messages, step-up prompts); it did not, and I confirmed the gap before starting. The first audit mapped visible elements and the re-audit only verified the 6 text fixes. Next: on the owner's go-ahead, audit every Account Settings action against its backend flow (confirm, re-auth/2FA prompt, emailed code, loading, success, each backend refusal) and add the missing states to the map plus a Stitch prompt.

## Earlier checkpoint - 2026-12-09 (re-audit)

All 6 design text fixes landed in Stitch and the dashboard map is updated: 36 covered, 9 backend missing, 9 UI missing. I re-audited read-only by diffing the new Stitch HTML against the first audit. Verified: 15-character password text and hint, recovery codes "Generate new codes" + one-time warning + Download .txt, 2FA setup panel (QR placeholder, key, 6-digit verify), deletion text with the 7-day wait + "Deletion scheduled" state + Cancel deletion, Apple removed, FLUX/Z-IMAGE removed from both pickers. Nothing else changed in the design. No milestone changed (12/15). Next: pick the next gap (sign-in/sign-up screens are the biggest UI-missing item) or resume B3.

## Earlier checkpoint - 2026-12-09 (Stitch prompt)

A Stitch prompt for the design text fixes is ready for you to paste into Stitch; I did not edit Stitch. It is saved in [UI-BACKEND-MAP.md](docs/architecture/UI-BACKEND-MAP.md#stitch-prompt-design-text-fixes-2026-12-09). It covers: password minimum 15, recovery codes shown once ("Generate new codes"), a 2FA setup state with QR, deletion locks the account at once and deletes it after 7 days (with a cancel state), remove Apple, remove FLUX/Z-IMAGE. Backend facts checked in model-infra/account-lifecycle.sql (7-day purge). No milestone changed (12/15). Next: owner pastes the prompt in Stitch, then I re-audit and update the map.

## Earlier checkpoint - 2026-12-09 (UI map built)

The dashboard now has a UI-to-backend map: 36 Stitch features are covered, 11 need backend work, and 10 backend features have no screen yet. I made the read-only audit of the latest Stitch design ("RenderLab - Web App", 5 views: Home, Create, Edit, Library, Account) without editing Stitch. Results live in [UI-BACKEND-MAP.md](docs/architecture/UI-BACKEND-MAP.md); tools/status_data.py parses them (`parse_ui_map`, "UI map" summary line), the dashboard shows count cards plus lists, and 2 new tests pass (8 total).
- **Backend missing (🟠):** folders, standalone uploads, storage meter (must not become a quota), notifications, avatar, preset/template galleries, auto-select-subject mask, FLUX/Z-IMAGE models, Apple sign-in (out of scope), Preferences/feedback/docs links.
- **UI missing (🔵):** sign-in, sign-up/confirm, password reset, 2-step prompt + backup code, re-confirm identity, security history, pending deletion cancel, past exports, job cancel/recover, error states.
- **Design text to fix:** password minimum 12 vs backend 15; recovery codes "View codes" (backend shows codes once); "Delete forever" (backend schedules deletion with grace period).
- No milestone changed (12/15). Next: owner reviews the map; B3 stays on hold until the owner resumes it. Re-run the audit when Stitch changes.

## Earlier checkpoint - 2026-12-09 (UI map requested)

Nothing changed: you asked for a new dashboard section mapping the Stitch UI to the backend, and I confirmed my understanding before starting (B3 is on hold). Scope as understood: read-only audit of the current Stitch project (no edits to Stitch), an inventory of every UI element and backend capability in one version-controlled map, and a dashboard section generated from that map (not hard-coded) showing what's covered, what the backend still needs, and what the UI still lacks. Goal: a near drop-in export from Stitch to the repo. Waiting for the owner's go-ahead.

## Earlier checkpoint - 2026-12-09 (A9 complete)

A9 is complete (12/15): the full-deletion test passed, removing only the approved test account and leaving every other account and the 7 job receipts untouched; one small step remains for you: remove the temporary redirect URL in Supabase.
- **X2:** the owner got into `+renderlab-qa` through a password-reset email (link pasted, `verifyOtp` recovery), then requested deletion; the account locked at once.
- **X3:** the test-only admin step moved that one row's `requested_at`/`purge_after` back 8 days, keeping the 7-day check.
- **X4:** one manual `account_worker_pass` returned `finished: true` with the history, storage and exports steps all done. The account's row, identities, sessions, events, profile, exports and deletion row are all 0. The other 3 accounts matched the before-snapshot, and the 7 receipts are intact.
- **Closeout:** the relay was force-stopped, so its proxy token was revoked manually (`renderlab-a9-qa-733d2905`; 0 left; journaled). Leftover test sessions were signed out.
- **Final:** 3 users, 4 identities, 0 sessions, 0 factors, 0 objects, 1 export, 0 deletions, 7 receipts, 27 events. The advisor shows only the existing leaked-password-protection warning. Modal has 4 deployed apps and 1 idle worker container.
- **Follow-ups:** E2 must add `/auth/confirm`; T8 stays off until then; the owner has not confirmed the alert emails; the `548102c5` test account's email is still on the `+a9` address.

Full results are in [AUTH-READINESS](docs/architecture/AUTH-READINESS.md#a9-live-session---2026-12-09). Next milestone: B3.

## Earlier checkpoint - 2026-12-09 (reset path)

The owner doesn't have the `+renderlab-qa` account's password, so we'll get in through "forgot password", which also tests the reset flow live. The test page (outside Git) gained an "Email me a reset link" button (`resetPasswordForEmail`, redirect back to the page). The reset link will hit the missing `/auth/confirm` page, so the owner pastes it into the existing paste-link box (`verifyOtp` type `recovery`), which signs the account in with a fresh sign-in. Then the owner requests deletion.

## Earlier checkpoint - 2026-12-09 (X1)

The owner approved permanently deleting the job-free test account `far…+renderlab-qa@gmail.com` for the purge proof (X1; owner: "Yes, delete it"). It has 0 jobs, 0 exports and 0 sessions. Waiting for the owner to sign in to it on the test page and request deletion (X2).

## Earlier checkpoint - 2026-12-09 (T10)

T10 passed and all owner tests are done. T8 was deferred on purpose.
- **T10:** a fresh sign-in at 05:56, then a deletion request at 05:57 locked the account at once (`account_locked_at_once` true). Cancel unlocked it (`deletion_cancelled_account_unlocked` true). Database: 0 deletion rows, 1 session, and `deletion_requested` / `deletion_canceled` events recorded.
- **Purge target changed:** the inbox-less `ren…` account owns all 7 existing job receipts, so it must NOT be purged (runbook: never touch those receipts; the free option needs a job-free account). The job-free candidates are the email-only `far…+renderlab-qa@gmail.com` account (0 jobs, 0 exports, 0 sessions) and the Google-only account.

Waiting for the owner to name the account to lose (X1).

## Earlier checkpoint - 2026-12-09 (T10 refusal)

T10 retry was refused on purpose: deleting an account needs a sign-in from the last 10 minutes, and yours was from 05:39 (`caller_session(true)` checks the session's latest `mfa_amr_claims` time; the RPC returned 403). The safety rule works. The page now shows the reason, and two failed password sign-ins at 05:53 explain why there was no fresh sign-in. Next: the owner signs in again (latest password, or Google) and retries within 10 minutes.

## Earlier checkpoint - 2026-12-09 (T10 popup)

T10 first try did nothing: the page's "Are you sure?" popup (`confirm()`) is blocked in the app's browser pane, so no deletion was requested (0 deletion rows). The page now asks for a second click within 10 seconds instead. Two password sign-ins also failed, most likely with the pre-T7 password; the existing session is still active. Next: the owner retries T10.

## Earlier checkpoint - 2026-12-09 (T9)

T9 passed: you downloaded your export through the sign-in server's owner-checked link, and the zip opens. Page journal: the relay forwarded `POST /v1/account/exports/<id>/link` with status 200 and `export_download_link` was true. A live attempt to fetch another user's export was not tried; the offline endpoint tests cover it. Next: T10 delete and cancel.

## Earlier checkpoint - 2026-12-09 (T9 half)

T9 first half passed: the worker built your export zip in one manual pass, and it is ready to download for 7 days. Pass result `{exports: [{ready: true, size: 1316}]}`. Database: export `ready`, the artifact path matches `exports/<user>/<export>.zip`, expiry is exactly ready + 7 days (2026-12-16 05:48 UTC), and `export_requested` / `export_ready` were recorded. The account has 0 job receipts, so the zip is small with no history entries. Next: the owner downloads it through the host link and opens it.

## Earlier checkpoint - 2026-12-09 (T7)

T7 passed: both ways of changing the password work. Recent-sign-in change at 05:41; emailed-code change at 05:46 after two expected refusals (under 15 characters, then the same password). Two `password_changed` events. T8 ("require current password") is deferred with the setting left off, because the runbook only allows it once the forgot-password reset works end to end, and reset links currently hit the missing `/auth/confirm` page. Next: T9 export.

## Earlier checkpoint - 2026-12-09 (T7 retry)

T7 code-path retry was refused again, this time because the new password matched the current one (auth log 05:44: 422 `same_password`). That is the expected rule. Next: the owner retries with a different 15+ character password.

## Earlier checkpoint - 2026-12-09 (T7 half)

T7 is half done: the change right after sign-in worked (`password_changed` at 05:41). The emailed-code change was refused only because the new password was under 15 characters (auth log: 422 "Password should be at least 15 characters"), so the length rule is confirmed live. The page now shows refusal reasons for the code path. Next: the owner retries with 15+ characters, getting a new code if needed.

## Earlier checkpoint - 2026-12-09 (T6)

T6 passed: after both pasted links were confirmed, the email switched to the new `+a9` address. Database: no pending change; the email identity now has the `+a9` address and the Google identity is unchanged; `email_changed` was recorded at 05:39. Page: `pasted_link_confirmed_email_change` true twice. The owner still needs to confirm the "email changed" alert arrived. Closeout: offer to switch the email back. Next: T7 (password change, both paths).

## Earlier checkpoint - 2026-12-09 (email link gap)

Found a real gap: the email confirmation links go to `renderlab.faresuniform.uk/auth/confirm`, which shows "page not found" because the website was retired, so for now nobody can confirm an email change, sign-up or reset by clicking the link.
- **Evidence:** the owner's T6 link opened `https://renderlab.faresuniform.uk/auth/confirm?token_hash=pkce_…&type=…` and got a Vercel 404 (`NOT_FOUND`, fra1). Supabase logs show no `/verify` request, and the email change is still pending (`email_change_confirm_status` 0).
- **Cause:** the custom email templates (E1) target a frontend route that no longer exists.
- **Must fix before real users:** the future frontend (or a small trusted confirm route) must implement `/auth/confirm` with `verifyOtp({token_hash, type})`.
- **For this session:** the test page (outside Git) gained a "paste a confirmation link" box. It accepts only https links from that site or the Supabase project, with an allowlisted type, and calls `verifyOtp` in-page. The token is never shown to the agent.

Next: the owner pastes both T6 links.

## Earlier checkpoint - 2026-12-09 (switching account)

The owner chose to switch to a real-inbox test account for T6–T7; waiting for the owner to add the redirect URL, sign in with that account and start the email change. The inbox-less account is set aside for the purge proof.

## Earlier checkpoint - 2026-12-09 (T6 paused)

T6 is paused because the account used for T1-T5 has a made-up email with no inbox, so it can't receive the confirmation emails. Plan: run T6 and T7 on one of the three other test accounts, whose addresses are real Gmail inboxes (two have a password). The inbox-less account is a good candidate for the free purge proof (X1-X4).

## Earlier checkpoint - 2026-12-09 (T5)

T5 passed: removing the photo deleted it from storage (0 objects; `avatar_removed` event; page `photo_removed` true). T1-T5 are all done. Next: T6 email change, which needs the temporary Supabase redirect `http://localhost:8770/**` first.

## Earlier checkpoint - 2026-12-09 (T5 part 1)

T5 (first half) passed: name saved, photo uploaded, replaced and shown to you only; outsiders are refused. Database: 1 object `avatars/<uid>/avatar` (PNG, replaced 05:27), bucket private, 1 named profile, events `profile_updated` and `avatar_changed` x2. Outsider checks with the publishable key and no sign-in: public URL 404 "Bucket not found", authenticated object 400/404 "Object not found", bucket list `[]`. A second signed-in user was not tried live (covered by the part 2 policy suite). Next: owner clicks Remove; then the agent checks 0 objects.

## Earlier checkpoint - 2026-12-09 (T4)

T4 passed: signing out other devices removed the second browser's session immediately. Database: the second session (05:24) is gone; only the test-pane session (05:20) remains; `other_sessions_revoked` was recorded. Page journal: `devices_listed` and `other_devices_signed_out` true. Next: T5 (profile name and photo).

## Earlier checkpoint - 2026-12-09 (T3)

T3 passed: a backup code signed you in without 2-step, turned 2-step off, and the same code could not be used again. Database after use: 0 factors, 0 codes (the `record_factor_change` trigger clears all codes when 2-step is removed, so the runbook's "9 left" was outdated and is corrected), 1 aal1 session, and the events `mfa_removed` and `recovery_code_used`. The page check `same_backup_code_refused_again` logged false only because the reuse is refused with an error ("2-step verification is not on") instead of returning `false`; the code was still refused. Next: T4 (devices, needs a second browser).

## Earlier checkpoint - 2026-12-09 (T2)

T2 passed: 2-step is on and 10 backup codes were created. The database has 1 verified factor, the session at aal2, 10 hashed codes and the `mfa_enabled` and `recovery_codes_generated` events; the page journal shows `test_2step_on_at_aal2` and `ten_backup_codes_shown_once` true. T3 needed a page fix (outside Git): password sign-in automatically stepped up to aal2, but the backup-code path needs aal1. A new "T3 step 1: sign out (keeps test code)" button signs out locally and skips the step-up for the next sign-in. Next: T3.

## Earlier checkpoint - 2026-12-09 (T1)

T1 passed: you signed in on the test page, and the database shows exactly one session and a new `signed_in` event (aal1, 05:16 UTC; events 5 to 6). Next: T2 (2-step and backup codes).

## Earlier checkpoint - 2026-12-09 (session started)

The test session has started: the local test page is open and connected to the live sign-in server, which answered a signed-in health check; waiting for you to sign in (T1). The relay `auth-runtime/a9_account_qa.py` runs on localhost:8770 with one temporary Modal proxy token, which is revoked when the relay stops. Authorized `/health` returned 200 (closing the open D3 check). Two startup fixes were made in the relay (outside Git): the host check now accepts Modal's region label (`*.us-east.modal.run`), and the token is created with `modal.Workspace.from_context()`. Both failed attempts exited before any token was created; none were left over.

## Earlier checkpoint - 2026-12-09 (deployed)

The three A9 pieces are now live in the cloud (history service, account worker, sign-in host), and every after-deploy check passed; next is your test session T1–T10. Deploys were made with the owner's go-ahead ("Yes, deploy now") from `main` @ ec14380, using the security venv (modal 1.4.2):
- **D1 `renderlab-history`:** `list` answers; `account_runs` for an unknown owner returns `[]`; unknown action, extra envelope field and bad owner refused.
- **D2 `renderlab-account-worker`** (`ap-LzoRbpIBOSnZQH6HkMI8qN`, cron */15, max 1 container): a manual pass returned `{deletions: [], exports: [], expired: 0}`.
- **D3 `renderlab-auth-qualification`:** download endpoint on, host holds no R2 key; anonymous `/health` and link calls refused with 401. The authorized health check is not yet done; it happens at session start via the QA relay's temporary proxy token.

Live afterwards: 4 deployed apps (inference, history, auth-qualification, account-worker). 1 idle worker container remained from the manual pass and will scale down. No data changed.

Owner pre-step before T6/T7: add the temporary redirect `http://localhost:8770/**` in Supabase URL Configuration. Next: owner signs in on the QA page for T1–T10, then the free purge X1–X4.

## Earlier checkpoint - 2026-12-09 (setup complete)

Your key works: a read-only check from inside Modal confirmed the worker can reach Storage, the database, the image store and the history service. Nothing is deployed, and setup is complete. Owner O1 is done: Modal secret `renderlab-account-worker` exists with `RENDERLAB_SUPABASE_SECRET_KEY`, and `renderlab-account-worker-db` with its two keys.

New read-only `preflight` function and local entrypoint in `model-infra/account_worker_app.py`, run with `modal run --env main model-infra/account_worker_app.py::main` using the security venv (modal 1.4.2). Every check passed:
- secret key format;
- Storage API accepts the key, and the avatars bucket is private;
- DB login as the worker, 0 expired export files;
- R2 presign builds;
- `renderlab-history.history_action` found.

The first attempt with the modal 1.7.0 qualification-cli venv was refused by Modal before building (`image builder 2024.10 no longer supported`); nothing ran.

Closeout: temporary apps `ap-TZJt4aruBPCYXgalRg6ILy` (refused) and `ap-T0GIi7EsQKHd5jpeUwFw9l` (preflight) are both stopped with 0 tasks. Live: 3 deployed apps (inference, history, auth-qualification), 0 containers. No data changed.

Next: with the owner's go-ahead, deploys D1–D3, then session tests T1–T10 and the free purge X1–X4.

## Earlier checkpoint - 2026-12-09 (key name)

Nothing changed: Supabase key names only allow lowercase letters, digits and underscores, so the secret key is named `renderlab_account_worker`. The Modal secret name `renderlab-account-worker` is unchanged. Waiting on owner O1.

## Earlier checkpoint - 2026-12-09 (setup reduced to one step)

Your remaining setup is down to one 3-minute step: create a Supabase secret key and paste it into one Modal secret. I removed the R2 key step and made the test decision; I'm not allowed to handle secret keys myself, even with permission.
- O3 is removed. The new non-web Modal function `export_download_link` in `account_worker_app.py` presigns with the existing `renderlab-r2` secret. The host calls it after its own ownership check (`RENDERLAB_EXPORT_LINKS=worker`, set by `auth_host.py`) and holds no R2 key.
- O4 is merged into O1. The owner secret `renderlab-account-worker` now needs only `RENDERLAB_SUPABASE_SECRET_KEY`; the project ref is a code constant.
- Decision X4: free option, purging a job-free test account; no paid GPU run.

Tests: 56 auth/worker tests pass, including a new wiring check that the host never sees R2 keys. Nothing deployed. Next: owner O1, then the session.

## Earlier checkpoint - 2026-12-09 (worker login created)

The worker's database login is set up: I created it as you approved, and the password exists only encrypted on this PC and in a Modal secret. Setup step O2 is done:
- `renderlab_account_worker` is now LOGIN, connection limit 3, statement_timeout 15s.
- The random password was generated locally by `auth-runtime/a9_worker_credential.py` and stored DPAPI-encrypted as `auth-runtime/account-worker-credential.dpapi`. Only its SCRAM-SHA-256 verifier was sent to the database, and the verifier file was deleted. The password was never displayed, committed or logged.
- Modal secret `renderlab-account-worker-db` (DSN + pinned CA) was created in `main`, and both keys are confirmed.
- Probe over the pooler (verify-full, pinned CA): logged in as the worker; `auth.users`, `storage.objects`, the deletion table, job receipts and `request_deletion` were all refused; nothing due and no export waiting (state unchanged).
- `account_worker_app.py` now reads two secrets: `renderlab-account-worker-db` (done) and the owner's `renderlab-account-worker` (Supabase ref + secret key, not created yet).

Rollback: `ALTER ROLE renderlab_account_worker NOLOGIN` and delete the secret. Still waiting on the owner: O1 (Supabase secret key), O3 (read-only R2 key), O4 (2-key Modal secret), the GPU-run decision and timing. Nothing deployed.

## Earlier checkpoint - 2026-12-09 (no-change explanation)

Nothing changed: I explained what the "worker's database login" decision (setup step O2) means.

## Earlier checkpoint - 2026-12-09 (A9 live-session prep)

Prep for the A9 live session is done: the "download your export" link, the local test page, a re-check of all 39 deletion checks and a "before" snapshot are ready; the session itself still needs you.
- **P1:** `POST /v1/account/exports/{id}/link` in `model-infra/auth_api.py`, with `SupabaseIdentity.export_record` in `auth_boundary.py`. It is owner-checked through the caller's own `renderlab_exports()` and the file path is derived from the verified identity. The link is presigned up to the 7-day expiry. It stays off until the host gets a read-only R2 token (new owner step O3). `auth_host.py` now ships `account_worker.py`. Tests: `test_export_link.py` (7); 55 auth/worker tests pass.
- **P2:** loopback page `auth-runtime/a9_account_qa.{py,html,js}` (outside Git, port 8770) covers T1–T10. It loaded in the browser pane without console errors; wrong-host and origin-less posts were refused. The relay is stopped and no journal was written.
- **P3:** part 3a suite re-run, 39/39.
- **P4:** baseline in `auth-runtime/a9-baseline.json`: 4 users, 5 identities, 0 sessions/factors/objects/profiles/codes/deletions/exports, 7 receipts, 5 events, worker role cannot log in; Modal 3 apps, 0 containers.

Nothing deployed and no settings changed. Next: the owner's setup O1–O4 and the three decisions in the [runbook](docs/architecture/A9-LIVE-SESSION.md), then deploys and tests.

## Earlier checkpoint - 2026-12-09 (A9 live-session plan)

The A9 live session is planned: a step-by-step runbook now lists what I prepare, what you set up (about 10 min) and what we test together; nothing was run or changed live. The [runbook](docs/architecture/A9-LIVE-SESSION.md) covers:
- Agent prep, no owner needed: P1 host export-download endpoint, P2 loopback QA page, P3 re-run the 39-check part 3a suite, P4 baseline.
- Owner setup: O1 Supabase secret key, O2 worker role credential, O3 `renderlab-account-worker` Modal secret.
- Deploys: history update, worker, host.
- Tests T1–T10, all flows, owner signs in. Then a throw-away account purge (X1–X4), rollback rules and closeout.

Open owner decisions:
- Who sets the worker credential: the agent via the DPAPI job-writer pattern, or the owner.
- Whether to prove job deletion with one small paid GPU run, or purge a job-free account.
- When to run the session.

No database, Modal or setting changes this turn. Next: P1–P4 prep (no owner needed), then the session.

## Earlier checkpoint - 2026-12-09 (A9 part 3b)

A9 is now fully built: the worker that deletes accounts and builds data-export zips is written and tested, but not deployed. All that remains for A9 is one live session with you. Part 3b adds:
- `model-infra/account_purge.py`, wired into `history_action` as `account_purge` / `account_runs`. It covers every run of the account and uses only the existing safe delete paths. Unsettled runs are reported and never forced. Browser requests cannot reach these actions.
- `model-infra/account_worker.py`, which runs the deletion steps (history, photo via Storage API, export files, finish) and builds the export zip. The zip holds the account snapshot plus each run's record, original inputs, outputs and the profile photo. It goes to private R2 with a hash-checked PUT, and links never outlive the 7-day expiry. It also cleans up expired exports.
- `model-infra/account_worker_app.py`: a Modal cron every 15 min, 1 container, no web endpoint. **Not deployed.**
- Migration `renderlab_account_worker`: role `renderlab_account_worker` is NOLOGIN and can call only the worker steps. Export claim and completion are refused for accounts being deleted.

Checks: 18 offline tests, including the AWS SigV4 published vectors; rolled-back live suite 12/12; regression gate passes; advisor unchanged. The part 3a suite was not re-run after the export-guard change; the new 12 checks cover the changed functions.

Next (owner live session):
1. Provision the worker credential and the `renderlab-account-worker` Modal secret.
2. Deploy the `renderlab-history` update and `renderlab-account-worker`.
3. Wire the host export-download endpoint.
4. Exercise every A9 flow for real, including one full purge of a throw-away test account.

[Evidence](docs/architecture/AUTH-READINESS.md#a9-part-3b-cleanup-and-export-worker---2026-12-09).

## Earlier checkpoint - 2026-12-09 (A9 part 3a)

A9 part 3a is live: account deletion (locked at once, 7-day grace, cancellable) and data-export requests passed 39 of 39 database checks; the cleanup/export worker (part 3b) is next. Migration `renderlab_account_lifecycle` adds:
- Deletion request, cancel and status RPCs. A request needs a recent sign-in (AAL2 with 2-step), signs out other devices, and makes `session_active` refuse the account everywhere. Cancel works only before the purge starts.
- Export request/list RPCs (one in progress at a time; repeat requests return it) and a secret-free `account_snapshot`.
- Worker steps (claim/record/finish purge; claim/complete/fail/clear export), granted to **nobody** until part 3b. Finishing is refused unless history, storage and export cleanup are confirmed, no photo/export file remains and every job receipt is settled (never forced).
- Hourly cron `renderlab-export-expiry` for the 7-day link.

Checks: rolled-back suite 39/39 on the first run; 9 offline tests in CI; advisor unchanged. Live: 4 users, 0 sessions, 0 deletion requests, 0 exports, 7 job receipts unchanged. Next: A9 part 3b, a least-privilege Modal worker that removes Modal history/R2 media, the Storage photo and export files, and builds the export zip with original images; then one owner live session for all of A9. [Evidence](docs/architecture/AUTH-READINESS.md#a9-part-3a-account-deletion-and-data-export-database---2026-12-09).

## Earlier checkpoint - 2026-12-09 (A9 part 2)

A9 part 2 of 3 is live: profile name, a private profile photo, and safer email/password changes passed 33 of 33 database checks. Migrations `renderlab_account_profile` and `renderlab_account_profile_ascii_name_rule` add:
- `renderlab_profile()` / `renderlab_profile_update()`. Names are 1–50 visible characters; invisible and text-direction characters are refused (11/11 name-rule check).
- A private `avatars` bucket (PNG/JPEG/WebP, 2 MB, one file per account). Owner-only policies require a verified session; a 2-step account must be at AAL2.
- History triggers for profile, photo, email and password changes.

Supabase setting changed today: **secure password change ON**. Already on: secure email change, password/email-changed alert emails, 15-character minimum. "Require current password" is deliberately left off until the live session proves the reset flow still works.

Limits: the Storage service checks the declared type, not the bytes; no server re-encode. Photo removal at deletion must use the Storage API. Real GoTrue/Storage calls are not yet exercised.

Checks: rolled-back suite 33/33 (dry run 31/33 due to a same-statement read in the test); 9 offline tests in CI; advisor unchanged. Live: 4 users, 5 identities, 0 sessions, 0 objects. Next: A9 part 3, data export and 7-day-grace deletion, which needs a Modal/R2 + Storage cleanup worker; then one owner live session for all of A9. [Evidence](docs/architecture/AUTH-READINESS.md#a9-part-2-profile-photo-and-emailpassword-changes---2026-12-09).

## Earlier checkpoint - 2026-12-09 (A9 part 1)

A9 part 1 of 3 is live: 2-step backup codes, a devices list with sign-out, and a 1-year security history all passed 32 of 32 database checks. Owner decisions (2026-12-08): 7-day grace before account deletion; export includes everything (zip, 7-day link); 10 one-time backup codes; 1-year history. Supabase has no recovery codes, so migration `renderlab_account_security` adds hashed single-use codes. A code used at AAL1 removes 2-step factors and other sessions, and 5 wrong codes lock entry for 15 minutes. It also adds a device list with revoke-one/revoke-others, history triggers on `auth.sessions`/`auth.mfa_factors` that never block sign-in, and a daily pg_cron retention job. The rolled-back live suite passed 32/32 and the 9 offline tests are in CI. The advisor is unchanged (pre-existing leaked-password warning only). Live state: 4 users, 5 identities, 0 sessions, 0 factors, 0 codes. Not yet exercised by a real GoTrue sign-in. Next: A9 part 2, profile/avatar and secure email/password changes. Part 3 (export and 7-day-grace deletion) needs a Modal/R2 cleanup worker. [Evidence](docs/architecture/AUTH-READINESS.md#a9-part-1-account-security---2026-12-09).

## Earlier checkpoint - 2026-12-08

A8 (Google sign-in + 2-step verification) is complete: once 2-step is on, a Google login alone is refused, and Google plus the 2-step code is allowed. The owner signed in with Google twice. The loopback QA page enrolled a temporary TOTP factor and computed its codes in-page (RFC vector verified). All 14 checks passed: AAL1 Google login refused after enrollment; AAL2 allowed; factor removal at AAL1 refused by Supabase (`AAL2 required to unenroll verified factor`); A7 link grant refused at AAL1 and passing the session gate at AAL2; global logout revoked. Closeout: 0 factors, 0 sessions, 4 users, 5 identities, 0 grants; server stopped; temporary redirect removed and 2 production redirects kept. The production OAuth callback route moves to E2 (needs the frontend). Milestones 11/15. Next: A9 account settings and management. [Evidence](docs/architecture/AUTH-READINESS.md#a8-google-and-mfa-live-qualification---2026-12-08).

A7 (account linking) is complete: in a real Google test, removing Google without RenderLab's approval was blocked, while approved removal and re-linking both worked on the same account. With Supabase manual linking enabled, the owner signed in with Google once. The direct provider unlink was rejected by the database trigger (Postgres log: `renderlab_link: identity unlink requires a recent RenderLab grant`). The granted unlink and granted Google re-link both succeeded with the same owner and Google provider ID, and global logout revoked the old token. Database check: 4 users, 5 identities, 0 sessions. A leftover same-email link grant was deleted. The QA server is stopped and the temporary localhost redirect removed (2 production redirects preserved). Manual linking stays enabled as the guarded release. Different-email link/bypass is proven by the rolled-back DB suite only (no spare Google account). Milestones now 10/15. Next: A8 Google sign-in and MFA integration. [Evidence](docs/architecture/AUTH-READINESS.md#a7-final-google-link-and-unlink-qualification---2026-12-08).

A7 (account linking) is in progress: a new database guard now blocks any sign-in method being added or removed without a fresh RenderLab check, and it passed 33/33 live tests. Applied migration `renderlab_account_linking_guard` adds BEFORE INSERT/DELETE/UPDATE triggers on auth.identities, so direct Supabase provider calls are covered too. A link/unlink needs a single-use, 10-minute grant from `public.renderlab_identity_grant`, which requires an active session, a server-recorded sign-in within 10 minutes, and AAL2 when MFA is enrolled. The last usable method is re-checked in the trigger. Ownership is enforced and identities cannot be re-parented. Unlinking revokes other sessions. Supabase linked/removed security emails were confirmed on. The rolled-back synthetic suite passed 33/33 as a dry run and again after applying; 4 users and 5 identities were unchanged; 9 offline tests were added; regressions passed. Supabase "Allow manual linking" stays OFF. Next: a real Google link/unlink end-to-end QA (needs owner sign-in and a temporary localhost redirect), then enable manual linking to complete A7. [Evidence](docs/architecture/AUTH-READINESS.md#a7-account-linking-guard---2026-12-08).

Explained A7 (account linking) to the owner; nothing changed. Read-only turn: no code, cloud or milestone change. Next: A7 when the owner says go.

B1b (Execution reliability) is complete: two real jobs queued, survived a lost response and a reconnect, and settled once each with verified images. Live hosted qualification on protected host v9 with the designated QA user (owner signed in manually; agents may not enter passwords on hosted sign-in). Each of two distinct keys was submitted once (receipts e06104da…, f9168356…) and both were listed pending before polling. They queued behind the single GPU worker. One real authenticated GET response was discarded and recovered on attempt 2 by the bounded read helper. Receipts were restored from the journal, and private archive checksums matched. Independent database check: exactly one run attempt per new job, 5 original jobs and 9 attempts unchanged, zero sessions. Logout denial passed. Relay stopped, token revoked, 3 deployments, 0 containers. Relay startup now retries only its read-only proxy health probe while a new token propagates; two undispatched starts are archived. Milestones now 9/15. Next: A7 account linking (design and offline safeguards first; manual linking stays disabled). [Evidence](docs/architecture/AUTH-READINESS.md#b1b-final-live-queue-and-reconnect-qualification---2026-12-08).

The dashboard now has a full system map that colors each part live, being built, or planned. tools/architecture.py renders a GPT-style dark architecture of the clients/identity, protected API host, creative app layer, Modal CPU, A10G GPU and storage. Box colors follow checklist milestone IDs, and mixed states show amber. Facts checked in code: A10G, max 1 worker, scale to zero; 8 apps; protected host and history on Modal CPU; receipts schema v2. Saved as editable docs/visuals/system-architecture-status.svg and indexed. Six tools tests check the status rules, that every mapped milestone ID exists, and that the committed SVG is current. No milestone, backend or cloud change.

Removed the old Claude OS experiment from the PC; RenderLab itself is unchanged. The owner identified the unknown 8501 Streamlit as Claude OS (B:\AgenticOS, "WANDA Agentic OS", 523 MB). It ran a dashboard plus a runner that launched headless Claude Code with acceptEdits on daily and weekly schedules. Owner chose full deletion with no backup, which permanently removed its vault notes and an unpushed retired-frontend RenderLab worktree commit 78c498c (branch fix/create-phone-first-screen, never on GitHub; retired UI stays retired). Two tasks ran elevated, so an owner-approved admin script unregistered all 5 tasks, stopped runner pid 12624 and deleted the folder. Verified: 0 tasks, folder absent, 8501 closed, no references in Claude config or desktop. No RenderLab source, cloud or milestone change.

PC cleanup: closed the unused RenderLab B1b test page and revoked its cloud access token; nothing was sent, so the test must be set up again later. At the owner's request, stopped the B1b relay (pids 41048/50140, port 8769) before any dispatch. Journal ended at ready, so there were no receipts or GPU work. Revoked exact temporary proxy token from the journal using auth-runtime/modal-qualification-cli (the security-venv SDK lacks modal.Workspace), verified absent and journaled proxy_revoked. Also stopped non-RenderLab leftovers that FIBO Studio does not depend on: Fibo-2.0-Local android-app Vite dev page (4178) and its headless QA Brave (9241, 7 processes). Kept FIBO Studio 7865 and its ComfyUI backend 8192 (owner uses them), the fares-uniform-v2 staff UI dev server 3201 (separate active project), the WANDA MCP server 18784 used by wanda-openai-tunnel, the status dashboard 8790, and an unidentified Streamlit on 8501 (runs in session 0, origin not found). B1b remains in progress. Next: when the owner is ready, re-prepare the queue/reconnect relay with a new token, then sign in and test.

Agents now update the dashboard every turn; no project progress changed. Added the every-turn dashboard rule at the top of AGENTS.md: checklist table, plain first handoff sentence (shown as "Latest update"), `python tools/status_data.py` verification and a compact visual status in each reply. The dashboard now shows that latest-update line under "Your move". No milestone, backend or cloud change. Next remains the owner's B1b QA sign-in.

Owner status dashboard added: owner (ADHD) needs an abstracted, visual status they can trust without reading agent reports. Local read-only Streamlit page at http://127.0.0.1:8790 via tools/status-dashboard.ps1 (dedicated dashboard venv, pinned streamlit 1.40.2; security venv untouched; port 8501 was already used by an unrelated process, left alone). Milestones and progress are parsed from the AUTH-READINESS checklist, so keep that table accurate. Live tiles: git sync, GitHub CI, Modal apps/containers and local QA relay plus latest journal event (event names only, no secrets). Three new parser tests; all 236 Python regressions and docs passed. No backend, cloud, account or Stitch change. B1b queue/reconnect relay still listening on 8769 with journal at ready (not dispatched). Next: owner QA sign-in for B1b as below. Owner declined auto-start (2026-12-08): they start the dashboard manually. Do not add login or startup tasks.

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
