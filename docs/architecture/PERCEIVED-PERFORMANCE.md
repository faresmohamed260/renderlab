# Perceived Performance Engineering — source of truth

> 🟡 **Backend built offline (2026-12-13), $0, nothing deployed.** The owner approved PP1–PP9 and made the final PP3/PP4/PP5/PP6 decisions on 2026-12-13 ([decisions](#owner-decisions-2026-12-13)). The Stitch designs were updated for review ([designs](#ui-designs-google-stitch)). This page records status, evidence, verification and gaps for each item. Method: the same as [RENDER-FMEA](RENDER-FMEA.md). Use platform features first, measure everything, never invent a progress figure, ETA or state, and prove behaviour with tests.
> Labels: ✅ verified · 🟡 built, live proof at P7 · 🔵 frontend (app not built yet) · ⏸️ waiting for an owner decision · ❔ unknown. **⚙️ actual** = the work itself gets faster. **👁️ perceived** = the wait feels shorter or clearer, but the work takes the same time.
> Background: [investigation](PERCEIVED-PERFORMANCE-INVESTIGATION.md) · [PP1–PP9 proposals](PERCEIVED-PERFORMANCE-PROPOSALS.md) · [PP4 queue position](PP4-QUEUE-POSITION.md) · [P7 live checks](P7-ACCEPTANCE.md#6-perceived-performance-pp1pp9)

## At a glance

| PP | Owner decision (2026-12-13) | Status | Kind |
|---|---|---|---|
| PP1 | Stage progress from real backend events | 🟡 Built and tested offline | 👁️ perceived (and ⚙️ one fewer Modal read per poll) |
| PP2 | End-to-end timing across the backend and frontend | 🟡 Backend built · 🔵 browser marks | Measurement only |
| PP3 | "ETA: 20–50 seconds" from measured ranges; omitted without evidence | 🟡 Built, **switched off until P7 data** (decided: no provisional numbers) | 👁️ |
| PP4 | "2 earlier requests waiting", updated live | 🟡 Built · wording approved · live count over Realtime | 👁️ |
| PP5 | "Slower than usual" from measured stage times, independent of timeouts | 🟡 Built, **switched off until P7 data** (decided: no provisional numbers) | 👁️ |
| PP6 | **Supabase Realtime** (chosen over adaptive polling) | 🟡 Built and tested offline ([below](#pp6-supabase-realtime)) · migration not applied | ⚙️ + 👁️ |
| PP7 | Instant feedback and skeletons as app-wide standards | 🔵 Standard written · 🎨 in the Stitch design system | 👁️ |
| PP8 | Per-image progress, previews, cancel feedback and errors | 🟡 Built and tested offline · 🔵 display | 👁️ |
| PP9 | Progressive reveal, blur-to-sharp, thumbnails, lazy load, prefetch, cache, stable layout | 🟡 Stored sizes in the API · 🔵 the rest | 👁️ (⚙️ for thumbnails) |

**Waiting on you:** [review the updated Stitch designs](#ui-designs-google-stitch). **At P7 (your setting):** turn off Realtime "Allow public access". **Live proof:** P7, once spending is authorized.

## What was built (offline)

| Piece | File | What it does |
|---|---|---|
| Event timeline | [`render_queue.py`](../../model-infra/render_queue.py) `timeline` column, `mark`, `timeline` | Records the **first** time each image reaches each event: `spawned`, `prompt_done`, `published`, `pool_wait`, `gpu_accepted`, `rendering`, `first_preview`, `image_ready`, `recorded`, with `admitted` = row created. Written inside the existing writes (stage, progress, spawn, rendered), so no extra transaction per event. Unknown events are refused |
| Writer marks | [`history_app.py`](../../model-infra/history_app.py) `_mark`, `_log_timeline`, `_overtaken` | Records `published` and `prompt_done` after the prompt is published, `pool_wait` when the pool is full, one `render_timeline` log line per image (seconds after admission), and `earlier_waiting` on each `gpu_accepted` log (PP4 option C: did Modal serve in submit order?). A failure here is logged and never affects the render |
| Order cross-check | `history_app._watch_pool_stats` | Logs `queue_count_drift` when Modal's backlog differs from our count of waiting calls (PP4 D′). No extra Modal call |
| Stage rules | [`perceived.py`](../../model-infra/perceived.py) | Stages `preparing → waiting_for_gpu / starting_gpu → waiting_in_batch → generating → saving → done`, each taken only from a recorded event. Measured segments (prep, start, render, save). ETA ranges and slow flags come from quantiles and only exist when `ETA_POLICY` is set. It is **unset** until you decide |
| API reads | [`render_progress.py`](../../model-infra/render_progress.py) | Gets the owner's rows by action key, the confirmed waiting count, and recent successful samples. Owner-scoped, read role only |
| Job progress | [`job_progress.py`](../../model-infra/job_progress.py) | Replaces the old-path claim reads (finding G1) and the old "usually takes" times (G2). Per image: `stage`, `stageSince`, `step/total`, `eta`, `slow`, `waiting.ahead`, `imagesAhead`, `outcome`, `error` |
| Cancel feedback | [`async_jobs.py`](../../model-infra/async_jobs.py) `image_cancel_states` | Per image: `requested` → `confirmed` / `finished_first` / `not_applied`, from the saved cancel and the real outcome |
| Removed guesses | `async_jobs.queue_ahead`, `auth_api.writer_backlog` | The serial-render queue estimate (G3) is gone. It assumed one GPU |
| Stored sizes | [`library_index.py`](../../model-infra/library_index.py) | Each library output carries `sizes.thumb/preview` (pixels) **only when stored**, so the app can reserve the box before the image loads. No new image processing |
| Migration | [`perceived-performance.sql`](../../model-infra/perceived-performance.sql) | `timeline` column with size/JSON check, read grants for the API role, two partial indexes. **Not applied** (P7 step 0) |
| Live events (PP6) | [`progress_events.py`](../../model-infra/progress_events.py), `render_queue.RenderQueue(publish=…)`, [`perceived-performance-realtime.sql`](../../model-infra/perceived-performance-realtime.sql) | Sends one small per-image message on each real state change, inside the same transaction. See [PP6](#pp6-supabase-realtime). **Not applied** (P7 step 0) |

### Real-event mapping (PP1)

| Stage shown | Recorded event that starts it | Data shown |
|---|---|---|
| `received` | Receipt only; the writer has not reserved it | — |
| `preparing` | Writer reservation / render row admitted; prompt not published | ETA (policy) |
| `waiting_for_gpu` | Published and the pool is at its GPU limit | `waiting.ahead` = confirmed earlier waiting requests (PP4) |
| `starting_gpu` | Published, the pool has room, the GPU has not accepted | ETA (policy) |
| `waiting_in_batch` | GPU accepted the call, this image not started | `imagesAhead` (exact: one GPU renders a batch in order) |
| `generating` | `rendering` event | `step/total` from the GPU's own steps; ETA (policy) |
| `saving` | Image ready, record not finished | — (the image is already on screen) |
| `done` | Settled | `outcome`, `error {code, message}` |

### Why no ETA in two stages (PP3/PP4)

| Stage | Why there is no ETA | What would make one honest |
|---|---|---|
| `waiting_for_gpu` | It depends on when *other* renders finish. We do not model GPU turnover, and Modal's order is not documented (N3) | P7 data on how long a full pool takes to free a GPU, plus the order check (option C) showing submit order holds |
| `waiting_in_batch` | It depends on the images ahead on the same GPU | Sum of the measured render times for `imagesAhead` images. Not built: it is a policy choice for after P7 data |

## Verification (offline, 2026-12-13)

| Test | What it proves | Result |
|---|---|---|
| [`test_perceived.py`](../../model-infra/test_perceived.py) `PureLogic` (8) | Stage mapping only from recorded events; segments exclude queue waits; ETA needs a policy and enough samples; ETA counts down and disappears past the measured upper bound; slow flag from the median; policy is unset in production | ✅ |
| `QueueTimeline` (2) | Events written once (first wins) inside existing writes; unknown events refused; the order measurement ignores canceled calls; stale rows stop counting after `GPU_CALL_LIMIT_SECONDS` | ✅ |
| `ApiReads` (7) | Real SQL run on SQLite: the waiting count includes only earlier, not-canceled, other-group calls; owner isolation; every single-image stage; a batch with independent image states and an exact place on the GPU; ETA only with a policy and samples; **a database read failure drops progress instead of guessing** | ✅ |
| `EndToEndTimeline` (2) | A whole render through the real `_render_direct`/`_deliver` (Modal, R2 and writer stubbed) records all 9 events, logs `earlier_waiting` and `render_timeline`; a failing database never affects the render | ✅ |
| [`test_job_progress.py`](../../model-infra/test_job_progress.py) | Rewritten: receipt-only, reserved-not-admitted, no Modal volume reads, identity mismatch refused, batch listing | ✅ |
| [`test_async_jobs.py`](../../model-infra/test_async_jobs.py) | No invented queue estimate; per-image cancel feedback | ✅ |
| [`test_library_index.py`](../../model-infra/test_library_index.py) | Stored sizes travel with the item; missing or invalid sizes are never invented | ✅ |
| [`test_progress_realtime.py`](../../model-infra/test_progress_realtime.py) `Live` (9) · `Rules` (4) · `Migration` (3) | PP6: each real change sent once, in order; only to the owner's topic; batch images independent; cancel requested → confirmed / finished first; live waiting count sent only when it changes; a failed or half-failed send never affects the render; no message survives a rolled-back state write; the app merge rule ignores late, duplicated and replayed messages; the live path never submits work; SQL function and policy are locked down | ✅ |
| Full gate `tools/check_regressions.py` | Everything together | ✅ 683 tests OK (was 666) · Node 33/33 |

**Not verified offline (honest list):** real Postgres behaviour of the migrations and grants (❔ until P7 step 0); `realtime.send`, the RLS policy, replay and reconnect against real Supabase (SQLite stands in for `realtime.messages` offline); timeline values from a real GPU (P7); slow, interrupted and delayed connections in a browser (🔵 no app yet; the backend side, a failed read, is tested); the poll gap between an event and the app seeing it (🔵 needs browser marks).

## Acceptance criteria (measurable)

| # | Criterion | How measured | When |
|---|---|---|---|
| AC1 | Every stage shown matches a recorded event; never a guess | Offline tests above ✅; at P7, compare API answers with `render_timeline` lines | P7 |
| AC2 | 100 % of P7 renders have a complete timeline (all events except `pool_wait`, which only appears when the pool was full) | `render_timeline` log lines vs settled rows | P7 |
| AC3 | ETA hidden unless ≥ `min_samples` measured renders exist; once shown, the real time falls inside the range at least as often as the policy's quantiles promise (p10–p90 → ≥ 80 %) | Calibration over P7 + later renders | After policy + samples |
| AC4 | `waiting.ahead` never counts later, canceled, settled or own-batch requests | Offline ✅; P7 two-user check | P7 |
| AC5 | Out-of-order serving is measured, not assumed | `earlier_waiting` > 0 count in logs | P7 + ongoing |
| AC6 | No loading state without feedback: every stage has a `stageSince`, every render reaches `done` (watchdog/reconciler, [FMEA](RENDER-FMEA.md)), and the app shows a message once a status poll fails ([patterns](#app-wide-ux-patterns)) | Backend ✅ offline; app 🔵 | P7 / app build |
| AC7 | Slow flag never fails or stops a job; it reads no timeout value | Code: `perceived.slow` uses only measured medians ✅ | Done |
| AC8 | Perceived time (press Generate → image on screen) recorded per stage for one single and one batch of 4 | Owner timing at P7 + PP2 browser marks | P7 / app build |

## PP6 research: how status reaches the app

Sources were read on 2026-12-13: Supabase docs ([Realtime limits](https://supabase.com/docs/guides/realtime/limits), [pricing](https://supabase.com/docs/guides/realtime/pricing), [reports](https://supabase.com/docs/guides/realtime/reports), [getting started](https://supabase.com/docs/guides/realtime/getting_started), [connecting](https://supabase.com/docs/guides/database/connecting-to-postgres)), [Caddy reverse_proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy), MDN [EventSource](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/EventSource) and [SSE](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events). Our own setup: Caddy → API on Oracle ([Caddyfile](../../deploy/oracle/Caddyfile)), and the API reads Supabase.

| | Adaptive polling (today) | SSE from our API | WebSockets from our API | Supabase Realtime (Broadcast from the database, private channels) |
|---|---|---|---|---|
| Works with what exists | ✅ Already built: `GET /v1/jobs/{id}`, server p50 0.03 s, end-to-end p50 0.76 s ([P4](P4-SCALING.md)) | Caddy flushes `text/event-stream` immediately ✅ | Caddy proxies it ✅; connections are **closed on every config reload** by default ✅ | Platform feature ✅; the app already uses Supabase Auth |
| Auth | Existing bearer header ✅ | Browser `EventSource` **cannot send an Authorization header** ✅ → a cookie, a token in the URL (❌ our privacy rule) or a `fetch` stream reader | Token in the first message (custom) | Private channels need RLS policies on `realtime.messages` per owner topic (new trust surface) |
| Where updates come from | API reads the DB per poll | The API still has to poll the DB, or hold a `LISTEN` connection: the docs list a direct connection (IPv6) or session pooler for long-lived backends; `LISTEN` through the pooler ❔ | Same as SSE | Trigger on `render_tasks` → `realtime.send` / `broadcast_changes` (an extra write per event). Postgres Changes runs "on a single thread" and is aimed at low user counts |
| Latency | Up to one poll interval | Push from our side; tied to the server-side DB poll unless `LISTEN` | Same as SSE | Push; replication lag is reported in Realtime reports (value ❔) |
| Reconnect | Trivial: GET is idempotent, submit idempotent by key ✅ | Automatic reconnect; `retry:` settable ✅; `Last-Event-ID` resend not stated on MDN ❔ | Custom reconnect + resync | Client library reconnects; app must refetch state after a gap (custom) |
| Limits | Our API and DB only | HTTP/1.1: 6 per browser and domain ✅; HTTP/2: ~100 streams ✅ | One socket | Free plan: 200 concurrent connections, 100 msg/s, 2 M messages/month, no paid overage on Free ✅ |
| Cost / resources | One small query per poll (+1 while waiting) | Holds a connection per viewer on Oracle; Caddy `stream_timeout` none by default | Same, plus reload drops | Free quota; 2 users × ~30 events per image is far below the limits |
| Fallback still needed | — | Yes: GET for resync | Yes | Yes: GET for resync and when Realtime is down |
| New failure modes | None | Proxy buffering, reload behaviour for SSE (❔ not stated by Caddy) | Reload drops (✅ documented) | Trigger failure, RLS mistakes, publication/replication lag, a second source of truth to reconcile |

**Owner decision (2026-12-13):** Supabase Realtime, not adaptive polling. The implementation is below.

## PP6: Supabase Realtime

Sources read on 2026-12-13: Supabase [Realtime overview](https://supabase.com/docs/guides/realtime), [Broadcast](https://supabase.com/docs/guides/realtime/broadcast) (database broadcast, `realtime.send`, replay), [Authorization](https://supabase.com/docs/guides/realtime/authorization), [Postgres Changes](https://supabase.com/docs/guides/realtime/postgres-changes), [limits](https://supabase.com/docs/guides/realtime/limits). Live database checked read-only the same day: RLS is on for `realtime.messages`, no Realtime policies exist, `realtime.send`/`realtime.topic` exist, and no `renderlab_jobs` table is published.

**Mechanism chosen: Broadcast from the database on a private channel per user.** Supabase recommends Broadcast for scale and security; Postgres Changes runs on a single thread and would expose table rows through a publication. No table is exposed, and there is no new server, socket or poll loop on Oracle.

```mermaid
flowchart LR
  W[Writer state write<br/>render_queue, one transaction] -->|SAVEPOINT| F[renderlab_jobs.publish_progress<br/>SECURITY DEFINER, writer only]
  F -->|realtime.send private| T[(realtime.messages<br/>topic renderlab:progress:&lt;user id&gt;)]
  T -->|RLS: own topic, read only| A[App: one private channel]
  A -->|subscribe, reconnect, gap, done| G[GET /v1/jobs/id<br/>authoritative]
```

| Requirement | How it is met | Proof |
|---|---|---|
| Near-real-time progress and completion | A message is sent in the same transaction as each real change: stage, step, saved, done, waiting count | `Live` tests ✅ · latency at P7 |
| Independent per-image updates | One message per image (`task`), never a batch summary | `test_batch_images_are_independent_messages` ✅ |
| Accurate cancellation feedback | `request_cancel` sends `cancel: requested`; settle sends `confirmed` / `finished_first` / `not_applied` from the real outcome | `test_cancel_requested_then_confirmed` ✅ |
| Reconnection and reconciliation | supabase-js reconnects on its own; on every (re)subscribe the app reads `GET /v1/jobs/{id}` and merges by the lifecycle rule ([`merge`](../../model-infra/progress_events.py)) | Rule tests ✅ · browser at P7/app |
| Recovery of missed events | GET is the full state, so missed messages need no replay. Replay (`since`, at most 25, private channels, supabase-js ≥ 2.74.0) is optional and flagged `meta.replayed` | Design · live at P7 |
| User-level authorization and isolation | Topic `renderlab:progress:<auth uid>`. RLS SELECT policy: `authenticated` users read only their own topic. No INSERT policy, so clients cannot send. Only the writer role may call the function | `Migration` + topic tests ✅ · two-user check at P7 |
| No duplicate generation requests | The live path only reads; submit stays idempotent by key | `test_live_path_never_submits_work` ✅ |
| Subscription management | One channel per signed-in user for all renders; remove it on sign-out; `setAuth` on token refresh (rechecks access); no per-job channels | App (🔵) |
| No unnecessary writes or messages | No new table or trigger: the message rides the existing write. Repeated steps and unchanged waiting counts send nothing. Payload ≤ 1000 chars, no user text | `test_single_render_sends_each_real_change_once`, `test_waiting_count_is_live_and_sent_only_on_change` ✅ |
| Status API preserved | `GET /v1/jobs/{id}` unchanged and authoritative; it now also names each image's `task` and the `live` topic | `test_job_progress` ✅ |

**Payload v1 (per image):** `v, task, seq (ms), stage, stageSince (ms)`, plus `step/total` while generating, `waiting.ahead` while waiting for a GPU, `outcome` when done, `cancel` when a cancel exists. Unknown versions are ignored by the app.

**Failure modes (FMEA):**

| Failure | Detection | Handling |
|---|---|---|
| `realtime.send` fails | Exception in the savepoint | Rolled back to the savepoint, `progress_event_skipped` logged, the state still commits; the app catches up from GET |
| State write rolls back | Same transaction | No message exists for a state that never happened ✅ |
| Message late, duplicated or replayed | Lifecycle rank + `seq` | Ignored by `merge` ✅ |
| Connection lost | supabase-js channel status | "Reconnecting…", then GET ("Catching up…") on resubscribe |
| Realtime down or quota reached | Channel error / no subscribe | App falls back to GET on its own schedule (rate set at app build, from P7 timings) |
| Access revoked mid-session | Rechecked only on join or new token | Keep JWT expiry short (Supabase guidance); messages contain no user text |
| Public channel access left on | Dashboard setting | Owner turns off "Allow public access" at P7 step 0 |

**Still open (not decided here):** the GET fallback interval while Realtime is down, and whether ETA/slow (once P7 data turns them on) travel in a payload v2 or are re-read from GET. Both wait for P7 timings.

## App-wide UX patterns

These are standards for the app (PP5, PP7, PP8). They are 🔵 until the app exists.

| Pattern | Rule |
|---|---|
| Instant acknowledgement (PP7) | Every press changes state on the next frame (pressed/disabled/spinner on the control itself), before any network call returns. Generate is idempotent by key, so a double press never makes two renders |
| Skeletons (PP7) | Shaped like the content (library grid uses stored `sizes` → no layout jump). Each skeleton has an end: after the measured p90 load time it changes to "Still loading…", and on error it shows a retry. It never spins forever |
| Stage copy (PP1) | Named stage + data the API gives: "Starting a GPU", "2 earlier requests waiting", "Image 2 of 4 — step 12 of 28", "Saving". No percentage invented from time |
| ETA (PP3) | Exactly `ETA: 20–50 seconds` when the API sends `eta`; nothing when it does not. Never "about", never a single number |
| Slow (PP5) | When `slow` is true: "Taking longer than usual — still working." The job continues and nothing is canceled. The threshold is measured and does not depend on backend timeouts |
| Live connection (PP6) | Only problems are shown: "Reconnecting…" → "Catching up…" (GET) → hidden. If the status cannot be read: "Connection lost. Checking on your render…". Never show a stage older than the last answer as current |
| Cancel feedback (PP8) | Per image: requested → "Canceling…"; confirmed → "Canceled"; finished_first → "Finished before the cancel"; not_applied → "Could not cancel" |
| Errors (PP8) | Per image `error.code` + `message`, other images unaffected |
| Images (PP9) | Thumbnail first, blur-to-sharp to preview, original on demand; lazy-load off-screen; prefetch only the next likely view; reserve the box from `sizes` |

## Frontend requirements that wait for the app

| # | Requirement | Depends on |
|---|---|---|
| F1 | Browser timing marks: press, request sent, receipt, each stage first seen, first preview drawn, final image drawn (PP2). Send to the API's log with the job id | App build |
| F2 | One private Realtime channel per user, `merge` rule, GET on subscribe/reconnect/done, `setAuth` on refresh, cleanup on sign-out, GET fallback when Realtime is down | App |
| F3 | Skeletons, instant feedback, stage/ETA/slow/cancel copy as in the patterns above | App |
| F4 | Blur-to-sharp, lazy loading, controlled prefetch, HTTP cache headers check on R2 links | App; measure before adding server work |
| F5 | Network tests: throttled 3G profile, offline mid-render, delayed responses, API 503 with `Retry-After` | App |

## Outstanding gaps

| Gap | Status |
|---|---|
| ETA and slow flags inactive: `ETA_POLICY` unset | By owner decision until P7 data exists |
| No ETA while `waiting_for_gpu` (no turnover model) or `waiting_in_batch` | By design; see table above |
| No real timings yet; the old B3/P4 numbers are from the previous Modal API | P7 |
| Sample query runs per poll once a policy is set (bounded by the window, indexed) | Cache per pool per minute if P7 shows cost; ❔ |
| Migration and grants untested on real Postgres | P7 step 0 |
| Realtime delivery delay unmeasured | Needs F1 + P7 |
| Realtime migration, RLS policy and public-access setting not applied | P7 step 0 |

## Owner decisions (2026-12-13)

| Item | Decision |
|---|---|
| PP3, PP5 | Wait for P7 measurements and enough real renders before setting any ETA or delay threshold. No provisional numbers |
| PP4 | "2 earlier requests waiting", with the number updated live |
| PP6 | Supabase Realtime over adaptive polling, using Supabase's native, recommended mechanism |
| UI | Resume Stitch design work; review before any frontend implementation |

## UI designs (Google Stitch)

🎨 **Ready for your review (2026-12-13).** Edited in the existing RenderLab project (web app screen and DESIGN.md design system), one focused edit at a time, each snapshotted before and audited after (no IDs, functions or brand images lost). Nothing was imported into code or deployed.

| Edit | What changed |
|---|---|
| E1 design system | New "Progress, loading and feedback patterns" section in DESIGN.md: instant feedback, non-blocking work, stage stepper, ETA rule, delay note, live connection chip, batch tiles, cancel results, skeletons, image reveal, empty/error/recovery. Existing tokens unchanged |
| E2 single image | Invented percentages removed from activity entries and Home "In progress". Stage stepper on Create and Edit: Preparing → Starting a GPU / Waiting for a GPU ("2 earlier requests waiting") → Generating ("Step 12 of 28", blurred "Preview") → Saving → Done (blur-to-sharp). ETA shown only in some simulated runs. Amber delay note. Cancel → "Canceling…" → "Canceled" / "Finished before the cancel" |
| E3 batch | Per-image tiles with their own stage, step, done, failed + "Try again as a new render", canceled; "2 of 4 done"; honest stop summary |
| E4 app-wide | Skeletons on Home, Library, viewer and Account; "Still loading…" and error + Retry; thumbnails first with blur-to-sharp; lazy loading; empty states; busy states on every action; connection chip in Activity |
| E5 corrections | Image toolbar hidden while a render runs (it covered the stage line). A batch shows the batch's GPU state on every tile until a GPU takes it; "waiting in batch" only after that |

A "Prototype · Demo states" menu lets you trigger each state. **Prototype limits:** timings and the "N images ahead" count are simulated; the app will show only what the backend sends.
