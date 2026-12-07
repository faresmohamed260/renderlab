# RenderLab — living handoff

[Dashboard](docs/README.md) | [Engineering instructions](AGENTS.md) | [Visual library](docs/visuals/README.md)

## Account management planning — 2026-12-07

Owner is designing RenderLab externally in Google Stitch and requested [account settings backend requirements](docs/architecture/ACCOUNT-SETTINGS.md) for later implementation. Six UI sections, auth lifecycle, logical records, proposed operations, trusted ownership, export/deletion and acceptance gates are recorded. No UI source restored; no backend, database, provider, live data or deployment changes; no runtime tests. Google Stitch is the current UI design workspace; the earlier Freefield frontend adoption plan is superseded. The integration architecture and implementation remain unapproved.

**Exact next account action:** after implementation authorization, audit existing owner mapping and history/R2 contracts, select and verify auth provider capabilities and session strategy. Continue external UI design independently. No commercial features.

## Current baseline — 2026-12-07

**Owner direction:** continue the new UI in Google Stitch. The previous temporary playground and custom studio UI remain retired from the repository. Do not revive their implementation. Preserve the existing Freefield-derived backend; its frontend is not the integration target.

| Area | Current state |
|---|---|
| Modal image inference and CPU history | Retained; previous representative qualification unchanged |
| Registry | Seven executable image workflows, three model families |
| Creative apps | A1–A6 complete within documented representative scope; eight apps |
| Batch and archive | Existing durable identities, verification, recovery and cancellation retained |
| Frontend | External Google Stitch design in progress; repository integration not started |
| CI | Offline backend contracts/regressions only |

**Recommended next backend milestone (awaiting implementation authorization):** authentication and the trusted owner boundary. Audit owner mapping and current history/R2 contracts, then verify managed auth provider capabilities and choose a session/server strategy. Qualify sign-in and owner-isolated app/history access before wiring the first Stitch generation flow. Do not bypass ownership, archive verification or duplicate-action protections. Full account management and storage improvements can follow in independently qualified increments.

## Storage performance proposal — 2026-12-06

Owner requested saving the [storage and media-delivery recommendations](docs/architecture/STORAGE-PERFORMANCE.md). Documentation only: retain R2; prioritize direct authorized transfers, image derivatives, private caching, pagination and lazy loading; benchmark Local Uploads and GPU region alignment before adoption. No live storage, frontend, inference or provider configuration changed; no actual performance baseline or implementation audit performed. Editable visuals reconstruct the chat upload diagram, transfer-size comparison and static calculator example; the interactive calculator itself is not preserved. Next storage action, only if separately authorized: audit current contracts and establish baseline measurements before implementing changes. Current frontend direction is external Google Stitch; storage work remains separate.

## Owner decisions and roadmap

Personal non-commercial research/portfolio project. Modal-only inference; no RunPod/Vast/local GPU, custom quantization, billing, subscriptions or usage limits. Video/audio and other models deferred. Specialized template visual quality release gate remains open. No automatic playground startup (retired). Preserve data on B: and private credentials outside Git.

## Current backend access and source map

- [Infrastructure guide](model-infra/README.md) and [operator reference](model-infra/REFERENCE.md): existing renderlab-inference and renderlab-history deployments, trusted native actions, private R2 and Modal volumes. No live configuration changed during cleanup.
- [Registry](workflow-registry/README.md), [app abstraction](docs/architecture/APP-ABSTRACTION.md), [template contracts](docs/architecture/A6-TEMPLATES.md), [creative definitions](apps/creative/README.md).
- [A5 compatibility](docs/architecture/A5-QUALIFICATION.md), [batch hardening](docs/architecture/BATCH-HARDENING.md), [security remediation](docs/architecture/SECURITY-REMEDIATION.md), [image qualification follow-up](docs/architecture/IMAGE-QUALIFICATION-FOLLOWUP.md), [chronological native evidence](model-infra/QUALIFICATION.md).
- WANDA local Python 3.12: B:/homelab/renderlab-inference/security-venv/Scripts/python.exe. Use offline tools/check_regressions.py, registry npm test/validate/check:nodes. No cloud reruns in this cleanup.
- Headless qualification fixtures and legacy form validation tests moved to model-infra/qualification; A5/A6/batch script paths updated. Future A5 batch checks native committed run/job identity instead of retired client projection. Historical projection evidence remains historical. UI-specific browser/action-journal tests and frontend build removed.

## Continuity rule

Read current source and docs before work. Keep trusted action identity, owner scope, receipts and exact original/output checksums, single-writer archive, fail-closed reserved/uncertain records. Never replay ambiguous GPU submissions. Actual provider outage/physical loss remains unverified; do not force delete guarded lost work. Do not expose secrets.

Historical technical and UI records remain in [pre-cleanup commit](https://github.com/faresmohamed260/renderlab/tree/df0069f) and [prior handoff](https://github.com/faresmohamed260/renderlab/blob/df0069f/HANDOFF.md), not active instructions. Original design assets recoverable from Git history only. The initial repository cleanup did not alter external Stitch projects, running processes, cloud deployments, user media or storage. The subsequent owner-authorized local cleanup stopped the old loopback playground server and removed its generated files and retired design cache. Port 3300 has no listener. No cloud services or user media were changed.

## Cleanup verification

Final residual cleanup completed: retired local UI worktrees, obsolete dependency/build caches and 88 local artifacts removed; stale provenance, documentation and operator terminology corrected. The maintenance checkout and all 38 recovery-journal files remain deliberately preserved. All offline regression suites, 22 Node tests, eight creative app manifests, seven workflows, fourteen node definitions and documentation checks passed. At that cleanup checkpoint, no frontend listener, integration or live service changes. External Stitch projects and historical Git objects remain outside the local/repository cleanup scope. See [cleanup record](docs/architecture/FRONTEND-RETIREMENT.md).
