# Modal platform audit (P3, 2026-12-12)

> Follow-up: [architecture suitability assessment](MODAL-ARCHITECTURE-ASSESSMENT.md) → approved and built offline as the [single-path design](SINGLE-PATH-RENDER-DESIGN.md) (M13 eliminated in source). R1/R6/R7 re-evaluated in [RENDER-FMEA §9d](RENDER-FMEA.md#9d-r1-r6-r7-against-the-new-design). **Final owner decisions (2026-12-13):** R1 not configured · R6 accepted · R7 = O1 (per-image cancel), built offline ([§10](RENDER-FMEA.md#10-cancellation-o1-and-n1-review-2026-12-13)).

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Checklist](AUTH-READINESS.md) | [Render FMEA](RENDER-FMEA.md)

The owner asked for this before P3 closes: check what Modal already provides, then compare our render code against it. No GPU was used, and no Modal app was started.

**Status (round 2, 2026-12-12)**
- **R2, R3 and R4 are built and tested offline.** They are not deployed: the render app and the Oracle writer must go out together, at P7.
- **R5 needs no change.** You already have a $30 Modal limit.
- **R1, R6 and R7 are researched.** Options and recommendations are in [Round 2](#round-2-owner-decisions-2026-12-12). Nothing is changed until you decide.
- **New defect found (R7, M13).** On BiRefNet (the only 2-slot pool), cancelling one render can stop the other render running on the same GPU.
- **Round 3:** a CPU-only probe settled the three open questions live. See [Probe results](#probe-results-2026-12-12-cpu-only). Total cost was ≤ $0.006, against a $0.05 cap.

**Sources used**
- Official Modal docs, read 2026-12-12 (listed in [Sources](#sources)).
- The installed SDK source, `modal` **1.7.0** (security venv).
- Our own measurements in [RENDER-FMEA §2, §6–§8](RENDER-FMEA.md#2-provider-facts-used-evidence).

**Evidence labels**
- ✅ confirmed: the docs or SDK say so, or we measured it.
- 🟡 suspected: likely, but not proven.
- ❔ unknown: neither the docs nor our tests answer it.

## Verdict at a glance

| # | Area | What Modal provides | Our implementation | Verdict |
|---|---|---|---|---|
| M1 | Start-up bound | `startup_timeout` | **not set** → Modal allows a start up to the full call timeout of **2,100 s** | 🔴 missed capability · R1 researched, waiting on owner |
| M2 | Pools and snapshots | each parameter value gets its own container pool and snapshots | the per-image `limit` was a class **parameter** | 🟢 fixed in source (R2), deploy at P7 |
| M3 | Memory snapshots | GPU snapshot is **alpha**; it needs 2–3 snapshots per GPU type, and every redeploy makes them obsolete | assumed to be ready after one start | 🟢 every start now labelled (R3), deploy at P7 |
| M4 | Queued vs running | `get_current_stats()`: backlog, container count and running inputs for each pool | FMEA said the two "cannot be told apart" | 🟢 counts now logged and watched (R4), deploy at P7 |
| M5 | Prewarm | `autoscaler.update(min_containers / buffer_containers)` for each pool | a dummy `warm()` call plus warm-hold files | 🔵 possible simplification; keep for now |
| M6 | Crash re-run | deployed apps re-run crashed or preempted work **indefinitely**; a GPU cannot opt out | atomic claim, start limit, breaker | 🟢 needed, not redundant |
| M7 | Cancel and stop | `cancel(terminate_containers)`, `container stop --graceful`, 30 s exit grace | used as documented | 🟢 correct; the watchdog is still needed |
| M8 | Spending | Workspace budget (hard cap) and spend limit, set by the owner in Modal settings | **already set by the owner: $30 a month, covering promotional credits only** | 🟢 in place (corrected: the first version wrongly said it was never set) |
| M9 | Alerts | Modal has no failure alerts or webhooks; metrics come only through Datadog | Resend email alerts plus the watchdog | 🟢 needed, not redundant |
| M10 | Timeouts | `timeout` excludes queue time, counts per attempt, results are kept 7 days | self-enforced limits; Modal's timeout is a backstop | 🟢 correct |
| M11 | GPU fallback | `gpu=["A10G", "L4", …]` in order of preference | A10G only | ⚪ not recommended now |
| M12 | Pickle | `allow_pickle=False` | we send basic types only | ⚪ hardening, outside P3 |
| M13 | Cancel on a shared GPU | in a non-async method with input concurrency, a cancel **shuts the whole container down** (SDK) | BiRefNet (2 slots) uses plain cancel and assumes the other render is safe | 🔴 our defect · R7, waiting on owner |

## Findings

### M1 🔴 Start-up has no native bound below 35 minutes

- **What we found** ✅
  - In SDK `app.py:963`, `startup_timeout` has "higher precedence than `timeout`".
  - In `_functions.py:1040`, `startup_timeout_secs = startup_timeout or timeout_secs`.
  - `Render` sets `timeout = RENDER_TIMEOUT + 300 = 2,100 s` and no `startup_timeout`. Modal therefore lets one container start for up to **35 minutes**.
- **Why it matters**
  - Our own start limit (120–280 s) cancels such a call. On 1-slot pools the cancel also asks Modal to terminate the container.
  - In G4, however, a GPU **kept booting ≥ 30 s after the cancel**.
  - A boot that hangs (rather than crashes) is then stopped only by our watchdog, which needs two passes about 1 min apart. Modal itself would bill it for up to 2,100 s.
- **Native fix:** set `startup_timeout` on `Render`, so Modal itself ends a start that hangs.
- **Value derived from measurements** (round 1; **corrected in round 2 to 280 s**, [see below](#r1-native-start-up-limit-study)): use the existing "2 × slowest measured" rule.
  - The slowest full start seen is 128 s (BiRefNet fresh boot).
  - That gives **256 s**.
  - It stays above the boot-plus-snapshot-creation path (47–57 s measured).
- **Still unknown** ❔
  - The docs don't say whether a start that times out **fails the input or is retried as a crash**. Under the documented crash rule it may be retried indefinitely.
  - Our start limit would still fail the job, so the user is unaffected either way. The open question is only what Modal does with the call.
  - Answering it needs a CPU-only probe (a few cents, `modal_semantics_probe.py` pattern).

### M2 🔴 The image time limit splits pools and snapshots

- **What we found** ✅
  - `Render(pool, slots, limit)` makes `limit` a `modal.parameter`.
  - Modal docs: "instances with different parameter values use separate container pools which autoscale independently". Each pool also gets its own snapshots.
- **Measured** ✅
  - In G1/G3, the first start after changing `render_limit_seconds` was a fresh boot plus snapshot creation: 47.1 s to acceptance, 56.7 s from spawn.
  - Any warm container of the old value is stranded.
- **Why it is wrong**
  - The limit does not change anything the container boots. It is only read during a render.
  - `pool` and `slots` do change the boot (which model is warmed, how many ComfyUI servers run), so they must stay parameters.
- **Native-aligned fix:** pass `limit` with each call (a method argument). Changing a limit then costs no cold start and no new snapshot set.

### M3 🟠 Snapshot coverage builds up slowly, and our deploys reset it

These facts come from the memory-snapshot docs ✅:
- Snapshots exist only for deployed apps.
- A GPU function needs **2–3 snapshots per GPU type** for full coverage.
- A redeploy with new code or config makes earlier snapshots obsolete.
- GPU memory snapshot is an **alpha** feature: "still quite new", and it can slow start-up when weights load from storage.

**What this explains.** P3 redeployed `renderlab-render` many times, and M2 split pools further. That fits "no cold start used a snapshot today" and the 23 → 128 s spread. 🟡 suspected as the main cause, not proven.

**Missed observability.** Modal marks restored containers in two ways: a dashboard icon, and the log line `Restoring Function from memory snapshot`. We record neither. Every timing we measured is therefore unlabelled, and "slow start" cannot be split into "fresh boot" and "slow restore".

**Docs alternative ✅ (not proposed now).** A more mature path skips GPU snapshot entirely:
- load weights to CPU memory in `snap=True`;
- move them to the GPU in `snap=False`.

Worth measuring only once start times are labelled.

### M4 🟠 Modal can say "waiting for a container" at pool level

- **What we found** ✅ SDK `_functions.py:2282`: `Function.get_current_stats()` returns these live counts for each pool:
  - `backlog`
  - `num_total_runners` (containers)
  - `num_running_inputs`
  - `input_headroom`
- **Correction to RENDER-FMEA §2.**
  - It is true that a single call cannot be told apart: queued and running both show `PENDING`.
  - It is not true for a pool. "Backlog > 0, containers > 0, running 0" means a container is up but not taking work (booting, or crash-looping).
  - "Backlog > 0, containers 0" means no GPU has been given yet.
- **Use (diagnostic only).** Record the stats when a start limit fires. `gpu_unavailable` can then say which of two cases it was:
  - Modal gave no GPU.
  - A GPU booted but never became ready.
  Today these look identical. The per-task R2 acceptance marker stays the decision signal.
- **Still unknown** ❔ whether stats work on a `with_options`-bound parameterized instance. This needs the CPU probe.

### M5 🔵 Native prewarm exists, but it is not clearly simpler

**Native option ✅:** `obj.method.autoscaler.update(min_containers=1)` (or `buffer_containers`) works for each parameterized instance. The override stays until it is reset or the app is redeployed.

**Ours:** a no-op `warm()` input, plus warm-hold files and the watchdog grace period. The dummy input occupying the booting container's slot is what caused the double-GPU case that the final pass fixed (17 offline tests).

| | Dummy `warm()` input (current) | Native autoscaler floor |
|---|---|---|
| Double GPU risk | handled by warm-hold (offline-verified, not GPU-verified) | none by design |
| Orphan risk | none: the input ends on its own | 🔴 the floor persists if the writer dies before resetting it, keeping a GPU billed until reset or redeploy. This needs a new reconciler |
| Code | exists and is tested | new state, new reconciler and new tests |

**Recommendation:** keep the current design. Revisit only if the P7 live render shows warm-hold problems.

### M6 🟢 Modal re-runs crashed work by design, so our claim is required

Docs ✅:
- For deployed apps, crashed containers' work is rescheduled "indefinitely" with crash-loop backoff.
- Preemption restarts "the same input".
- "All Modal Functions are subject to preemption".
- `nonpreemptible` "is not supported for GPU Functions".

This matches our probe: a re-run happens with `retries=0`, and a failing `@enter` stays pending forever. The atomic `started.json` claim, the start limit and the breaker are therefore the only protection against duplicate renders and endless boots. None of them is redundant.

### M7 🟢 Cancellation and stopping are used as documented

- `cancel(terminate_containers=True)` on 1-slot pools is correct. On multi-slot pools it would reschedule the other render, so we leave it off there, as the docs warn.
- `container stop --graceful` lets the container finish its inputs first.
- The exit handler gets 30 s; ours stops ComfyUI within 10 s.

The docs give **no guarantee** that a cancelled input cannot still start, and no time for when a container stops ❔. Both were seen in G4/G5. The watchdog therefore stays.

### M8 🟢 Modal's native spending cap is already set (corrected)

**Correction (owner, 2026-12-12):** a $30 monthly limit is already configured, covering promotional credits only. The first version of this audit wrongly said it was never set. No change is needed. The documentation below stays for reference.

Docs ✅ (Modal budgets page):
- **Workspace budget:** "the hard outer cap for the entire Workspace".
- **Spend limit:** "Modal stops workloads that would incur additional out-of-pocket charges".
- Both are set by the owner in Modal → Settings → Usage & Billing.
- Environment budgets need the Team plan.

How this compares with our guards:
- Our `gpu_budget.py` guards each qualification run. It must stay, because Modal billing reports full hours only and lags.
- It does not protect against a runaway day.

❔ Which containers Modal stops at the limit is not documented. Testing that would cost real money, so the only safe way to adopt it is a cap set well above normal use.

### M9 🟢 No native alerting, so our alerts stay

Docs ✅:
- Modal has no failure alerts, webhooks or crash-loop notifications.
- `modal app stats` is "best-effort" and may be delayed.
- Termination reasons (OOM, crash) are exported only to Datadog, which would be a new provider (owner rule: none).

Our Resend alerts and watchdog are the only way the owner is told.

### M10–M12

| # | Finding |
|---|---|
| M10 | ✅ Facts from the docs: `timeout` excludes queue time; each attempt (including a preemption restart) gets a new one; results are kept 7 days, then `OutputExpiredError`, which we handle. Our self-enforced limits remain the primary bounds. |
| M11 | Facts from the docs: a GPU fallback list could avoid "no A10G available", but each GPU type needs its own snapshots, and our limits were measured on A10G only. ⚪ Not now. Revisit if M4 diagnostics show capacity shortages. |
| M12 | `allow_pickle=False` would refuse pickled payloads. We already pass only basic types. ⚪ Low-risk hardening, outside P3. |

## Owner decisions still on hold

**Internal container restarts (M6)**
- **Today:** the restarted attempt loses the claim, so the job ends as `gpu_stopped` and you press Generate again. Cost: the restarted container's boot (≈ 30–60 s of A10G, ≈ $0.01–0.02).
- **Alternative:** let Modal's restart finish the image. That is an automatic re-run of a generation, which current owner rules forbid. It would also need proof that the first container is dead, which neither Modal nor R2 can give (a slow container and a dead one look the same).
- **Recommendation:** keep today's behaviour.

**Delayed container termination after cancel (M7)**
- Modal gives no time bound.
- Containment today: the watchdog's graceful stop (≤ ~2 min) plus an email.
- **R1** adds a native bound for starts that hang.
- **Recommendation:** accept, with R1.

## Recommendations (nothing done yet)

| # | Change | Effort | Needs | Verification |
|---|---|---|---|---|
| R1 | Set `startup_timeout` on `Render` (M1); round 2: **280 s**, not 256 s ([why](#r1-native-start-up-limit-study)) | small | owner OK; CPU probe first (cents) to learn what Modal does with the timed-out input; then a redeploy, which resets snapshots once | offline tests + CPU probe; GPU check deferred to P7 |
| R2 | Move `limit` from class parameter to call argument (M2) | small–medium | owner OK; redeploy (do it together with R1: one snapshot reset) | offline tests; GPU start deferred to P7 |
| R3 | Label every GPU start "restored" or "fresh boot" from Modal's own log line, in qualification tooling and the `gpu_accepted` record (M3) | small | none (no GPU) | CPU-side parsing tests; real labels at P7 |
| R4 | Record `get_current_stats()` when a start limit fires; fix the FMEA §2 wording (M4) | small | CPU probe for parameterized instances | offline + CPU probe |
| R5 | ~~Set a Modal Workspace budget~~ Already set: $30 a month, promotional credits only (owner) | — | — | no change |
| — | Keep: atomic claim, start limit, breaker, watchdog, alerts, warm-hold, budget guard | — | — | already verified |

Round 1 suggested order: R3 + R4 first, then a CPU probe, then R1 + R2. **Superseded by the owner's round-2 decisions below.**

## Not answered by Modal's docs or our tests ❔

- Whether a start that hits `startup_timeout` fails the input or is retried.
- Whether a cancelled input can still start, and how long container termination takes.
- Whether preemption or crash re-runs count against `retries`.
- Which containers a spend limit stops, and when.
- The exact shutdown signal and what happens to an in-flight input on SIGTERM.
- How long a pending input waits if no container ever starts (our probe: indefinitely while crash-looping).

## Sources

**Modal docs (read 2026-12-12)**
- [lifecycle functions](https://modal.com/docs/guide/lifecycle-functions)
- [preemption](https://modal.com/docs/guide/preemption)
- [retries](https://modal.com/docs/guide/retries)
- [timeouts](https://modal.com/docs/guide/timeouts)
- [job queue](https://modal.com/docs/guide/job-queue)
- [FunctionCall](https://modal.com/docs/reference/modal.FunctionCall)
- [cold start](https://modal.com/docs/guide/cold-start)
- [memory snapshot](https://modal.com/docs/guide/memory-snapshot)
- [scale](https://modal.com/docs/guide/scale)
- [concurrent inputs](https://modal.com/docs/guide/concurrent-inputs)
- [GPU](https://modal.com/docs/guide/gpu)
- [budgets](https://modal.com/docs/guide/budgets)
- [billing](https://modal.com/docs/guide/billing)
- [developing/debugging](https://modal.com/docs/guide/developing-debugging)
- [Datadog](https://modal.com/docs/guide/datadog-integration)
- CLI [container](https://modal.com/docs/reference/cli/container), [app](https://modal.com/docs/reference/cli/app) and [billing](https://modal.com/docs/reference/cli/billing)

**SDK, `modal` 1.7.0**
- `app.py:915-1016`
- `_functions.py:647-806`, `1040`, `1340-1400`, `2282-2296`, `2514-2524`, `2651-2725`

**Our evidence**
- [probe results](evidence-fmea-modal-probe.json)
- [RENDER-FMEA](RENDER-FMEA.md)
- code: [render_pool_app.py](../../model-infra/render_pool_app.py) and [history_app.py](../../model-infra/history_app.py)

## Round 2: owner decisions (2026-12-12)

| # | Decision | Done now (no paid resources) |
|---|---|---|
| R1 | Approved in principle: study the exact behaviour, then justify the value | Studied ([below](#r1-native-start-up-limit-study)). **Waiting on owner:** value and a paid CPU probe |
| R2 | Approved: build, verify offline, live check at P7 | 🟢 Built and tested offline. Not deployed |
| R3 | Approved: record fresh vs restored from reliable evidence | 🟢 Built and tested offline. Not deployed |
| R4 | Approved: add Modal's counts to our monitoring, keeping fact apart from guess | 🟢 Built and tested offline. Not deployed |
| R5 | Already set at $30 (promotional credits only) | Audit corrected |
| R6 | On hold: can Modal prevent restarts natively? | Studied ([below](#r6-container-restarts-study)) |
| R7 | On hold: map the whole cancellation lifecycle | Studied ([below](#r7-cancellation-lifecycle-study)). **New defect M13** |

### Built: R2, R3, R4 (offline, not deployed)

**R2: per-image limit**
- `Render` now has only `pool` and `slots` as parameters.
- `render`, `direct` and `direct_batch` take `limit` as an argument. It is checked to be a whole number between 30 and 1800 s, the same bounds as `render_pools`.
- The writer passes the pool's `render_limit_seconds` with every call.
- Result: a limit change no longer creates a new pool or new snapshots.
- Tests:
  - an AST check that the only parameters are `pool` and `slots`;
  - the binding, the limit value and its validation;
  - the deadline in the worker uses the call's limit;
  - all fakes assert the limit reaches the spawn.

**R3: fresh vs restored start.** The evidence comes from Modal's own SDK mechanics (1.7.0), not from timing:
- `MODAL_ENABLE_SNAP_RESTORE` is `"1"` only in snapshot and restore containers (`_container_entrypoint.run_function`).
- A restore rewrites `MODAL_TASK_ID` from `/__modal/restore-state.json` (`task_lifecycle_manager.memory_restore`).
- The `snap=True` hook records its own task ID, so a different ID after restore means **restored**, and the same ID means **snapshot_created**.
- Missing or contradictory evidence is recorded as **unknown**, never guessed.

Where the label goes:
- the container's start log;
- `accepted.json`;
- the writer's `gpu_accepted` event.

The existing test that "nothing secret is captured in the snapshot" now allows exactly this one marker. It also checks that the marker is never used as the worker identity.

**Still unproven** ❔: that the snapshot-making container keeps the same task ID after its snapshot. The SDK suggests it does. Live confirmation at P7 will compare the label with Modal's own dashboard icon.

**R4: Modal pool counts**
- When a start limit fires (direct and queue path), `gpu_start_limit` now logs Modal's counts as fact: `pool_stats` = backlog, containers, running inputs, free slots.
- It also logs a separate guess, `pool_stats_reading`:
  - `no_container`
  - `container_not_ready`
  - `pool_full`
  - `running`
  - `unknown`
- The watchdog report now holds the same counts and reading for each pool.
- Neither is used to decide anything; the stop rule is unchanged.

**Evidence that it works** ✅ (partial): during the test run, one read reached the real deployed app with this session's Modal login, through the same bound pool object. It returned `0/0/0/0` while idle. That read is free: it starts no container. Tests are now kept offline, so CI never calls Modal. Whether the counts are attributed per pool is still ❔ unverified.

Tests: 9 new tests in `ModalAuditR2R3R4`. The full render suite has 196 tests, all OK.

### R1 native start-up limit study

**Exact behaviour (what we know)**
- ✅ `startup_timeout` bounds one container's start: imports plus `@enter` hooks, including our snapshot `start_comfy` and the post-restore `attach`. It does not include time waiting for a GPU. The default is `timeout` (SDK `_functions.py:1040`).
- ✅ It can only be set once for the whole `Render` class. `Cls.with_options` accepts `timeout` but **not** `startup_timeout` (SDK `cls.py:773-790`), so it cannot differ per pool.
- ❔ When the limit is passed, Modal's docs don't say whether the input fails or the container is restarted.
  - Modal's documented crash rule for deployed apps is: re-schedule "indefinitely" with crash-loop backoff.
  - 🟡 Likely result: a start that times out is killed and retried, like a crash loop. It would bound each **attempt**, not the total.

**Justifying the value against our per-pool start limits**
- Our start limits count from "request ready" to "GPU accepted the task". That is waiting for a GPU **plus** the container start.
- So a container start that a pool's limit would allow is always shorter than that limit.
- The limits are: FIBO 120 s, Kandinsky 60 s, BiRefNet 280 s.

| Choice | Effect |
|---|---|
| **280 s = the longest pool start limit (recommended)** | It never stops a start that any of our limits would still accept. A start over 280 s has already failed its job in every pool. |
| 256 s (round 1: 2 × slowest boot) | ❌ Wrong. It could kill a BiRefNet start that our own 280 s limit still allows. Corrected. |
| Per pool (60 / 120 / 280) | Not possible: Modal allows only one value for the whole class. |

**Implications**

| | Without R1 (today) | With R1 at 280 s |
|---|---|---|
| User | The job fails at the pool's start limit (`gpu_unavailable`) | Same: our start limit still decides |
| Hung start, Oracle watchdog working | Stopped by the watchdog about 1–2 min after the start limit | Same, or Modal ends it at 280 s, whichever is first |
| Hung start, Oracle watchdog down | Modal allows up to **2,100 s** of A10G (≈ $0.84) | At most 280 s per attempt (≈ $0.11). A loop of attempts is possible (❔) until the call is cancelled |
| Snapshot | — | Changing the decorator means a redeploy, which resets snapshots once. Do it together with R2 at P7 |

**Paid CPU probe requested (not run).** See [Paid experiments requested](#paid-experiments-requested-in-round-2-run-in-round-3).

### R6 container restarts study

**Can Modal prevent restarts natively? No.** Evidence ✅:
- Docs: in deployed apps, crashed containers' work is re-scheduled "indefinitely".
- Docs: preemption restarts "the same input".
- Docs: `nonpreemptible` "is not supported for GPU Functions".
- Our probe: `retries=0` does not stop it.
- SDK: each attempt carries an internal retry count and attempt token (`container_io_manager.IOContext`), but neither is public API. The only public context IDs are `current_input_id` and `current_function_call_id`.

**Options**

| Option | User experience | Resources | Policy |
|---|---|---|---|
| **O1 (today, recommended): the restarted attempt loses the atomic claim and ends `gpu_stopped`** | Job fails, measured about 89 s after the start (G3); the message says to try again | 1 extra container start (restore ≈ 6 s, fresh 30–60 s) + ≈ 5 s run, ≈ $0.003–0.02 | ✅ never re-renders |
| O2: reduce the causes we control | Fewer restarts | Free | ✅. Causes we control: running out of memory (A10G memory request 32 GiB; render limits stop runaway renders), crashes in our own code (ComfyUI is a separate process). Preemption cannot be avoided |
| O3: cancel the call as soon as the first attempt dies | — | — | Not possible: Modal re-queues before anything outside can see the death (G3 re-ran in about 19 s) |
| O4: let Modal's restart finish the image | Image arrives, later | One more full render | ❌ an automatic re-run, forbidden by owner policy |

**Recommendation:** accept with O1 + O2. A cancelled input is never restarted ("without retrying"). The one exception is M13 below, where our own cancel restarts **another** render.

### R7 cancellation lifecycle study

**Where cancels come from today**
- Users can cancel only **queued** renders: `cancel_render` → `render_stage.cancel_queued_render`.
- "Single-image cancellation not supported" for a started render. A batch stop lets started renders finish.
- Every Modal `cancel()` is issued by the system, for a render that has **not started drawing**:
  - the GPU was started but the request could not be published;
  - the prompt failed after the GPU started;
  - the start limit fired;
  - the dispatcher closed a task that will never run.
- An abort or stop marker is always written first, and each input checks it itself.

**What Modal does with a cancel (SDK 1.7.0 `_container_entrypoint.call_function`)**
- **1 slot** (FIBO, Kandinsky): the cancel raises `InputCancellation` inside the input. That is a `BaseException`, so our `except Exception` does not swallow it, and the `finally` clean-up runs. Our `terminate_containers=True` then stops the container, and with it ComfyUI.
- **2 slots** (BiRefNet): any cancel of an input already inside the container sends **SIGINT to the whole container**. The SDK warns that this "shuts down the container, causing concurrently running inputs to be rescheduled". That is true even with `terminate_containers=False`.
- The other render is re-scheduled, loses its claim, and ends `gpu_stopped`. That disrupts an unrelated generation.
- Our `_cancel_call` assumed the reverse. ✅ Confirmed from SDK source; not live-tested.

| Stage when cancelled | What happens (RenderLab → Modal → ComfyUI) | Unrelated renders | Resources | Evidence |
|---|---|---|---|---|
| Before a GPU is given (input queued) | Abort marker written → cancel removes the input → nothing reaches ComfyUI | Safe | A container Modal had already decided to start may still boot (G5: about 25 s after cancel) and sit idle, until the watchdog's graceful stop (about 1–2 min) or `scaledown_window` | ✅ docs + G5 |
| During container start (`@enter`) | Input not delivered yet → cancel removes it → the container finishes booting with nothing to do | Safe | Same as above. A start that crash-loops kept booting ≥ 30 s after cancel (G4). R1 would cap each attempt | ✅ G4 |
| Started, waiting for its request (direct path) | **1 slot:** `InputCancellation` + container terminated. **2 slots:** SIGINT kills the container | **2 slots: ❌ the other render is stopped (M13)** | 1 slot: freed at once | ✅ SDK |
| During inference | Not issued today (no user cancel of started renders; the render limit uses ComfyUI's own `/interrupt` on that slot's server only) | Safe | GPU freed by ComfyUI | ✅ code |
| Several jobs on one container | See the 2-slot rows | ❌ M13 | — | ✅ SDK |
| Late start after cancel | Container starts with no input; idle | Safe | Watchdog: 2 sightings ≥ 1 min apart, then graceful stop | ✅ G5 + watchdog live |
| Restart after cancel | The cancelled input is never restarted. With `terminate_containers=True`, other inputs on that container are re-scheduled (we only terminate 1-slot containers). With 2 slots, SIGINT re-schedules the sibling (M13) | M13 only | — | ✅ docs + SDK |

**Options for M13 (the only defect)**

| Option | User experience | Resources | Effort / proof |
|---|---|---|---|
| **A (recommended): on multi-slot pools, never send a Modal cancel. Rely on the abort/stop markers already written** (each input stops itself: ≤ 0.25 s + one R2 read on the direct path; the queue path checks once it accepts) | No unrelated render is ever stopped | A start that crash-loops on BiRefNet keeps its call pending. That is no new cost (G4: cancel did not stop the booting anyway); the breaker and watchdog limit it | Small; offline tests; uses only mechanisms already verified |
| B: make the render methods `async` (render in a worker thread). Modal then cancels only that input's task (SDK: async + concurrency → `task.cancel()`), plus `/interrupt` on that slot's ComfyUI | Same as A, and a single started render can later be cancelled natively | Same | Bigger change; needs GPU qualification (P7) |
| C: set BiRefNet to 1 slot (`renders_per_gpu = 1`) | Same as A | Up to 2× GPUs for parallel BiRefNet work | Config only; cost is your call |

**Recommendation:** A now (small, verifiable offline). B only if per-render user cancel is wanted later (it is a Perceived Performance topic).

### Paid experiments (requested in round 2, run in round 3)

One CPU-only probe, on a small separate app with no GPU. Estimated cost < $0.05 (0.125 CPU × a few minutes, list price). It would be stopped and cleaned up like the earlier probe.

| Question | Probe |
|---|---|
| R1: does a start that times out fail the input or restart? How many times? | `startup_timeout=10` with an `@enter` that sleeps 60 s; record boots, call graph, `get()` |
| R4: are counts reported for each parameter set? | 2 parameter sets; send work to one; read both |
| R7 M13 live: does a cancel on a 2-slot sync method stop the sibling? Does the async version spare it? | sync vs async method, `max_inputs=2`, cancel one of two running inputs |

## Probe results (2026-12-12, CPU only)

**Setup**
- The owner authorized a hard cap of $0.05. No GPU was used.
- Probe: [`modal_round2_probe.py`](../../model-infra/probes/modal_round2_probe.py), on a deployed app `renderlab-audit-probe` with SDK 1.7.0.
- Each container: 0.125 CPU and 128 MiB.
- Run: 18:37–18:44 UTC.
- Raw results, cost and clean-up: [evidence](evidence-modal-audit-probe.json).

| Question | Result | Verdict |
|---|---|---|
| **R1:** does passing `startup_timeout` restart the container? | **Yes, repeatedly.** With a 10 s limit and a start needing 60 s, every container was stopped at ≈ 10–11 s and a **new** one started. That made 11 starts in 115 s (≈ 11.4 s apart), then a 41 s back-off, then a 12th start. The call stayed `PENDING` and `get()` kept raising plain `TimeoutError`: the input never fails by itself. After `cancel()`, no new start came in 45 s, but Modal still showed the call `PENDING` with backlog 1. | ✅ confirmed: it behaves like a crash loop. It limits each **attempt**, not the total |
| **R4:** are the counts per parameterized pool? | **Yes.** Pools `a` and `b` were bound exactly as production binds them (`with_options` + `with_concurrency` + parameter) and re-read fresh each time. `a` showed backlog 1 / 1 container / 1 running; `b` showed 0/0/0/0 the whole time. Counts lag: backlog stays 1 for ≥ 45 s after a cancel. During the start-loop back-off, containers read 0. | ✅ confirmed per pool; counts lag (diagnostics only, as built) |
| **M13:** does cancelling one input stop the other on a shared container? | **Sync method (as production): yes.** Cancelling `x` stopped the container 0.7 s later (its exit hook ran). `y` was re-run from the start in a **new** container 5 s later and ran its full 40 s again. In RenderLab that re-run loses the claim and the unrelated render fails `gpu_stopped`. **Async method: no.** Only `x` got `CancelledError`; `y` finished in the same container. | ✅ confirmed live: M13 is real; option B's mechanism works |

**Cost and clean-up**
- **Cost:** 16 containers, ≥ 142 recorded container-seconds.
  - Bound from recorded time plus 15 s per container: **$0.0007**.
  - Worst case (409 s wall × 7 containers): **$0.0055**, ≤ 11% of the cap.
  - Two small image builds are not included in either figure.
  - Modal's billing report only covers full hours, so the bill for the 18:00–19:00 UTC hour is still to be checked.
- **Clean-up** (18:45 UTC):
  - both probe app IDs stopped with 0 tasks;
  - Modal container list empty;
  - probe Dict deleted;
  - `renderlab-render` untouched (deployed, 0 tasks).

### What the results change

**R1 recommendation reversed: don't add `startup_timeout`**
- Passing the limit does not end the call. It **restarts** the start in a loop, with back-off.
- Our start limit (60–280 s) is never later than a 280 s native limit, so the cancel at our start limit would always come first. The CPU probe showed a cancel stops further starts.
- With the Oracle watchdog down, a hang would loop every 280 s instead of every 2,100 s. A container would be starting almost all the time in both cases, so the total cost per hour is about the same.
- So the native limit adds no real protection. It would cost a redeploy and a snapshot reset, and would add a loop of starts.
- **New recommendation:** leave it unset. Keep our start limit with cancel, plus the watchdog, as the bound. Your call.

**M13 confirmed live**
- Option A (no Modal cancel on multi-slot pools, rely on our stop markers) remains the smallest fix.
- Option B (async methods) is now proven to spare the other render at Modal level. Each render would still need its own ComfyUI `/interrupt` on cancel, and a GPU check at P7.

**R4 reading wording refined**
- "no_container" can also mean "Modal is backing off a failing start", not only "no container given yet".
- Counts lag a cancel by ≥ 45 s.
- The code comment now says so. The counts are still never used to make a decision.

**R6 / R7 facts for your review**
- A start that fails (crash or timeout) restarts forever with back-off until it is cancelled. A cancel stopped it on CPU.
- A cancelled input itself is never re-run.
- The only way an unrelated render is re-run is a sync cancel on a shared container (M13).
