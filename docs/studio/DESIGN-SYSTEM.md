# RenderLab Studio — design system (D5)

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [D1](MVP-PRODUCT-DEFINITION.md) · [D2](INFORMATION-ARCHITECTURE.md) · [D3](USER-FLOWS.md) · [D4](WIREFRAMES.md)

**Status:** D5 revision 3 — Interference, 2026-12-04. Owner rejected Quiet Precision and Filmstock. Existing Interference logo is the identity. Owner requirements: true black, dark only, Apple-inspired hierarchy/materials, actual spring physics, Sileo-like morphing, strong accent usage inspired by Higgsfield/OpenArt. Owner explicitly approved D5 on 2026-12-04; cyan primary accent and v0.3 visual tokens are the approved design baseline. D6 is in progress; no production studio implementation or deployment. See [current design status](CURRENT-STATUS.md).

## 1. Visual direction — Interference

![Approved Explore with owner-directed R5 correction](../visuals/studio-stitch/navigation-r6/explore.png)

![Approved Edit Image with owner-directed R5 correction](../visuals/studio-stitch/navigation-r6/studio.png)

![Approved Library with owner-directed R5 correction](../visuals/studio-stitch/navigation-r6/library.png)

[Research](D5-VISUAL-RESEARCH.md) · [Asset and visual library](../visuals/studio-interference/README.md) · [Motion lab](../visuals/studio-interference/motion-lab.html)

Use the supplied mark, icon and interference background unchanged as brand sources. Background confined to Explore, not every screen. True black page and media canvas; ink shell and raised graphite controls. Clear sans typography, compact two-column core tools like the supplied OpenArt screenshot, media emphasis like Higgsfield. No sales banners, credits, video/audio or fictional features. One cyan primary action; visible purple/violet selective identity accents. The approved R4 navigation uses a restrained violet/purple-to-ink gradient, purple inset highlight, and cyan label; Studio selection uses spectral material. Library success is green, partial is amber. Original supplied background must be visible in Explore hero, not substituted by a generic gradient. No blanket glow or gradients. Neutral stage preserves image pixels. Prior public-domain photos are reference samples, not app results; logo tile is a brand asset sample, not inferred removal output. D6 requires reviewed examples or placeholders.

Owner brand palette: Purple #A855F7, Violet #7C3AED, Cyan #22D3EE, Ink #080B10, True Black #000000. No orange, editorial serif, paper, light/system theme, theme toggle or replacement logo. Honor reduced motion/transparency and contrast accessibility; optional settings persistence is separate.

## 2. Color and optical material

![Foundations and morphing specimens](../visuals/studio-interference/foundations.svg)

| Role | Dark only |
|---|---|
| canvas | #000000 |
| surface | #080B10 |
| inset | #15171D |
| hover | #22252D |
| text | #F5F5F7 |
| secondary | #C4C5CD |
| muted | #989BA6 |
| border | #292C36 |
| controlBorder | #737985 |
| accent | #22D3EE |
| accentHover | #67E8F9 |
| accentPressed | #0FB8D4 |
| onAccent | #001318 |
| selected | #102B35 |
| onSelected | #67E8F9 |
| focus | #67E8F9 |
| success | #77E29B |
| successTint | #142A1C |
| warning | #FFD079 |
| warningTint | #322718 |
| danger | #FFA1AA |
| dangerTint | #351B23 |
| info | #C5A6FF |
| infoTint | #252039 |
| media | #000000 |
| checkerA | #252830 |
| checkerB | #171920 |
| scrim | #000000B3 |
| stageText | #F5F5F7 |
| stageSecondary | #C4C5CD |
| stagePanel | #15171D |

