# RenderLab visual library

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [Maintenance rules](../DOCUMENTATION.md)

## Navigate visuals

| Illustration | Status | Open |
|---|---|---|
| System overview | 🟢 Current architecture | [SVG](system-overview.svg) |
| Managed inference lifecycle | 🟢 Current architecture | [SVG](inference-lifecycle.svg) |
| FIBO model architecture | 🟢 Current architecture | [SVG](fibo-architecture.svg) |
| Playground architecture | 🟢 Implemented in image scope | [SVG](playground-architecture.svg) |
| Registry flow | 🟢 Current architecture | [SVG](registry-flow.svg) |
| Full/Lite weight footprint | 🟢 Current pinned model sizes | [SVG](variant-comparison.svg) |
| Original playground wireframe | ⚪ Historical concept | [SVG](playground-wireframe.svg) |
| Freefield batch submission | 🟢 Audited upstream | [SVG](freefield-batch-flow.svg) · [Audit](../architecture/BATCH.md) |
| Generic batch architecture | 🟢 Implemented; representative Full and Lite renders verified | [SVG](batch-architecture.svg) · [Design](../architecture/BATCH.md) |
| Batch hardening | 🟢 Full, shared storage, live cancel and controlled recovery verified | [SVG](batch-hardening.svg) · [Evidence](../architecture/BATCH-HARDENING.md) |
| Managed batch GPU qualification | 🟢 12/12 representative Lite renders | [SVG](batch-qualification.svg) · [Evidence](../architecture/BATCH-IMPLEMENTATION.md) |
| Full/Lite and repository status | 🟢 Historical checkpoint 420e5ea | [SVG](qualification-status.svg) · [Evidence](../playground/CLEANUP-FOLLOWUP.md) |

## Current architecture

[![System overview](system-overview.svg)](system-overview.svg)

[![Inference lifecycle](inference-lifecycle.svg)](inference-lifecycle.svg)

[![FIBO architecture](fibo-architecture.svg)](fibo-architecture.svg)

[![Playground architecture](playground-architecture.svg)](playground-architecture.svg)

[![Registry flow](registry-flow.svg)](registry-flow.svg)

[![Full/Lite footprint](variant-comparison.svg)](variant-comparison.svg)

## Batch architecture and Freefield comparison

[![Freefield browser batching](freefield-batch-flow.svg)](../architecture/BATCH.md)

[![RenderLab managed batch orchestration](batch-architecture.svg)](../architecture/BATCH.md)

## Qualification checkpoint

[![Batch hardening](batch-hardening.svg)](../architecture/BATCH-HARDENING.md)

[![Managed batch GPU qualification](batch-qualification.svg)](../architecture/BATCH-IMPLEMENTATION.md)

[![Full and Lite graph coverage and repository snapshot](qualification-status.svg)](../playground/CLEANUP-FOLLOWUP.md)

The 98/98 tests and repository clean/synchronized indicators belong to the historical 420e5ea checkpoint, not a live status claim. Representative graph execution, not exhaustive GPU settings.

## Actual playground screenshots

Historical browser captures, not proposals or live screenshots. Synthetic inputs or masked private metadata only.

| Phase | Open |
|---|---|
| P2 shell | [Screenshot](playground-shell-p2.png) |
| P3 generate / edit | [Generate](playground-p3-generate.png) · [Edit](playground-p3-edit.png) |
| P4 archived result | [Screenshot](playground-p4-result.png) |
| P5 history | [Screenshot](playground-p5-history.png) |
| Mask painter | [Screenshot](playground-mask-painter.png) |
| Batch count and live child rows | [Controls](playground-batch-controls.png) · [Progress](playground-batch-progress.png) · [Grouped history](playground-batch-history.png) |

![Implemented mask drawing](playground-mask-painter.png)

## Maintenance and provenance

