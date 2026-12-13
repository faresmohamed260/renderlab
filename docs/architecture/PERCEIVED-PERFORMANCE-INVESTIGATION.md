# Perceived Performance Engineering — investigation (step 1)

> ➡️ **Decided 2026-12-13 — current status lives in [PERCEIVED-PERFORMANCE](PERCEIVED-PERFORMANCE.md).** This page is the historical proposal/evidence.

> 🟠 **Findings for owner review. Nothing decided, nothing built, $0.** Started 2026-12-13 after P3 closed (owner D5). Same method as [RENDER-FMEA](RENDER-FMEA.md): read the code, separate ✅ confirmed / 🟡 suspected / ❔ unknown, cite measurements, propose; the owner decides UX policy.
> Yardstick (owner): **press Generate → image on screen**. Scope: [planned programme](AUTH-READINESS.md#planned-programmes).

## At a glance

| | |
|---|---|
| 🔴 Biggest gap | Progress stages read **old Modal files the single path never writes** → a render would show "Preparing" until it finishes (G1) |
| 🟠 No baseline | Press → image has **never been timed** on the current setup (Oracle + single path). All numbers below are from the old Modal-CPU path |
| 🟠 Estimates | "Usual time" and queue wait come from old-path numbers and assume renders run one after another (G2, G3) |
| 🟢 Already good | Step previews while rendering, finished image shown before history saves it, fixed error messages, cancel acknowledged at once (D1) |
| ⚪ No app yet | No frontend exists (Stitch designs only), so this covers the API contract the app will use plus the Stitch design behaviour |

## 1. Today's timeline (what the user would experience)

Historical numbers: old Modal-CPU path, batch of 3 FIBO, 2026-12-11 ([evidence](DIRECT-RENDER-PATH.md)). ❔ = not measured on the current setup.

| # | Moment | Old path (measured) | Current setup | What the API tells the user |
|---|---|---|---|---|
| 1 | Press Generate → receipt | ❔ | ❔ | `202` + job id |
| 2 | Writer reserves the action | 3.6 s | ❔ | `queued` |
| 3 | Prompt writing (Gemini, FIBO only) | 12–17 s | ❔ (~4 s estimated, [CPU move](CPU-HOST-MOVE.md)) | `preparing` |
| 4 | Save run + publish request | 6.0 s | ❔ | `preparing` |
| 5 | GPU start (snapshot, in parallel with 3–4) | ready after ~8 s | ❔ | `preparing` (should be `generating`, see G1) |
| 6 | First step preview | ~29 s | ❔ | `previews[]` (blurry frame) |
| 7 | First finished image | 40.6 s | ❔ | `previews[]` final link |
| 8 | Recorded in history / last image | 54.5 s (last of 3: 69 s on one GPU) | ❔ | `succeeded` |

## 2. Findings

| ID | Finding | Evidence | Status |
|---|---|---|---|
| G1 | `job_progress._single` reads the claim in the old Modal volume (`submission-keys/…`). The single path writes its stages to Supabase `render_tasks` (`claimed → gpu_accepted → rendering → recorded`, plus `progress_step`), not there, so `generating`/`saving` are never reported. Each poll also makes Modal Volume API reads from Oracle (against "Modal renders only") | `job_progress.py:130`, `auth_api.py:543`, `render_queue.py:53` | ✅ confirmed by code; ❔ not seen live |
| G2 | `typicalSeconds` = old measurements: preparing 45 s (2026-12-09 cold start), warm render per workflow (A5) + 32 s model load. The single path restores a loaded model from a snapshot, so the 32 s add-on probably no longer applies | `job_progress.py:24-38` | ✅ stale source; 🟡 values wrong |
| G3 | Queue wait = renders ahead (all users, all models) × 75 s. The single path renders in parallel up to each pool's GPU limit, so this overstates the wait, and "queued" really means the writer has not reserved yet, not a GPU queue | `async_jobs.py:255-268` | ✅ confirmed by code |
| G4 | No end-to-end timing exists for the current setup; each stage above is ❔ | P7 not run | ✅ |
| G5 | Polling only, with no advised interval. The poll gap adds to perceived time (on average half the interval). Job status: server p50 0.03 s; end-to-end p50 0.76 s from the owner's PC (load test, 100 sessions) | [P4 load test](P4-SCALING.md) | ✅ measured (under load); ❔ single user |
| G6 | Step previews exist but the frame rate and first-frame time on the current path are unknown; the first frame was ~29 s on the old path | `library_index.render_previews` | ❔ |
| G7 | Batches: `progress.batch` is a count (`done/total`) with no per-image state, though D2 now settles each image on its own | `job_progress.py` | ✅ |
| G8 | Thumbnails from R2: p95 4.96 s from the owner's PC during the load test; not measured for one user | [P4](P4-SCALING.md) | 🟡 load artefact likely |
| G9 | No "slow" signal from the server: the app must decide when a stage is slow; the agreed rule (owner rule: "slow" at ≈2× the measured usual time) has no measured inputs yet (G2/G4) | — | ✅ |
| G10 | Cold paths: the first render after a deploy builds the GPU snapshot (70 s measured); BiRefNet's start limit is 280 s | [DIRECT-RENDER-PATH](DIRECT-RENDER-PATH.md), RENDER-FMEA | ✅ measured once |

## 3. Proposed improvements (owner picks; no order implied)

**Full detail per proposal (before/after, actual vs perceived, resources, verification, alternatives): [PERCEIVED-PERFORMANCE-PROPOSALS.md](PERCEIVED-PERFORMANCE-PROPOSALS.md).**

| ID | Proposal | Fixes | Kind | Needs your decision on |
|---|---|---|---|---|
| PP1 | Read stages from Supabase `render_tasks` (one query, already indexed) and stop reading Modal volumes | G1 | Bug fix (backend) | Go-ahead only |
| PP2 | Stage timestamps in one structured log line per render (press → receipt → reserve → prompt → GPU accepted → first preview → image → recorded); P7 owner timing becomes the baseline | G4, G2 | Measurement | Go-ahead only |
| PP3 | "Usual time" per stage from PP2 data (median, with the sample count shown in evidence) | G2, G9 | Backend | Which statistic (median vs p75) |
| PP4 | Honest queue message: per-pool "waiting for a free GPU" only when the pool is really full; otherwise no wait figure | G3 | Backend + copy | Wording |
| PP5 | Feedback thresholds policy: instant acknowledgement, then named stage, then "taking longer than usual" past ≈2× usual; never fails a job | G9 | UX policy | Thresholds |
| PP6 | Poll contract: server-advised interval per stage, or push (Server-Sent Events) | G5 | Architecture | Poll vs push |
| PP7 | Optimistic card: the app shows the job card on click, before the receipt returns | §1 row 1 | UX (Stitch) | Yes/no |
| PP8 | Per-image batch state (`progress.batch.images`) so each card changes on its own | G7 | Backend + Stitch | Yes/no |
| PP9 | Progressive reveal: step-preview cadence, blur-to-sharp, preload the final image while it is saved | G6, G8 | UX + GPU worker | Cadence (costs nothing on the GPU per measurement, to verify) |

## 4. What happens next (proposed)

1. You pick from PP1–PP9 (PP1 and PP2 are low risk and unblock the rest).
2. Offline build + tests for the chosen items. No paid runs (D4).
3. At P7: one timed single + batch render = the baseline; re-derive every number above.
4. Then the UX policy items (PP5–PP9) go to Stitch (agent-run edits, style preserved).

**Not verified (disclosed):** everything marked ❔; G1's effect is inferred from code, not seen in a live render (none has run on the current setup).
