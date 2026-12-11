# Render API audit: plain API vs. what is built (2026-12-11)

Owner direction (2026-12-11): RenderLab should behave like a normal API. The user sends an authenticated request, the job runs, and the user gets the output or an error message in place of the result. No automatic retry. Use what Modal and ComfyUI already report natively instead of custom code.

**Verdict: 🟠 partly.** The outer shape is already a standard async job API. Failures, though, do not reach the user as a plain error: they become "needs recovery" states, and one failure has no message at all. The plain model is better for users and simpler. The internal safety rules (never start a job twice, ownership, archive) stay, but stay invisible to the user.

## Target vs. built

| Step | Plain API (target) | Built today | |
|---|---|---|---|
| Request | `POST /v1/jobs` with sign-in + idempotency key → job id | same (`202` + `Location`) | 🟢 |
| Waiting | `GET /v1/jobs/{id}` → `queued` / `running` (+ progress) | `submitted` + progress stages and step previews | 🟢 |
| Success | `succeeded` + output | same | 🟢 |
| Failure | `failed` + `{code, message}` | `failed` with **no message** (status view has no error field) | 🔴 |
| GPU crashed | `failed`: "The GPU stopped unexpectedly. Try again." | becomes `interrupted` → user sees **`needs_recovery`** (202, looks unfinished); the client must call recover | 🔴 |
| Render hangs | `failed` after a sensible limit | waits for Modal's 35 min limit (30 + 5) | 🔴 |
| Server unsure whether a start happened | server resolves it itself, then `failed` (never re-run) | user sees **`submission_unknown`** / `needs_recovery` | 🟠 |
| Retry | never automatic; the user chooses Try again | never automatic | 🟢 |

## What Modal and ComfyUI already tell us

| Source | Native signal | Used today? |
|---|---|---|
| Modal | function `timeout` → `FunctionTimeoutError` to the caller (per attempt) | 🟠 yes, but 35 min |
| Modal | container crash or preemption: a deployed app **re-runs the input by itself**, indefinitely; GPU functions can't opt out (`nonpreemptible` is CPU only) | 🟠 our `started.json` guard refuses the re-run → `interrupted` |
| Modal | `FunctionCall.get()` returns the result or raises the failure; `FunctionCall.cancel()` | 🟢 yes |
| ComfyUI | `execution_error` (node, exception), `execution_interrupted`, `execution_success`, `/history` status, `/interrupt` | 🟠 detects the error, but drops the reason |

So a crashed GPU is already detected natively: Modal restarts the input within seconds and our guard sees a different worker. The only gap is how that is reported.

## P3 as built (heartbeat + stall watchdog): not needed

| Part | Native replacement |
|---|---|
| Heartbeat `alive.json` every 10 s + waiter check | Modal's own crash re-run + existing `started.json` guard → fail at once |
| 300 s stall watchdog | Modal `timeout` set to a realistic limit per model (e.g. ~5× the normal render time) instead of 30 min |

**Recommendation:** remove both, which is about 150 lines plus 12 tests.

## Changes: approved 2026-12-11 (all 6), built + deployed same day

Live GPU check pending (final render tests). Owner 2026-12-12 ("5 and 10 minutes are too long"): image limits now ~2.5× the slowest measured GPU time (FIBO Full 25.6 s → 60 s; Kandinsky 10.9 s → 30 s; BiRefNet 1.9 s → 30 s floor); unknown outcomes checked every 15 s for 60 s; a call still running after 10 min (was 1 h) is checked. Hard backstops unchanged: Modal call limit 35 min. Not changed: the user may still call `/recover` explicitly; batches keep `partial`; a deletion with an unknown outcome is `failed` `delete_not_confirmed` (retry the delete).

