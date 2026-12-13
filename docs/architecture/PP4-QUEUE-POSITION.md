# PP4 — Queue position and ETA: what is possible

> ➡️ **Decided 2026-12-13 — current status lives in [PERCEIVED-PERFORMANCE](PERCEIVED-PERFORMANCE.md).** This page is the historical proposal/evidence.

> 🟠 **Investigation for owner review. Nothing built, $0, no paid tests.** Owner ask (2026-12-13): a reliable, live-updating queue position next to the ETA, without bringing back our own GPU scheduler. Part of [Perceived Performance PP4](PERCEIVED-PERFORMANCE-PROPOSALS.md#pp4--honest-wait-message).
> ✅ confirmed · 🟡 inferred · ❔ unknown.

## At a glance

| Question | Answer |
|---|---|
| Does Modal give one job's queue position? | ❌ **No** ✅ |
| Does Modal promise an order (first come, first served)? | ❌ **Not documented** ✅ (our open item N3) |
| Can a single Modal call say "waiting" vs "running"? | ❌ No: `PENDING` covers both ✅ |
| What does Modal give? | Per-pool snapshot counts only: waiting inputs, containers, running inputs, free slots ✅. Seen lagging: still showed 1 waiting 45 s after a cancel (probe 2026-12-12) ✅ |
| Can we still show a reliable position? | 🟢 **Yes, from our own render queue in Supabase**, which already records every render, its pool, submit time, GPU acceptance and cancels. That needs no scheduler. It gives an exact **"submitted before you and not started"** count. It becomes your **execution position** only if Modal serves in submit order, which we can measure ourselves (option C) |
| Exact execution position? | Exact for images **inside your own batch** (one GPU renders them in order). Across users it is only possible by deciding the order ourselves, which is the scheduler you removed |
| Recommendation | **B + C + E**, with Modal's counts (D) as a background cross-check only. ETA only from our own measured render times |

## 1. Evidence

| Source | Finding |
|---|---|
| Modal SDK 1.7.0, `Function.get_current_stats()` (`_functions.py:2282`) | Returns `backlog`, `num_total_runners`, `num_running_inputs`, `input_headroom` for the whole function (one parameterised pool) ✅ |
| Modal SDK `FunctionCall` | `get`, `num_inputs`, `cancel`, `get_call_graph`. The call graph is "not populated in real-time" and best-effort per its own docstring; the status `InputStatus.PENDING` is used for both queued and running ✅ |
| Modal docs ([scale](https://modal.com/docs/guide/scale), [job queue](https://modal.com/docs/guide/job-queue), [Function](https://modal.com/docs/reference/modal.Function), [FunctionCall](https://modal.com/docs/reference/modal.FunctionCall), [timeouts](https://modal.com/docs/guide/timeouts), read 2026-12-13) | No dispatch order, priority or fairness stated. The stats are called a "snapshot", with no freshness stated. Queued time does not count toward the call timeout. Cancel "terminate[s] its inputs"; nothing about queued inputs ✅ |
| Our probe 2026-12-12 ([audit](MODAL-PLATFORM-AUDIT.md)) | Counts are per pool ✅; backlog lagged ≥ 45 s after a cancel ✅ |
| Our render queue (`render_tasks`, Supabase) | Each row: `pool`, `created` (submit time), `stage` (`claimed` → `gpu_accepted` → `rendering`), `gpu_group` (one Modal call per batch), `stage_at`; D1 `render_cancels` ✅ |
| GPU acceptance signal | The GPU writes `accepted.json` the moment it takes a call; the submit loop checks it every 0.4 s (`history_app.py` delivery loop) ✅ + R2 latency ❔ |
| Every input to `renderlab-render` | Comes from our submit function (one setup, no other caller) ✅. So Modal's waiting inputs for a pool should equal our "submitted, not accepted" calls for it |

**Unit of queueing:** one Modal call = one batch (1–4 images, one GPU, rendered in order). Positions therefore count **calls**; ETAs weight each call by its image count.

## 2. Three kinds of "position" (kept apart in every label)

| Kind | Meaning | Exact? | Example wording |
|---|---|---|---|
| **Submitted earlier** | Calls for the same model submitted before yours, not yet taken by a GPU and not canceled | ✅ exact count (our records) | "2 requests ahead of you" |
| **Estimated execution position** | Where you will actually be served, **assuming** Modal serves in submit order | 🟡 estimate until C has measured the order | Same number, shown only when C supports it |
| **Exact execution position** | Known order of service | ✅ only inside your own batch (one GPU, index order) | "Image 3 of 4 · 2 ahead on your GPU" |

## 3. Approaches

| | Approach | Accuracy | Limitations | Resource overhead | Scheduler? |
|---|---|---|---|---|---|
| A | Ask Modal for the call's position | — | ❌ Not offered | — | No |
| **B** | **Count from our render queue:** same pool, submit time earlier than yours, no GPU acceptance, not settled, not canceled (D1), grouped per call | ✅ exact "submitted earlier"; updates on the next poll after each accept/cancel/finish (accept seen within ≈0.4 s + R2 latency ❔) | Equals execution position only if order = submit order (N3) | One indexed count per poll while waiting (~1 ms class query; ❔ measure). Needs a small index `(pool, created)` for unsettled rows | **No** (read-only) |
| **C** | **Measure Modal's order:** at each GPU accept, log whether an earlier-submitted call in the same pool was still waiting (`out_of_order`) | ✅ turns N3 from unknown into data | Needs real concurrent load; only P7 or real use produces it; no paid test now | One extra check per accept | No |
| D | Modal's pool counts (`get_current_stats`) as the position | 🟡 aggregate only; lagged ≥ 45 s once | No per-call info; lags after cancels | One Modal API call (CPU, no GPU) per read | No |
| D′ | Modal's counts as a **cross-check** (reconciler, e.g. once per pass), alarm when `backlog` ≠ our waiting count for longer than the measured lag | ✅ detects drift (lost rows, external callers) | Detection, not display | One call per pool per pass | No |
| **E** | **Exact position inside your batch** | ✅ exact | Only your own images | None (data already there) | No |
| F | Decide the order ourselves: hold calls until a GPU is free, then spawn in our order | ✅ exact for everyone | **Reintroduces the custom scheduler** (removed 2026-12-12: extra gaps, stuck-queue risk, slower starts) | Our own dispatcher + locking | **Yes** ❌ |

## 4. How each condition is handled (B + C + E)

| Condition | Handling |
|---|---|
| Several GPUs per pool | Position counts calls ahead; you start when one of the pool's `max_gpus` frees. "2 ahead, 2 GPUs" means likely next round. A queue position appears **only when the pool is really full** (`pool_full`, our evidence); otherwise the stage is "Starting a GPU", which is a start-up wait, not a queue |
| Cancellations | Canceled calls leave the count as soon as the cancel is saved (D1), before Modal's own counts catch up |
| Many users | Count includes everyone's calls in that pool; only the number is shown, never whose |
| Delayed provider stats | Not used for display (only D′ cross-check), so Modal's lag cannot make the position wrong |
| Out-of-order service by Modal | The count stays truthful ("submitted earlier"). C records it; if out-of-order turns out common, the label stays "requests ahead", never "your position" |
| Number goes up? | Cannot: it only counts calls submitted **before** yours. If later calls overtake you, your number does not fall as fast; PP5's "taking longer than usual" covers that honestly |
| Batch | Call position across the pool (B) + exact image position inside the batch (E) |
| Lost row / reconciler down | D′ alarm; the display shows the stage without a number when the count cannot be read (never a guess) |

## 5. ETA

**ETA = time until a GPU frees for you, plus your own render time.** It is built from:
- the `step/total` of renders already running (we have these);
- measured per-pool render and start times from PP2/PP3 (none exist yet for the current setup);
- the image counts of the calls ahead.

| Rule | Why |
|---|---|
| Shown as a range ("about 1–2 min"), from measured spread | A single number would claim more precision than we have |
| No ETA until measured samples exist; position only | Never fabricate |
| Re-computed on every poll; when exceeded, PP5 "taking longer than usual" | Honest, never "failed" |
| Labelled an estimate even when the position is exact | Render times vary |

## 6. Recommendation and what is needed from you

1. **Build B + E + D′ offline** (read-only, no scheduler, free). Labels: "N requests ahead of you" and "Image k of n".
2. **Add C** (order measurement) at the same time; its first real data comes at P7 or from normal use. Only if it shows submit order is kept do we relabel B as "your position".
3. **ETA** waits for PP2/PP3 measurements; until then show the position without a time.
4. **Not recommended:** F (it is the scheduler you removed). D alone is too coarse.

**Your decisions:** approve B + C + E + D′; wording "requests ahead of you" vs "your place in line" (the second only after C proves the order); OK to show no ETA until it is measured.

**Not verified (disclosed):** Modal's real dispatch order (N3), how far Modal's counts lag beyond the one 45 s observation, query cost on Supabase, and R2 latency for the accept signal. All of it is measured at P7, with no paid test before then.
