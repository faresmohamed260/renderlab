# RenderLab Studio — low-fidelity wireframes (D4)

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [D1](MVP-PRODUCT-DEFINITION.md) · [D2](INFORMATION-ARCHITECTURE.md) · [D3](USER-FLOWS.md) · [Artifact register](CHAT-ARTIFACT-REGISTER.md)

**Status:** D4 completed as proposed layout baseline, 2026-12-04. Source baseline bba3222. At the D4 checkpoint, no final visual styling or owner approval. D5 and R4 anchor layouts were subsequently approved. No UI implementation, runtime, deployment, model expansion or GPU jobs. The actual editable SVG boards, not an approximation of these layouts, are the D4 design artifacts. All media and history examples are explicitly illustrative placeholders. No generated product imagery or claims of aesthetic quality.

**Current:** [D1–D6 status](CURRENT-STATUS.md) — D5 approved, D6 in progress, R4 anchors approved; three new core drafts await review. Earlier stage-specific decisions and metrics below are historical unless explicitly current.

## 1. Layout decisions

Desktop: a persistent compact labeled left rail with Explore and Library above Image/Apps creative flyouts; Activity and Account utilities in the shell; Settings and sign out accessible through account navigation (rail shortcuts in boards are provisional). App-specific controls live in a left form region; media/result and action status occupy the larger adjacent region. Generate remains reachable near the form's lower edge. Library presents grouped batches and individual verified work; detail uses a viewer with adjacent metadata/action inspector. Activity panel is a utility overlay; the action detail is an independently accessible surface for recovery and status. No new primary destination. Explore after sign in; Studio entry resolves last eligible app or Create Image, without submission.

Smaller web screens: compact labeled navigation, menu for utilities, vertically stacked form then result and metadata, focused mask editor, reachable batch selector. Proposed small-screen boards illustrate compact bottom primary navigation plus menu; exact pattern, sizes, breakpoints and component treatment are D5/D6 decisions. Do not add competing navigation if the selected design can expose the same destinations in one accessible control. Desktop frames are illustrative 1280-class layouts, mobile panels illustrative 320-class proportions. Neither is an implementation pixel requirement.

Grayscale strokes, rectangles, media placeholders, readable labels and temporary typography show grouping, relative priority and placement only. No selected brand, theme, color palette, fonts, icon library, animations, component library, imagery or exact dimensions. D5 selects system foundations; D6 produces approved high-fidelity screens. Old Stitch designs were deleted; do not use them. Current R4 anchors are approved.

## 2. Actual editable wireframes

All boards live in [studio-wireframes](../visuals/studio-wireframes/README.md). Individual SVGs are independently editable; [generator](../visuals/studio-wireframes/generate.py) is a reproducible static-document source (not app code). Open a board for full-size text.

| Board | Surface and mapped flows | Layout intent |
|---|---|---|
| [W01 Explore](../visuals/studio-wireframes/w01-explore.svg) | N2 / F02 | Core tools first, grouped by intent; specialized tools after; optional recent work P1 |
| [W02 Studio](../visuals/studio-wireframes/w02-studio.svg) | N3/N4 / F03–F09 | Contextual app title and controls, Generate, media/result, activity and conditional batch strip |
| [W03 Library](../visuals/studio-wireframes/w03-library.svg) | N6 / F14/F20 | Verified media, parent groups, honest legacy labels; P1 search/filter |
| [W04 Run detail](../visuals/studio-wireframes/w04-run-detail.svg) | N7 / F15–F19 | Viewer, originals/settings, verified download, guarded deletion and contextual reuse |
| [W05 Batch detail](../visuals/studio-wireframes/w05-batch-detail.svg) | N8 / F09/F15–F19 | Parent state, child selection/status, shared originals, verified output and parent-only deletion |
| [W06 Activity](../visuals/studio-wireframes/w06-activity.svg) | N9/N10 / F10–F13 | Global panel and action detail; original identity and eligible recovery; no replacement run |
| [W07 Mask](../visuals/studio-wireframes/w07-mask-editor.svg) | N5 / F06 | Focused original and mask editor; paint, erase, undo/reset, apply/cancel |
| [W08 Entry/settings](../visuals/studio-wireframes/w08-entry-settings.svg) | N0/N1/N11 / F01/F21 | Session gate, sign in and account preferences; provider unspecified |
| [W09 Contextual errors](../visuals/studio-wireframes/w09-contextual-errors.svg) | N12 / F01/F02/F11/F14 | Catalog/app unavailable, neutral access-denied/not found and expired session |
| [W10 Base app forms](../visuals/studio-wireframes/w10-base-app-forms.svg) | N4 / F04/F05/F07 | Four canonical app control arrangements |
| [W11 Template forms](../visuals/studio-wireframes/w11-template-app-forms.svg) | N4 / F07 | Four specialized control arrangements; quality/batch release gate |
| [W12 State board A](../visuals/studio-wireframes/w12-states-a.svg) | F04–F12 | First seven D3 state groups |
| [W13 State board B](../visuals/studio-wireframes/w13-states-b.svg) | F09–F16/F21 | Remaining six D3 state groups |
| [W14 Dialogs](../visuals/studio-wireframes/w14-contextual-dialogs.svg) | F03/F10/F16–F19 | Cancel/delete/switch confirmations, P1 use/recreate/compare |
| [W15 Small primary](../visuals/studio-wireframes/w15-small-primary.svg) | N2/N4/N6/N9 | Explore, Studio, Library, Activity stacked alternatives |
| [W16 Small details](../visuals/studio-wireframes/w16-small-details.svg) | N1/N5/N7/N8/N11/N12 | Result detail, batch detail, mask, settings/sign-in/unavailable |
| [W17 Compare](../visuals/studio-wireframes/w17-compare.svg) | F19 P1 | Paired original and verified result view |

