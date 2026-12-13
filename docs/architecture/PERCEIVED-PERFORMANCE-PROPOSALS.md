# Perceived Performance Engineering — proposals PP1–PP9 in detail

> ➡️ **Decided 2026-12-13 — current status lives in [PERCEIVED-PERFORMANCE](PERCEIVED-PERFORMANCE.md).** This page is the historical proposal/evidence.

> 🟠 **For owner review, one proposal at a time. Nothing built, nothing decided, $0.** Follows the [investigation](PERCEIVED-PERFORMANCE-INVESTIGATION.md) (findings G1–G10). Same standard as [RENDER-FMEA](RENDER-FMEA.md): ✅ confirmed · 🟡 suspected · ❔ unknown; numbers cite their source; nothing marked done without a measurement.
> **Rules for every proposal:** never fake progress, never hide a failure, never show a state the backend has not reported, never fail a job because of a display timer, never re-run a render.

**Scope change (disclosed):** to cover the whole journey, three proposals are wider than in the investigation: PP6 now includes slow networks and lost connections, PP7 includes app start-up, navigation and skeletons, and PP9 includes library browsing. No proposal was added or removed.

## At a glance

| ID | Proposal | Kind | Recommendation | Size | Paid run needed |
|---|---|---|---|---|---|
| PP1 | Read progress from the render queue, not old Modal files | ⚙️ Actual + 👁️ perceived (bug fix) | 🟢 Do | S | No (P7 confirms) |
| PP2 | Time every stage, server and app | 📏 Measurement | 🟢 Do | S–M | No (P7 baseline) |
| PP3 | "Usual time" from our own measurements | 👁️ Perceived | 🟢 Do, after PP2 | S | No |
| PP4 | Honest wait message | 👁️ Perceived | 🟢 Do | S | No |
| PP5 | One delay-notification policy | 👁️ Perceived (policy) | 🟢 Do, thresholds yours | S | No |
| PP6 | Status updates, slow networks, lost connections | ⚙️ Actual + 👁️ perceived | 🟢 Advised poll interval now; push later only if measured | M | No |
| PP7 | Instant feedback, app start-up, navigation, skeletons | 👁️ Perceived (+ ⚙️ start-up) | 🟢 Do (in Stitch + app build) | M | No |
| PP8 | Per-image batch state and cancel feedback | 👁️ Perceived | 🟢 Do | S | No |
| PP9 | Progressive reveal, image loading, library browsing | ⚙️ Actual + 👁️ perceived | 🟢 Mostly do; one part waits for PP2 data | M | No |

⚙️ **Actual** = the thing really finishes sooner. 👁️ **Perceived** = it finishes at the same time but the wait feels shorter or clearer. 📏 = makes both measurable.

## User journey coverage

