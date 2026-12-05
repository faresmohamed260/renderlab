# D4 — wireframe redesign

[Current status](CURRENT-STATUS.md) | [Product requirements](MVP-PRODUCT-DEFINITION.md) | [Information architecture](INFORMATION-ARCHITECTURE.md) | [User flows](USER-FLOWS.md)

**Status: restarted on 2026-12-05.** Owner rejected the dashboard-like designs and requested individual wireframes before Stitch. The old 17 boards and all prior screen compositions are withdrawn. **One approved wireframe: Explore (draft 2).**

## Review process

1. Define one screen's task, content hierarchy and relevant D1–D3 requirements.
2. Produce a single low-fidelity editable wireframe for that screen. Focus on the creative experience, not dashboard grids, unnecessary chrome or decorative panels. Compare appropriate creative products, not generic dashboards.
3. Review with owner and revise that screen until explicitly approved. Save exact artifact and decision in the repository.
4. Move to the next screen only after approval. Establish shared navigation while reviewing Explore, not by assuming the discarded sidebar.
5. Owner decision 2026-12-05: right after each wireframe is approved, use Stitch to produce high-fidelity designs from approved wireframes and Interference D5. Do not reuse deleted designs.

## Process change (owner, 2026-12-05)

**No more layout wireframes.** The owner rejected Library draft 4 as ugly and said a wireframe must not dictate what the app looks like. New process per screen:

| Step | Who | Output |
|---|---|---|
| 1. Requirements | Claude | A checklist of what must be on the screen: content, actions, states, rules. No layout |
| 2. Design | Stitch | Full creative freedom for layout and visual design, within the brand rules |
| 3. Review | Claude | Check only consistency (other screens, brand rules) and missing components; targeted Stitch edits |
| 4. Approval | Owner | Approves the Stitch design |

## Library — requirements checklist (for Stitch)

Status: **🔵 ready for Stitch.** Built from owner directions on 2026-12-05 and IA N6–N8. Layout is Stitch's choice.

| Area | Must have |
|---|---|
| Spaces | Outputs and Inputs kept separate; upload images into Inputs |
| Folders | Create, open and navigate folders like a file manager (current path visible); move items between folders; rename folders and items (display name only); delete with confirmation |
| Actions | Multi-select with bulk Move, Download, Delete; per-item menu: Open, Rename, Move, Download, Copy prompt, Delete |
| Find | Search (names, prompts, apps); filters for app, date, type (single or batch) and folder; sort; active filters removable |
| Gallery | Pinterest-like masonry gallery (owner choice); adjustable image size; details overlay on hover or focus like Pinterest (name, app, time, Download, menu) |
| Loading | More media loads automatically on scroll; no Load more button |
| Batches | Shown as one item with a count; partial batches show how many are saved |
| Honesty | Items not yet saved show no preview; old records labeled Legacy; status in neutral grey icon + words; no colored tags |
| Viewer | Media opens in a Pinterest-like viewer: large image, previous/next, Download, Open in app, name and rename, app, model, time, size, prompt with copy, inputs used (and outputs made from an input), folder with Move, batch members, more from the same folder; closing returns to the same scroll position |
| States | Empty library (link to Home), empty folder, loading, error with retry, no search results, deleting / not yet confirmed |
| Shared | Same top navigation as Home; Interference dark brand; embedded logo |
| Never | Favorites, sharing, like counts, fake quality scores, invented "similar" recommendations, colored tags |

Backend gap: folders, move and rename need new backend support; not implemented. Rename never changes stored object ids; delete always uses the guarded delete.

Superseded layout drafts (history only, not design input): [draft 1](wireframes/library-draft-1.svg), [draft 2](wireframes/library-draft-2.svg), [draft 3](wireframes/library-draft-3.svg), [draft 4](wireframes/library-draft-4.svg).

## Approved: Explore, draft 2

[![Explore wireframe draft 2](wireframes/explore-draft-2.svg)](wireframes/explore-draft-2.svg)

Editable source: [explore-draft-2.svg](wireframes/explore-draft-2.svg). Status: **approved by owner 2026-12-05** ("Approve Explore"), as drawn: top bar, hover-expanding Image/Apps panels, intent-grouped tiles, Specialized row, optional Recent work. Owner direction (2026-12-05): navigation like Higgsfield, expanding on hover. Draft 2 keeps the top bar; Image and Apps expand on hover or keyboard focus into a panel with large visual cards, a Features list and a Models list (Apps shows the four specialized tools as cards). Page behind dims while open. No dead Video/Audio/MCP tabs, no promos, no invented badges. Loading, empty, error and small-viewport states are not drawn yet. Open items carried forward, not decided by this approval: whether clicking Image/Apps itself navigates (default until decided: panel only), touch behavior (proposed tap-to-open), and the undrawn loading/empty/error/small-viewport variants, which belong to the state and responsive review.

Superseded: [draft 1](wireframes/explore-draft-1.svg) (flyouts drawn as static boxes). Kept for history only.

## Proposed review queue

| Screen or surface | Review |
|---|---|
| Explore / global navigation | 🟢 Approved 2026-12-05 (draft 2); state variants pending |
| Library gallery and media viewer | 🔵 Requirements checklist ready for Stitch (layout drafts withdrawn) |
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
