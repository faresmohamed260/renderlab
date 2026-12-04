# RenderLab Studio — design system (D5)

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [D1](MVP-PRODUCT-DEFINITION.md) · [D2](INFORMATION-ARCHITECTURE.md) · [D3](USER-FLOWS.md) · [D4 wireframes](WIREFRAMES.md)

**Status:** D5 complete as a proposed design-system baseline, 2026-12-04. Source baseline 90b222d. Working direction **Quiet Precision**: premium, restrained, image-first creative studio. No final owner approval or high-fidelity screen designs yet. D6 uses this system to style the D4 layouts. D1–D4 scope and safety rules remain unchanged. No application UI code, production CSS, package installation, backend, deployment or GPU changes.

## 1. Visual direction

Neutral graphite and off-white surfaces, one restrained blue interactive accent, generous but controlled spacing, crisp typography, subtle boundaries, minimal elevation. Images take precedence over interface decoration. Avoid ornamental gradients, glassmorphism, heavy shadows, multicolored navigation, dashboard metric cards and constant motion. Full-bleed media belongs only in the viewer; surrounding UI remains readable. Use approved real examples or explicit neutral placeholders, never fabricated generated results.

System theme default; light/dark/system preference is D1 P1, subject to persistence support. Both themes designed now for parity; actual preference control only if implemented. Dark is a proposed comfortable image-editing option, not forced default. Media sits on neutral contrast-adaptive canvas; transparency uses checkerboard with labels and controls outside the checkerboard. Do not modify image pixels via theme or color grading. No selected logo artwork, icon package, framework or component library; use text wordmark until brand approved. System sans avoids a new font dependency. D6 may refine direction after owner review.

[Machine-readable tokens](design-system/tokens.json) are design reference only, not runtime config; version 0.1.0-proposed. [Contrast validation source](design-system/validate_tokens.py) and [results](design-system/contrast-results.json). [Editable reference board library](../visuals/studio-design-system/README.md). Token role names, not individual hex values, are the future implementation contract.

## 2. Color and themes

![Light and dark palette](../visuals/studio-design-system/ds01-palette.svg)

| Role | Light | Dark |
|---|---|---|
| Canvas | #F6F7F9 | #111316 |
| Surface | #FFFFFF | #191C21 |
| Inset | #EEF0F3 | #22262D |
| Hover | #E8EBEF | #2A3038 |
| Text | #17191D | #F2F4F7 |
| Secondary | #4B5563 | #BEC5CF |
| Muted | #626B78 | #A1AAB8 |
| Decorative border | #D4D9E0 | #353B45 |
| Control boundary | #7B8491 | #84909F |
| Accent | #2457D6 | #9BB5FF |
| On accent | #FFFFFF | #111827 |
| Selected background | #E8EEFF | #263652 |
| Focus ring | #2457D6 | #A7BDFF |
| Success | #166534 | #86E2A5 |
| Warning | #854D0E | #F5CE85 |
| Danger | #B42318 | #FFACA5 |
| Info | #1D4ED8 | #A9C3FF |

Full tokens include hover/pressed accent, onSelected, status tints, media canvas, checkerboard and scrim. Decorative border is for separators only; use controlBorder for boundaries required to identify a control. Accent for primary action, active selection, links and focus; not arbitrary colored surfaces. One primary action per task surface, not multiple competing blue buttons. Neutral secondary, text-only tertiary, explicit danger text/tint for destructive confirmation. Semantic statuses use icon + label + tint, never color alone. Avoid lowering opacity for important text. Disabled controls show clear reason when needed and remain distinguishable.

Contrast check uses relative luminance WCAG formula: 4.5:1 normal text, 3:1 essential boundary/focus against intended opaque surfaces. 76/76 tested pairs passed; minimum normal text ratio 4.51:1, minimum non-text 3.163:1. This checks token pairs only, not an accessibility audit; actual compositing, media overlays, browser zoom, focus visibility, keyboard/screen reader, disabled states and high-fidelity screens require D6/D7 testing. Do not place text directly on arbitrary image pixels; use opaque surface or verified scrim contrast. No color-only signals. WCAG 2.2 AA is a target, not certification.

## 3. Typography

![Typography, spacing and layout foundations](../visuals/studio-design-system/ds02-foundations.svg)

System sans stack: system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif. Native platform rendering; no custom font downloaded. Monospace only technical identifiers if needed; no raw secret/internal graph IDs in consumer UI. Tabular numbers for counts, sizes, durations and numeric controls. Avoid all-caps except tiny technical labels in design docs; sentence case in UI.

| Role | Size / line height (px reference) | Weight |
|---|---|---|
| Page heading | 28 / 36 | 600 |
| Section heading | 20 / 28 | 600 |
| Card heading | 16 / 24 | 600 |
| Body | 14 / 22 | 400 |
| Larger body / touch inputs | 16 / 24 | 400 |
| Label | 13 / 20 | 500 |
| Button | 14 / 20 | 600 |
| Caption | 12 / 18 | 400 |

Use relative units in implementation so browser text scaling works; do not use fixed-height containers to clip wrapped labels. 12px is the minimum supporting caption reference, not body or form text. Allow longer localization labels and text zoom; English initial copy only, localization not expanded in MVP.

## 4. Spacing, shape and responsive layout

4px base scale: 0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64. Group labels/controls with 8px, internal control/card padding 12–16px, between form groups 16–24px, page sections 24–32px. Avoid every container becoming a card; use alignment and whitespace. Radii: 6 small, 8 controls, 12 cards, 16 dialog, full pill only for status/segmented indicator. Stroke 1px; focus outline 2px + 2px offset. Standard desktop controls 40px high, compact 32px for secondary dense desktop controls; touch targets at least 44x44px in compact navigation/small-screen layouts; enlarge hit area for small icons without overlapping. Icons 20px normal/16px small, consistent stroke and accessible names; provider/package selection D7.

