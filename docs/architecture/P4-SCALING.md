# P4 · Scaling and speed (100 users at once) - design, 2026-12-10

**Status: 🟠 building (non-GPU phases). GPU phases on hold (owner 2026-12-10).**

## Owner decisions (2026-12-10)

| # | Decision |
|---|---|
| D1 | 30 s sign-out delay rejected as too long → **instant sign-out kept**: token signature checked locally, session checked in the database (same region, one short query) instead of two calls to Supabase per request. |
| D2 | API moves to the EU (`region="eu"`, ~1.15× CPU price for the API only; routing `eu-west`). |
| D3 | 1 warm API container. |
| D4 | **4 GPUs at most** (owner 2026-12-10, after lifting the GPU hold). |
| D5 | Load test with 2 QA accounts × 50 sessions (reads only). |
| D6 | Stay on Supabase Free; decide after the load test. |

Goal (owner 2026-12-10): 100 users at once. Acceptance, measured as p95 under a 100-user load test: library list < 0.5 s · thumbnail < 0.3 s · job status check < 0.5 s · 100 simultaneous signed-in users with 0 errors. Enterprise-level performance = P4 + [P2](AUTH-READINESS.md) (measurement and alerts) + P5 (push updates).

## Where time and capacity go today (measured or read from code)

| # | Bottleneck | Evidence | Effect with 100 users |
|---|---|---|---|
| 1 | 🔴 Database connections | Supabase Free `max_connections` = 60 (13 in use). API can now open up to 20 containers × (8 job + 8 library) = 320. `renderlab_job_writer` has no connection limit. | Under load the API could use up every connection and starve the writer and account worker. Low risk today (tiny traffic); must be fixed first. |
| 2 | 🔴 Status checks queue behind one lock | `PostgresJobStore.transaction()` takes one global `pg_advisory_xact_lock` for every call, reads included (`status`, `list_jobs`). | 100 users polling run one at a time. |
| 3 | 🟠 Sign-in check per request | `SupabaseIdentity.authenticate` calls `/auth/v1/user` every request: 0.35–0.44 s even for refused requests (API logs). Project signs tokens with ES256 (public JWKS available). | Adds ~0.4 s to every call. |
| 4 | 🟠 Distance | API in us-east; database in eu-west-1. List executes ~1 s server-side. | Several Atlantic round trips per request. |
| 5 | 🟠 Cold starts | API `min_containers=0`; logs show 7.4 s total vs 2.6 s execution on a cold request. | First user after a quiet spell waits. |
| 6 | 🔴 Renders one after another | `history_action` is max 1 container and holds it for the whole render (it runs the Node history child, which calls the GPU). | 100th render waits ~75 min. |
| 7 | 🔴 One GPU | `Inference` max_containers 1 (A10G). | Same ~75 min. |
| 8 | ⚪ No place in line | Users see stages, not their position; owner sees no queue length. | No expectation of wait. |

## Proposed plan (each phase is its own change, tested, then deployed)

| Phase | Change | Fixes | Cost | Risk |
|---|---|---|---|---|
| **1 · Safety first** | Connection budget: smaller pools (2 job + 2 library per container), `renderlab_job_writer` CONNECTION LIMIT 40, leaving room for writer/worker/media roles. | #1 | none | low |
| **2 · Fast reads** | Status/list reads without the global lock (writes keep it; reads are single snapshots). Library list: one query, no per-request schema check after the first. | #2 | none | low; offline tests + live check |
| **3 · Local sign-in check** | Verify the token signature locally with Supabase's public ES256 keys (cached; refreshed on unknown key). Sign-out: confirm the session is still active at most every **30 s** per session (cached), instead of every request. | #3 | none | 🟡 owner trade-off: sign-out can take up to 30 s to apply |
| **4 · Near the data + warm** | Run the API in Modal's EU region next to the database; keep **1 warm API container**. | #4, #5 | small fixed monthly CPU cost (1 small container 24/7) | 🟡 API address may change; owner approves the move |
| **5 · Parallel renders** | Writer keeps only short durable steps (reserve, commit, record result). Each render runs in its own scalable **render runner** (CPU, max N) that calls the GPU and archives to R2, then hands the result back to the writer. Same keys, same commit-before-submit, never replay. | #6 | CPU only while rendering | 🔴 largest change: touches B1b durability; needs offline tests + live interruption qualification |
| **6 · More GPUs** | `Inference` max_containers 1 → **N** (scales to zero; pay only while rendering). | #7 | owner picks N | 🟡 cost: N GPUs can run at once |
| **7 · Place in line** | Status includes position and estimated wait; dashboard shows queue length. | #8 | none | low |
| **8 · Proof** | Load test: reads CPU-only from Modal (EU + US), 100 concurrent signed-in sessions; render sample of ~10 small images. Report p95 per target. | acceptance | small GPU sample | needs test accounts |

