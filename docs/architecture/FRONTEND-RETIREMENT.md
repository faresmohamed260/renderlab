# Frontend retirement — 2026-12-06

[Handoff](../../HANDOFF.md) | [Dashboard](../README.md)

Owner selected Freefield's frontend for a future integration and explicitly requested cleanup only. Retired custom frontend, temporary Next.js playground, browser-only routes/bridges/tests, studio specifications, wireframes, brand assets, Stitch exports, localizer and frontend CI. Prior versions retained only in Git history. No Freefield code imported or adapted.

Backend app manifests, workflows, preparation, Modal deployments, native trusted history, batch logic, archive and receipts are unchanged. To avoid breaking future qualification, moved synthetic image/mask fixtures, headless legacy model-form contract adapter/tests and trusted relay to model-infra/qualification; adjusted existing harness paths. A5 batch now verifies native committed route/run/job identity rather than the retired frontend projection. Prior frontend-specific tests intentionally retired, not reported as passing. Historical backend multireference evidence retained in [image qualification follow-up](IMAGE-QUALIFICATION-FOLLOWUP.md).

Scope is the repository. No external Stitch deletion, cloud deployment, storage deletion, running-process intervention or new inference. Local generated build caches are excluded from version control, not new source. Future Freefield integration requires separate owner authorization.

## Offline verification

139 Python tests (83 infrastructure, 9 headless model contract, 34 creative apps, 5 lab, 8 FIBO model), 22 registry Node tests passed. Seven workflow manifests, 14 node definitions, eight creative apps validated. No GPU or live qualification rerun. The updated live A5 harness was not executed; historical browser-specific tests are retired, not counted.
