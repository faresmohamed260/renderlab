# Documentation audit — 2026-12-05

[Dashboard](README.md) · [Handoff](../HANDOFF.md) · [Visual library](visuals/README.md) · [Documentation rules](DOCUMENTATION.md)

[![Documentation audit](visuals/docs-audit-2026-12-05.svg)](visuals/docs-audit-2026-12-05.svg)

Scope: all 44 Markdown pages, 40 existing SVGs (plus 2 added now), tables and links. Source of truth: the repository as checked out at a0b6b4b. Not a GPU or cloud re-qualification.

## Checks run

| Check | Result | How |
|---|---|---|
| Local links, SVG XML, visual READMEs | 🟢 0 errors | `python tools/check_docs.py` |
| Markdown table column counts | 🟢 0 mismatches in 44 pages | ad-hoc script, header vs every row |
| SVG well-formed, viewBox, title | 🟢 40/40 | XML parse; every SVG has a title and a viewBox |
| Every README has an inline figure | 🟢 10/10 | REFERENCE.md pages are exempt by design |
| Offline Python suites | 🟢 163 tests pass | `python tools/check_regressions.py` |
| Registry Node tests | 🟢 22 pass | `npm test` in workflow-registry |
| Creative manifests | 🟢 8 apps valid | `model-infra/creative_apps.py validate` |

## Contradictions found and resolved

| # | Where | Contradiction | Repo truth | Fix |
|---|---|---|---|---|
| 1 | docs/README, abstraction section | Said "no new app contract or runtime code implemented yet" | A1–A6 implemented; 4 base apps with `app.json`, 4 derived with `template.json`, 8 valid | Relabeled historical, pointed to A6 |
| 2 | docs/README, A4 section | "A5 live qualification pending" | A5 completed ([evidence](architecture/A5-QUALIFICATION.md)) | Marked historical checkpoint |
| 3 | docs/README, security section | "A5 remains pending" | Same | Marked historical checkpoint |
| 4 | HANDOFF, MVP definition | "187/187" as current CI | Reproduced 163 Python + 22 Node = 185 | Recorded as last GitHub CI record; 185 is the verified local count. Cause of the 2-test gap is not established |
| 5 | Visual library | `studio-interference/chat-palette.svg` not in the index; roadmap SVGs look current | Roadmap cards D1/D2/D3 are historical snapshots | Indexed palette, labeled the roadmaps historical |
| 6 | Studio docs | No single current-state visual; only historical roadmap cards saying "D4 next" | D4 restarted, 0 approved, D5 approved, D6 blocked | Added [studio-current-status.svg](visuals/studio-current-status.svg) |

## Reviewed, no contradiction

- Studio stage tables agree across README, HANDOFF, CURRENT-STATUS, MVP definition, DESIGN-SYSTEM, STITCH-WORKFLOW and WIREFRAMES.
- Stitch: no active project. The 2026-12-04 concept project and the GPT-created project are both deleted; their IDs are historical.
- The three older roadmap SVGs and D2/D3 diagrams are correctly worded as dated checkpoints.

## Gaps remaining (not fixed, need owner or live access)

| Gap | Why open |
|---|---|
| Cause of 185 vs 187 test count | Needs the GitHub run 47277177348 log or the A6 commit's suite listing |
| No approved wireframes | Owner-gated by the design reset |
| Chat-drawn SVGs are reconstructions | Original renderer source unavailable; disclosed in the register |
| Rendered appearance of SVGs not eyeballed in every viewer | XML and structure validated only |