## Owner decisions

| # | Decision | Options | Recommendation |
|---|---|---|---|
| D1 | Sign-out delay | instant (keep today's call, ~0.4 s/request) · **up to 30 s** · up to 60 s | **30 s**: standard for token-based APIs; sign-out still blocks all new sessions immediately |
| D2 | API region | stay us-east · **move to EU (next to database)** | **EU**: biggest single speed gain; users are mostly in/near Europe/Middle East |
| D3 | Warm API container | none · **1 warm** | **1 warm**: removes cold starts for the first user |
| D4 | GPU max containers (N) | 2 · 4 · 8 · 10 | **4 to start**: 100 renders finish in ~20 min instead of ~75; raise after the load test |
| D5 | Load-test accounts | 2 QA accounts × 50 sessions · create ~10 test accounts (sign-ups stay closed; created by admin) | **2 × 50**: no new accounts; still 100 simultaneous signed-in sessions |
| D6 | Supabase plan | stay Free · paid compute | **stay Free** for now; decide after the load test (phase 1 keeps us inside 60 connections) |

Unchanged rules: no user quotas or caps (owner 2026-12-08); private archive; owner checks; durable keys; never auto-replay; production deployments never stopped.

## Build order (after OK)

1 → 2 → 3 → 4 (CPU-only, fast wins, each with a before/after timing) → 5 + 6 (parallel renders, qualified with a small GPU sample) → 7 → 8 (load test against the targets).


## Build progress - 2026-12-10

| Phase | Status | Evidence |
|---|---|---|
| 1 · Connection budget | 🟢 live | Per-container hard cap (job 2 + library 2), API max 6 containers × 16 requests, `media_derive` max 2; roles `renderlab_job_writer` CONNECTION LIMIT 30, `renderlab_media_writer` 4 (total ≤ 60). |
| 2 · Lock-free reads | 🟢 live | `status`/`list_jobs` use one REPEATABLE READ READ ONLY snapshot, no advisory lock; writes unchanged. |
| 3 · Local sign-in check | 🟢 live | `LocalSupabaseIdentity`: ES256 signature with cached public keys (refetch on unknown key ≤ 1/min); every request also passes `renderlab_private.api_session_active` (instant sign-out, ban, deletion, MFA). Executable only by the API role (checked: authenticated/anon false). `cryptography==51.0.1` pinned (image + CI). |
| 4 · EU + warm | 🟢 live | `region="eu"`, `min_containers=1`. Modal 1.4.2 has no routing-region option, so requests still enter at us-east (URL unchanged) and are carried to the EU container; database round trips are now local. |
| 7 · Place in line | 🟢 live | Queued jobs show `progress.queue = {ahead, estimatedWaitSeconds}` (receipts ahead, capped by the writer's Modal backlog; 75 s per render). |
| 8 · Load test (reads) | 🟠 run twice | See below: server meets targets; end-to-end from the owner's PC does not. |
| 5, 6 · GPU | ⏸️ on hold | Owner 2026-12-10. |

Offline: regression gate all OK (289 + 9 + 34 + 5 + 10 + 8); new tests for local sign-in (6), connection cap/lock-free reads, place in line.

## Load test - 2026-12-10 (100 sessions, 2 accounts × 50, 60 s, reads only, from the owner's PC in Egypt)

| Measure (p95) | Target | Run 1 end-to-end | Run 2 end-to-end | Run 2 server time (`Server-Timing`) |
|---|---|---|---|---|
| Library list | < 0.5 s | 1.56 s | 1.98 s (p50 0.41) | 🟢 **0.21 s** (p50 0.14) |
| Job status | < 0.5 s | 1.25 s | 1.11 s (p50 0.45) | 🟢 **0.35 s** (p50 0.19) |
| Thumbnail (R2 direct) | < 0.3 s | 1.45 s | 1.38 s (p50 0.11) | — (not our server) |
| Errors | 0 | 🟢 0 / 2,687 | 🟢 0 / 2,782 | — |

- Between runs: reads cut from ~8 database round trips to 1–2 (single statements, one-trip snapshot), 8 requests per container; Modal scaled the API to 4 containers under load.
- **Server meets both targets. End-to-end from Egypt does not**, for two reasons outside the server: (1) Modal 1.4.2 has no routing-region option, so every request enters at us-east and crosses the Atlantic twice before reaching the EU container; (2) all 100 users ran in one Python process on one home PC, which inflates p95 (thumbnails from Cloudflare show the same pattern: p50 0.11 s, p95 1.38 s).
- Next to close the gap: Modal client upgrade (1.4.2 → 1.7.0) if it offers an EU entry point (dependency + security review), then rerun the load test from an independent EU load generator as well as the PC.

## Load test on Oracle - 2026-12-11 (100 sessions, 2 test accounts × 50, 60 s, reads only, from the owner's PC) 🔴

| Measure (p95) | Target | End-to-end | Server time (`Server-Timing`) |
|---|---|---|---|
| Library list | < 0.5 s | 🔴 7.76 s (p50 5.47) | 🔴 6.33 s (p50 4.23) |
| Job status | < 0.5 s | 🔴 8.00 s (p50 5.57) | 🔴 6.71 s (p50 4.61) |
| Thumbnail (R2 direct) | < 0.3 s | not measured (test link helper failed; R2 is not our server) | — |
| Errors | 0 | 🟠 2 / 1,152 (status 503) | — |

- **Cause: the server's CPU allowance.** While loaded, `renderlab-api` (VM.Standard.E2.1.Micro) showed ~21% user CPU, ~50% taken by the hypervisor (steal) and ~30% idle. That is the same ~25% cap measured for B5. Memory was fine (≥ 99 MB free, no swap). Requests queued: one request alone takes ~0.1 s of server time, and 100 users need ~20 requests/s, about 4× what this shape gives us. The keep-busy job was not running (18:06 UTC, outside its minute 0–15 window).
- Unloaded single requests from Egypt: library 0.09–0.10 s server time.
- Clean-up done: 2 test accounts deleted (Supabase back to 1 user), 50 fake jobs + 50 attempts deleted (0 left), R2 test object removed, token files deleted.
- Tool: [`tools/load_test.py`](../../tools/load_test.py) (+ tests), reusable.

**Options (owner to choose):**

| Option | What | Cost | Verdict |
|---|---|---|---|
| **A · Move the API to an Arm server (recommended)** | Oracle Always Free also includes Ampere A1 (up to 4 cores, 24 GB, not throttled like E2 Micro). New A1 server, same setup scripts; then re-run this test | free (Always Free); A1 capacity can be "out of stock" in a region, retry needed | 🟢 |
| B · Make each request cheaper first | Cache sign-in checks for a short time, more API workers, fewer DB/TLS round trips; then re-test on the same server | free, code changes + security review of auth caching | 🟠 alone probably not 4× |
| C · Accept fewer users at once | Lower the 100-user target | free | 🔴 changes the owner's goal |

**Owner choice 2026-12-11: A (Arm A1).** Rule from the earlier attempt: A1 was "out of capacity" in London AD-1/AD-2, and changing zone once silently switched the shape to a paid E5; check "Always Free-eligible" + shape on the review page before every create.

**Attempt 2026-12-11 ~18:30 UTC:** `renderlab-arm`, VM.Standard.A1.Flex 2 OCPU / 12 GB ("Always Free-eligible"), Ubuntu 24.04 Minimal aarch64, existing VCN/subnet, RenderLab SSH key. AD-1 and AD-2: "Out of capacity for shape VM.Standard.A1.Flex". AD-3: no free shape offered for this image at all. Form cancelled; instance list checked: nothing created (still 2 E2 Micros + the old terminated E5). Free Arm capacity in London has to be retried.

**Automatic retry (owner 2026-12-11):** `deploy/oracle/arm_retry.py` + `renderlab-armretry.timer` on `renderlab-prompt` (every 5 min; oci SDK 2.194.0 in its own venv). Shape fixed to VM.Standard.A1.Flex 2 OCPU / 12 GB and refused otherwise (tests in `tools/test_arm_retry.py`); tries AD-1..3; stops for good once `renderlab-arm` exists. Owner added the API key 2026-12-11 (fingerprint 29:cc:…:61:95; private key generated on the server and never left it, `/etc/renderlab/oci`, root only). Dry run: image Canonical-Ubuntu-24.04-Minimal-aarch64-2026.11.05-0, A1.Flex 2/12, all 3 zones, subnet found. First rounds: AD-1/AD-2 "out of capacity"; AD-3 "LimitExceeded" (no Arm allowance in that zone for this account) → skipped; Oracle 429 "too many requests" → wait for the next round. Running every 5 min. Owner deletes the key once the server exists.

## Speed-up + load test 2 on Oracle - 2026-12-11 18:38 UTC (same test, after the fix)

Profile on the server (one signed-in request, no load): token check 0.2 ms CPU; session check 12 ms, library list 36 ms (3 database trips), status 47 ms (4 trips); database round trip London → Ireland 11 ms. **The time was database trips while holding one of only 2 shared connections**, not CPU.

Fix (owner chose "speed up", 2026-12-11): library first page and job status are now ONE statement each (one trip, no BEGIN/COMMIT; deletion status keeps its 3-read snapshot); API database pool 2 → 6 (about 10 connections used by everything else, Supabase Free allows 60). Session check unchanged (security). Tests: +1 status equivalence test, +1 one-trip/pool test; gate 419 + 75 OK.

| Measure (p95) | Target | Before (server time) | After: server time | After: end-to-end from the owner's PC |
|---|---|---|---|---|
| Library list | < 0.5 s | 🔴 6.33 s | 🟢 **0.22 s** (p50 0.03) | 🔴 2.19 s (p50 0.76) |
| Job status | < 0.5 s | 🔴 6.71 s | 🟢 **0.21 s** (p50 0.03) | 🔴 1.98 s (p50 0.76) |
| Thumbnail (Cloudflare R2, not our server) | < 0.3 s | — | — | 🔴 4.96 s, 25 timeouts / 1,176 |
| API errors | 0 | 🟠 2 | 🟢 **0 / 2,352** | — |

- Throughput doubled (2,352 vs 1,152 requests in 60 s). Server: CPU ours ≤ 16%, steal ≤ 50%, idle ≥ 34%, ≥ 108 MB free, no swap.
- **Server now meets the targets. End-to-end does not, and the thumbnail result shows why:** R2 files come straight from Cloudflare, not our server, yet took 5 s. 100 sessions in one Python process on one home connection (new TLS handshake per request) is the bottleneck. Same pattern as 2026-12-10. Needs a load generator that is not the owner's PC before P4 can close.
- Clean-up done again: 2 test accounts deleted (1 user left), 50 jobs + 50 attempts deleted (0 left), R2 test object removed, tokens deleted.

## Re-measure on Oracle - plan (2026-12-11)

The 2026-12-10 numbers above were against Modal entry points, which are gone. The API now runs on one Oracle Always Free server (2 vCPU, 1 GB). Re-run the same reads-only test against it; no GPU, no renders.

| Step | What | Needs |
|---|---|---|
| 1 | 2 disposable test accounts made with the Supabase admin API (sign-ups stay off), deleted after | 🟢 owner OK 2026-12-11; done and deleted |
| 2 | A few fake library entries per test account (test data, no render) so list / status / thumbnail have something to read | from step 1 |
| 3 | `tools/load_test.py` (new; the 2026-12-10 script was never saved): 100 sessions (2 × 50), 60 s, `GET /v1/jobs`, `GET /v1/jobs/{id}`, thumbnail; p50/p95 end-to-end + `Server-Timing`, errors | none |
| 4 | Watch the server while it runs (CPU, memory, swap); if 1 GB is not enough, report it before changing anything | none |
| 5 | Delete test accounts and their data; write results here and in the checklist | none |

Same targets: p95 library < 0.5 s · thumbnail < 0.3 s · status < 0.5 s · 0 errors.

## European entry point: Modal upgrade check - 2026-12-10

| Question | Finding |
|---|---|
| Does a newer Modal offer it? | 🟢 Yes: `routing_region="eu-west"` (Dublin) on `@app.function`, Modal client ≥ 1.4.3, **Public Beta**. Verified in client 1.7.0 (`App.function` has `routing_region`). |
| Does it help? | 🟢 Measured from the owner's PC with a throwaway app (`renderlab-p4-routing-probe`, stopped): `/health` p50 **257 ms → 107 ms** (p95 263 → 111 ms) per request. |
| Address change? | 🟠 Yes: new endpoint `…eu-west.modal.run`, and routing can only be set on a function's first deploy, so the API needs a new function (new URL); the old one can be retired after switching. |
| Breaking changes 1.4.2 → 1.7.0 for our code? | 🟢 None in the APIs we use (checked: function/cls options, secrets, volumes, Function/Cls lookup, FunctionCall, images; no `@app.cls __init__`, no `Volume.delete`, all images Python 3.12). |
| Catch | 🔴 Client 1.7.0 refuses image builder 2024.10 (ours). Moving to builder 2025.06 rebuilds every image on next deploy, including the GPU inference image, which then needs GPU requalification (GPU work is on hold). |

**Options**

| | Option | Gain | Cost / risk |
|---|---|---|---|
| A | API-only upgrade now: deploy `renderlab-api` with client 1.7.0 + builder 2025.06 + EU entry; other apps stay on 1.4.2 until the GPU work resumes | ~150 ms per request now | Temporary exception to "same pins everywhere" (CI would test the API with 1.7.0); new API URL |
| B | Upgrade everything together when GPU phases resume | Same gain, one clean upgrade | Waits for GPU work |
| C | Stay | none | ~150 ms extra per request from Egypt |

**Owner decision 2026-12-10: option B.** The Modal 1.7.0 upgrade (image builder 2025.06, new API function with `routing_region="eu-west"`, new URL) is done together with the GPU phases 5–6 when the hold lifts, followed by GPU requalification and a rerun of the load test (PC + EU generator). Until then the API stays on 1.4.2 with the us-east entry point.

## GPU hold lifted - 2026-12-10

**Done (live):** Modal client 1.7.0 (pins: CI, API, auth host, account worker; `pip check` OK; regression gate OK). API redeployed with image builder 2025.06 (`MODAL_IMAGE_BUILDER_VERSION=2025.06` at deploy time; 1.7.0 refuses 2024.10) as new function `api_eu`, `routing_region="eu-west"`, label `renderlab-api`:
`https://faresmohamed260-main--renderlab-api.eu-west.modal.run`. Health 200 (p50 126 ms from the owner's PC, server 1 ms), signed-out list 401. Old `…renderlab-api-api.us-east.modal.run` retired (404). QA relay URL updated (outside Git). Other apps keep their running images until their next deploy, which must also set the builder variable.

**Finding: phases 5 and 6 are a redesign, not a setting.** Raising `Inference` max_containers to 4 today would be unsafe:

| Today's single-GPU design (`modal_app.py`) | What breaks with several GPU containers |
|---|---|
| One shared scratch batch on the `renderlab-inference-state` volume; each new container's boot runs `reconcile_interrupted` + quarantine | A second container starting would treat the first one's running renders as interrupted and quarantine them |
| Gateway claims/receipts files on the same volume, committed every 20 s | Volume commits from different containers are last-writer-wins: receipts can be lost |
| `hold.spawn` assumes "the same single-container class pool"; it returns `lost` when it lands on another container | Renders still running would be reported lost |
| History polls the job over one `serve` web URL | Requests are load-balanced: status may reach a container that never saw the job |

And the GPU renders ComfyUI's queue one at a time, so parallel writers (phase 5) only help together with several GPUs (phase 6).

**Proposed redesign (needs owner OK; several sessions; GPU qualification cost):** one render = one native Modal call to a GPU render function (max 4 containers, one render per container at a time, container-local scratch wiped between renders, outputs archived to R2 by that call). The history writer only does short durable steps: commit intent → spawn → commit the call ID (commit-before-submit kept) → later record the result from the call. A lost container shows as a failed call → run marked interrupted, never replayed. Recovery, deletion and acknowledgment rules unchanged. Qualify: offline tests, live small renders ×4 in parallel, forced worker interruption, then the load test with a ~10-image render sample.

## Owner direction - 2026-12-10 (parallel renders, discussion)

Goal: loosely coupled and scalable; jobs run in parallel; several models in use by different users at once; GPU count 4 now, must be able to grow (N is a setting, not a design constant). Agreed:

| # | Decision |
|---|---|
| D7 | Fair order across users in the queue: decides who goes next only; nobody is limited (no-quota rule unchanged). |
| D8 | Build for a GPU type per model family (A10G everywhere for now). |
| D9 | Measure 2 renders at once on one A10G before deciding the per-GPU unit (small GPU cost). Owner asked first to confirm the design follows standard enterprise practice. |

Proposed shape (not built): durable job queue (Postgres) → dispatcher with N GPU slots, fair ordering and model-aware routing → one GPU pool per model family, stateless workers (own scratch, outputs straight to R2) → results back to the queue; history/library records only.

## GPU test: one A10G, 1 render vs 2 at once - 2026-12-10 (D9)

Script [`model-infra/qualify_gpu_concurrency.py`](../../archive/model-infra/qualify_gpu_concurrency.py) (opt-in, isolated: deployed lab image rebuilt with builder 2025.06, read-only models, temporary local state, no production state/secrets). Ephemeral app `renderlab-p4-gpu-concurrency` `ap-WdUvTwH3UQ8aP3AAyBRw8b`, ran ~7 min, stopped (0 tasks). Test settings: FIBO 512×512, 8 steps; BiRefNet fixture. GPU: NVIDIA A10, 23 GB.

| Case | Wall time | Peak GPU memory | Result |
|---|---|---|---|
| BiRefNet, 1 alone | 0.62 s | 2.9–4.8 GB | 🟢 |
| BiRefNet, 2 queued (one ComfyUI) | 1.24 s | 2.9 GB | 🟢 (one after another) |
| BiRefNet, 2 at once (two ComfyUI) | 1.03 s | 5.9 GB | 🟢 **only 1.2× throughput** |
| FIBO, first load of the model | 14–21 s | 22.4 GB | model switch cost |
| FIBO, 1 alone | 3.2–3.4 s | 21.7 GB | 🟢 |
| FIBO, 2 queued (one ComfyUI) | 6.25 s | 22.2 GB | 🟢 |
| FIBO, 2 at once (two ComfyUI) | 3.82 s | 22.6 GB | 🔴 **second job failed** (GPU memory full) |
| FIBO + BiRefNet at once (two ComfyUI) | 3.65 s | 21.8 GB | 🔴 **BiRefNet failed** |
| FIBO then BiRefNet queued (one ComfyUI) | 3.87 s | 22.3 GB | 🟢 |

**Conclusion:** one render per GPU at a time is the right unit (matches standard practice for image models). Two at once gives ~20% more for small models and fails for FIBO, which uses ~22 of 23 GB; mixing a small model next to FIBO also fails. Loading a big model costs 14–21 s against a ~3 s render, so model-aware routing (per-model GPU pools that keep the model loaded) matters more than packing jobs onto one GPU.

Follow-up found: Modal 1.7.0 changed `modal app/container list --json` keys (`app_id`, `description`, `state`, `tasks`, `app_name`); older qualification scripts that read `App Name`/`Description` (inspect_scratch, qualify_* with idle-container checks) must be updated before their next run.

## Owner direction - 2026-12-10 (after the GPU test)

| # | Decision |
|---|---|
| D10 | Different models on different GPUs (one GPU pool per model). Smaller models may run several renders at once on one GPU; "renders per GPU" is a per-pool setting (FIBO 1; BiRefNet 2 to start; Kandinsky ImageSR to be measured). |

Routing key is the **model**, not the app or workflow: every workflow on that model shares the pool and reuses the loaded weights.

| Pool (model) | Apps / templates served | Workflows |
|---|---|---|
| FIBO (`fibo-2`) | create-image, edit-image, ghost-mannequin, image-relighting, product-photography | fibo-generate, fibo-edit-1…4 |
| Kandinsky ImageSR (`kandinsky-imagesr-2`) | enhance-upscale, faithful-upscale | kandinsky-imagesr-upscale |
| BiRefNet (`birefnet`) | remove-background | birefnet-remove-background |

Caveat: a workflow that adds extra weights (e.g. a LoRA or upscaler) on top of FIBO needs memory FIBO already uses (~22 of 23 GB); such workflows must be measured, and may need a bigger GPU type for that pool (D8).

## Full parallel-render design

Written 2026-12-10 at the owner's request: [P4-PARALLEL-RENDERS.md](P4-PARALLEL-RENDERS.md) (proposal; owner decisions O1–O3 pending).