Editable SVGs are original sources where available or faithful reconstructions of chat figures; they are not exact exports of the chat renderer. The batch architecture (now relabeled implemented) and qualification status cards were reconstructed from the owner's supplied screenshot references, preserving layout, color, typography and meaning with explicit status/snapshot captions. The Freefield diagram recreates the preceding chat comparison. The system and playground architecture illustrations retain their layouts with updated implementation labels. The [original wireframe](playground-wireframe.svg) remains a dated concept, not the current UI.

Update the index and affected current diagrams at every relevant project turn; link from HANDOFF.md. Keep historical snapshots dated and labeled. See [documentation rules](../DOCUMENTATION.md). Never save credentials or private media.
## Kandinsky ImageSR controls

[![Scale and creativity controls](kandinsky-imagesr-controls.svg)](../architecture/KANDINSKY-IMAGESR.md)

Editable reconstruction of the supplied screenshot, not a live browser capture. Historical control reference; actual implementation below.

[![Live Kandinsky qualification](kandinsky-imagesr-qualification.svg)](../architecture/KANDINSKY-IMAGESR.md)

[Actual playground controls](playground-imagesr-controls.png) · [Exact evidence](../architecture/kandinsky-imagesr-gpu-results.json).

## Fresh Freefield comparison

[![Workflow inventory comparison](freefield-current-comparison.svg)](../architecture/FREEFIELD-COMPARISON.md)

Editable reconstruction of the chat comparison card; counts at December 4 audit checkpoint.

