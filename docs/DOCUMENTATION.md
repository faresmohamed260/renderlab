# Documentation and visual communication

[Dashboard](README.md) · [Handoff](../HANDOFF.md) · [Visual library](visuals/README.md)

The owner prefers visual, scannable project communication: compact diagrams, meaningful status colors, short lists, comparison tables, and direct navigation links. Maintain detailed engineering evidence underneath these summaries.

## Every project turn

1. Read AGENTS.md and HANDOFF.md; verify actual state as needed.
2. Update the canonical handoff checkpoint **before ending every RenderLab project turn**, including read-only audits, decisions, planning and progress checks. Record outcome, evidence or explicitly not tested, blockers, and exact next action. If nothing changed, state that instead of inventing work.
3. Update affected documentation and the dashboard when status, scope, architecture or next action changes. Link detail rather than duplicating logs.
4. Save every new project illustration from chat (architecture, comparison, lifecycle, roadmap and qualification cards) as original editable SVG/source when available. Otherwise faithfully reconstruct and disclose that fact. Screenshots are evidence, not substitutes for editable diagrams.
5. Maintain the visual index, affected current diagrams, and handoff links. Date historical snapshots; update current diagrams as implementation changes. Preserve old evidence and Git history.
6. Verify links, SVG XML and git diff. Commit/push using the approved workflow. If access or verification fails, disclose the limitation.

## Visual language

| Color / label | Meaning |
|---|---|
| 🟢 Green — verified | Implemented and tested within explicit scope |
| 🟠 Amber — limitation | Partial coverage, blocked, or external unverified condition |
| 🔵 Blue — planned | Approved direction or proposed work, not implemented |
| ⚪ Gray — excluded | Deferred by owner or deliberately out of scope |

Use restrained color, plain labels, high contrast and consistent typography. Prefer a small status table near the top of a long technical page, navigation to major sections, and clickable references. Preserve the layout, proportions and style of chat illustrations. Do not turn a diagram into a dense wall of text. Use real observed results; identify historical snapshots and avoid claims of live state without checking.

## Evidence and ownership

Never copy secret values, customer media, or private credentials into docs. Keep historical qualification logs and limitations; do not rewrite past outcomes. Distinguish app-owned UI (e.g. mask drawing) from infrastructure-owned execution (e.g. batch orchestration). Technical evidence remains canonical in the linked source and qualification records; the dashboard is a navigational projection.
## README landing pages

Every project README must display at least one relevant inline figure or actual screenshot near the top, not merely link to the visual library. Use compact status/configuration tables and direct navigation. Move long engineering prose and operator procedures into linked REFERENCE.md pages in the same directory; preserve detail and historical evidence. Do not add decorative filler images. The documentation checker enforces an inline local figure in every tracked README.

## Chat-to-repository completion gate

Before concluding each design stage, cross-check the final response against committed specifications and visual index. Record every substantive requirement, decision, state, scope boundary, dependency and evidence claim. Preserve each generated visual in original editable format when accessible; otherwise reconstruct its actual labels, order, layout and meaningful styling, disclose approximation, and keep alternative engineering diagrams separate. Index and link each artifact in the corresponding document. Record external previews or design-tool assets that cannot be exported; never claim they are local. Do not substitute a semantically similar diagram or a screenshot for editable source.

## Current status and remote verification

Use the [authoritative release checklist](architecture/AUTH-READINESS.md) for remaining tasks and the [living handoff](../HANDOFF.md) for progress. Keep current status tables synchronized; historical next-step notes are not active instructions. Avoid duplicating active roadmaps. Do not label historical designs, roadmap cards or commissioning reports as current. Update linked landing pages and current reference summaries; retain dated evidence. Validate all local links, then confirm remote main equals local HEAD and read back the relevant GitHub page before claiming synchronization. A successful local commit alone is not publication.
