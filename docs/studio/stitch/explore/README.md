# Explore — Stitch high-fidelity design (D6)

[Current status](../../CURRENT-STATUS.md) · [Approved wireframe](../../WIREFRAMES.md#approved-explore-draft-2) · [Design system](../../DESIGN-SYSTEM.md) · [Stitch workflow](../../STITCH-WORKFLOW.md)

[![Explore in Stitch](explore-preview.png)](explore.png)

**Status: ⚪ superseded by [Home](../home/README.md) (owner revision 2026-12-05).** Kept for history. Generated 2026-12-05 from the approved [Explore wireframe draft 2](../../wireframes/explore-draft-2.svg) and Interference v0.3 tokens. Owner decision (2026-12-05): finish each screen in Stitch right after its wireframe is approved, instead of waiting for the whole wireframe set.

## Screens

| State | Preview | Exact export |
|---|---|---|
| Default page | [preview](explore-preview.png) | [PNG](explore.png) · [HTML](explore.html) |
| Image menu open (hover) | [![Image menu](explore-image-menu-preview.png)](explore-image-menu.png) | [PNG](explore-image-menu.png) · [HTML](explore-image-menu.html) |
| Apps menu open (hover) | [![Apps menu](explore-apps-menu-preview.png)](explore-apps-menu.png) | [PNG](explore-apps-menu.png) · [HTML](explore-apps-menu.html) |

## Stitch identity

| Item | ID |
|---|---|
| Project (private) | `projects/11302625025765802401` "RenderLab — Explore (D6)" |
| Design system | `assets/15047968896284330392` "Interference v0.3" |
| Default page, v2 (current) | screen `e3c21fcc66db41f682f0dea8e74be75d` |
| Image menu, v2 (current) | screen `35f9985a32384cad951a3e59c5fb4706` |
| Apps menu, v2 (current) | screen `ec0766344b96411f80ca1e8a0b1ad810` |
| Default page, v1 (superseded) | screen `74866959c1e44fe390675ffd8d4b87f3` · [PNG](explore-v1.png) |

## Iterations

| Version | Change | Why |
|---|---|---|
| v1 | Generated from wireframe | Layout matched; "Ready" and "Verified" were cyan, "Experimental" saturated violet |
| v1 edit | Inline-style color fix | Stitch reported success but the stored HTML did not change; discarded |
| v2 | Regenerated with token classes | Ready/Verified green `#77E29B` on `#142A1C`, Experimental lavender `#C5A6FF` on `#252039`, Explore nav text white |

## Review against the wireframe and rules

| Check | Result |
|---|---|
| Layout: top bar, Create / Edit / Enhance / Specialized / Recent work | 🟢 Matches wireframe |
| Hover panels: Image (2 cards, Features, Models), Apps (4 cards) | 🟢 Matches; page dims behind |
| No Video/Audio tabs, promos, pricing, New/Top badges | 🟢 None in HTML |
| Status colors with text and icon | 🟢 v2 |
| Placeholders, no fabricated outputs | 🟢 Icon placeholders only |

## Known gaps (not fixed)

- **Brand assets:** the logo is a gradient circle and the header uses a CSS purple pattern. The approved Interference mark and background can't be uploaded through these Stitch tools, so both are placeholders.
- **Specialized tools:** "Experimental" is my reading of A6 (functional, not aesthetic, qualification). You decide the real release state.
- **Canvas listing:** `list_screens` still lists only the v1 screen. The v2 screens read back correctly by ID with `get_screen`, and their files downloaded.
- **Not covered:** static exports only, no motion, glass blur, accessibility or responsive check. HTML loads Tailwind and fonts from CDNs.
