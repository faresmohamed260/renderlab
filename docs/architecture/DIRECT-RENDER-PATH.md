# Direct render path — redesign

> 🟠 **Status (2026-12-11): stage 1 built and live (canary QA account). Batch of 3: 68 s → 59.5 s measured.** Stage 2 live: finished images are shown while history is still recording them (batch of 3: first image at 40.6 s, done 54.5 s). See [Stage 1](#stage-1-built-and-measured---2026-12-11) and [Stage 2](#stage-2-images-before-history---2026-12-11). The proposal below was owner-approved the same day.

> **2026-12-12:** the direct path is now the *only* path ([single-path design](SINGLE-PATH-RENDER-DESIGN.md), built offline, deployed at P7); the fallback queue path described below is removed.

![Today vs target render path](../visuals/direct-render-path.svg)

## Stage 1: built and measured - 2026-12-11

**What runs now (single images and batches, canary owners):** one warm function drives the run:
reserve → claim a GPU slot and start the GPU **while** the prompt is written → writer saves the run, then publishes the request → the waiting GPU renders at once → each image is recorded as soon as its GPU returns → return.
The dispatcher hop, result polling and duplicate recording are gone. The dispatcher now only sweeps direct tasks whose function was lost (after 45 min, from R2 evidence, never re-run).

| Live run (QA, verified, repeat-safe, deleted) | End to end | Before |
|---|---|---|
| Batch of 3, cold start from snapshot (`batch-10.json`) | **59.5 s** | 68 s (`batch-8.json`) |
| Single image, warm GPU (`direct-4.json`) | **45.6 s** | — |
| Batch of 3 right after a deploy (`batch-9.json`) | 90 s | one-off: writer start-up 25 s |
| `direct-1/2.json` | 70 / 72 s | GPU snapshot built (twice by Modal) |
| `direct-3.json` | 26 s | ❌ not valid: identical prompt served from ComfyUI cache; the check now uses a unique prompt |

**Where batch-10's 57 s went:**

| Step | Time | On the path because |
|---|---|---|
| Reserve (writer) | 3.6 s | identity before any preparation (A4 contract) |
| Prompt writing (Gemini) | 17.3 s | FIBO needs it; GPUs restore meanwhile (ready after ~8 s, then wait) |
| Save runs + publish (writer) | 6.0 s | rule: a GPU never starts for an unsaved run |
| GPU render (3 in parallel) | 16–17 s | real work |
| Record results (writer, one at a time) | 5–11 s | archive + history before the user sees it |
| Final view (writer) | 2.3 s | result shape |

**Not as proposed (disclosed):**

| Proposal | Built | Why |
|---|---|---|
| Submit inside the API | One warm function (`render_wait`) | the API image has no registry or preparation code; the API already polls a call ID |
| Identity = one Postgres row | Writer reservation (existing) + Postgres task row | the reservation is what blocks key reuse across all history |
| History after the user sees the image | History still saved before GPU and recorded before return | run IDs, media links, deletion and archive checks all read history; changing that is stage 2 |

**Cost note:** the writer and `render_wait` now keep one small CPU container warm each (they are on the user's path).

## Stage 3: one GPU per batch, images one by one, step previews - 2026-12-11

**Owner direction:** images arrive individually as soon as they are done; a batch runs on one GPU, one image after another; step previews are shown while each image renders (blur to sharp).

| What runs now | How |
|---|---|
| One GPU per batch | `Render.direct_batch(tasks)` renders the batch's images in order; the queue counts tasks with the same `gpu_group` as one GPU slot |
| Each image delivered on its own | the GPU writes each image's manifest to R2 when it is done; the submit function (`_deliver`) picks it up at once and records it while the next image renders |
| Step previews | ComfyUI `--preview-method latent2rgb` (built in, no extra model); the GPU uploads the latest frame (`preview.jpg`) and `progress.json` per step; the submit function copies the step to the queue; `GET /v1/jobs/{id}` shows `previews` entries with `final: false, step, total` |

| Live run (QA, final bytes checksum-verified, every step preview a JPEG, repeat-safe, deleted) | Step 1 visible | Final image visible |
|---|---|---|
| Batch of 3 (`step-batch-1.json`), image 1 | **29.1 s** | **39.9 s** |
| image 2 | 44.2 s | 54.6 s |
| image 3 | 58.9 s | 69.0 s |
| Single image (`step-1.json`), first run after deploy (GPU snapshot rebuilt) | 69.6 s | 80.4 s |

**Trade-off (disclosed):** on one GPU the last image of a batch of 3 now appears at 69 s (was ~48 s on 3 GPUs); the first image is unchanged (~40 s) and the user sees step previews from ~29 s. The single-image warm time was not re-measured. The preview frames were checked to be JPEGs, not looked at by a person. The queue path (no free GPU) still runs batch images on separate GPUs.

## Stage 2: images before history - 2026-12-11

**What runs now:** as soon as a GPU returns, its task row is marked `rendered` with the GPU manifest. While a job is still running, `GET /v1/jobs/{id}` adds `previews`: short-lived (300 s) signed links to those images in private render storage.

| Safety rule | How it holds |
|---|---|
| Only your own images | owner from the verified session; only this job's action key and its batch child keys |
| Only finished GPU work | `rendered` or settled-succeeded rows; output keys must belong to that task |
| No new write access | API reads 6 columns of `render_tasks` (read-only grant) and signs with its existing read-only R2 key |
| History unchanged | the run is still saved and verified (checksums) before the job reports `succeeded`; a preview failure never breaks job status |

| Live run (QA, checksums of preview bytes verified, repeat-safe, deleted) | Image visible | Job done |
|---|---|---|
| Single image (`preview-1.json`) | **39.2 s** | 43.9 s |
| Batch of 3 (`preview-batch-1.json`) | **40.6 / 41.4 / 47.6 s** | 54.5 s |

**Not as planned (disclosed):** the job still finishes only after history records (no early return), so run IDs, deletion and archive checks are unchanged. The previews were measured with the API's own preview code, database role and R2 key in a short-lived side app, not through a signed-in browser call; the API endpoint change is covered by offline tests.

**Still on the path:** prompt writing (Gemini, 12-17 s) and the writer's reserve + save (~5-9 s) before the GPU can start.

**Next options:** a prompt model on our own GPU ([plan](PROMPT-MODEL-PLAN.md); owner decision 1; needs a quality check), and a frontend that shows `previews`.

**Earlier stage 2 idea (superseded by the above):** return as soon as the GPU outputs are in private R2 (hash-checked), serve them from there, and record history in the background. Touches the API job status and media endpoints. A prompt model on the GPU (owner decision 1, later) would cut most of the remaining ~15 s of prompt writing.

## Goal

Owner direction (2026-12-11): the user waits only on **input → GPU → output**. Everything else runs in parallel and never makes the user wait.

## Today: 8 hand-offs before the user sees anything

Measured on a live batch of 3 (`batch-8.json`, 68 s). Real model work is about **24 s** (prompt 10 s plus render 14 s).

| # | Step on the user's path | Why it is there | Cost |
|---|---|---|---|
| 1 | API spawns the **waiter** (`render_wait`) | long-poll holder | ~1 s, 10 s cold |
| 2 | Waiter calls the **prompt service** (Gemini) | FIBO needs a structured prompt | ~10 s |
| 3 | Waiter calls the **writer** (`history_action`, one global lock) | reserve the action, build the graph, write the history record, stage to R2, insert queue row | ~9 s |
| 4 | **Dispatcher** wakes and spawns the GPU | queue → GPU | ~5 s |
| 5 | **GPU** renders | the only real work | ~14 s |
| 6 | **Recorder** writes history through the writer again | history projection | ~5 s |
| 7 | Waiter polls and returns | completion | ≤1 s |
| 8 | API poll returns to the client | completion | ≤1 s |

## Target: one direct path

| # | On the user's path | Cost (estimate from measured parts) |
|---|---|---|
| 1 | **Submit** (in the API, no lock): check ownership, validate the form, build the graph, insert **one task row** (unique owner + action key), then start the prompt **and** the GPU at the same moment | ~1 s |
| 2 | **Prompt writing ∥ GPU start**: the GPU restores from its snapshot (model already loaded) while Gemini writes the prompt; the GPU job waits for the prompt call | ~10–11 s (the longer of the two) |
| 3 | **GPU render**, output to private R2, task row → `rendered` | ~14 s |
| 4 | **Client poll** reads the task row and gets a signed link | ≤1 s |
| | **Single image or batch of 3 (3 GPUs in parallel)** | **~25 s** (today 68 s) |

**Off the path, in parallel (nobody waits):**

| Job | Becomes |
|---|---|
| History records, library, thumbnails | **Projector**: the writer reads rendered task rows and writes history afterwards |
| Archive verification | Runs after the user already has the image |
| Batch parent bookkeeping | Derived from the child task rows |
| Dispatcher | **Sweeper** only: finds lost or stuck tasks and marks them `uncertain`. It never replays a task. |
| Cleanup | Unchanged, runs in the background |

## Safety rules: same guarantees, no longer blocking

| Rule | Today | Target |
|---|---|---|
| 🟢 Ownership | Writer checks the trusted owner | API checks the signed-in owner before the task row is created |
| 🟢 No replay (O3) | Writer reserves the action before the GPU | **Unique task row** inserted before any spawn. A repeat returns the existing row. A failed spawn → `uncertain`, never resubmitted. GPU `started.json` and the per-restore worker ID stay. |
| 🟢 One GPU per task | Dispatcher claim | GPU claims the row atomically (`submitted → running`). A second claim is refused. |
| 🟢 Verified archive | Before history shows it | Output is hashed on the GPU. The user gets a private signed link at once. The archive is verified before history and deletion treat it as archived. |
| 🟢 Cancellation | Queue row + writer | Row → `canceled`; the GPU checks it before rendering (existing render-queue cancel) |
| 🟢 Deletion safeguards | History + render-queue acks | Unchanged. Deletion also checks task rows not yet in history. |
| 🟢 No quotas or caps | — | Unchanged |

## Decisions for the owner

| # | Decision | Recommendation |
|---|---|---|
| 1 | Prompt writing: Gemini **in parallel** with GPU start (now), or a prompt model **on the GPU** like your local Qwen VGL (later, needs a quality check) | Parallel Gemini first (~25 s). On-GPU prompt as a later option (~18–20 s estimated, not measured). |
| 2 | History shows a new image a few seconds **after** the user already sees it | Accept |
| 3 | Rollout: canary owners first (the routing switch already exists), old chain kept until the new path passes live checks, then retired | Accept |

## Build order (after approval)

| Step | What | Done when |
|---|---|---|
| D1 | Submit in the API: validate, task row, start prompt + GPU | Unit tests: repeat-safe, ownership, failed spawn → `uncertain` |
| D2 | GPU job waits for the prompt call, claims the row, renders, marks `rendered` | Unit tests plus the claim race |
| D3 | Client poll reads the task row → signed link | Same result shape as today |
| D4 | Projector (history) and sweeper (lost tasks) off the path | History matches today's shape; no replays |
| D5 | Batch = N task rows, one shared prompt, N GPUs | Partial results on mixed outcomes, as today |
| D6 | Live QA: single + batch of 3 vs 68 s; then switch canary, retire waiter/dispatcher chain | Measured ≤ ~30 s, hash-verified, repeat-safe, deleted |
