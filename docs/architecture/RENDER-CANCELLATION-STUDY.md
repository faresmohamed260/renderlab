# Cancelling a render that has started (R7 study, 2026-12-13)

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Checklist](AUTH-READINESS.md) | [Single-path design](SINGLE-PATH-RENDER-DESIGN.md) | [Render FMEA](RENDER-FMEA.md) | [Modal audit](MODAL-PLATFORM-AUDIT.md)

> 🟡 **Status (2026-12-13): owner approved O1; built and verified offline** (no GPU, not deployed). Implementation, Kandinsky fix and new failure modes: [RENDER-FMEA §10](RENDER-FMEA.md#10-cancellation-o1-and-n1-review-2026-12-13). Live checks (j)–(q) at [P7](SINGLE-PATH-RENDER-DESIGN.md#p7-qualification). The study below is kept as written; its Kandinsky limit is now lifted by the module interrupt hook (§10a).

**Owner question:** why can't users cancel a generation once ComfyUI has started? Now that each container runs one render, can ComfyUI and Modal stop it safely?

**Evidence labels:** ✅ confirmed (source code at our pinned versions, or our own live measurement) · 🟡 likely (reasoned from source, not measured) · ❔ unknown (needs a GPU check).

**Sources read:** ComfyUI at our pinned revision `dea870e` (`server.py`, `execution.py`, `nodes.py`, `comfy/model_management.py`, `comfy/ops.py`, `comfy_extras/nodes_bg_removal.py`), the Kandinsky ImageSR node at our pinned commit `328b8a2`, Modal SDK 1.7.0 (`_container_entrypoint.py`, `_runtime/container_io_manager.py`, `FunctionCall.cancel`), and our own `render_pool_app.py` and `history_app.py`.

## Answer in one table

| Question | Finding | Evidence |
|---|---|---|
| Is it a platform limitation? | **No.** ComfyUI and Modal both have a native way to stop one running job. | ✅ source |
| Then why can't users cancel? | **An intentional design decision, now a missing implementation.** The earlier design chose "started renders finish" (only queued renders could be cancelled) to keep things simple, and M13 made a Modal cancel unsafe on the 2-slot BiRefNet pool. With one render per container, M13 is gone, so the main reason no longer applies. | ✅ code (`cancel_render`, `batch_cancel`) |
| Is any part a real limitation? | **Yes, one: Kandinsky.** Its node checks for a stop only *between* images, not while drawing one. A cancel takes effect when the current image finishes (cold, about 46 s measured), and that image is then thrown away. | ✅ source |

## 1. ComfyUI's native stop

| Mechanism | What it does | Evidence |
|---|---|---|
| `POST /interrupt` (what our render limit uses) | Sets one global "stop" flag. With `{"prompt_id": …}` it only sets the flag if that prompt is running | ✅ `server.py` |
| `POST /api/jobs/{id}/cancel` (newer, in our revision) | Stops the job if it is running, removes it if it is waiting. The check and the stop happen under the queue lock, so a stop can never land on the *next* job | ✅ `server.py`, `execution.py` `interrupt_if_running` |
| Where the flag is checked | Before each node, and on every layer operation of models built on ComfyUI's own layers (`comfy/ops.py` `run_every_op`) | ✅ source |
| Flag left over? | No. It is cleared at the start of every job | ✅ `execute_async` |
| What `/history` shows | Status `error` with an `execution_interrupted` message (not `execution_error`) | ✅ `execution.py` |

**How fast each model stops**

| Model | Built on | Stops | Evidence |
|---|---|---|---|
| FIBO 2 / Lite | ComfyUI's own layers (`KSampler`) | At the next layer operation: well under a second 🟡 | ✅ source · live: render limit interrupted FIBO at **30.0 s** exactly (G2b) |
| BiRefNet | ComfyUI's own layers (`comfy.ops`) | At the next layer operation 🟡; renders are short anyway | ✅ source |
| Kandinsky ImageSR | Its own pipeline (custom node) | Only after the current image (cold ~46 s measured); then the image is discarded | ✅ source (`throw_exception_if_processing_interrupted` only before each image) |

**Gap in our code:** `comfy_failure` maps an `execution_interrupted` job to `render_error`. A user cancel would be shown as a render error. Any option below needs a `canceled` code.

## 2. Modal's native cancel

| Call | With one render per container (our new setup) | Evidence |
|---|---|---|
| `FunctionCall.cancel()` | `max_inputs=1` means Modal does *not* treat the container as concurrent. It sends `SIGUSR1`, which raises `InputCancellation` inside our method. The container **survives** | ✅ SDK (`input_concurrency_enabled` = max > 1) |
| `cancel(terminate_containers=True)` (what our system cancels use) | The container is stopped, ComfyUI with it | ✅ SDK, docs |
| Scope | Cancels the **whole call**. A batch is one call with up to 4 images on one GPU, so it stops every image not yet finished | ✅ our code (`direct_batch`) |
| A cancelled input is re-run? | Never ("without retrying") | ✅ docs + CPU probe |
| Does `InputCancellation` stop ComfyUI? | **No.** ComfyUI is a separate process and keeps drawing until we tell it to stop or the container dies | ✅ our code |
| How long after `cancel()` does the GPU stop? | **Not measured.** Earlier GPU runs saw containers keep booting after a cancel (G4/G5) | ❔ |

## 3. Can they be combined safely?

Yes. There are three possible stop signals:

| Signal | Reaches | Per image? | Container after | Risk |
|---|---|---|---|---|
| **A. Our abort marker, checked by the render loop** (it already polls `/history` every 0.25 s) → ComfyUI job cancel | Our own code only | ✅ yes | reused, warm | Lowest: we choose the stop point, with no signal arriving mid-write |
| **B. Modal `cancel()`** → `InputCancellation` → our handler cancels the ComfyUI job | The whole call | ❌ whole batch | reused, warm | The exception can arrive anywhere, including mid R2 write or during the `started.json` claim. Each point needs handling and testing |
| **C. Modal `cancel(terminate_containers=True)`** | The whole call | ❌ whole batch | stopped | Simple and certain, but the next render starts cold, and stop timing is unmeasured |

**Reuse after an interrupt:** 🟡 safe. ComfyUI clears the flag per job, the models stay loaded, and the scratch folders are reset in our `finally`. ❔ GPU memory after a mid-sampling stop has not been measured. Our existing ComfyUI health check (`_comfy_ok`) runs before the next image, and a ComfyUI that does not confirm the stop can be retired (`stop_fetching_inputs`), as it is today for a crashed ComfyUI.

## 4. GPU use after cancel

| Option | ComfyUI stops drawing | Container billed until | Next render |
|---|---|---|---|
| A or B (reuse) | FIBO/BiRefNet: next layer (🟡 < 1 s) + marker check (≤ 1 poll) · Kandinsky: end of current image | Normal 300 s warm tail after the stop (the same as after a finished render) | Warm, no start-up |
| C (terminate) | When Modal kills the container (❔) | That moment (❔) | Cold: restore ~6 s, fresh start 30–60 s (measured) |

**Saving:** a cancel saves the rest of the render (FIBO at most ~80 s limit, Kandinsky only the images after the current one). It does not save the warm tail unless the container is terminated.

## 5. Outputs, job state and batches

| Topic | What would happen | Needed |
|---|---|---|
| Partial outputs | No final image. Step previews already in R2 stay until the daily orphan clean-up deletes them (they are never a result) | ✅ existing clean-up covers it |
| Race: cancel as the image finishes | If the manifest is written first, the image is kept and the user is told it finished first. No image is ever deleted because of a late cancel | Rule + test |
| Job state | New render outcome **`canceled`** (removed last turn, because only queued renders could be cancelled). History already supports a `canceled` status | Recorder, history, API, `failures.ts` |
| Batch | Finished images stay. The image being drawn stops. Images not started are never drawn (an abort marker per image). The batch ends as partial/canceled | `batch_cancel` writes per-image markers |
| Never re-run | Unchanged. A cancelled image is never re-submitted | Existing rule |
| Kandinsky | The cancel is accepted, but the current image still uses the GPU until it ends; the UI must say so | Message + test |

## 6. Options

| Option | User experience | Resources | Complexity | Proof |
|---|---|---|---|---|
| **O0: keep as is** (started renders finish) | Cancel says "already started; it will finish" | Render runs to the end (FIBO ≤ 80 s) | None | Done |
| **O1 (recommended): stop through our abort marker** (A), with C as a backstop if ComfyUI does not confirm the stop | Per-image cancel, also inside a batch; FIBO/BiRefNet stop within about a second; Kandinsky stops after the current image | Saves the rest of the render; the warm container is reused | Medium: marker check in the render loop, ComfyUI targeted job cancel, `canceled` outcome end to end, batch per-image markers, single-image cancel endpoint. **No Modal change** | Offline fault injection; live at P7: stop time per model, GPU memory after interrupt, reuse |
| O2: Modal `cancel()` without terminate (B) | Whole-call cancel (a batch stops entirely) | Same as O1 | Medium-high: the exception can land at any line | Each landing point must be fault-tested |
| O3: Modal cancel + terminate (C) | Whole-call cancel | Saves the warm tail too; next render cold | Low code, but stop timing unknown | Live timing at P7 |

**Recommendation:** O1, built after P7 (or together with it), only with your approval. It uses no new Modal mechanism, keeps one stop signal (the abort marker), and is per image. O3 remains the backstop for a ComfyUI that does not stop.

**Not yet known (needs GPU at P7, ~cents):** stop time per model, GPU memory after a mid-sampling stop, whether a reused container renders the next image normally, and Modal's terminate latency.
