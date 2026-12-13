# P7 acceptance criteria (live qualification)

> 🟠 **Not started.** Nothing here has been run. **Spending is not authorized** (owner D4, 2026-12-13): the owner sets the cap when P7 begins. This list collects every live requirement deferred from P3 (owner D5: P3 closed as "engineering complete, live qualification pending").
> Sources: [P3 closure plan](P3-CLOSURE-PLAN.md) · [single-path checks](SINGLE-PATH-RENDER-DESIGN.md#p7-qualification) · [FMEA §7 deferred rows](RENDER-FMEA.md#7-final-engineering-review-of-the-render-lifecycle-2026-12-12) · [FMEA §10–§11](RENDER-FMEA.md#11-d1d3-implemented-2026-12-13)

## 0. Deploy (free, before any GPU)

| # | Step | Pass when |
|---|---|---|
| 0.1 | Apply [`render-queue-single-path.sql`](../../model-infra/render-queue-single-path.sql), then [`render-cancel.sql`](../../model-infra/render-cancel.sql), then [`perceived-performance.sql`](../../model-infra/perceived-performance.sql), then [`perceived-performance-realtime.sql`](../../model-infra/perceived-performance-realtime.sql). **Owner:** turn off "Allow public access" in Supabase Realtime settings | All commit; `render_cancels`, `jobs.cancel` and `render_tasks.timeline` exist; `publish_progress` executable only by the writer role; the own-topic policy exists on `realtime.messages`; public access off; grants as written |
| 0.2 | Deploy the Oracle writer and API (bundle includes `progress_events.py`, `perceived.py`, `render_progress.py`, `render_stage.py`), and Modal `renderlab-render`, together | Writer and API start (they read the new column/table); `/health` ok |
| 0.3 | Confirm 0 GPU containers, then open the spend guard with the owner's cap | `gpu_budget.py open --cap <owner cap>` |

## 1. Owner's authenticated API test (owner's own account, no GPU)

| # | Check | Pass when |
|---|---|---|
| 1.1 | Owner runs `p3_auth_check.py` on `renderlab-api` (command in HANDOFF) **after 0.2** | Every check in the script passes; result file `/var/lib/renderlab/p3-auth-check.json` written; sign-out refused at once |
| 1.2 | Cancel envelope through the public API (part of the authenticated session) | `{"image": "x"}` and other malformed bodies → 400; a cancel on someone else's job → 404 |

## 2. Render basics and the owner's timing

| # | Check | Pass when |
|---|---|---|
| (b) | One cold + one warm render per model (FIBO, Kandinsky, BiRefNet) | All succeed; new snapshots created; start labels (R3) match Modal's dashboard |
| P7 | Owner timing: one single + one batch of 4, press Generate → image on screen | Times recorded per stage; this is the baseline for Perceived Performance |
| R2 | Per-call render limit | An over-limit render ends `timed_out` with a confirmed stop |
| R4 | Modal pool counts in logs | Counts match the dashboard |

## 3. Single path

| # | Check | Pass when |
|---|---|---|
| (c) | Two BiRefNet renders at once | Two containers, both succeed |
| (d) | Pool full (pool limited to 1 GPU, 2 renders) | The second waits and is not failed |
| (e) | A start that hangs | Fails `gpu_unavailable` at the start limit; call cancelled |
| (f) | Breaker | 2 failed starts → pause → exactly one trial start |
| (g) | Cancel one of two BiRefNet renders | Only that container stops; M13 gone |
| (h) | After all checks | No stray GPU containers; watchdog quiet |
| (i) | ComfyUI killed mid-render | `renderer_stopped`; container retired |

## 4. Cancellation (O1 + D1–D3)

| # | Check | Pass when |
|---|---|---|
| (j) | Cancel mid-render ×3 per model | Stops with `how=stopped` (not killed). Seconds logged; `STOP_CONFIRM_SECONDS` (10 s) and `CANCEL_CHECK_SECONDS` (1 s) re-derived from these numbers |
| (k) | Kandinsky mid-image | Stops within the same image (module hook) |
| (l) | GPU memory after each stop | `vram_free` back to `vram_ready` within measured noise; reuse rule set from the numbers |
| (m) | Reuse after a cancel | The next render on the same container succeeds; same seed gives a matching image |
| (n) | Batch of 3, cancel image 2 | Images 1 and 3 kept; batch `partial` |
| (o) | Cancel before the GPU starts | No image; no GPU call started (D1 claim check), or the call cancelled; measure whether Modal still boots a container |
| (p) | Hook speed cost | Render time with the hook within the run-to-run spread of a no-hook copy (else limit the hook to Kandinsky) |
| (q) | Fallback (no-hook copy, heavy Kandinsky) | ComfyUI killed, container retired, restarted only for the next image, which renders |
| D1a | Requested vs confirmed | Job shows `cancel.state` `requested` and then `confirmed` (or `finished_first`) |
| D1b | Supabase saved, R2 write blocked for the writer | API answers "stop requested"; marker appears when R2 is back (reconciler); outcome `canceled` |
| D1c | Modal cancel refused | Saved cancel stands; GPU stops from the marker |
| D2 | Canceled/failed image inside a batch | Its status changes within seconds, before the next image finishes (`ended.json`) |
| D3 | Fallback on the last image | No ComfyUI restart (`comfy_restarted` absent) |

## 5. Deferred from P3 (FMEA §7)

| # | Check | Pass when |
|---|---|---|
| G7 | Wrong storage secret on a GPU copy | Job fails `storage_unavailable` with the reason shown |
| F17 | Node error end to end on a GPU | Job shows `render_error` + node type in the API |
| Half-open | Breaker trial on a live pool | One trial; closes on success, reopens on failure |

## 6. Perceived Performance (PP1–PP9)

Rides on the renders above; no extra GPU work. Source of truth: [PERCEIVED-PERFORMANCE](PERCEIVED-PERFORMANCE.md#acceptance-criteria-measurable).

| # | Check | Pass when |
|---|---|---|
| PP-a | Timeline on every P7 render (AC2) | One `render_timeline` line per image with all events (`pool_wait` only if the pool was full) |
| PP-b | Stages from the API during a single and a batch of 4 (AC1, PP8) | Polled stages follow the recorded events in order; per-image cancel states correct |
| PP-c | Two requests against a full pool (AC4/AC5) | `waiting.ahead` counts the earlier one only; `earlier_waiting` logged; `queue_count_drift` noted |
| PP-d | API role reads after the migration | Progress answers carry stages (not dropped by a permission error) |
| PP-e | Live messages (PP6) during a single and a batch of 4, watched with the owner's signed-in Realtime channel | One message per real change, per image, in order; no `progress_event_skipped` in logs; GET agrees with the last message |
| PP-f | Isolation: a second test user subscribes to the owner's topic | Join refused or no messages received; a client send to the topic is refused |
| PP-g | Reconnect: drop the connection mid-render, then reconnect | GET after resubscribe shows the true state; no older stage shown; nothing submitted twice |
| PP-h | Failed send (fault injection: revoke `publish_progress` from the writer for one render, then restore) | Render completes; `progress_event_skipped` logged; the app catches up from GET |

## Stays offline (cannot be produced safely or cheaply)

F8 spawn failure after a reservation · the N1 2,200 s last-resort limit · GPU out of memory · the $30 workspace limit (N2) · Modal's order inside a pool (N3).

## Cost estimate (for the owner's cap decision at P7)

Expected ≈ $0.89, worst case ≈ $2.89 (A10G all-in $0.000398/s). [Breakdown](P3-CLOSURE-PLAN.md#4-p7-qualification-plan). D1–D3 add no separate GPU tests: they ride on (j), (n), (o) and (q).