### Explore

![Explore wireframe](../visuals/studio-wireframes/w01-explore.svg)

### Shared Studio

![Studio wireframe](../visuals/studio-wireframes/w02-studio.svg)

### Library and detail

![Library wireframe](../visuals/studio-wireframes/w03-library.svg)

[Run detail](../visuals/studio-wireframes/w04-run-detail.svg) · [Batch detail](../visuals/studio-wireframes/w05-batch-detail.svg)

### Activity and mask

![Activity wireframe](../visuals/studio-wireframes/w06-activity.svg)

[Mask editor](../visuals/studio-wireframes/w07-mask-editor.svg)

### App form variations

![Base apps](../visuals/studio-wireframes/w10-base-app-forms.svg)

![Template apps](../visuals/studio-wireframes/w11-template-app-forms.svg)

App forms render from existing catalog; no invented model/variant/parameter choices. Conditional inspiration, mask, advanced fields and batch eligibility follow canonical rules. Template batch count appears only after release qualification. For Faithful Upscale, creativity zero is fixed info, not an advanced editable field. Model selection is read-only where only one implementation exists. P1 controls are labeled optional, not part of the release gate.

### Smaller-screen alternatives

![Small primary screens](../visuals/studio-wireframes/w15-small-primary.svg)

![Small detail screens](../visuals/studio-wireframes/w16-small-details.svg)

## 3. Interaction state coverage

[W12](../visuals/studio-wireframes/w12-states-a.svg) and [W13](../visuals/studio-wireframes/w13-states-b.svg) depict each of the 13 state groups from D3. These are state-region wireframes, not separate page routes. The actual status determines available actions. Use neutral unavailable and loading placeholders for read failures, indeterminate progress without a reliable percentage, and distinguish provisional render previews from verified archived media. Only verified output can be downloaded. Partial batch preserves verified children and does not invent skipped/failed output. Requesting cancellation does not mean cancellation confirmed. Same-action recovery does not launch inference. Unresolved or lost evidence stays guarded; never replay or force delete. W09 adds neutral catalog/access/session surfaces; W14 shows confirmation and reuse overlays. All text labels remain readable without color.

| D3 state | Board | Main placement |
|---|---|---|
| Empty draft / ready draft | W12 | Studio input and viewer |
| Invalid / stale catalog | W12 | Studio inline errors and refresh |
| Submitting / reserved | W12 | Studio and Activity |
| Preparing / queued / running | W12 | Studio status and Activity |
| Cancel requested | W12/W14 | Activity and confirmation |
| Archive pending | W12/W06 | Original action, no download |
| Verified success | W13/W04 | Result viewer and detail |
| Partial batch | W13/W05 | Parent and child selection |
| Failed / canceled / skipped | W13 | Status and safe return |
| Unknown / reserved-only / lost / recoverable | W13/W06 | Same action and evidence |
| Deleting / deleted | W13/W14 | Detail and confirmation |
| Session expired / access denied | W13/W09 | Clear private data, safe reauthentication |

All 15 D1 feature priorities and 13 D2 surfaces covered by boards and D3 flows. The 21 flows are not new tests; they are preserved and referenced in the board table. These wireframes do not implement a live experience. Loading/read-error feedback uses same region as corresponding content; no new navigation. Focus order follows content hierarchy, modal focus restored, labels independent of color, no hover-only essential controls. Final accessible motion/keyboard behavior and responsive details in D5–D7.

## 4. Handoff, limitations, and next stage

D4 was a proposed layout baseline; the three R4 anchor layouts are subsequently owner-approved. Desktop anchor rail/utility placement and proportions are approved in R4. Mobile navigation, advanced disclosure, auth mechanism and release-eligible templates remain open. Existing trusted web/session adapter, durable action discovery, progress/cancel correlation, private media transfer, template reconstruction and batch quality dependencies unchanged. No claim of browser interaction qualification, rendering performance or release readiness.

**Historical D4 next step — D5 design system (completed and approved):** define typography, color/theme tokens, spacing, shape, media and interaction components, focus/status semantics, motion/reduced motion and responsive rules against these boards. Do not implement the studio until D6 design review and D7 implementation plan/owner instruction.

Historical D4 checkpoint was 4/7 planning stages (57%, rounded), not implementation progress. Historical D1–D3 checkpoint visuals remain unchanged. Documentation and Git evidence recorded in living handoff.

[![D4 planning roadmap](../visuals/studio-planning-roadmap-d4.svg)](../visuals/studio-planning-roadmap-d4.svg)

## Validation

All 17 actual boards regenerated, XML parsed, rectangle bounds and text bounds checked with font metrics. All 17 SVGs rasterized with existing Sharp, and three contact sheets visually inspected. An initial optional headless Edge preview failed to produce a screenshot; Sharp rasterization provided the visual review instead. No browser interaction or accessibility audit performed. The static boards are complete for low-fidelity planning, not interactive prototypes. No new packages or services installed.



**Owner constraint (D5 revision 3):** true black/dark only; no theme switch, light/system appearance or replacement logo. Honor reduced motion and transparency. This supersedes earlier appearance variants; functional scope unchanged.

**R6 navigation override:** D4 structural boards are historical for rail/app-switcher geometry. [Current R6 Stitch designs](../visuals/studio-stitch/navigation-r6/README.md) remove Studio destination and in-form app selector. Library stays independent. Remaining responsive and interaction designs must use the new navigation.