[![Freefield app-centric abstraction](freefield-app-abstraction.svg)](../architecture/FREEFIELD-COMPARISON.md#app-centric-abstraction-discussion--2026-12-04)

Editable reconstruction of the conceptual chat diagram, not a literal directory tree or approved RenderLab architecture change.

[![Proposed RenderLab app architecture](renderlab-app-architecture.svg)](../architecture/APP-ABSTRACTION.md)

Editable reconstruction of the chat diagram; proposed app layer, not live architecture.

## Creative app contract — A1

[![A1 implemented contract](creative-app-contract.svg)](../architecture/APP-ABSTRACTION.md#a1-implementation--2026-12-04)

New editable source diagram of implemented A1 contract. The earlier proposed full studio diagram remains historical; A2–A6 not implemented.

## Creative app registration and routing — A2/A3

[![A2/A3 routing](creative-app-routing.svg)](../architecture/APP-ABSTRACTION.md#a2-and-a3-implementation--2026-12-04)

Editable source diagram of four registered tools, seven workflow routes and the A4 boundary. Earlier A1 and full proposed studio diagrams are historical.

## Creative app execution — A4

[![Trusted app execution](creative-app-execution.svg)](../architecture/APP-ABSTRACTION.md#a4-implementation--2026-12-04)

Editable architecture of implemented trusted native app execution; actual GPU compatibility qualification is A5.

## Security remediation

[![Security remediation](security-remediation.svg)](../architecture/SECURITY-REMEDIATION.md)

Editable security and verification snapshot; counts are GitHub scanner results, not an absolute security guarantee.

## A5 qualification

[![A5 qualification](a5-qualification.svg)](../architecture/A5-QUALIFICATION.md)

Editable representative live qualification snapshot and guarded lost-job boundary.

## A6 template app system

[![Template app system](template-app-system.svg)](../architecture/A6-TEMPLATES.md)

Editable template inheritance and execution architecture.

## Post-A6 Freefield comparison

[![Post-A6 comparison](freefield-post-a6-comparison.svg)](../architecture/FREEFIELD-COMPARISON.md)

Latest source comparison. Earlier comparison visual and app-abstraction proposal are historical snapshots.

## Studio planning roadmap — D1 checkpoint

[![Studio planning roadmap](studio-planning-roadmap.svg)](../studio/MVP-PRODUCT-DEFINITION.md#6-planning-and-design-progress)

Editable reconstruction of the chat roadmap: 1/7 (14%), planning only. Historical D1 snapshot; not release progress.

## Studio information architecture — D2 checkpoint

[![Studio information architecture](studio-information-architecture.svg)](../studio/INFORMATION-ARCHITECTURE.md)

[![Studio planning roadmap D2](studio-planning-roadmap-d2.svg)](../studio/INFORMATION-ARCHITECTURE.md#8-planning-dependencies-and-handoff)

Editable proposed page hierarchy and 2/7 planning checkpoint. D1 roadmap remains a historical snapshot. No final visual design.

## Studio user flows — D3 checkpoint

[![Primary creative journey](studio-user-flows.svg)](../studio/USER-FLOWS.md)

[![Cancel and recovery decisions](studio-recovery-flows.svg)](../studio/USER-FLOWS.md#4-recovery-and-interrupted-actions)

[![Planning roadmap D3](studio-planning-roadmap-d3.svg)](../studio/USER-FLOWS.md#8-handoff-and-next-stage)

Editable proposed flow diagrams and 3/7 planning checkpoint; previous D1 and D2 diagrams are historical snapshots. No implemented UI.

## Studio chat artifact fidelity register

[Full register and traceability](../studio/CHAT-ARTIFACT-REGISTER.md). Editable chat-layout reconstructions; canonical engineering diagrams retained. Original renderer source not available; icons and typography approximated.

- [Initial conceptual workspace](studio-chat-initial-workspace.svg)
- [D1 app cards](studio-chat-d1-app-cards.svg)
- [D1 release checklist](studio-chat-d1-acceptance-checklist.svg)
- [D2 application structure](studio-chat-d2-application-structure.svg)
- [D2 Explore hierarchy](studio-chat-d2-explore.svg)
- [D2 Library hierarchy](studio-chat-d2-library.svg)
- [D3 primary journey](studio-chat-d3-primary-journey.svg)
- [D3 mask editing](studio-chat-d3-mask-editing.svg)
- [D3 generation lifecycle](studio-chat-d3-generation-lifecycle.svg)
- [D3 cancellation and recovery](studio-chat-d3-cancel-recovery.svg)
- [D3 interaction states](studio-chat-d3-interaction-states.svg)

## D4 actual editable wireframes

[![Shared Studio](studio-wireframes/w02-studio.svg)](../studio/WIREFRAMES.md)

[All 17 wireframe boards](studio-wireframes/README.md) and [D4 roadmap](studio-planning-roadmap-d4.svg). Full-size editable SVGs, original static generator, all 13 D2 surfaces, eight app forms, 13 D3 state groups and smaller-screen alternatives. No selected visual style or implementation.


## D5 Interference (owner-approved)

[![Foundations](studio-interference/foundations.svg)](../studio/DESIGN-SYSTEM.md)

[Three actual editable boards and brand assets](studio-interference/README.md) · [Motion laboratory](studio-interference/motion-lab.html). True black only, cyan-led accent and owner logo. [Filmstock historical boards](studio-design-system/README.md) are rejected, not active.

[Approved D5 planning roadmap](studio-planning-roadmap-d5-approved.svg).

## D6 Stitch designs (in progress)

[![Approved R4 Explore](studio-stitch/navigation-r6/explore.png)](../studio/CURRENT-STATUS.md)

[Approved R4 anchor records](studio-stitch/README.md#r4-owner-approval--2026-12-04) · [All historical rounds and exports](studio-stitch/README.md).

[![New Create Image workspace](studio-stitch/navigation-r6/create-image.png)](studio-stitch/remaining-core/README.md) — three core workspace candidates, owner review pending. Six visible screens; three approved. [Current design status](../studio/CURRENT-STATUS.md).

[Current six R5 screen exports](studio-stitch/shell-r5/README.md).

**Current R6:** [eight screen/state exports](studio-stitch/navigation-r6/README.md). Six original screens plus two open flyouts; Library independent, no Studio destination. Core forms and menu states await review.
