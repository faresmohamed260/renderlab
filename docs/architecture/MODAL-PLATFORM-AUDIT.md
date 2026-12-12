# Modal platform audit (P3, 2026-12-12)

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Checklist](AUTH-READINESS.md) | [Render FMEA](RENDER-FMEA.md)

The owner asked for this before P3 closes: check what Modal already provides, then compare our render code against it. Status: **findings only. Nothing in the code or deployment has changed.** No GPU was used, and no Modal app was started.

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
| M1 | Start-up bound | `startup_timeout` | **not set** → Modal allows a start up to the full call timeout of **2,100 s** | 🔴 missed capability |
| M2 | Pools and snapshots | each parameter value gets its own container pool and snapshots | the per-image `limit` is a class **parameter** | 🔴 wrong design assumption |
| M3 | Memory snapshots | GPU snapshot is **alpha**; it needs 2–3 snapshots per GPU type, and every redeploy makes them obsolete | assumed to be ready after one start | 🟠 incorrect assumption (explains the slow starts) |
| M4 | Queued vs running | `get_current_stats()`: backlog, container count and running inputs for each pool | FMEA says the two "cannot be told apart" | 🟠 missed capability (diagnostics) |
| M5 | Prewarm | `autoscaler.update(min_containers / buffer_containers)` for each pool | a dummy `warm()` call plus warm-hold files | 🔵 possible simplification; keep for now |
| M6 | Crash re-run | deployed apps re-run crashed or preempted work **indefinitely**; a GPU cannot opt out | atomic claim, start limit, breaker | 🟢 needed, not redundant |
| M7 | Cancel and stop | `cancel(terminate_containers)`, `container stop --graceful`, 30 s exit grace | used as documented | 🟢 correct; the watchdog is still needed |
| M8 | Spending | Workspace budget (hard cap) and spend limit, set by the owner in Modal settings | only our own `gpu_budget.py` guard and the breaker | 🟠 missed capability (owner setting) |
| M9 | Alerts | Modal has no failure alerts or webhooks; metrics come only through Datadog | Resend email alerts plus the watchdog | 🟢 needed, not redundant |
| M10 | Timeouts | `timeout` excludes queue time, counts per attempt, results are kept 7 days | self-enforced limits; Modal's timeout is a backstop | 🟢 correct |
| M11 | GPU fallback | `gpu=["A10G", "L4", …]` in order of preference | A10G only | ⚪ not recommended now |
| M12 | Pickle | `allow_pickle=False` | we send basic types only | ⚪ hardening, outside P3 |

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
- **Value derived from measurements:** use the existing "2 × slowest measured" rule.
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

### M8 🟠 Modal has a native spending cap that we never set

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
| R1 | Set `startup_timeout=256` on `Render` (M1) | small | owner OK; CPU probe first (cents) to learn what Modal does with the timed-out input; then a redeploy, which resets snapshots once | offline tests + CPU probe; GPU check deferred to P7 |
| R2 | Move `limit` from class parameter to call argument (M2) | small–medium | owner OK; redeploy (do it together with R1: one snapshot reset) | offline tests; GPU start deferred to P7 |
| R3 | Label every GPU start "restored" or "fresh boot" from Modal's own log line, in qualification tooling and the `gpu_accepted` record (M3) | small | none (no GPU) | CPU-side parsing tests; real labels at P7 |
| R4 | Record `get_current_stats()` when a start limit fires; fix the FMEA §2 wording (M4) | small | CPU probe for parameterized instances | offline + CPU probe |
| R5 | Set a Modal Workspace budget well above normal use (M8) | 2 min | **owner only** (Modal settings) | none possible without spending |
| — | Keep: atomic claim, start limit, breaker, watchdog, alerts, warm-hold, budget guard | — | — | already verified |

Suggested order: R4 doc fix and R3 now (no Modal cost). Then one CPU probe for M1 and M4. Then R1 + R2 in one deploy, GPU-verified in P7. R5 whenever you like.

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