| Journey step | Today (evidence) | Gap? | Proposal |
|---|---|---|---|
| App start-up and navigation | No app built yet (static app on Vercel chosen, [hosting](WEB-APP-HOSTING.md)); every API call checks the session in Supabase | ❔ unmeasured | PP7, PP2 |
| Skeleton loading | Stitch: library skeleton grid 🟢; "couldn't load" state 🔵 missing ([UI map](UI-BACKEND-MAP.md)) | 🟠 endless skeleton on failure | PP7 |
| Immediate interaction feedback | Stitch: busy buttons 🟢 ("Saving…", spinner) | 🟡 generate card waits for the server reply | PP7 |
| Progressive reveal, blur-to-sharp | Step previews every ≥0.4 s from the GPU ([`render_pool_app.py`](../../model-infra/render_pool_app.py) `StepPreviews`); final image shown before history saves it | 🟠 no blur-to-sharp handover, first frame time ❔ | PP9 |
| Loading hints, contextual messages | Stitch "informed progress" 🔵 UI missing; backend stage feed broken (G1) | 🔴 | PP1, PP3, PP5 |
| Consistent delay thresholds | Rule exists only as a memory note ("slow" ≈ 2× usual); no inputs | 🟠 | PP5, PP3 |
| Accurate progress indicators | G1: stuck on "Preparing" | 🔴 | PP1 |
| Background work, non-blocking | Renders run server-side; app can leave the page (job keeps running) ✅ | 🟡 not stated in the UI | PP7 |
| Cancellation feedback | D1: `cancel.state` requested → confirmed ✅ (built, not deployed) | 🟠 UI wording not designed | PP8 |
| Image loading, library browsing | Thumb 2.1 KB in 0.33 s, original 547 KB in 1.36 s, library list 1.8–4.3 s from your PC ([B3 check](B3-MEDIA-DELIVERY.md#signed-in-live-check---2026-12-10), old Modal API) | 🟠 list slow end-to-end | PP9, PP2 |
| Slow network / slow backend | 503 + `Retry-After: 60` from the API; "unavailable" banner 🔵 missing | 🟠 | PP6, PP5 |
| Recovery from lost connection | Stitch "Connection lost. Checking on your render…" 🟢; submit is safe to retry with the same key (`POST /v1/jobs` idempotent) ✅ | 🟡 no reconnect rule | PP6 |

---

## PP1 — Read progress from the render queue

| | |
|---|---|
| **Current behaviour** | `job_progress._single` decides the stage from the old Modal volume claim (`submission-keys/…`) and receipt files. Each job status poll makes Modal Volume API reads from Oracle. |
| **Problem** | ✅ The single path never writes those files; it writes `render_tasks.stage` (`claimed → gpu_accepted → rendering → recorded`) and `progress_step` in Supabase. So the stage stays `preparing` until the job ends (G1). Also an extra Modal dependency on every poll. |
| **Proposed solution** | Map the queue's stages: no task row → `preparing`; `claimed` → `starting` (new, "Starting a GPU"); `gpu_accepted`/`rendering` → `generating` with `step/total`; manifest ready → `saving`; one indexed query per poll, same read role the previews already use. Remove the Modal volume reads. |
| **Example** | Before: "Preparing…" for 40 s, then the image. After: "Writing your prompt" → "Starting a GPU" → "Generating · step 12 of 28" → "Saving to your library". |
| **Actual performance** | Small gain: removes Modal volume API round trips from each poll (❔ size; PP2 measures it). |
| **Perceived performance** | Large: the user sees real movement instead of one frozen label. |
| **Resources** | Fewer: one Supabase read replaces Modal API calls. No GPU change. |
| **Complexity** | Small: `job_progress.py` + read grant already exists (`progress_step`, `stage` columns granted to `renderlab_job_writer`). |
| **Verification** | Offline: tests per stage transition, batch children, missing rows, DB error → stage omitted (never a guessed stage). P7: the timed render must show every stage in order (screenshot/log). |
| **Alternatives** | (a) keep the Modal files and also write them from the single path — duplicates state, rejected; (b) derive stage from R2 objects — slower, more requests. |
| **Recommendation** | 🟢 Do first. It is a correctness bug in what we tell the user. |

## PP2 — Time every stage (server and app)

| | |
|---|---|
| **Current behaviour** | Timings exist in scattered logs (`render_direct_wait_seconds`, stop seconds) and old documents; press → image has never been timed on the current setup (G4). |
| **Problem** | Without our own numbers every "usual time", threshold and optimisation is a guess; the reliability standard forbids that. |
| **Proposed solution** | Server: one structured line per render, `render_timeline` {receipt, reserved, prompt_done, published, gpu_accepted, first_preview, image_ready, recorded} (Oracle clock; GPU times taken from R2 object times). App (when built): browser Performance marks for press, receipt, first preview shown, image painted, plus page start-up and library first paint. No third-party analytics; nothing leaves our servers. |
| **Example** | Before: "it feels slow" with no way to say where. After: "prompt 4.1 s, GPU start 9.8 s (overlapped), render 16 s, save 3 s; poll gap added 0.6 s". |
| **Actual performance** | None by itself; it shows where real gains are. |
| **Perceived performance** | None by itself; feeds PP3, PP5, PP6. |
| **Resources** | One log line per render; no new service, no storage beyond the existing logs. |
| **Complexity** | Small for the server; app part is built with the app. |
| **Verification** | Offline: test that each timestamp is recorded once and in order, missing ones stay empty (never filled in). P7: compare the log line with a stopwatch on your screen for the single + batch render. |
| **Alternatives** | (a) Modal/Supabase dashboards only — no end-to-end view; (b) an external RUM/analytics tool — privacy and cost, not needed for one owner. |
| **Recommendation** | 🟢 Do together with PP1, before any tuning. |

## PP3 — "Usual time" from our own measurements

| | |
|---|---|
| **Current behaviour** | `typicalSeconds`: preparing 45 s, saving 10 s, generating = old warm time + 32 s model load (2026-12-09 and A5 numbers, old path). |
| **Problem** | 🟡 Probably wrong now: snapshots already hold the loaded model, the prompt writer moved to Oracle, saving changed. Wrong "usual" times make "slow" fire wrongly or never. |
| **Proposed solution** | Per (workflow, variant, stage): median of the last N measured renders from PP2 lines, stored with its sample count and date. Show "usually about X s" only when measured samples exist; otherwise show the stage with no time. Cold and warm GPU starts kept apart (the boot label already exists). |
| **Example** | Before: "Generating · usually about 46 s" when it takes 16 s. After: "Generating · usually about 16 s" (from 12 renders) — or just "Generating" until measured. |
| **Actual performance** | None. |
| **Perceived performance** | Medium: honest expectations; the bar does not overshoot or stall. |
| **Resources** | A small table or file of medians; computed on Oracle; no GPU. |
| **Complexity** | Small. |
| **Verification** | Offline: statistic tests (median, empty sample → no time). P7: values match the PP2 lines from the same renders. |
| **Alternatives** | Statistic: median (robust, recommended) vs p75 (more cautious) vs mean (skewed by cold starts). Sample window: last N vs last 7 days. |
| **Recommendation** | 🟢 Median, sample count shown in evidence. **Your call:** median or p75; N (I'd derive it from P7 spread rather than pick one now). |

## PP4 — Honest wait message

| | |
|---|---|
| **Current behaviour** | While `queued`, the API returns `ahead` (all unfinished renders of every user and model) and `estimatedWaitSeconds = ahead × 75 s`. |
| **Problem** | ✅ The single path renders in parallel up to each pool's GPU limit, so a render does not wait behind unrelated renders; the figure overstates the wait. `queued` really means "the writer has not reserved it yet" (seconds). |
| **Proposed solution** | Show a wait only when the model's pool is really full (`pool_full` is already known to the submit path): "Waiting for a free GPU (N ahead for this model)". No minutes estimate until PP2 gives measured per-pool turnover. Otherwise no wait message at all. |
| **Example** | Before: "3 ahead · about 4 min" while it actually starts in 5 s. After: nothing about a queue; or, when the pool is full, "Waiting for a free GPU · 1 ahead". |
| **Actual performance** | None. |
| **Perceived performance** | Medium: removes false alarming waits. |
| **Resources** | One read of pool state per poll while waiting (same DB). |
| **Complexity** | Small. |
| **Verification** | Offline: pool not full → no wait field; full → count of this pool only. P7 check (d) (pool limited to 1 GPU, 2 renders) shows the message on the second render. |
| **Alternatives** | (a) keep a minutes estimate from pool turnover — only after PP2 data; (b) hide queue info entirely — less honest when a pool is full. |
| **Recommendation** | 🟢 Do; minutes estimate later only if measured. **Your call:** wording. |
| **Update 2026-12-13** | Owner wants a live queue position + ETA: options, accuracy and limits in [PP4-QUEUE-POSITION](PP4-QUEUE-POSITION.md) (Modal gives no per-call position or order; our render queue can, without a scheduler). |

## PP5 — One delay-notification policy

| | |
|---|---|
| **Current behaviour** | Stitch has busy buttons and toasts; the "informed progress" state is not designed (🔵). The slow rule (≈2× usual) lives only in a memory note. Backend timeouts are separate and correct (FMEA). |
| **Problem** | Without one written policy each screen will invent its own timing, and "slow" could be confused with "failed". |
| **Proposed solution** | One table used everywhere (app + Stitch), independent of backend limits. Published HCI guidance (Nielsen/Card response-time limits: 0.1 s feels instant, 1 s keeps flow, 10 s holds attention) gives the starting points; **your choice**, not a measurement of ours: <br>• < 0.1 s: visible reaction to every press (pressed state). <br>• > 1 s: busy state with what is happening ("Saving…"). <br>• > 10 s or a known long task: named stage + usual time (PP3). <br>• > 2 × usual for that stage: "Taking longer than usual — still working" (never "failed"). <br>• Failure only when the backend reports it, with its fixed message. |
| **Example** | Before (risk): a spinner for 90 s with no words, or a timer that says "failed" while the GPU is still rendering. After: "Starting a GPU · usually about 10 s" → at 21 s "Taking longer than usual — still working" → image. |
| **Actual performance** | None. |
| **Perceived performance** | High: predictable, calm, honest. |
| **Resources** | None. |
| **Complexity** | Small (document + Stitch Design System note + app helper). |
| **Verification** | App unit tests on the helper (fake clock: each threshold, no failure from a timer). Stitch audit after the edit. P7: slow-start case observed in check (e) logs vs screen. |
| **Alternatives** | Fixed seconds per screen (simpler, inaccurate for long renders); progress-bar-only (hides stage meaning). |
| **Recommendation** | 🟢 Do. **Your call:** the four thresholds (I propose the ones above). |

## PP6 — Status updates, slow networks and lost connections

| | |
|---|---|
| **Current behaviour** | The app must poll `GET /v1/jobs/{id}`; no advised interval. Job status: server p50 0.03 s, end-to-end p50 0.76 s from your PC (load test, [P4](P4-SCALING.md)). API outages return 503 with `Retry-After: 60`. Submit is idempotent by the action key. Stitch has "Connection lost. Checking on your render…". |
| **Problem** | A fixed slow poll adds on average half the interval to every change you see (e.g. 2 s polling ≈ +1 s per update); a fast poll wastes requests on a 1/8-CPU free server. No rule for reconnecting, backing off, or resubmitting after a dropped request. |
| **Proposed solution** | (1) Every status reply carries `pollAfterMs` chosen by the server from the stage (short while generating previews, long while queued/saving) — values taken from PP2 data. (2) Reconnect rule: on a network error keep the card, show "Connection lost — checking…", retry with growing gaps (honouring `Retry-After`), resume on success; never resubmit except with the same key, which can never start a second render. (3) Slow backend: "RenderLab is temporarily unavailable" banner from 502/503/504 (designed but 🔵). |
| **Example** | Before: Wi-Fi drops for 20 s; app shows an error and you press Generate again (with a new key this would be a second render). After: card says "Connection lost — checking…", then "Generating · step 18 of 28" as soon as it's back; the same render, no duplicate. |
| **Actual performance** | Small: shorter poll gap during generation shows changes sooner (measured by PP2). |
| **Perceived performance** | High on bad networks; medium otherwise. |
| **Resources** | Shorter interval only while generating; longer elsewhere — total requests about the same or fewer (❔ to measure). |
| **Complexity** | Medium (API field + app client + Stitch banner). |
| **Verification** | Offline: API tests for `pollAfterMs` per stage; app tests with a fake network (drop, 503 + Retry-After, slow 3G profile in the browser's throttling). Fault injection: kill the connection mid-render → same job resumes, no second POST with a new key. P7: one render with throttling on. |
| **Alternatives** | (a) Server-Sent Events: lowest delay, but long-lived connections on a 1 GB / 1/8-CPU server and proxies that cut idle streams — only if PP2 shows the poll gap matters; (b) WebSocket: same plus more complexity; (c) fixed client interval: simplest, least efficient. |
| **Recommendation** | 🟢 Server-advised polling + reconnect rule now; revisit push with measurements. **Your call:** poll vs push. |

## PP7 — Instant feedback, app start-up, navigation, skeletons

| | |
|---|---|
| **Current behaviour** | No app is built. Stitch has busy buttons and a library skeleton grid; the generate card appears only after the server replies (❔ time); "library couldn't load" is missing, so a failed load would show the skeleton forever. Each API call checks the session in Supabase. |
| **Problem** | Up to ~1 s (end-to-end p50 0.76 s, load test) between pressing Generate and any card; a stuck skeleton hides a failure (breaks "never hide failures"). Start-up time unknown. |
| **Proposed solution** | (1) On press, show the job card at once marked "Sending…" (client state, clearly not a backend state); replace it with the server's state when the reply arrives; on refusal show the reason on that card. (2) Skeletons with a limit: after the PP5 ">10 s" point show "Still loading…", on error show "Couldn't load · Try again". (3) Start-up: static shell cached by the CDN and browser; show your library skeleton immediately while the session is checked; prefetch the next screen's data on hover/idle. (4) Tell the user they can leave: "You can keep working; we'll keep rendering." |
| **Example** | Before: press Generate → nothing for ~1 s → card. After: card appears instantly ("Sending…") → "Writing your prompt". |
| **Actual performance** | Start-up: caching the app shell makes repeat opens really faster (❔ size). Feedback items: none. |
| **Perceived performance** | High: every press reacts at once. |
| **Resources** | None on the server (prefetch only on idle, limited to the next page). |
| **Complexity** | Medium; mostly app and Stitch work. Stitch edits are agent-run with the style preserved. |
| **Verification** | App tests: card states (Sending → server state; refusal shown; never "Generating" before the server says so). Browser timing marks (PP2) for first paint and press → card. Stitch audit after each edit. |
| **Alternatives** | Wait for the server before showing a card (honest but slower); full offline app (service worker) — more complexity, little gain for one user. |
| **Recommendation** | 🟢 Do as part of the app build; Stitch edits for the missing states first. |

## PP8 — Per-image batch state and cancel feedback

| | |
|---|---|
| **Current behaviour** | `progress.batch` = `{done, total}`. D2 (built, not deployed) settles each image on its own; D1 gives `cancel.state` and `cancel.images`. |
| **Problem** | The app cannot show which image is done, failed or stopped — only a count. Cancel wording for "requested" vs "confirmed" is not designed. |
| **Proposed solution** | `progress.batch.images = [{index, state: waiting|generating|done|failed|canceled, step, total}]` from the batch children + queue rows. Cancel copy: press Stop → "Stopping…" (requested) → "Stopped" (confirmed) or "Finished before it could stop" (finished_first); kept images stay. |
| **Example** | Before: "2 of 4" and a Stop button with no follow-up. After: four tiles: ✅ ✅ ⏹ Stopped · ⏳ step 9 of 28; tile 3 changes within seconds of Stop. |
| **Actual performance** | None (D2 already made the real update sooner). |
| **Perceived performance** | High for batches and cancels. |
| **Resources** | Same reads as today plus one row per image (≤ 4). |
| **Complexity** | Small (API) + Stitch tile states. |
| **Verification** | Offline: projection tests for every mix of states, cancel transitions. P7 checks (n) and D2: tile changes before the next image finishes. |
| **Alternatives** | Count only (today); per-image only after the batch ends (loses D2's benefit). |
| **Recommendation** | 🟢 Do. |

## PP9 — Progressive reveal, image loading, library browsing

| | |
|---|---|
| **Current behaviour** | Step previews: GPU uploads the latest frame every ≥ 0.4 s; the API returns a 5-minute link with each status. Final image shown from R2 before history saves it. Library: signed thumb/preview/original links, 50 per page, `Cache-Control: private, max-age=300`; thumb 2.1 KB in 0.33 s, original 547 KB in 1.36 s, list 1.8–4.3 s end-to-end (2026-12-10, old Modal API, server ~1 s). |
| **Problem** | No defined handover from blurry preview to sharp image (a jump or a blank flash); full-size original loaded where a 1280 px preview would do; library list slow end-to-end (🟡 mostly distance + session check, ❔ on Oracle). |
| **Proposed solution** | (1) Blur-to-sharp: keep the last step frame on screen, load the final image in the background, cross-fade when decoded — never replace a real frame with a fake placeholder. (2) Use `preview` (≈1280 px) in the viewer and `original` only on zoom/download. (3) Library: thumbnails with fixed aspect boxes (no layout jumps), lazy-load below the fold, preload the next page on scroll, keep the 5-minute links cached. (4) Measure the Oracle list time (PP2) before any server change; if the session check dominates, consider a short-lived verified-session cache (security review needed). |
| **Example** | Before: blurry frame → white flash → final image; library grid pops in item by item. After: blurry frame sharpens in place; grid holds its shape and fills smoothly; opening an image shows the preview at once, full detail on zoom. |
| **Actual performance** | Real: smaller images (preview vs original ≈ 547 KB vs ❔) load sooner; preloading hides page latency. |
| **Perceived performance** | High. |
| **Resources** | Fewer bytes per view; R2 reads: free tier 10 M/month (current use is far below — ❔ exact). No GPU. |
| **Complexity** | Medium (app + Stitch); the session cache, if needed, is a separate security-reviewed item. |
| **Verification** | App tests (handover never shows a blank frame; correct size per view). Browser timing marks: press → first preview, image decoded, grid first paint. Throttled-network test. P7: the timed render records first-preview and final-image times. |
| **Alternatives** | Low-quality placeholder images (blurhash) for library items — extra work per image, small gain on 2 KB thumbs; server-side image CDN resizing — paid tiers, not needed. |
| **Recommendation** | 🟢 Do (1)–(3); (4) only after measurement. |

## Your decisions, one per proposal

| ID | Approve? | Choice needed |
|---|---|---|
| PP1 | ⬜ | — |
| PP2 | ⬜ | — |
| PP3 | ⬜ | Median or p75 |
| PP4 | ⬜ | Wording |
| PP5 | ⬜ | The four thresholds |
| PP6 | ⬜ | Polling now / push now |
| PP7 | ⬜ | — (app build still needs your go-ahead and a security review) |
| PP8 | ⬜ | — |
| PP9 | ⬜ | — |

**Order if approved:** PP1 + PP2 (backend, offline) → PP3, PP4, PP8 (backend) → PP5–PP9 Stitch states → app build items with the app. All backend items are offline until P7; no paid runs.
**Not verified (disclosed):** every ❔ above; all current-setup timings wait for P7.
