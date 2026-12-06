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
| 4 | HANDOFF, MVP definition | "187/187" read as one suite count | CI run 47277177348 (commit 0f449c1) logs: offline job 22 Node + 83 + 33 + 34 + 5 + 8 = 185, plus 2 Node tests in the separate playground build job = 187 | Docs now state the split; local rerun of the offline gate reproduces 185. No discrepancy remains |
| 5 | Visual library | `studio-interference/chat-palette.svg` not in the index; roadmap SVGs look current | Roadmap cards D1/D2/D3 are historical snapshots | Indexed palette, labeled the roadmaps historical |
| 6 | Studio docs | No single current-state visual; only historical roadmap cards saying "D4 next" | D4 restarted, 0 approved, D5 approved, D6 blocked | Added [studio-current-status.svg (historical)](https://github.com/faresmohamed260/renderlab/blob/df0069f/docs/visuals/studio-current-status.svg) |

## Reviewed, no contradiction

- Studio stage tables agree across README, HANDOFF, CURRENT-STATUS, MVP definition, DESIGN-SYSTEM, STITCH-WORKFLOW and WIREFRAMES.
- Stitch: no active project. The 2026-12-04 concept project and the GPT-created project are both deleted; their IDs are historical.
- The three older roadmap SVGs and D2/D3 diagrams are correctly worded as dated checkpoints.

## Follow-up closed the same day

| Item | Result |
|---|---|
| 187 vs 185 tests | 🟢 Explained from the CI log: 185 offline job + 2 playground build job |
| SVG rendering | 🟢 All 42 SVGs inlined in Edge-class Chromium; 707 text labels measured, 0 outside the canvas, 0 overflowing their containing box. Wide diagrams also viewed in the browser pane |

## Gaps remaining

| Gap | Why open |
|---|---|
| No approved wireframes | Owner-gated by the design reset |
| Chat-drawn SVGs are reconstructions | Original renderer source unavailable; disclosed in the register. Fidelity to the original chat renders cannot be verified without those originals |
