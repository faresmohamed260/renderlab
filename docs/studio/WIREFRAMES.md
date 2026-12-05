# D4 — wireframe redesign

[Current status](CURRENT-STATUS.md) | [Product requirements](MVP-PRODUCT-DEFINITION.md) | [Information architecture](INFORMATION-ARCHITECTURE.md) | [User flows](USER-FLOWS.md)

**Status: restarted on 2026-12-05.** Owner rejected the dashboard-like designs and requested individual wireframes before Stitch. The old 17 boards and all prior screen compositions are withdrawn. **One approved wireframe: Explore (draft 2).**

## Review process

1. Define one screen's task, content hierarchy and relevant D1–D3 requirements.
2. Produce a single low-fidelity editable wireframe for that screen. Focus on the creative experience, not dashboard grids, unnecessary chrome or decorative panels. Compare appropriate creative products, not generic dashboards.
3. Review with owner and revise that screen until explicitly approved. Save exact artifact and decision in the repository.
4. Move to the next screen only after approval. Establish shared navigation while reviewing Explore, not by assuming the discarded sidebar.
5. Owner decision 2026-12-05: right after each wireframe is approved, use Stitch to produce high-fidelity designs from approved wireframes and Interference D5. Do not reuse deleted designs.

## In review: Library, draft 1

[![Library wireframe draft 1](wireframes/library-draft-1.svg)](wireframes/library-draft-1.svg)

Editable source: [library-draft-1.svg](wireframes/library-draft-1.svg). Status: **🔵 awaiting owner review.** Owner decision 2026-12-05: "library first", ahead of Create Image. Draws the gallery (N6): shared top bar with Library active; type chips (All, Single images, Batches) with Search, App and Date filters marked P1; newest first, grouped by day on server time; batches as one stacked tile with a count, partial batches showing how many are verified; legacy records labeled honestly; an unverified item has no preview and links to Activity; hover shows Open and Download (verified only), Delete stays in the detail page; Load more at the end. Open questions: list view, day grouping, uniform tiles versus masonry. Not drawn: empty, loading, error, small viewport, run/batch detail (N7/N8).

## Approved: Explore, draft 2

[![Explore wireframe draft 2](wireframes/explore-draft-2.svg)](wireframes/explore-draft-2.svg)

Editable source: [explore-draft-2.svg](wireframes/explore-draft-2.svg). Status: **approved by owner 2026-12-05** ("Approve Explore"), as drawn: top bar, hover-expanding Image/Apps panels, intent-grouped tiles, Specialized row, optional Recent work. Owner direction (2026-12-05): navigation like Higgsfield, expanding on hover. Draft 2 keeps the top bar; Image and Apps expand on hover or keyboard focus into a panel with large visual cards, a Features list and a Models list (Apps shows the four specialized tools as cards). Page behind dims while open. No dead Video/Audio/MCP tabs, no promos, no invented badges. Loading, empty, error and small-viewport states are not drawn yet. Open items carried forward, not decided by this approval: whether clicking Image/Apps itself navigates (default until decided: panel only), touch behavior (proposed tap-to-open), and the undrawn loading/empty/error/small-viewport variants, which belong to the state and responsive review.

Superseded: [draft 1](wireframes/explore-draft-1.svg) (flyouts drawn as static boxes). Kept for history only.

## Proposed review queue

| Screen or surface | Review |
|---|---|
| Explore / global navigation | 🟢 Approved 2026-12-05 (draft 2); state variants pending |
| Library gallery | 🔵 Draft 1 in review (owner: library first) |
| Create Image | Next after Library |
| Edit Image and mask editor | Pending |
| Remove Background | Pending |
| Enhance & Upscale | Pending |
| Four specialized apps | Pending |
| Library run / batch detail | Pending |
| Activity, Account, sign-in, settings, safe errors | Pending |
| Responsive layouts, state and dialog variants | Pending |

Library must stay independent and easy to reach. All eight app forms remain catalog-driven, with real supported controls only. Preserve authorized action identity, draft protection, verified archive and recovery semantics; no fake status, automatic replay or unapproved features. Preserve approved branding, but do not use colors/typography to disguise weak layout.

This queue is a proposed order, not approval of any screen. No Stitch or production implementation during D4.
