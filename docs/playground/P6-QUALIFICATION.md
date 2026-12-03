# P6 — playground end-to-end qualification

[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Visual library](../../docs/visuals/README.md)

**🟢 Historical P6:** six live HTTP workflows passed. The orphan and browser timing gaps were subsequently addressed; isolated real GPU-evidence recovery and Full/Lite representative graph coverage followed. [Cleanup](CLEANUP.md) · [Latest evidence](CLEANUP-FOLLOWUP.md).

**Sections:** [Real workflow results](#real-workflow-results) · [Status race correction](#status-race-correction) · [Interrupted archive qualification](#interrupted-archive-qualification) · [Scope and closure](#scope-and-closure)


Date: 2026-12-03. Existing image scope: FIBO Lite INT8, BiRefNet Full. Actual local playground HTTP endpoints, existing production Modal and R2 services. No new model downloads, deployed cloud service or GPU tier changes.

## Real workflow results

| Workflow | GPU seconds | Initial POST ms | Original files | Live preview observed |
|---|---:|---:|---:|---|
| fibo-generate (inspiration) | 21.0 | 2742 | 1 | yes |
| fibo-edit-1 (mask) | 29.4 | 2582 | 2 | no |
| fibo-edit-2 | 43.2 | 2743 | 2 | yes |
| fibo-edit-3 | 58.8 | 4344 | 3 | no |
| fibo-edit-4 | 75.0 | 4565 | 4 | no |
| birefnet-remove-background | 1.7 | 2682 | 1 | no |

All six matched the intended graph, completed with a verified terminal acknowledgment, returned identical original bytes and checksum/size-matching outputs via P5 HTTP routes, and confirmed native guarded deletion via P5. HTTP 202 responses matched original action IDs. SSE progress was observed, and actual preview frames were delivered through the playground API on generation and two-reference editing. Preview absence on short/other observation windows is not a failure or proof of no upstream preview. These are execution/archival checks, not semantic image-quality judgments or exhaustive Full BF16 testing.

Run evidence (synthetic only): p6-workflow-results.json alongside this document. Harness tools/qualify_playground.mjs --execute (explicit paid opt-in); --resume reads its existing local journal and never resubmits recorded actions. P6_JOURNAL must point to a dedicated result file on B:. Synthetic PNG fixtures in apps/playground/tools.

## Status race correction

The first live run briefly projected recoverable after GPU completion because the native call completed between the initial committed snapshot and the handle poll. Re-reading committed metadata/claim/ack after completion corrects that race. Successful native results with temporarily invisible acknowledgment remain archiving. Completed archive_pending/lost/expired or failed calls can expose recovery eligibility, not automatic regeneration. Three new regression tests cover the transition, lagging visibility and explicit pending archive. The original first run was verified and cleaned using the same action, without replay.

## Interrupted archive qualification

Isolated CPU Modal app, no production volume mounts, only existing R2 storage credential, synthetic unique run and synthetic committed GPU evidence. The real History implementation stored original bytes and an output into actual R2; injected an exception after the verified output write, leaving archive_pending and no exposed outputs. Reopened persisted history with a fresh writer. Local adapter's real status/recover and action journal were exercised with isolated snapshot volume fixtures and isolated native function target. Recovery dispatched only the original owner/action key, native history-service.ts used verified materialize_manifest evidence and inaccessible GPU URLs, restored the same run/job, committed the matching archive acknowledgment and verified exact original/output bytes. Adapter projected succeeded; native guarded deletion passed. No GPU calls by recovery harness.

Passed run 20261203-165830158-b7f1; synthetic job b3ff25b8-9867-41ff-b508-83f55ba83d3d; action fe7ee82b-57fa-494d-afa4-ab98367da5d3. No production interruption, provider outage, or actual GPU-loss recovery through the playground is claimed. Previous backend qualification covers isolated real GPU interruption and real R2 write faults. This is specifically an injected archive interruption using synthetic receipt evidence with real R2 and native history recovery, not an end-to-end live production crash test.

Harness: tools/qualify_recovery.py --execute; matching local Python 3.12 and Modal dependencies required, P6_RECOVERY_JOURNAL points to a dedicated evidence file. Uses actual native child and archive acknowledgment function source, isolated fixtures for volume reads and exact synthetic job identity. First two attempts failed during worker startup/Python version check, before media writes. Third attempt stored a synthetic original then hit the in-memory live guard; it did not expose output or recover. Its temporary metadata was lost; exact random R2 run prefix not recorded, so a possible orphan synthetic original remains, deliberately not deleted by guessed prefix. Final corrected attempt succeeded and its own media was deleted. Future fault harness logs exact run identity and preserves recovery evidence. User media untouched.

## Scope and closure

23 playground Python tests and TypeScript check passed. Six live image workflows and isolated interrupted archive recovery passed. All six live synthetic runs and successful recovery fixture deleted. At final check no active Modal containers. Original owner history preserved. P6 complete within tested image scope; no claim of production fault injection, exhaustive parameter/variant qualification, video/audio support, or a fully instrumented initial browser POST timing test (timing measured via actual HTTP API; prior browser reload and display checks remain valid). No Next.js rebuild necessary for Python-only bridge correction: the server invokes the script per request. Next scope: plan video/audio model integration, then further image models as agreed; preserve existing exclusions.
