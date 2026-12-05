# D4 — wireframe redesign

[Current status](CURRENT-STATUS.md) | [Product requirements](MVP-PRODUCT-DEFINITION.md) | [Information architecture](INFORMATION-ARCHITECTURE.md) | [User flows](USER-FLOWS.md)

**Status: restarted on 2026-12-05.** Owner rejected the dashboard-like designs and requested individual wireframes before Stitch. The old 17 boards and all prior screen compositions are withdrawn. Zero approved wireframes.

## Review process

1. Define one screen's task, content hierarchy and relevant D1–D3 requirements.
2. Produce a single low-fidelity editable wireframe for that screen. Focus on the creative experience, not dashboard grids, unnecessary chrome or decorative panels. Compare appropriate creative products, not generic dashboards.
3. Review with owner and revise that screen until explicitly approved. Save exact artifact and decision in the repository.
4. Move to the next screen only after approval. Establish shared navigation while reviewing Explore, not by assuming the discarded sidebar.
5. After the wireframe set is approved, use Stitch to produce high-fidelity designs from approved wireframes and Interference D5. Do not reuse deleted designs.

## Current review: Explore, draft 2

[![Explore wireframe draft 2](wireframes/explore-draft-2.svg)](wireframes/explore-draft-2.svg)

Editable source: [explore-draft-2.svg](wireframes/explore-draft-2.svg). Status: **draft for owner review, not approved.** Owner direction (2026-12-05): navigation like Higgsfield, expanding on hover. Draft 2 keeps the top bar; Image and Apps expand on hover or keyboard focus into a panel with large visual cards, a Features list and a Models list (Apps shows the four specialized tools as cards). Page behind dims while open. No dead Video/Audio/MCP tabs, no promos, no invented badges. Loading, empty, error and small-viewport states are not drawn yet. Owner feedback and approval will be recorded here.

Superseded: [draft 1](wireframes/explore-draft-1.svg) (flyouts drawn as static boxes). Kept for history only.

## Proposed review queue

| Screen or surface | Review |
|---|---|
| Explore / global navigation | 🔵 Draft 2 awaiting owner review; not approved |
| Create Image | Pending |
| Edit Image and mask editor | Pending |
| Remove Background | Pending |
| Enhance & Upscale | Pending |
| Four specialized apps | Pending |
| Library and individual/batch detail | Pending |
| Activity, Account, sign-in, settings, safe errors | Pending |
| Responsive layouts, state and dialog variants | Pending |

Library must stay independent and easy to reach. All eight app forms remain catalog-driven, with real supported controls only. Preserve authorized action identity, draft protection, verified archive and recovery semantics; no fake status, automatic replay or unapproved features. Preserve approved branding, but do not use colors/typography to disguise weak layout.

This queue is a proposed order, not approval of any screen. No Stitch or production implementation during D4.
