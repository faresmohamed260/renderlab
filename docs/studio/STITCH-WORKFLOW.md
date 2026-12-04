# RenderLab D6 — Google Stitch workflow

[Approved D5](DESIGN-SYSTEM.md) · [D4 wireframes](WIREFRAMES.md) · [D3 flows](USER-FLOWS.md) · [Stitch artifacts](../visuals/studio-stitch/README.md)

Owner directive (2026-12-04): use Google Stitch for frontend design, then adapt the approved design into the frontend only after owner approval and D7. Old RenderLab designs must not be used. Old project projects/14776950261586675775 deleted and absence verified in owned project list. Fresh private project [RenderLab - Interference D6](https://stitch.google.com/projects/12211594650434054590), resource projects/12211594650434054590. New design system asset assets/15774105459507312285 created from owner-approved D5; no old screen used.

## Tool access and execution

WANDA has Stitch CLI 0.11.0; standalone CLI status reports unauthenticated. Existing authenticated WANDA MCP bridge B:/homelab/stitch-mcp/Invoke-Stitch.ps1 supports tools/list and tools/call via locally protected credential. Do not export or copy the key into Git. Read live schemas before calls. Supported tools include create/get/update/delete project, list/get screens, generate_screen_from_text, edit_screens, generate_variants, create/list/apply design system, upload_design_md, update_screen, download_file. Screens do not have an individual delete operation in the exposed catalog; owner requested deletion of old RenderLab designs so the old project was deleted, not merely hidden. Fresh private project verified. Canonical URL returned by stitch url project; CLI URL resolver did not authenticate, but MCP get/list confirmed the project.

## Design review gate

1. Use the approved [Stitch brief](../visuals/studio-stitch/DESIGN.md) and same design system asset in generation prompts. Record exact request, screen ID and returned screenshot/HTML. Start with Explore, Studio, Library anchors. Iterate via edit_screens/variants only on fresh candidates; never reuse deleted project.
2. Review actual screenshot and HTML against D5: true black, cyan, ink, original logo slot, layout, visual hierarchy, no fictional features. Text generation schema accepts prompt and design system but no image attachment; reserve existing mark slot and integrate actual owner artwork unchanged in approved implementation. Do not mistake placeholder for logo approval. Insert actual artwork in design previews before review; review each screen explicitly before treating it as approved.
3. After anchors approved, complete all other D4 surfaces and eight app form variations, 13 interaction groups, responsive alternatives and prototype. Static Stitch output is not a proof of spring physics, accessibility or runtime behavior. Preserve actual editable HTML/export and screenshots plus iteration metadata.
4. D7 maps approved screens to reusable components, routes, catalog-driven controls and trusted server contracts. Stitch-generated HTML/CSS is visual source material, not safe production application code. Convert to approved frontend architecture, integrate original assets, real Motion/Sileo candidate and server-authoritative action/history/media APIs. No invented endpoints, secrets, automatic inference or mock state in production. No production frontend changes until owner approval and plan.

D6 is in progress, not complete. No production source, deployment or GPU change.

## Competitor-informed iteration

Mandatory [comparison gate](D6-COMPETITOR-REVIEW.md) for every candidate. Round 1 exported and inspected; round 2 generated, exported and inspected; round 3 exact brand integration and markup refinement rendered and uploaded/read back in Stitch. No old project reused. D6 not complete; owner approval remains required.

**Historical R3 checkpoint:** superseded by R4. Do not use its old screen IDs.

**Historical R4 correction checkpoint (subsequently approved):** Owner approved retaining layouts and requested brand/color-only correction. Actual visible project nodes inspected via list_screens rather than assuming historical IDs. All three visible nodes updated with original brand mark, purple/violet navigation balance, original Explore background, Studio selection and Library semantic colors. [R4 exact exports and verification](../visuals/studio-stitch/README.md#current-visible-stitch-screens--r4-branding-correction). Branding subsequently approved; no implementation.

**Owner-approved R4 baseline:** 2026-12-04, owner approved the three visible R4 screens. Freeze those nodes, not historical R3. Continue D6 in batches: remaining core app workspaces, specialized templates, run/batch/activity/mask/account/entry/error surfaces, state/dialog/responsive variants and prototype. Each new candidate requires visual review. No production implementation until D6/D7 approval.

**Canvas membership:** generation returns new screen resources which may not be visible in list_screens until attached. Read get_project, preserve all existing instances including hidden source assets, append new resource instances with nonoverlapping positions, update_project with screen_instances mask, then get_project and get_screen readback. Verified for [core app batch](../visuals/studio-stitch/remaining-core/README.md); approved anchor files unchanged.

**Current status:** [canonical D6 inventory and next action](CURRENT-STATUS.md). Six visible nodes, three approved and three review candidates; no new implementation.

**Current R5 shared shell:** [Owner-directed correction and exact exports](../visuals/studio-stitch/shell-r5/README.md). All six existing nodes updated; older exports retained as historical evidence. Future screens use R5. Approved R4 layouts remain the baseline with these authorized changes; three core candidates still await review.

**R6 current:** [owner-directed scalable navigation and eight current exports](../visuals/studio-stitch/navigation-r6/README.md). Six existing nodes updated and two open-menu states attached; R5 shell retained, earlier navigation historical. No production changes.
