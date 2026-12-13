# Perceived Performance Engineering — source of truth

> 🟡 **Backend built offline (2026-12-13), $0, nothing deployed.** The owner approved PP1–PP9 on 2026-12-13. This page records status, evidence, verification and gaps for each item. Method: the same as [RENDER-FMEA](RENDER-FMEA.md). Use platform features first, measure everything, never invent a progress figure, ETA or state, and prove behaviour with tests.
> Labels: ✅ verified · 🟡 built, live proof at P7 · 🔵 frontend (app not built yet) · ⏸️ waiting for an owner decision · ❔ unknown. **⚙️ actual** = the work itself gets faster. **👁️ perceived** = the wait feels shorter or clearer, but the work takes the same time.
> Background: [investigation](PERCEIVED-PERFORMANCE-INVESTIGATION.md) · [PP1–PP9 proposals](PERCEIVED-PERFORMANCE-PROPOSALS.md) · [PP4 queue position](PP4-QUEUE-POSITION.md) · [P7 live checks](P7-ACCEPTANCE.md#6-perceived-performance-pp1pp9)

## At a glance

| PP | Owner decision (2026-12-13) | Status | Kind |
|---|---|---|---|
| PP1 | Stage progress from real backend events | 🟡 Built and tested offline | 👁️ perceived (and ⚙️ one fewer Modal read per poll) |
| PP2 | End-to-end timing across the backend and frontend | 🟡 Backend built · 🔵 browser marks | Measurement only |
| PP3 | "ETA: 20–50 seconds" from measured ranges; omitted without evidence | 🟡 Built, **switched off** · ⏸️ policy values | 👁️ |
| PP4 | Confirmed count of earlier waiting requests, plus ETA when reliable | 🟡 Built · order check logged | 👁️ |
| PP5 | "Slower than usual" from measured stage times, independent of timeouts | 🟡 Built, **switched off** · ⏸️ policy values | 👁️ |
| PP6 | Compare polling, SSE, WebSockets and Supabase Realtime first | ✅ Research done ([below](#pp6-research-how-status-reaches-the-app)) · ⏸️ choice | ⚙️ + 👁️ |
| PP7 | Instant feedback and skeletons as app-wide standards | 🔵 Standard written ([patterns](#app-wide-ux-patterns)) | 👁️ |
| PP8 | Per-image progress, previews, cancel feedback and errors | 🟡 Built and tested offline · 🔵 display | 👁️ |
| PP9 | Progressive reveal, blur-to-sharp, thumbnails, lazy load, prefetch, cache, stable layout | 🟡 Stored sizes in the API · 🔵 the rest | 👁️ (⚙️ for thumbnails) |

**Waiting on you:** [three decisions](#decisions-waiting-for-you). **Live proof:** P7, once spending is authorized.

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
| `waiting_in_batch` | It depends on the images ahead on the same GPU | Sum of the measured render times for `imagesAhead` images. Not built because it is a policy choice ([decision 1](#decisions-waiting-for-you)) |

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
| Full gate `tools/check_regressions.py` | Everything together | ✅ 666 tests OK (was 644) · Node 33/33 |

**Not verified offline (honest list):** real Postgres behaviour of the migration and grants (❔ until P7 step 0); timeline values from a real GPU (P7); slow, interrupted and delayed connections in a browser (🔵 no app yet; the backend side, a failed read, is tested); the poll gap between an event and the app seeing it (🔵 needs browser marks).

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

**Recommendation (not a decision):** keep **adaptive polling** for now. The interval should follow how fast each stage changes: no faster than the 0.4 s preview cadence while generating, and slower while preparing or waiting. The values come from P7 timings (PP2), not guesses. Reconsider **Supabase Realtime Broadcast** (private channels, owner-scoped RLS) only if PP2 shows the poll gap is a meaningful share of press-Generate → image-on-screen. Realtime is the platform-native push option and avoids holding connections on Oracle. SSE and WebSockets add Oracle-side connection handling and auth work without removing the database poll. **Your choice:** [decision 2](#decisions-waiting-for-you).

## App-wide UX patterns

These are standards for the app (PP5, PP7, PP8). They are 🔵 until the app exists.

| Pattern | Rule |
|---|---|
| Instant acknowledgement (PP7) | Every press changes state on the next frame (pressed/disabled/spinner on the control itself), before any network call returns. Generate is idempotent by key, so a double press never makes two renders |
| Skeletons (PP7) | Shaped like the content (library grid uses stored `sizes` → no layout jump). Each skeleton has an end: after the measured p90 load time it changes to "Still loading…", and on error it shows a retry. It never spins forever |
| Stage copy (PP1) | Named stage + data the API gives: "Starting a GPU", "2 earlier requests waiting", "Image 2 of 4 — step 12 of 28", "Saving". No percentage invented from time |
| ETA (PP3) | Exactly `ETA: 20–50 seconds` when the API sends `eta`; nothing when it does not. Never "about", never a single number |
| Slow (PP5) | When `slow` is true: "Taking longer than usual — still working." The job continues and nothing is canceled. The threshold is measured and does not depend on backend timeouts |
| Lost connection | A failed or late poll → "Connection lost. Checking on your render…" (already in the Stitch design), then refetch. Never show a stage older than the last answer as current |
| Cancel feedback (PP8) | Per image: requested → "Canceling…"; confirmed → "Canceled"; finished_first → "Finished before the cancel"; not_applied → "Could not cancel" |
| Errors (PP8) | Per image `error.code` + `message`, other images unaffected |
| Images (PP9) | Thumbnail first, blur-to-sharp to preview, original on demand; lazy-load off-screen; prefetch only the next likely view; reserve the box from `sizes` |

## Frontend requirements that wait for the app

| # | Requirement | Depends on |
|---|---|---|
| F1 | Browser timing marks: press, request sent, receipt, each stage first seen, first preview drawn, final image drawn (PP2). Send to the API's log with the job id | App build |
| F2 | Poll scheduler per the chosen PP6 option, with the lost-connection message | Decision 2 + app |
| F3 | Skeletons, instant feedback, stage/ETA/slow/cancel copy as in the patterns above | App |
| F4 | Blur-to-sharp, lazy loading, controlled prefetch, HTTP cache headers check on R2 links | App; measure before adding server work |
| F5 | Network tests: throttled 3G profile, offline mid-render, delayed responses, API 503 with `Retry-After` | App |

## Outstanding gaps

| Gap | Status |
|---|---|
| ETA and slow flags inactive: `ETA_POLICY` unset | ⏸️ [Decision 1](#decisions-waiting-for-you) |
| No ETA while `waiting_for_gpu` (no turnover model) or `waiting_in_batch` | By design; see table above |
| No real timings yet; the old B3/P4 numbers are from the previous Modal API | P7 |
| Sample query runs per poll once a policy is set (bounded by the window, indexed) | Cache per pool per minute if P7 shows cost; ❔ |
| Migration and grants untested on real Postgres | P7 step 0 |
| Poll gap unmeasured | Needs F1 |

## Decisions waiting for you

1. **ETA / slow policy (PP3, PP5).** Proposed: show an ETA after **5** measured renders of the same pool, range **p10–p90** of the last **30**, and "slower than usual" at **2×** the median (your earlier 2× rule). Also: show an ETA while `waiting_in_batch` from the images ahead × measured render time — yes or no?
2. **PP6 delivery.** Keep adaptive polling (recommended for now) and reconsider Supabase Realtime Broadcast after P7 measurements — or choose another option from the table.
3. **PP4 wording.** Proposed: "2 earlier requests waiting" (never "position 3").
