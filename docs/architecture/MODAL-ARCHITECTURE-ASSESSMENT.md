# Modal architecture suitability assessment (P3, 2026-12-12)

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Checklist](AUTH-READINESS.md) | [Modal audit](MODAL-PLATFORM-AUDIT.md) | [Render FMEA](RENDER-FMEA.md)

The owner asked whether our whole Modal integration is the right design, not only whether it is well protected.

**Status (updated 2026-12-12): the owner approved all five changes.** They are built and verified offline in [SINGLE-PATH-RENDER-DESIGN.md](SINGLE-PATH-RENDER-DESIGN.md); not deployed (P7). R1, R6 and R7 are re-evaluated in [RENDER-FMEA §9d](RENDER-FMEA.md#9d-r1-r6-r7-against-the-new-design) and wait for the owner's acceptance. The text below is the original assessment, kept as written.

**Evidence labels**
- ✅ confirmed: by the docs, the SDK source, Modal's reference code or our own measurements.
- 🟡 likely: reasoned from evidence but not measured.
- ❔ unknown.

## Answers at a glance

| Question | Answer | Evidence |
|---|---|---|
| Functions/Classes or Modal Servers? | **Keep `@app.cls`.** Servers do not fit our work. | Servers return 503 when no container is up, never queue requests, never retry, and lose the request on a crash ✅. Modal's own ComfyUI API example used a Cls, with `web_server` only for the interactive UI ✅ |
| Native job scheduling or our dispatcher? | **Our dispatcher mostly copies what Modal already does.** Modal already holds a waiting list for each pool, up to 1 million inputs, and per-pool counts are now proven accurate. | Modal job-queue docs ✅; our probe E2 ✅ |
| Are both the direct and the fallback path needed? | **No.** One path that starts the GPU early and lets Modal hold any overflow covers both. | Code walk-through; probe E1/E2 |
| Is our prewarm (`warm()`) needed? | **No.** Only the fallback path uses it. The direct path already boots the GPU with the real job while the prompt is written. | Code ✅; measured overlap: prompt 17.3 s vs GPU ready about 8 s ✅ |
| Share a GPU container between renders? | **No. Use 1 render per container.** | FIBO uses 22 of 23 GB ✅. Kandinsky ran out of memory at 2 ✅. BiRefNet gains only 1.2× ✅. Sharing causes M13 ✅ |
| Does BiRefNet concurrency pay off? | **No.** It gives 1.2× throughput on a render of about 1 s, while a GPU start takes 23–128 s. The start dominates time and cost. | P4-SCALING measurements ✅; FMEA run 2 ✅ |
| Does our cancel complexity come from a design choice? | **Mostly yes.** Two choices cause it: sharing containers (M13) and starting GPUs from two separate paths. Two other parts are genuinely needed: starting the GPU before the request exists (a real speed gain), and Modal never failing a stuck start. | Section 4 |
| Is the Oracle / Modal / ComfyUI split right? | **Yes.** Oracle handles accounts, durable records and prompts; Modal runs the GPU work; ComfyUI runs the image graph; R2 carries the data. One native gap: when ComfyUI dies, nothing tells Modal to stop sending that container work. | Section 5 |

## 1. What Modal recommends

**Modal's ComfyUI reference** (last version `c7c0e3f9ac`) ✅
- It was removed from Modal's examples repository on 2026-03-05 (commit `1430ffe04a`). No reason was given, so there is no current official ComfyUI example.
- The last version used `@app.cls` with ComfyUI started as a separate process in `@modal.enter`.
- It used a method that runs a saved workflow, with `scaledown_window=300`.
- It used `@modal.concurrent(max_inputs=5)` on **one** ComfyUI server, so ComfyUI's own queue handled order.
- **A health check:** if ComfyUI stops answering, call `modal.experimental.stop_fetching_inputs()` so that container takes no new work.
- A separate memory-snapshot version started ComfyUI in `snap=True` (CPU only) and re-enabled the GPU in `snap=False`.

**Modal's other image examples** (SD3.5, Flux, Flux Kontext) ✅
- One Cls per model.
- Weights loaded in `@modal.enter`.
- No shared GPU concurrency.
- Results returned from the call.

**Modal's job-queue guide** ✅
- Use `spawn()` → keep the call ID → poll with `FunctionCall.get(timeout=0)`.
- Results are kept 7 days.
- "Up to 1 million" pending tasks.
- `max_containers` sets the limit for each pool.

**Modal Servers** ✅
- For low-latency HTTP traffic.
- `target_concurrency` must be set explicitly.
- Returns 503 when scaling from zero.
- No queueing, no retries.
- A crash or preemption loses the request.

**`modal.Queue` and `modal.Dict` are not durable job stores** ✅
- A Queue is "not guaranteed" to persist and is cleared 24 h after the last write.
- A Dict entry expires after 7 days without use.
- So our Postgres task rows are needed.

**Not found** ❔: a Modal production case study for ComfyUI or multi-user image generation. The blog index has none.

## 2. Our integration today

**User path (direct)**
- `render_wait` reserves the job.
- It claims a GPU slot from **our** budget in Postgres.
- It spawns `direct_batch` **before** the prompt exists.
- The GPU polls R2 until the request is published (`DIRECT_WAIT` 300 s).
- Results go out through R2.

**Fallback (queue) path**
- Used when our budget has no free slot.
- The task waits in Postgres.
- The dispatcher runs every minute and on demand, and spawns `render(task)`.
- `warm()` boots a GPU while the prompt is written.
- A "warm-hold" stops the dispatcher starting a second GPU while the warm one boots.

**Containers**
- FIBO and Kandinsky run 1 render per container.
- BiRefNet runs 2, with two separate ComfyUI servers in one container.

**What it costs to maintain**
- About 650 lines of queue (`render_queue.py`).
- About 490 lines of GPU worker.
- About 1,000 render-related lines in the writer.
- 196 offline render tests.

## 3. Mechanism inventory

| Mechanism | Verdict | Why |
|---|---|---|
| Atomic `started.json` claim | 🟢 **needed** | Modal re-runs crashed or preempted work indefinitely, and GPUs cannot opt out ✅ |
| Start limit + cancel | 🟢 **needed** | A stuck start never fails by itself, even with Modal's own limit (probe E1) ✅ |
| Crash-loop breaker | 🟢 **needed** | Same reason; Modal only backs off ✅ |
| Watchdog for idle or late containers | 🟢 **needed** | Modal gives no time bound for late starts after a cancel ✅ |
| Email alerts | 🟢 **needed** | Modal has no failure alerts ✅ |
| Postgres task rows (durable intent, call ID) | 🟢 **needed** | Modal Queue/Dict are not durable ✅ |
| R2 as the data plane (request, outputs, previews, markers) | 🟢 **needed** | Large media and step previews; results outlive the call |
| Publish gate + abort marker | 🟢 **needed, because of the early start** | The GPU starts before the run is saved; that is a measured latency gain |
| Our GPU budget and pool-overflow queue | 🔵 **duplicates Modal** | Modal's waiting list per pool + `max_containers` |
| Dispatcher **starting GPUs** | 🔵 **duplicates Modal** | Same. Its other jobs (recording orphans, closing no-run tasks) stay as a reconciler |
| `warm()` + warm-hold + warm notes for the watchdog | 🔵 **removable** | Only the fallback path needs them |
| F8 hand-over to the queue, `NotStarted` re-queue | 🔵 **removable** | They exist only because there are two paths |
| 2 renders per BiRefNet container (`Slots`, a ComfyUI per slot, the 1-slot vs multi-slot cancel split) | 🔴 **causes a defect (M13), little benefit** | 1.2× throughput |
| ComfyUI health → `stop_fetching_inputs()` | 🟠 **missing** | If ComfyUI dies mid-life, the container keeps accepting renders and fails each one as `render_error` until it scales down (5 min). The breaker does not count `render_error` (from code reading; not produced live) |

## 4. Alternatives compared

| | A0 today | **A1: 1 render per container + ComfyUI health** | **A2: A1 + one path, Modal holds overflow** | A3: ComfyUI as a Modal Server |
|---|---|---|---|---|
| What changes | — | `renders_per_gpu=1` for BiRefNet; remove slot code; when ComfyUI dies → `stop_fetching_inputs()` + `gpu_stopped` | Spawn `direct_batch` at reservation for every job. When a pool is full, Modal holds the input. Remove the fallback path, `warm()`, warm-hold and the dispatcher's GPU starts. The dispatcher becomes reconcile-only | Oracle calls ComfyUI's HTTP API on a Modal Server |
| User experience | — | Same; no unrelated render fails from M13 | Same normally. Under load, no dispatcher hop or warm-hold wait. Queue position must come from Postgres order (Modal reports a count per pool, not each job's place) | Worse: 503 while scaling from zero; Oracle must retry |
| Latency | — | Same; BiRefNet renders take ~1 s, so a waiting job runs right after 🟡 | Same or better under load 🟡 | Same once warm |
| Resources | — | Under parallel BiRefNet load, possibly more containers; each extra container costs its start + a 300 s idle tail (≈ $0.12) ❔ not measured | Fewer stray boots (no `warm()` double GPU) 🟡 | Similar |
| Scalability | — | Same | Modal's waiting list (1 million inputs) replaces ours | Needs our own load-shedding |
| Reliability | — | Removes M13 and the poisoned-container gap | Removes the F8 hand-over, the warm double-GPU and the two-path races. **Adds** one rule: time spent waiting because the pool is full must not count against the start limit (use the per-pool counts, proven per pool) | Lost requests on crash, no retries |
| Maintainability | — | Less code (no slots) | Much less: one GPU start site instead of three | Different model entirely |
| Effort | — | Small | Medium–large: design, FMEA rows, offline tests, then GPU qualification | Large |
| **Lost** | — | ~20 % BiRefNet throughput per GPU | Our cross-pool GPU budget (Modal only limits each pool; the workspace GPU limit is a global cap, ❔ its value is unverified) and our "fair order" between users (Modal order within a pool is not documented ❔) | — |

**A4** (put the API and writer back on Modal) is excluded by your 2026-12-11 direction to move CPU work off Modal.

## 5. Oracle / Modal / ComfyUI split

The split is right. Each layer owns what it is good at.

| Layer | Owns |
|---|---|
| **Oracle** | Identity, durable records, prompts and recovery decisions. These need durability and our rules. |
| **Modal** | GPU allocation, scaling and isolation. |
| **ComfyUI** | The image graph. Its built-in `/interrupt`, `/history` and step previews are used. |
| **R2** | The bytes. |

**Two changes would make it cleaner.**
- **Let Modal own the GPU waiting list (A2).** Two schedulers stacked on each other is the main source of our races.
- **Let Modal know when ComfyUI is dead (A1).** The container should stop taking work.

## 6. What this means for the items on hold

| Item | Under A1/A2 |
|---|---|
| **M13** | Disappears with 1 render per container. Fix A is no longer needed. |
| **R7 cancel** | Every cancel can terminate its container (`terminate_containers=True`), and that becomes always safe. The cancel stages left are "queued" (safe) and "starting" (bounded by the watchdog). |
| **R6 restarts** | Unchanged: Modal re-runs crashed work no matter which design we use, so the claim stays. |
| **R1** | Unchanged: leave it unset. |

## Recommendation

1. **A1 now** (small; offline tests; no GPU). It removes M13 and the poisoned-container gap and deletes code.
2. **A2 as a designed change before the P7 GPU qualification**, so the GPUs are qualified once, on the final design.
   - It needs your decisions on two things A2 gives up:
     - **(a)** our cross-pool GPU budget. Per-pool limits plus Modal's workspace cap may be enough with no quotas and two users.
     - **(b)** fair order between users. Today there are only two users.
   - I would write a short design doc and FMEA delta first.
3. **Keep** Cls, R2, Postgres, the claim, start limit, breaker, watchdog and alerts. They cover real Modal behaviour, not design mistakes.
4. **Not recommended:** Modal Servers, GPU sharing, or Modal's `startup_timeout`.

**Not verified (would need paid runs, not requested)**
- How fast Modal hands a waiting 1-slot BiRefNet job to the warm container vs starting a new one.
- Modal's order within a pool's waiting list.
- The workspace GPU concurrency limit for your plan.
- The ComfyUI-death behaviour, live.
