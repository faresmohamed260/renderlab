# Home — Stitch high-fidelity design (D6)

[Current status](../../CURRENT-STATUS.md) · [Approved wireframe](../../WIREFRAMES.md#approved-explore-draft-2) · [Brand assets](../../../visuals/studio-interference/README.md) · [Previous Explore version](../explore/README.md)

[![Home](home-preview.png)](home.png)

**Status: 🔵 awaiting owner review, not approved.** Revision of the Explore design per owner direction (2026-12-05): rename **Explore → Home**, **transparent header**, **no headline**, use the **original background asset**, **RenderLab mark + typographic wordmark**.

## Screens

| State | Preview | Files |
|---|---|---|
| Default | [preview](home-preview.png) | [render](home.png) · [HTML](home.html) |
| Image menu open (hover) | [![Image menu](home-image-menu-preview.png)](home-image-menu.png) | [render](home-image-menu.png) · [HTML](home-image-menu.html) |
| Apps menu open (hover) | [![Apps menu](home-apps-menu-preview.png)](home-apps-menu.png) | [render](home-apps-menu.png) · [HTML](home-apps-menu.html) |

## Revision 2026-12-05 (owner: upload brand assets, fix empty space, remove Explore)

| Change | Result |
|---|---|
| Brand assets in Stitch | 🟢 The three Stitch screens now carry the real background and mark, embedded in the screen HTML, with matching screenshots. Readback verified: 1 JPEG + 1 PNG embedded per screen, 0 Stitch substitute images |
| Empty space | 🟢 Empty band above the cards cut from about 400 px to 180 px. The background now sits behind the page top and the beams meet at the first cards |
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
| Home | `146ee229318644a1bc01b96ed92893ed` |
| Home, Image menu | `4ea10e1d5bb541d0bedcb8e248113433` |
| Home, Apps menu | `4582892804374bc2bb83bec02095bdfd` |

## Review

| Check | Result |
|---|---|
| Nav says Home, active underline | 🟢 |
| Header transparent over the hero | 🟢 Default state. With a menu open, the header keeps a dark band behind it |
| No large empty area | 🟢 180 px of background before the first cards |
| No headline | 🟢 |
| Original background visible | 🟢 Crossing beams fill the hero, fade to black |
| Mark + typographic wordmark | 🟢 Mark image + "RenderLab" in Inter 600 |
| Status colors, no fake badges or promos | 🟢 Ready green, Experimental lavender |

**Open:** Motion, glass blur, accessibility and smaller screens are not checked.
