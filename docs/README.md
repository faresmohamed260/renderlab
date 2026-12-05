# RenderLab project dashboard

[Home](../README.md) · [Handoff](../HANDOFF.md) · [Visual library](visuals/README.md) · [Documentation rules](DOCUMENTATION.md)

> **Current:** [Design reset](studio/CURRENT-STATUS.md) — D4 restarted, one approved wireframe (Explore). D5 brand retained, D6 Home (formerly Explore) approved; Library requirements ready for Stitch.

[![Studio design status](visuals/studio-current-status.svg)](studio/CURRENT-STATUS.md)

[![Documentation audit 2026-12-05](visuals/docs-audit-2026-12-05.svg)](DOCS-AUDIT-2026-12-05.md)

## At a glance

| Area | Status | Open |
|---|---|---|
| Image inference, claims, receipts and recovery | 🟢 Verified within scope | [Architecture](../model-infra/README.md) |
| FIBO Full / Lite | 🟢 5/5 + 5/5 representative graphs | [Results](playground/CLEANUP-FOLLOWUP.md) |
| BiRefNet | 🟢 Full qualified | [Registry](../workflow-registry/README.md#birefnet-background-removal) |
| Playground and mask drawing | 🟢 Implemented | [Usage](../apps/playground/README.md) · [Screenshot](visuals/playground-mask-painter.png) |
| Browser submission | 🟢 3.5 s acknowledgment (one measured run) | [Evidence](playground/cleanup-browser-results.json) |
| History loading | 🟢 Improved (9.4 → 7.1 s, one comparison) | [Evidence](playground/CLEANUP-FOLLOWUP.md#completed-cleanup) |
| Isolated Modal scratch relocation | 🟢 Qualified | [Evidence](playground/CLEANUP-FOLLOWUP.md#live-cloud-scratch-quarantine) |
| Physical host loss / actual provider outage / production worker relocation | 🟠 Unverified | [Limits](playground/CLEANUP-FOLLOWUP.md#remaining-qualification) |
| Generic batch generation | 🟢 Representative Full/Lite renders and hardening verified | [Implementation](architecture/BATCH-IMPLEMENTATION.md) |
| Automatic reboot startup | ⚪ Excluded | [Owner decisions](../HANDOFF.md#owner-decisions-and-roadmap) |

## Visual overview

[![System architecture](visuals/system-overview.svg)](visuals/system-overview.svg)

[Inference lifecycle](visuals/inference-lifecycle.svg) · [FIBO architecture](visuals/fibo-architecture.svg) · [Playground architecture](visuals/playground-architecture.svg)

[![Implemented batch architecture](visuals/batch-architecture.svg)](architecture/BATCH-IMPLEMENTATION.md)

The batch orchestrator is deployed inside the existing trusted CPU history service. Existing runner and archive remain the foundation. No parallel GPU workers.

## Qualification

[![Qualification checkpoint](visuals/qualification-status.svg)](playground/CLEANUP-FOLLOWUP.md)

Historical checkpoint at [420e5ea](https://github.com/faresmohamed260/renderlab/commit/420e5ea), 2026-12-03. Not live Git or test status.

## Roadmap

| Stage | State | Detail |
|---|---|---|
| Image infrastructure | 🟢 Complete within tested scope | [Qualification record](../model-infra/QUALIFICATION.md) |
| Internal playground P1–P6 and cleanup | 🟢 Complete within image scope | [Playground index](playground/README.md) |
| Generic batch execution | 🟢 Representative Full/Lite renders and hardening verified | [Implementation](architecture/BATCH-IMPLEMENTATION.md) |
| Video/audio integration and agreed model expansion | 🔵 Later | [Owner roadmap](../HANDOFF.md#owner-decisions-and-roadmap) |
| Permanent studio MVP planning/design | D4 restarted, Explore approved; D5 brand approved; D6 Home (formerly Explore) approved | [Current status](studio/CURRENT-STATUS.md) |
| Studio implementation and product authentication | 🔵 Later, after design approval | [Product definition](studio/MVP-PRODUCT-DEFINITION.md) |

## Find anything

| Need | Document |
|---|---|
| Resume the project | [HANDOFF.md](../HANDOFF.md) — authoritative state and next action |
| Operator commands / cloud services | [Infrastructure guide](../model-infra/README.md) |
| Models, contracts and packs | [Registry guide](../workflow-registry/README.md) · [Full/Lite](../workflow-registry/lite/README.md) |
| Playground setup / routes | [App guide](../apps/playground/README.md) · [Phase index](playground/README.md) |
| Raw qualification evidence | [Infrastructure evidence](../model-infra/QUALIFICATION.md) · [Managed workflow evidence](../workflow-registry/lab/managed-workflows.json) |
| Diagrams / screenshots | [Visual library](visuals/README.md) |
| Maintain these docs | [Documentation rules](DOCUMENTATION.md) |

Legend: 🟢 implemented/verified in stated scope · 🟠 limitation/unverified · 🔵 planned · ⚪ excluded. Text labels accompany colors.
### Batch qualification (2026-12-03)

![Managed batch qualification](visuals/batch-qualification.svg)

All 12 outputs and original edit inputs passed exact archive readback. All three guarded parent deletions passed. [Evidence](architecture/batch-qualification-results.json).

### Batch hardening

[![Batch hardening](visuals/batch-hardening.svg)](architecture/BATCH-HARDENING.md)

[Qualification and remaining scope](architecture/BATCH-HARDENING.md) · [Exact evidence](architecture/batch-hardening-results.json).

### Kandinsky ImageSR 2.0 — activated

[![Owner control reference](visuals/kandinsky-imagesr-controls.svg)](architecture/KANDINSKY-IMAGESR.md)

Activated, staged and live-qualified in representative scope. [Integration and gates](architecture/KANDINSKY-IMAGESR.md).

[![Kandinsky live qualification](visuals/kandinsky-imagesr-qualification.svg)](architecture/KANDINSKY-IMAGESR.md)

[Actual controls](visuals/playground-imagesr-controls.png) · [GPU evidence](architecture/kandinsky-imagesr-gpu-results.json).

All three managed scales, BiRefNet and FIBO Lite/Full switching: 6/6 archive-verified and deleted. [Managed evidence](architecture/kandinsky-imagesr-managed-results.json).

### Post-A6 Freefield comparison — 2026-12-04

[![Post-A6 comparison](visuals/freefield-post-a6-comparison.svg)](architecture/FREEFIELD-COMPARISON.md)

[Ranked gaps, source evidence and scope](architecture/FREEFIELD-COMPARISON.md). App abstraction and templates complete; remaining CPU CI, multimodal, example publication and later studio work. No runtime changes.

### Creative app abstraction — original proposal (historical)

[![Proposed app architecture](visuals/renderlab-app-architecture.svg)](architecture/APP-ABSTRACTION.md)

Historical 2026-12-04 proposal, superseded: A1–A6 are implemented and qualified (see the sections below and the [A6 template system](architecture/A6-TEMPLATES.md)).

### Creative app contract — A1

[![A1 contract](visuals/creative-app-contract.svg)](architecture/APP-ABSTRACTION.md#a1-implementation--2026-12-04)

145/145 local regression tests. Contract/schema and read-only catalog implemented; four app registrations belong to A2. Expanded CI passed on GitHub. [Run evidence](architecture/a1-ci-results.json).

### Creative app registration and routing — A2/A3

[![Creative apps and routes](visuals/creative-app-routing.svg)](architecture/APP-ABSTRACTION.md#a2-and-a3-implementation--2026-12-04)

Four ready manifests, seven existing workflow routes, 158/158 local tests; offline plan only. GitHub CI passed both jobs. [Run evidence](architecture/a2-a3-ci-results.json). No live app dispatch yet.

### Creative app execution — A4

[![Trusted app execution](visuals/creative-app-execution.svg)](architecture/APP-ABSTRACTION.md#a4-implementation--2026-12-04)

174/174 offline tests. Existing CPU history service deployed; 4-app catalog and 7/7 native read-only routes verified. [CPU evidence](architecture/a4-cpu-results.json). Historical A4 checkpoint; A5 live qualification has since completed (see A5 below). GitHub CI passed both jobs. [CI evidence](architecture/a4-ci-results.json).

### Security remediation

[![Security remediation](visuals/security-remediation.svg)](architecture/SECURITY-REMEDIATION.md)

Zero open GitHub alerts after patches and fresh CodeQL analysis. [Evidence and environment pins](architecture/SECURITY-REMEDIATION.md). Five live managed regression renders verified and deleted. Historical checkpoint; A5 has since completed (see A5 below).

### A5 — compatibility qualification

[![A5 qualification](visuals/a5-qualification.svg)](architecture/A5-QUALIFICATION.md)

12 single runs, 4 normal batch children, live cancellation, same-job archive recovery, fail-closed lost-job safety and fresh legacy smoke verified. One guarded synthetic record retained; all verified archives removed.

### A6 — Template apps

[![Template app system](visuals/template-app-system.svg)](architecture/A6-TEMPLATES.md)

Eight apps, seven unchanged workflows, 187 offline tests and four real template runs qualified. Fresh CI and CodeQL passed; zero open alerts.

### Studio MVP planning — D1 (historical checkpoint)

[![Studio planning roadmap](visuals/studio-planning-roadmap.svg)](studio/MVP-PRODUCT-DEFINITION.md#6-planning-and-design-progress)

[Product definition and release gates](studio/MVP-PRODUCT-DEFINITION.md). Existing eight apps, image-first experience, proposed release priorities and boundaries. No visual design approved or implementation started. Feature/model expansion deferred.

### Studio MVP planning — D2 (historical checkpoint)

[![Studio information architecture](visuals/studio-information-architecture.svg)](studio/INFORMATION-ARCHITECTURE.md)

[![Planning roadmap D2](visuals/studio-planning-roadmap-d2.svg)](studio/INFORMATION-ARCHITECTURE.md#8-planning-dependencies-and-handoff)

Proposed three primary destinations, 13 page/surface entries, shared workspace, eight app placements, all 15 D1 feature priorities mapped. D3 user flows next; no UI implementation or selected visual style.

### Studio MVP planning — D3 (historical checkpoint)

[![Primary creative journey](visuals/studio-user-flows.svg)](studio/USER-FLOWS.md)

[![Cancel and recovery decisions](visuals/studio-recovery-flows.svg)](studio/USER-FLOWS.md#4-recovery-and-interrupted-actions)

[![Planning roadmap D3](visuals/studio-planning-roadmap-d3.svg)](studio/USER-FLOWS.md#8-handoff-and-next-stage)

21 proposed user flows and 13 state groups cover all 15 D1 feature priorities and 13 D2 surfaces. D4 wireframes next; no implementation or final visual direction.

### Studio chat artifact completeness audit

[Chat-to-repository register](studio/CHAT-ARTIFACT-REGISTER.md): initial planning and D1–D3 text/visual coverage; 14 indexed editable visuals (11 new reconstructions, three retained roadmaps). Canonical specs remain unchanged in scope. D4 was next at this historical audit; see current checkpoint below.

### Studio design reset — 2026-12-05

[![Interference foundations](visuals/studio-interference/foundations.svg)](studio/DESIGN-SYSTEM.md)

[Current status](studio/CURRENT-STATUS.md) | [New D4 process](studio/WIREFRAMES.md). Discarded wireframes and Stitch designs removed. Start Explore, review one screen at a time. No new Stitch project or production UI.
