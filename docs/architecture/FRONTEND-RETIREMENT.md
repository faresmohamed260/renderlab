# Frontend retirement — 2026-12-06

[Handoff](../../HANDOFF.md) | [Dashboard](../README.md)

At the 2026-12-06 cleanup checkpoint, the owner had selected Freefield's frontend for a future integration and explicitly requested cleanup only. That frontend choice is superseded as of 2026-12-07: Google Stitch is the active external UI design workspace. Retired custom frontend, temporary Next.js playground, browser-only routes/bridges/tests, studio specifications, wireframes, brand assets, Stitch exports, localizer and frontend CI. Prior versions retained only in Git history. No Freefield code imported or adapted.

Backend app manifests, workflows, preparation, Modal deployments, native trusted history, batch logic, archive and receipts are unchanged. To avoid breaking future qualification, moved synthetic image/mask fixtures, headless legacy model-form contract adapter/tests and trusted relay to model-infra/qualification; adjusted existing harness paths. A5 batch now verifies native committed route/run/job identity rather than the retired frontend projection. Prior frontend-specific tests intentionally retired, not reported as passing. Historical backend multireference evidence retained in [image qualification follow-up](IMAGE-QUALIFICATION-FOLLOWUP.md).

Initial scope was the repository only; the subsequent local cleanup is recorded below. No external Stitch deletion, cloud deployment, storage deletion or new inference. Any future integration of the current Stitch UI requires separate owner authorization.

## Offline verification

139 Python tests (83 infrastructure, 9 headless model contract, 34 creative apps, 5 lab, 8 FIBO model), 22 registry Node tests passed. Seven workflow manifests, 14 node definitions, eight creative apps validated. No GPU or live qualification rerun. The updated live A5 harness was not executed; historical browser-specific tests are retired, not counted.

## Follow-up cleanup — 2026-12-06

Owner approved the read-only audit recommendations. Stopped the retired Next.js server (PID 5876, loopback port 3300), verified no listener remained, and removed the ignored apps/playground directory (approximately 613 MiB of dependencies, build output and generated files) plus the obsolete studio-design-system Python cache. Removed the remaining obsolete December 5 design-status audit and its SVG from active Git source; corrected stale present-tense documentation while preserving dated qualification evidence. No external Stitch project, cloud service, user media or action journal changed. No frontend integration was performed at that checkpoint.

Follow-up validation: 26 Markdown pages, 373 local links, 21 SVGs, 7 visual READMEs; zero errors. Documentation-only tracked changes; no backend tests rerun.

## Final residual cleanup — 2026-12-06

Owner authorized the R1–R4 follow-up. Removed three disconnected retired UI worktrees (composer, rail and surfaces), their obsolete sibling dependency tree, and the old component-app build cache from B:/Documents/GitHub/_renderlab-retired-local-20261202. Removed 87 obsolete local browser/build scripts, screenshots, logs and PID files plus one duplicate ImageSR browser evidence JSON from B:/homelab/renderlab-inference. Preserved the separate maintenance checkout and all 38 files in the action/recovery journal; no active matching frontend process or port 3300 listener. Historical qualification reports remain in Git history; ten orphaned provenance references now point to the exact historical commit. Removed Next.js-specific ignore entries, obsolete UI instructions, stale lifecycle caption and UI-specific operator wording. Retained upstream-compatible schema keys and backend contracts. Historical records are explicitly not current instructions.

Offline verification: all Python regression suites and 22 Node tests passed; eight creative apps, seven workflows and fourteen stored node definitions validated; documentation checker passed with zero errors. No paid GPU qualification, deployment, frontend integration, external Stitch deletion, Git history rewrite or user-data changes.