| # | Change | User sees |
|---|---|---|
| 1 | Remove the P3 heartbeat + watchdog | nothing (internal) |
| 2 | Public status set: `queued`, `running`, `succeeded`, `failed`, `canceled`; `failed` always has `{code, message}` | a clear result or error, nothing else |
| 3 | GPU re-run refused (`moved_after_interruption`) → `failed` `gpu_stopped` "The GPU stopped unexpectedly. Try again." | error within seconds of the crash (to measure live) |
| 4 | ComfyUI `execution_error` → `failed` `render_error` with a short, safe reason (node type + first line, no paths or prompts) | why it failed |
| 5 | Modal timeout per model ≈ 5× its normal render, then `failed` `timed_out` | error in minutes, not 35 |
| 6 | Uncertain start / lost receipt: the server checks R2 evidence and Modal itself within a bounded time, then reports `succeeded` (image exists) or `failed` `not_confirmed`; never re-runs | never a "needs recovery" state |

Unchanged (standard for any serious API): sign-in, idempotency key, durable job record, ownership checks, private archive, no automatic replay, deletion safeguards. The internal states (receipts, uncertain, recover) stay as the server's own bookkeeping.

## Planned items under the same rule

| Item | Fit |
|---|---|
| P5 live progress events | 🟢 relay ComfyUI's native events (progress, previews, error) instead of polling; same status set |
| U1 notifications | 🟢 "finished" / "failed + message" from the same events |
| P2 alerts | 🟢 already native (systemd, request log, job tables) |
| E2 web app | 🟢 simpler: no recovery screens; Try again = a new job with a new key |

Sources: [Modal failures and retries](https://modal.com/docs/guide/retries), [Modal preemption](https://modal.com/docs/guide/preemption), [Modal timeouts](https://modal.com/docs/guide/timeouts), [ComfyUI server messages](https://docs.comfy.org/development/comfyui-server/comms_messages). Code: `async_jobs.py` `view()`, `render_record.py` LOST, `render_pool_app.py` `_render`, `history_app.py` `_deliver`.

## Failure map: every step names its own error (proposal, owner 2026-12-12)

Owner: "we should know exactly what broke and have an error message for it" — no one-size-fits-all timer. Each step of a job gets a limit from its measured time and a named error from the service's own signal. After the GPU has started, a later failure first runs the immediate evidence check (seconds): a saved image is still delivered. Never a re-run.

| # | Step | What can break | Native signal (how we know) | Today | Proposed code → message |
|---|---|---|---|---|---|
| 1 | Reserve (database) | database down or slow | Postgres connect 5 s / statement 5 s errors | 🟠 generic | `database_unavailable` → "Our database isn't responding. Try again in a minute." |
| 2 | Prompt writing (Gemini, ~17 s) | Gemini quota, error or slow | HTTP status from the prompt server; client limit **300 s** today | 🔴 up to 5 min silent | `prompt_unavailable` → "The prompt writer didn't respond. Try again." (limit ~45 s) |
| 3 | Save inputs (R2) | storage down or slow | R2 HTTP status / request timeout | 🟠 generic | `storage_unavailable` → "Storage isn't responding. Try again." |
| 4 | GPU start (~8 s from snapshot) | no free GPU, or container fails to start | Modal call-graph input status: `PENDING` (no container yet), `INIT_FAILURE` | 🔴 silent: Modal's time limit does not count waiting for a GPU | `gpu_unavailable` → "No GPU was free. Try again in a minute." / `gpu_start_failed` → "The GPU failed to start. Try again." |
| 5 | Render | crash, node error, too slow, no image | built 2026-12-11 | 🟢 | `gpu_stopped`, `render_error` (+ step), `timed_out`, `no_output` |
| 6 | Record result (writer, history, R2) | writer busy, storage error | writer lock wait, R2 status | 🟠 generic | `storage_unavailable` / `server_busy` → "The server is busy. Try again." |
| 7 | Job writer restarted mid-job | deploy or crash | writer call journal answers "lost in a writer restart" **immediately** | 🟠 shown as generic `not_confirmed` | `server_restarted` → "The server restarted during your render. Try again." |
| 8 | Anything not in this table | a bug | exception type not mapped | — | `internal_error` → "Something went wrong on our side. We've been alerted." + alert email (P2) |

Removed by this: the 10-min "no answer" timer and the generic `not_confirmed` (except a true gap in evidence, which should then be a bug alert, not a guess).