Solid ink content (#080B10), raised graphite (#15171D), floating optical surface (82% graphite, 24px backdrop blur, 1.15 saturation, restrained neutral specular border). Floating glass for menus, viewer toolbars, selection lenses, Activity and toasts, not ordinary fields/cards. Opaque backing if image contrast cannot be guaranteed; reduced-transparency fallback #15171D. Decorative borders not essential control boundaries. Primary cyan has dark text; purple/violet are brand/edge colors rather than status colors. Status uses icon and text. No accent gradient on required text. Apple HIG adapted to web, not native Liquid Glass. SVG boards approximate optical surfaces; HTML lab has real backdrop blur when supported.

[Tokens v0.3](design-system/tokens.json) · [Contrast validator](design-system/validate_tokens.py) · [Results](design-system/contrast-results.json). 42/42 opaque role pairs passed, min text 5.526:1, non-text 3.504:1. Composited glass/media contrast needs D6/D7 testing; not WCAG certification.

## 3. Typography

Native Apple system sans where available, Inter elsewhere, Segoe UI fallback. No SF font files copied/distributed. No serif. Sentence case, clear labels, tabular counts.

| Role | Size / line height / weight |
|---|---|
| display | 40 / 46 / 600 |
| page | 30 / 36 / 600 |
| section | 22 / 28 / 600 |
| card | 16 / 22 / 600 |
| body | 14 / 21 / 400 |
| label | 13 / 19 / 500 |
| button | 14 / 20 / 600 |
| caption | 12 / 17 / 400 |

## 4. Spacing and responsive geometry

4px scale (0,4,8,12,16,20,24,32,40,48,64). Radii: 8 small, 12 control, 18 card, 24 dialog/shell, capsule for floating controls/segments/status. 1px boundaries; 2px focus + 2 offset. Standard 40px, dense desktop 32px, touch 44px minimum. Sidebar 184px reference; inspector 336px preferred, range 300–400; gap 16, desktop padding 24, small 16, gallery minimum 240. Compact nav below 768, stack until split fits from 1024, wide from 1280. D4 layout remains proposed; reflow/zoom and focus need testing.

## 5. Reusable component inventory




These are design contracts, not implemented components or selected third-party libraries. The same primitives and state semantics serve all eight apps. Variants are semantic, not one-off CSS. Keep app routing and validation in the existing trusted contract; no generic UI control gains authority to admit or replay a job.

| ID | Component / variants | Required behavior / D4 coverage |
|---|---|---|
| C01 | App shell / rail / compact nav | Explore and Library; Image/Apps flyouts, contextual selection and indicator; brand, Activity and account utilities; W01–W08, W15–W16 |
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
| C20 | Toast / feedback | Sileo-style morphing notification; nonessential confirmation for completed action, not sole error/status channel; dismiss; no noisy polling announcements |
| C21 | Empty / loading / unavailable region | Guidance and read retry, neutral access denied, no foreign existence disclosure; W09/W12/W13 |
| C22 | Mask editor controls | Paint/erase/undo/reset, brush value, apply/cancel; preserve original and previous mask; W07/W16 |
| C23 | Filter/search toolbar | P1 only, app/date/query where supported, clear filters; no promised search API; W03 |
| C24 | Comparison viewer | P1 paired original/verified result, select reference, zoom/fit, close; no inference or accuracy claim; W17 |
| C25 | Account / appearance | P0 session/sign-out; P1 display/accessibility preferences if persisted; no theme switch, safe reauth, no private cache leak; W08/W16 |

Component placement remains D4; the component boards show reusable specimens, not D6 screen designs. States apply across the dark-only interface, mouse, keyboard and touch. Interactive controls provide visible focus; disabled is not a substitute for explaining blocked actions. Required fields label explicitly; errors associate with controls, not just placeholder or color. Use standard HTML semantics in future implementation: button/link distinction, label associations, fieldset/legend, accessible name for icon-only control, radio/selection semantics, appropriate dialog focus trap and restoration. No nested interactive cards with conflicting actions. Provide an accessible non-drag alternative for upload order and sliders; mask editing must have keyboard-operable controls, with canvas interaction accessibility to be qualified in D7. Screen-reader status updates use polite live regions for meaningful transitions, urgent errors only when justified. Do not announce every progress poll.

## 6. State system and safety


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


## 7. Physics, morphing and motion

[Motion lab (download/open locally)](../visuals/studio-interference/motion-lab.html). Standalone HTML/CSS/SVG/JS; no runtime dependencies, no actual job state. Presets are proposed tuning starting points, not copied Sileo defaults.

| Spring | Stiffness | Damping | Mass | Usage |
|---|---:|---:|---:|---|
| Press | 520 | 34 | 0.7 | Tactile 0.97 press scale |
| Selection | 420 | 35 | 0.8 | Shared segmented-selection lens |
| Morph | 300 | 28 | 0.9 | Capsule expands into toast |
| Panel | 260 | 32 | 1 | Activity, menus and dialog layout |

Use actual F=-kx-cv springs, preserve velocity on interruption, no duration-only easing pretending to be physics. Motion for React candidate for shared layout; actual Sileo package candidate for toast integration in D7 (not installed). Sileo uses SVG gooey morphing and springs; text remains sharp outside shape filter. Activity persists independently of toast: compact to expanded notification, safe action; dismissal cannot cancel a job. No simulated progress, no perpetual logo animation; state updates immediately. Reduced motion: instant layout, no spatial motion/gooey. Reduced transparency: opaque fallback. Keyboard and accessible live region. Lab demonstrates compact/expanded/verified example/dismiss, segmented selection and accessibility options. JS syntax and numerical spring settlement verified, not browser interaction certification.

## 8. Acceptance and handoff

Review all D4 screens/D3 states at 1440/1280/1024/768/390/320, zoom/reflow, keyboard, focus, readable text over media, optical fallback, interruption, motion/transparency, actual library compatibility and no false execution success. Keep all 25 component contracts, eight apps, 13 state groups and private archive/action safety. D1–D4 theme requirements superseded by dark-only. Three editable SVG boards and motion lab saved; static raster review done, browser interaction not certified. Previous systems historical at [Quiet Precision](https://github.com/faresmohamed260/renderlab/tree/690851fe1065be6109ef5352984fcfa38a158ba9) and [Filmstock](https://github.com/faresmohamed260/renderlab/tree/8890913).

**Next:** review the [three remaining core workspace candidates](../visuals/studio-stitch/remaining-core/README.md), then specialized and supporting surfaces. [Current D6 status](CURRENT-STATUS.md). 5/7 planning stages complete (71%), not implementation progress.

**Owner approval:** 2026-12-04 — “D5 is approved”. Interference v0.3 is locked for D6; changes to brand, palette, dark-only policy or motion/material direction require owner review. Approval covers the design baseline, not implementation or accessibility certification. Motion/Sileo integration and browser-level testing remain open for later stages.

**D6 application approved:** owner accepted the R4 layouts and corrected brand balance/background on 2026-12-04. [Exact approved screen records](../visuals/studio-stitch/README.md#r4-owner-approval--2026-12-04). Freeze them; historical D5 specimen SVGs remain in the asset library.

## 9. Shared shell — owner-directed R5 correction

All six existing Stitch screens use the same 44px header row and 30px/36px semibold page title, aligned to the main content origin (16px shell padding, 184px rail, 16px gap, 4px header inset). Activity and Account use identical 36px-high, 12px-radius neutral utility components, 13px medium labels, 18px icons and 8px gap. Remove Private Studio footer on all screens, No active job label in Studio workspaces, Private media only badge in Library. No change to security or authoritative job status. Preserve approved Interference assets and layouts. [R5 current exports and verification](../visuals/studio-stitch/shell-r5/README.md). Future screens must use this shell.

## 10. R6 scalable navigation

[Current design exports](../visuals/studio-stitch/navigation-r6/README.md). Keep R5 rail/header and D5 palette. Explore and Library first, then divider and Creative Tools: Image and Apps. Selected category uses existing spectral highlight. Rounded flyout adjacent to sidebar, featured Create/Edit tiles plus features/models, specialized app groups. No Studio destination or inspector switcher; contextual tool title at same R5 position. Accessible keyboard, narrow-layout and physical motion behavior remain D6/D7 requirements. No light mode.

![Image menu](../visuals/studio-stitch/navigation-r6/image-menu.png)

![Apps menu](../visuals/studio-stitch/navigation-r6/apps-menu.png)
