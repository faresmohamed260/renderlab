# Home — Stitch high-fidelity design (D6)

[Current status](../../CURRENT-STATUS.md) · [Approved wireframe](../../WIREFRAMES.md#approved-explore-draft-2) · [Brand assets](../../../visuals/studio-interference/README.md) · [Previous Explore version](../explore/README.md)

[![Home](home-preview.png)](home.png)

**Status: 🟢 approved by owner, 2026-12-05** (final: Stitch screens `296e70ae…`, `4ea10e1d…`, `45828928…`; repo commit `b597165`). Media are placeholders to replace with real RenderLab examples before release. Revision of the Explore design per owner direction (2026-12-05): rename **Explore → Home**, **transparent header**, **no headline**, use the **original background asset**, **RenderLab mark + typographic wordmark**.

## Screens

| State | Preview | Files |
|---|---|---|
| Default | [preview](home-preview.png) | [render](home.png) · [HTML](home.html) |
| Image menu open (hover) | [![Image menu](home-image-menu-preview.png)](home-image-menu.png) | [render](home-image-menu.png) · [HTML](home-image-menu.html) |
| Apps menu open (hover) | [![Apps menu](home-apps-menu-preview.png)](home-apps-menu.png) | [render](home-apps-menu.png) · [HTML](home-apps-menu.html) |

## Revision 2026-12-05 (owner: no colored tags on any screen)

Ready, Experimental and the Recent work check badges changed from green/lavender to neutral grey chips (icon + words) in all three screens; uploaded to Stitch with every image embedded and verified (no green or lavender left). Stitch design system rules updated to forbid colored tags. Layout otherwise unchanged from the approved version.

## Revision 2026-12-05 (owner: media tool cards; Stitch must keep the chosen background)

| Change | Result |
|---|---|
| Tool cards | 🟢 Redesigned **by Stitch** (`edit_screens`): every card leads with landscape media (16:9 / 16:10, never square), glass overlays show what each tool does (prompt pill, edit pill, transparency split, before/after slider, x4 chip). Recent work uses 4:3 landscape tiles |
| Media | 🟢 15 Stitch-generated photos saved in [media/](media/). Sneaker replaced with an unbranded mug because the first image showed a real trademark |
| Background and logo kept by Stitch | 🟢 Solved: Stitch keeps brand images when the screen it edits already embeds them as data URIs. Both Stitch edits returned the repo background and mark byte-identical. [tools/stitch_localize.py](../../../../tools/stitch_localize.py) checks this on every export and saves Stitch media locally |
| Menu screens | 🟢 Same cards copied into the two menu-open screens; menu tiles now show the matching photos (local edit, uploaded) |
| Stitch canvas | 🟢 Design system + 3 Home screens only. All three screens embed every image (no expiring Stitch links) |

**Disclosure:** the photos are illustrative design media made by Stitch, not RenderLab outputs. The approved D5 rule says "no fabricated output images"; the owner asked for media on 2026-12-05, so treat them as placeholders that must be replaced by real RenderLab examples before release.

Default screen is now Stitch screen `296e70ae18d741399da5fd3ff43fa7c6` (replaces `146ee229…`). Raw Stitch export: [home.stitch-raw.html](home.stitch-raw.html) (brand data URIs shortened to asset paths; media still remote Stitch links).

## Revision 2026-12-05 (owner: upload brand assets, fix empty space, remove Explore)

| Change | Result |
|---|---|
| Brand assets in Stitch | 🟢 The three Stitch screens now carry the real background and mark, embedded in the screen HTML, with matching screenshots. Readback verified: 1 JPEG + 1 PNG embedded per screen, 0 Stitch substitute images |
| Empty space | 🟢 Cards start directly under the header (88 px from the top: 64 px header + 24 px gap). The background stays behind the page top and shows around the first cards. Owner follow-up: first cut (180 px band) still left a gap |
| Old Explore designs | 🟢 All six Explore screens removed from the Stitch canvas; project renamed "RenderLab — Home (D6)". Repo copies kept as history in [explore/](../explore/README.md) |

Renders are now 1280 px wide, matching the Stitch frame. The upload was made through `update_screen` (HTML + screenshot), not by Stitch generation.

## How the first v3 files were made (disclosure)

| Step | What |
|---|---|
| 1 | Stitch edited the three v2 Explore screens into v3 Home screens. Raw exports kept: `*.stitch-raw.html`, [Stitch screenshot](home.stitch-raw.png) |
| 2 | Stitch ignored the requested asset paths and inserted its own generated images for the logo and hero. Those are **not** the brand |
| 3 | Local fix: in `home*.html` the two image `src` values point to [assets/background.jpg](assets/background.jpg) and [assets/mark.png](assets/mark.png); page title "Explore" → "Home"; Apps panel footer "Same tools as on Explore" → "Home". Nothing else changed |
| 4 | Web copies made from the originals in [studio-interference/assets](../../../visuals/studio-interference/assets/): background 6400×3600 → 2560×1440 JPEG, mark 1254 → 256 px PNG. Pixels not edited |
| 5 | Renders: headless Chrome, 1440 × 1660 viewport. Needs network for Tailwind and fonts CDNs |

## Stitch identity

Owner confirmed 2026-12-05: the three Home screens are visible on the Stitch canvas (right of the Explore screens), showing Stitch's substitute sky image, not the brand background.

| Screen | ID (project `11302625025765802401`) |
|---|---|
| Home | `296e70ae18d741399da5fd3ff43fa7c6` (earlier `146ee229318644a1bc01b96ed92893ed`, removed from canvas) |
| Home, Image menu | `4ea10e1d5bb541d0bedcb8e248113433` |
| Home, Apps menu | `4582892804374bc2bb83bec02095bdfd` |

## Review

| Check | Result |
|---|---|
| Nav says Home, active underline | 🟢 |
| Header transparent over the hero | 🟢 Default state. With a menu open, the header keeps a dark band behind it |
| No large empty area | 🟢 Cards start right under the header |
| No headline | 🟢 |
| Original background visible | 🟢 Crossing beams fill the hero, fade to black |
| Mark + typographic wordmark | 🟢 Mark image + "RenderLab" in Inter 600 |
| Status colors, no fake badges or promos | 🟢 Ready green, Experimental lavender |

**Open:** Motion, glass blur, accessibility and smaller screens are not checked.