| Viewport | Proposed behavior |
|---|---|
| 320–767px | Compact labeled bottom primary navigation and utility menu; stacked task form, Generate and status/result. 16px outer padding; 44px touch targets. |
| 768–1023px | Labeled rail (184px reference), stacked workspace if split would crowd; grid adapts to content. |
| 1024–1279px | Labeled rail, split workspace where minimum widths fit; 300px input minimum, 16px gap, 24px padding. |
| 1280px and above | 352px preferred form width (max 416px); flexible larger media region; inspector and Activity utility. |

Gallery min card reference 220px; use available space and collapse columns, never force horizontal scroll; media viewer scales contain by default, zoom/pan only on explicit action. Dialog max 480px reference, smaller viewports use viewport-safe margins or focused full-height subview. Activity drawer reference 360px, may be full-width on small screens. No pixel-fixed media ratio for user images; Explore example thumbnails may use consistent crop with clear purpose, result viewer preserves original aspect. Breakpoints are proposed references, require real content/zoom testing. On narrow/zoomed layout prefer stacking over squeezing. Generate accessible without covering form content. No hover-only essentials, no obscured focus or horizontal page scroll at 320px reference.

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
| press | 100 ms | Button press feedback, optional 2px displacement |
| control | 160 ms | Hover/selection, disclosure opacity |
| panel | 220 ms | Drawer/rail, maximum 16px entrance reference |
| dialog | 240 ms | Dialog opacity and maximum 8px entrance reference |

Standard ease cubic-bezier(0.2,0,0,1); exit ease cubic-bezier(0.4,0,1,1). Prefer opacity and small transforms over layout animation; no page-wide slide, bouncing, parallax, excessive blur or decorative loops. State is updated immediately; animation never blocks cancellation, download, focus or navigation. Mask brush responds directly, no delayed smoothing of correctness-critical edits. Viewer zoom/pan follows direct user control. No animated fabricated progress or simulation of inference. Loading indicator may animate only while genuinely busy; provide stable text and avoid rapid flashing.

Respect prefers-reduced-motion: remove spatial motion, decorative loops and shimmer; immediate transitions, static status text; direct viewer/mask manipulation remains functional. No forced autoplay. Motion storyboard shows schematic positions only, not literal displacement measurements or a runtime animation. Future D7 may select Motion/React Spring or simpler CSS based on actual requirements; no dependency selection or installation now.

## 8. Responsive and accessibility verification plan

![Responsive layout rules](../visuals/studio-design-system/ds07-responsive.svg)

Review every D6 screen in light and dark, desktop 1440/1280/1024, intermediate 768 and small 390/320 references; include 200% text scaling and reflow checks, keyboard-only paths, focus visible and not obscured, dialog focus return, labels, error association and status announcements, reduced motion, media transparency and contrast. Long text, multiple references and batches must not clip. Touch hit targets, no hover-only essentials. Do not imply WCAG conformance or implementation quality from static artifacts. Verify actual app/catalog values, all D3 states and owner-scoped safe actions when implemented. Use neutral placeholders until real approved examples are available.

## 9. Handoff and next stage

D5 choices are proposed for owner review: Quiet Precision direction, system font stack, light/dark palette and blue accent, token sizes, radius/control density, responsive references, 25 component contracts and restrained motion. Exact branding, icon/component library, framework, persistence, access/session adapter, actual accessibility and high-fidelity layout acceptance remain open. No UI, runtime, deployment, GPU or regression qualification performed.

**Next D6 — High-fidelity designs:** style every D4 surface with these tokens and component contracts, including eight app variations and interaction states, desktop/small-screen and theme variants. Resolve any design conflicts and review before D7 frontend implementation plan. No studio implementation authorized.

5 of 7 planning stages complete (71%, rounded), not implementation progress. Historical D1–D4 snapshots remain intact. Original editable boards, static generator, token JSON, contrast evidence and roadmap are indexed in the artifact register. Validation and Git evidence recorded in living handoff.

[![D5 planning roadmap](../visuals/studio-planning-roadmap-d5.svg)](../visuals/studio-planning-roadmap-d5.svg)

## Verification

76/76 defined contrast pairs passed. Seven editable design boards generated, XML parsed and element/text bounds checked with font metrics; all seven rasterized with existing Sharp and two contact sheets visually reviewed. A later optional supporting-component board/refinement did not land because the WANDA shell began timing out. It is not a required artifact; the 25 component contracts are documented and the seven reviewed boards are retained. No interactive browser testing, runtime animation, visual accessibility certification or D6 screens. No new packages installed.


## D5 recovered closeout — 2026-12-04

WANDA shell recovered. All 24 local D5 changed/new files matched the corresponding GitHub commit 71c044c blobs; the staged tree matched the remote tree exactly. A HEAD-only soft reconciliation synchronized local main without discarding any working files. The full project documentation checker passed before the follow-up additions (41 Markdown pages, 918 links, 67 SVGs, zero errors). The previously omitted supporting-component board DS08 has now been produced, and DS03–DS06 refined to clarify numeric value, status and motion specimens. All eight boards regenerated, XML/bounds checked, rasterized and visually reviewed in two contact sheets using existing Sharp. Token contrast rechecked: 76/76 passed, unchanged. The earlier seven-board checkpoint and shell limitation above are historical; no remaining D5 closeout blocker. Design decisions remain proposed; no implementation or runtime change. Final documentation validation and commit evidence are in the handoff.
