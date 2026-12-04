# RenderLab Studio — design system (D5)

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [D1](MVP-PRODUCT-DEFINITION.md) · [D2](INFORMATION-ARCHITECTURE.md) · [D3](USER-FLOWS.md) · [D4 wireframes](WIREFRAMES.md)

**Status:** D5 revised proposal, 2026-12-04. The owner explicitly rejected Quiet Precision; its blue/gray palette and generic productivity styling must not be reused. The original is preserved at [690851f](https://github.com/faresmohamed260/renderlab/tree/690851fe1065be6109ef5352984fcfa38a158ba9). Active candidate **Filmstock** is research-led, pending owner visual approval before D6. D1–D4 product scope and safety contracts remain unchanged. No UI implementation, runtime, package installation or deployment.

## 1. Visual direction — Filmstock

[Visual research and source decisions](D5-VISUAL-RESEARCH.md). Filmstock draws on OpenArt's grouped generation inspector and media-rich results, Higgsfield's cinematic workspace, Krea's canvas emphasis, Spectrum's creative control system and editorial photography templates from Framer. These are public screenshot/documentation observations, not authenticated audits or exact extracted competitor tokens. Do not copy their brand assets, colors, unsupported capabilities or marketing pages.

**Darkroom:** warm ink, tobacco-toned surfaces and bright ember-orange primary actions. **Paper:** warm ivory, uncoated-paper surfaces and burnt-orange actions. Both use an independently neutral dark media stage so artwork is not color-graded by the chrome. Inter for operational controls; editorial Georgia display type for Explore only. Use distinctive editorial image compositions, edge-to-edge thumbnail imagery with captions below, small section indexing labels, selected navigation with ember indicator, tightly grouped inspector fields and a generous viewer. No generic blue SaaS chrome, ornamental gradients/glow, marketing banners, nested cards, gratuitous shadows or fabricated stats.

### Contextual visual specimens — not D6 final screens

![Filmstock Explore dark](../visuals/studio-design-system/ds09-explore-dark.svg)

[Explore — paper appearance](../visuals/studio-design-system/ds09-explore-light.svg)

![Filmstock Studio dark](../visuals/studio-design-system/ds10-studio-dark.svg)

[Studio — paper appearance](../visuals/studio-design-system/ds10-studio-light.svg)

These four full-size editable SVG compositions test the system in context. Explore tests editorial heading scale, a panoramic reference image, four image-led core cards and compact specialized tool entries. The optional editorial cover is a design-only presentation of approved sample media, not a new feature or claimed output; omit it if approved imagery is unavailable. Studio preserves the D4 184px rail, grouped inspector, explicit Generate and larger neutral stage, with sample draft and no active job. No real generation shown. All photos are public-domain reference media and vector motifs are original; see [asset manifest](../visuals/studio-design-system/ASSETS.md). Actual product examples require visual qualification. The temporary brand mark is a geometric specimen, not a selected logo.

Dark and paper are equally intentional; system theme remains the proposed default, preference persistence P1. No separate product layout by theme. Neutral stage remains dark in both. Use opaque toolbar/label surfaces for contrast and preserve source pixels/aspect. D6 will refine all screens only after the owner accepts a direction.

[Token reference v0.2.0](design-system/tokens.json) · [Contrast validator](design-system/validate_tokens.py) · [Evidence](design-system/contrast-results.json) · [Editable reference boards](../visuals/studio-design-system/README.md). Reference JSON is not runtime config. React Aria is a first candidate for unstyled accessible components; Base UI alternative; Motion candidate for transitions, all to be evaluated D7. No dependency chosen.

## 2. Color and themes

![Light and dark palette](../visuals/studio-design-system/ds01-palette.svg)

| Role | Paper / light | Darkroom / dark |
|---|---|---|
| Canvas | #F3EEE6 | #151210 |
| Surface | #FFF9F0 | #211C19 |
| Inset | #EAE2D6 | #2B2420 |
| Hover | #E1D7C9 | #342C26 |
| Text | #211A16 | #F5ECE0 |
| Secondary | #51443B | #CDBFB0 |
| Muted | #665549 | #B4A494 |
| Decorative border | #D7CBBC | #473C34 |
| Control boundary | #756457 | #948373 |
| Accent | #A53512 | #FF8555 |
| On accent | #FFFFFF | #21150F |
| Selected background | #F4D8C7 | #452B20 |
| Focus ring | #A53512 | #FFB293 |
| Success | #205B3B | #A0D8AB |
| Warning | #77500B | #F0CD83 |
| Danger | #A02525 | #FFAAA0 |
| Info | #305879 | #AFCFE7 |
| Neutral media stage | #181615 | #100F0E |
| Stage text | #F5ECE0 | #F5ECE0 |

Full tokens include hover/pressed accent, onSelected, status tints, media canvas, checkerboard and scrim. Decorative border is for separators only; use controlBorder for boundaries required to identify a control. Accent for primary action, active selection, links and focus; not arbitrary colored surfaces. One primary action per task surface, not multiple competing ember buttons. Neutral secondary, text-only tertiary, explicit danger text/tint for destructive confirmation. Semantic statuses use icon + label + tint, never color alone. Avoid lowering opacity for important text. Disabled controls show clear reason when needed and remain distinguishable.

Contrast check uses relative luminance WCAG formula: 4.5:1 normal text, 3:1 essential boundary/focus against intended opaque surfaces. 84/84 tested pairs passed (76 original roles plus 8 stage pairs); minimum normal text ratio 4.987:1, minimum non-text 3.75:1. This checks token pairs only, not an accessibility audit; actual compositing, media overlays, browser zoom, focus visibility, keyboard/screen reader, disabled states and high-fidelity screens require D6/D7 testing. Do not place text directly on arbitrary image pixels; use opaque surface or verified scrim contrast. No color-only signals. WCAG 2.2 AA is a target, not certification.

## 3. Typography

![Typography, spacing and layout foundations](../visuals/studio-design-system/ds02-foundations.svg)

Inter for operational controls and body text; Georgia for editorial discovery headings only, with system serif fallback. Existing installed Inter and Georgia used in static boards; no font files bundled or installed. D7 to verify licensing and distribution of any chosen web font. Use generous editorial scale on Explore, compact clear typography in Studio and Library. Monospace only technical identifiers if needed; no raw secret/internal graph IDs in consumer UI. Tabular numbers for counts, sizes, durations and numeric controls. Avoid all-caps except tiny technical labels in design docs; sentence case in UI.

| Role | Size / line height (px reference) | Weight |
|---|---|---|
| Editorial display (Explore only) | 48 / 52 | 400 serif |
| Page heading | 32 / 40 | 600 |
| Section heading | 22 / 30 | 600 |
| Card heading | 16 / 24 | 600 |
| Body | 14 / 22 | 400 |
| Larger body / touch inputs | 16 / 24 | 400 |
| Label | 13 / 20 | 500 |
| Button | 14 / 20 | 600 |
| Caption | 12 / 18 | 400 |

Use relative units in implementation so browser text scaling works; do not use fixed-height containers to clip wrapped labels. 12px is the minimum supporting caption reference, not body or form text. Allow longer localization labels and text zoom; English initial copy only, localization not expanded in MVP.

## 4. Spacing, shape and responsive layout

4px base scale: 0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64. Group labels/controls with 8px, internal control/card padding 12–16px, between form groups 16–24px, page sections 24–32px. Avoid every container becoming a card; use alignment and whitespace. Radii: 4 small, 10 controls, 14 cards, 18 dialog, full pill only for status/segmented indicator. Stroke 1px; focus outline 2px + 2px offset. Standard desktop controls 40px high, compact 32px for secondary dense desktop controls; touch targets at least 44x44px in compact navigation/small-screen layouts; enlarge hit area for small icons without overlapping. Icons 20px normal/16px small, consistent stroke and accessible names; provider/package selection D7.

| Viewport | Proposed behavior |
|---|---|
| 320–767px | Compact labeled bottom primary navigation and utility menu; stacked task form, Generate and status/result. 16px outer padding; 44px touch targets. |
| 768–1023px | Labeled rail (184px reference), stacked workspace if split would crowd; grid adapts to content. |
| 1024–1279px | Labeled rail, split workspace where minimum widths fit; 300px input minimum, 16px gap, 24px padding. |
| 1280px and above | 336px preferred form width (max 400px); flexible larger media region; inspector and Activity utility. |

Gallery min card reference 240px; use available space and collapse columns, never force horizontal scroll; media viewer scales contain by default, zoom/pan only on explicit action. Dialog max 480px reference, smaller viewports use viewport-safe margins or focused full-height subview. Activity drawer reference 360px, may be full-width on small screens. No pixel-fixed media ratio for user images; Explore example thumbnails may use consistent crop with clear purpose, result viewer preserves original aspect. Breakpoints are proposed references, require real content/zoom testing. On narrow/zoomed layout prefer stacking over squeezing. Generate accessible without covering form content. No hover-only essentials, no obscured focus or horizontal page scroll at 320px reference.

## 5. Reusable component inventory

![Core component specimens, light theme](../visuals/studio-design-system/ds03-components-light.svg)

![Core component specimens, dark theme](../visuals/studio-design-system/ds04-components-dark.svg)

![Supporting component patterns](../visuals/studio-design-system/ds08-supporting-components.svg)

These are design contracts, not implemented components or selected third-party libraries. The same primitives and state semantics serve all eight apps. Variants are semantic, not one-off CSS. Keep app routing and validation in the existing trusted contract; no generic UI control gains authority to admit or replay a job.

| ID | Component / variants | Required behavior / D4 coverage |
|---|---|---|
| C01 | App shell / rail / compact nav | Explore, Studio, Library; selected label and indicator; brand, Activity and account utilities; W01–W08, W15–W16 |
| C02 | Button: primary, secondary, tertiary, destructive, icon | Default/hover/pressed/focus/disabled/busy; explicit action only, busy prevents duplicate submit; W02/W04/W14 |
| C03 | Text input / textarea | Label, optional/required, hint, invalid, disabled, focus; preserve draft and associate error text; W02/W10 |
| C04 | Select / segmented control | Catalog options, selected/focus/disabled, keyboard selection; no invented options; W02/W10/W11 |
| C05 | Numeric field / slider | Show exact numeric value, bounds and units; keyboard and direct entry where supported; canonical validation; W10 |
| C06 | Checkbox / toggle | Accessible label and checked/unchecked/disabled; toggles only when setting is genuinely binary; W08/W10 |
| C07 | Disclosure / advanced section | Collapsed/expanded, accessible heading and state; no hidden required controls; W02 |
| C08 | File upload / reference tile | Empty, drag-target, validating, accepted, error; browse/remove/reorder/replace; ordered references, preserve original; W02/W07 |
| C09 | App card | Name, concise purpose, input/eligibility, approved thumbnail or placeholder; clickable only when eligible; W01 |
| C10 | Gallery card / batch group | Verified thumbnail, app/legacy label, date, count/status; selected child remains distinct; W03/W05 |
| C11 | Media viewer / toolbar | Fit, explicit zoom, pan, checkerboard, keyboard-friendly controls; preserve aspect, provisional vs verified distinction; W02/W04/W05/W17 |
| C12 | Result strip / child selector | Actual child states, selected indicator, verified outputs only as downloads; skipped item no fabricated media; W02/W05 |
| C13 | Metadata inspector | Original inputs, available settings, implementation/variant and archive state; no private paths; W04/W05 |
| C14 | Status label / badge | Semantic status + text/icon, not color-only; map authoritative state; W06/W12/W13 |
| C15 | Inline validation / callout | Field or region error, warning/info/success where appropriate, readable reason and safe action; W09/W12 |
| C16 | Progress indicator / skeleton | Indeterminate when no real progress; determinate only measured progress; static fallback, no invented timing; W06/W12 |
| C17 | Activity panel / action item | Global utility with owned original action, status, eligible cancel/recover; W06/W15 |
| C18 | Dialog / confirmation | Explicit destructive/cancel scope, safe initial focus, Escape where safe, return focus, no implicit submit; W14 |
| C19 | Menu / popover | Account/app switch/compatible reuse chooser; keyboard, focus restoration, outside click does not execute; W02/W08/W14 |
| C20 | Toast / feedback | Nonessential confirmation for completed action, not sole error/status channel; dismiss; no noisy polling announcements |
| C21 | Empty / loading / unavailable region | Guidance and read retry, neutral access denied, no foreign existence disclosure; W09/W12/W13 |
| C22 | Mask editor controls | Paint/erase/undo/reset, brush value, apply/cancel; preserve original and previous mask; W07/W16 |
| C23 | Filter/search toolbar | P1 only, app/date/query where supported, clear filters; no promised search API; W03 |
| C24 | Comparison viewer | P1 paired original/verified result, select reference, zoom/fit, close; no inference or accuracy claim; W17 |
| C25 | Account / appearance | P0 session/sign-out; P1 system/light/dark if persisted, safe reauth, no private cache leak; W08/W16 |

Component placement remains D4; the component boards show reusable specimens, not D6 screen designs. States apply across light/dark, mouse, keyboard and touch. Interactive controls provide visible focus; disabled is not a substitute for explaining blocked actions. Required fields label explicitly; errors associate with controls, not just placeholder or color. Use standard HTML semantics in future implementation: button/link distinction, label associations, fieldset/legend, accessible name for icon-only control, radio/selection semantics, appropriate dialog focus trap and restoration. No nested interactive cards with conflicting actions. Provide an accessible non-drag alternative for upload order and sliders; mask editing must have keyboard-operable controls, with canvas interaction accessibility to be qualified in D7. Screen-reader status updates use polite live regions for meaningful transitions, urgent errors only when justified. Do not announce every progress poll.

## 6. State system and safety

![Status and interaction state specimens](../visuals/studio-design-system/ds05-status.svg)

| D3 group | Treatment / action |
|---|---|
| Empty draft | Neutral guidance, Generate unavailable until eligible |
| Ready draft | Inputs and explicit Generate |
| Invalid / stale catalog | Danger inline error or warning refresh; preserve draft; no resubmit |
| Submitting / reserved | Info, busy, original action; prevent duplicate |
| Preparing / queued / running | Info, actual known phase; indeterminate or measured progress only |
| Cancel requested | Warning, pending confirmation, check status |
| Archive pending | Warning, provisional output not verified; eligible Recover |
| Verified success | Success, verified result and download |
| Partial batch | Warning, verified subset + actual child labels |
| Failed / canceled / skipped | Failure danger, canceled/skipped neutral with explicit label; no invented output |
| Unknown / reserved-only / lost / recoverable | Warning, original identity, safe check/recover only; no replay/force deletion |
| Deleting / deleted | Pending/confirmed distinct; only remove after confirmation |
| Session expired / access denied | Neutral private-data-cleared surface, sign-in or safe return |

Success means evidence, not an optimistic animation. Recovery never starts a new render; P1 Recreate and Use In restore an editable draft only. Keep confirmed previous result separate from current provisional preview. No fake status percentages or disabled download styled as enabled. Never make toast the only place to learn that a job failed or an archive is pending. These labels are presentation mappings, not new backend enums.

## 7. Motion and interaction timing

![Motion reference storyboard](../visuals/studio-design-system/ds06-motion.svg)

| Token | Duration | Use |
|---|---:|---|
| instant | 0 ms | Authoritative state, errors, reduced motion |
| press | 90 ms | Button press feedback, optional 2px displacement |
| control | 180 ms | Hover/selection, disclosure opacity |
| panel | 260 ms | Drawer/rail, maximum 16px entrance reference |
| dialog | 240 ms | Dialog opacity and maximum 8px entrance reference |
| mediaReveal | 320 ms | Once verified media is available, optional 8px/opacity entrance; never simulate progress |

Standard ease cubic-bezier(0.16,1,0.3,1); exit ease cubic-bezier(0.4,0,1,1). Prefer opacity and small transforms over layout animation; no page-wide slide, bouncing, parallax, excessive blur or decorative loops. State is updated immediately; animation never blocks cancellation, download, focus or navigation. Mask brush responds directly, no delayed smoothing of correctness-critical edits. Viewer zoom/pan follows direct user control. No animated fabricated progress or simulation of inference. Loading indicator may animate only while genuinely busy; provide stable text and avoid rapid flashing.

Respect prefers-reduced-motion: remove spatial motion, decorative loops and shimmer; immediate transitions, static status text; direct viewer/mask manipulation remains functional. No forced autoplay. Motion storyboard shows schematic positions only, not literal displacement measurements or a runtime animation. Future D7 may select Motion/React Spring or simpler CSS based on actual requirements; no dependency selection or installation now.

## 8. Responsive and accessibility verification plan

![Responsive layout rules](../visuals/studio-design-system/ds07-responsive.svg)

Review every D6 screen in light and dark, desktop 1440/1280/1024, intermediate 768 and small 390/320 references; include 200% text scaling and reflow checks, keyboard-only paths, focus visible and not obscured, dialog focus return, labels, error association and status announcements, reduced motion, media transparency and contrast. Long text, multiple references and batches must not clip. Touch hit targets, no hover-only essentials. Do not imply WCAG conformance or implementation quality from static artifacts. Verify actual app/catalog values, all D3 states and owner-scoped safe actions when implemented. Use neutral placeholders until real approved examples are available.

## 9. Handoff and next stage

D5 v0.2 choices are proposed for owner review: Filmstock editorial discovery, darkroom/paper palettes, ember action signature, neutral stage, Inter and Georgia, 25 retained component contracts, compact inspector, responsive references and controlled motion. Exact branding, icon/component library, framework, persistence, access/session adapter, actual accessibility and high-fidelity layout acceptance remain open. No UI, runtime, deployment, GPU or regression qualification performed.

**Next: owner visual approval of revised D5, then D6 — High-fidelity designs:** style every D4 surface with these tokens and component contracts, including eight app variations and interaction states, desktop/small-screen and theme variants. Resolve any design conflicts and review before D7 frontend implementation plan. No studio implementation authorized.

5 of 7 planning stages drafted (71%, rounded); D5 revision awaiting owner approval, not implementation progress. Historical D1–D4 snapshots remain intact. Original editable boards, static generator, token JSON, contrast evidence and roadmap are indexed in the artifact register. Validation and Git evidence recorded in living handoff.

[![D5 planning roadmap](../visuals/studio-planning-roadmap-d5-r2.svg)](../visuals/studio-planning-roadmap-d5-r2.svg)

## Verification — revised D5

84/84 defined contrast pairs passed; 4.987:1 minimum normal text, 3.75:1 minimum essential non-text. Eight regenerated editable reference boards plus four contextual compositions; 12 total. XML and element/text bounds checked. Final 12/12 boards rasterized with existing Sharp and all three contact sheets visually inspected; a text-encoding defect was corrected and the boards regenerated and inspected again. Prior D5 execution evidence is retained at the rejected commit rather than treated as the current design. No interactive browser, full accessibility, UX, D6, inference or deployment qualification. The design system is a proposal, not owner-approved. Public reference access and media-fetch limitations are explicitly documented in the research record.
