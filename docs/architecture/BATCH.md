# Batch generation — Freefield audit and RenderLab design

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [Visual library](../visuals/README.md)

**🟢 Implemented and deployed; representative Full/Lite renders and hardening verified.** [Implementation and safety contract](BATCH-IMPLEMENTATION.md). The design audit below is historical. Audit completed 2026-12-03. Upstream Freefield MIT commit [b9540bc7](https://github.com/neuregex/freefield/tree/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb), verified as upstream main HEAD during the audit. RenderLab implementation baseline 420e5ea. No GPU jobs or implementation changes were made by the audit.

## Freefield today

![Freefield batch execution](../visuals/freefield-batch-flow.svg)

- [Workspace submission](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/web/js/workspace.js#L116-L156): generic 1–4 count, browser sequentially awaits individual API admissions; batch >1 omits seed fields to randomize each run.
- [Feed](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/web/js/feed.js#L43-L66): independent per-run POST, history polling, cancel and delete.
- [Runner](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/server/runner.ts#L245-L263): resolves inputs, prepares model set, binds assets and submits one job. [Seed resolution](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/server/runner.ts#L80-L105) picks a seed for unspecified/random inputs.
- [Server admission](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/server/server.ts#L291-L309) starts one history entry; no persistent batch parent. [Manifest schema](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/schema/app.schema.json) has no batch contract.

## Compare and reuse

| Capability | Freefield | RenderLab direction |
|---|---|---|
| Model-agnostic | 🟢 Generic browser count | 🔵 Registry capability, infrastructure orchestration |
| Count | 1–4 | 1–4 initially |
| Execution | Independent jobs | Reuse existing managed runner |
| Seeds | Randomized for batch | Deterministic, bounded distinct seeds when supported |
| Parent identity | None | Persistent parent and child keys |
| Progress and archive | Per run | Existing child lifecycle + aggregate parent |
| Cancel/recovery/delete | Per run | Guarded child operations + parent semantics |
| Shared inputs | Multipart resent per run | One trusted submission, shared references logically |

## Agreed architecture

![Proposed RenderLab architecture](../visuals/batch-architecture.svg)

The owner approved model-agnostic batching, not a FIBO-only feature. Modes opt in through registry/contract capability; FIBO generation/edit are the first planned consumers, BiRefNet remains opted out initially. Mask drawing stays app-owned; optional mask bytes are ordinary inputs to inference.

Reuse [RenderLabRunner](../../workflow-registry/renderlab.ts), [history](../../workflow-registry/server/history.ts), [native history service](../../model-infra/history_app.py), existing claims, receipts, archive acknowledgments and R2. Single GPU worker and single history writer remain. No new execution engine, backend, database or parallel GPU workers.

## Implementation sequence (design record)

| Step | Scope |
|---|---|
| 1 | Define generic capability, count, seed strategy and validation in trusted model contract |
| 2 | Design durable parent/child identity, commit-before-submit, shared inputs, bounded sequential managed execution |
| 3 | Define aggregate/mixed states, recovery of existing children, safe cancellation and guarded deletion |
| 4 | Expose capability and batch results in registry-driven playground |
| 5 | Qualify generate/edit batches, interruption/ambiguity, owner isolation, partial outcomes and deletion |

Before implementation, resolve persistence of shared prepared inputs, model-specific seed bounds/seedless modes, exact parent state transitions, restart behavior before child admission, and batch deletion consistency. Do not automatically replay uncertain children. A GPU scratch batch/epoch is **not** the user-facing generation batch.

**Current:** see [implementation and qualification](BATCH-IMPLEMENTATION.md). No video/audio work started.
**2026-12-06 frontend retirement:** References to the previous temporary client, browser qualification and design plans above are historical; that frontend is removed. Native contracts and historical backend qualification evidence remain valid within their documented scope. The current Stitch frontend has not been integrated; the earlier Freefield frontend plan is superseded. [Cleanup record](FRONTEND-RETIREMENT.md).
