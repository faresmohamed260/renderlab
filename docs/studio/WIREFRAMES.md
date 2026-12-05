# D4 — wireframe redesign

[Current status](CURRENT-STATUS.md) | [Product requirements](MVP-PRODUCT-DEFINITION.md) | [Information architecture](INFORMATION-ARCHITECTURE.md) | [User flows](USER-FLOWS.md)

**Status: restarted on 2026-12-05.** Owner rejected the dashboard-like designs and requested individual wireframes before Stitch. The old 17 boards and all prior screen compositions are withdrawn. **One approved wireframe: Explore (draft 2).**

## Review process

1. Define one screen's task, content hierarchy and relevant D1–D3 requirements.
2. Produce a single low-fidelity editable wireframe for that screen. Focus on the creative experience, not dashboard grids, unnecessary chrome or decorative panels. Compare appropriate creative products, not generic dashboards.
3. Review with owner and revise that screen until explicitly approved. Save exact artifact and decision in the repository.
4. Move to the next screen only after approval. Establish shared navigation while reviewing Explore, not by assuming the discarded sidebar.
5. Owner decision 2026-12-05: right after each wireframe is approved, use Stitch to produce high-fidelity designs from approved wireframes and Interference D5. Do not reuse deleted designs.

## In review: Library, draft 4

[![Library wireframe draft 4](wireframes/library-draft-4.svg)](wireframes/library-draft-4.svg)

Editable source: [library-draft-4.svg](wireframes/library-draft-4.svg). Status: **🔵 awaiting owner review.** Owner direction 2026-12-05: separate inputs and outputs; organize media in folders like a file manager with move, rename, delete and similar; no colored tags on any screen; search and filter controls; no Load more, load on scroll like Pinterest; media opens in a Pinterest-style viewer.

| Area | Drawn |
|---|---|
| Spaces | Outputs / Inputs switch; upload into Inputs |
| Folders | Breadcrumb, folder tiles first, New folder, drag onto a folder to move |
| Actions | Multi-select bar (Move to…, Rename, Download, Delete) and per-item ⋯ menu (Open, Rename, Move to…, Download, Copy prompt, Delete…) |
| Find | Search, Filters (app, date, type, folder), sort, removable filter chips, columns S/M/L |
| Wall | Masonry, hover details, neutral grey states (partial, saving, legacy), batch stacks |
| Loading | Next images load automatically on scroll |
| Viewer | Overlay with image, ‹ ›, Download, Open in app, name and rename, app/model/time/size, prompt with copy, inputs used, folder and Move, same batch, more from this folder |

Rules kept: rename changes the display name only; delete uses the guarded delete with confirmation; moving never copies media. Folders, rename and move need new backend support. Open questions: folder tiles or a folder tree; whether a folder can mix inputs and outputs. Not drawn: empty, loading, error, small viewport, delete confirmation, upload flow.

Superseded: [draft 3](wireframes/library-draft-3.svg) (no folders, inputs/outputs or viewer; colored tags). Kept for history only.

Superseded: [draft 2](wireframes/library-draft-2.svg) (Masonry/Grid layout switch; owner asked to discuss options first). Kept for history only.

Superseded: [draft 1](wireframes/library-draft-1.svg) (boxed cards grouped by day; owner rejected the card design). Kept for history only.

## Approved: Explore, draft 2

[![Explore wireframe draft 2](wireframes/explore-draft-2.svg)](wireframes/explore-draft-2.svg)

Editable source: [explore-draft-2.svg](wireframes/explore-draft-2.svg). Status: **approved by owner 2026-12-05** ("Approve Explore"), as drawn: top bar, hover-expanding Image/Apps panels, intent-grouped tiles, Specialized row, optional Recent work. Owner direction (2026-12-05): navigation like Higgsfield, expanding on hover. Draft 2 keeps the top bar; Image and Apps expand on hover or keyboard focus into a panel with large visual cards, a Features list and a Models list (Apps shows the four specialized tools as cards). Page behind dims while open. No dead Video/Audio/MCP tabs, no promos, no invented badges. Loading, empty, error and small-viewport states are not drawn yet. Open items carried forward, not decided by this approval: whether clicking Image/Apps itself navigates (default until decided: panel only), touch behavior (proposed tap-to-open), and the undrawn loading/empty/error/small-viewport variants, which belong to the state and responsive review.

Superseded: [draft 1](wireframes/explore-draft-1.svg) (flyouts drawn as static boxes). Kept for history only.

## Proposed review queue

| Screen or surface | Review |
|---|---|
| Explore / global navigation | 🟢 Approved 2026-12-05 (draft 2); state variants pending |
| Library gallery and media viewer | 🔵 Draft 4 in review (folders, inputs/outputs, viewer; owner: library first) |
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
