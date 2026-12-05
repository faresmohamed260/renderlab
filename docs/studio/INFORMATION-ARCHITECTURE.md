# RenderLab Studio — information architecture (D2)

[Dashboard](../README.md) · [Living handoff](../../HANDOFF.md) · [D1 product definition](MVP-PRODUCT-DEFINITION.md) · [App contract](../architecture/APP-ABSTRACTION.md)

**Status:** D2 complete as a proposed planning baseline, 2026-12-04. D1 scope unchanged. Proposed routes, names, navigation and content placements are design decisions for owner review, not implemented routes, approved visual styling or authorization to build. D3 user flows subsequently documented; [current D3 specification](USER-FLOWS.md), D4 wireframes were subsequently completed, then withdrawn on 2026-12-05.

**Owner decision 2026-12-05:** the Explore destination is now named **Home** (nav label and page); route naming is left for D7. Older text below says Explore.

**Current:** [Design reset status](CURRENT-STATUS.md) — requirements retained; D4 restarted, D5 brand/tokens approved, D6 per screen after wireframe approval (Home, formerly Explore, approved). All earlier layout approvals and placement diagrams superseded.

![Historical D2 information architecture (historical navigation)](../visuals/studio-information-architecture.svg)

![Historical original chat hierarchy (historical navigation)](../visuals/studio-chat-d2-application-structure.svg)

## 1. Architecture decisions

Functional requirements: **Explore and Library** remain independent. Image and specialized Apps must be discoverable through scalable categories; the actual navigation presentation is open for wireframe review. Library is never nested under media or app categories. Explore is the landing page; Library is the authoritative private archive. Studio is only the shared workspace implementation concept, not a navigation destination. Activity and Account remain persistent header utilities. No dead Video/Audio/3D or pricing tabs.

Organize apps by user intent, not model family: four core tools grouped as Create / Edit / Enhance in Explore, with Remove Background in Edit; four specialized apps in Specialized Tools. Categories are presentation labels only, not new catalog IDs. Each app appears once in the directory. A template may be experimental/withheld after visual quality review; show its true release state, no clickable unavailable generation action. The current catalog is not the final release eligibility list.

## 2. Sitemap and page inventory

Proposed logical routes (not API endpoints or framework commitments). All studio/library/activity content is private; sign-in and signed-out/error surfaces reveal no private metadata. Session/access mechanism remains open for D7. Opaque owner-scoped identifiers in routes; no credentials, raw prompts, file paths or input bytes in URLs.

| ID / priority | Screen or surface | Proposed route / placement | Content in priority order |
|---|---|---|---|
| N0 P0 | Entry | / | Resolve session; signed-in -> Explore, signed-out -> sign-in. No separate marketing homepage. |
| N1 P0 | Sign in | /sign-in | Brand, authentication, access/error feedback. No signup/billing/community. |
| N2 P0 | Explore | /explore | Purpose heading; essential app cards grouped by intent; specialized tools; optional recent work preview (P1 only, links to Library). |
| N3 P0 | Creative tool navigation | Global Image / Apps flyouts | Create/Edit featured tiles, Image Features and Models, specialized app categories. No automatic execution. |
| N4 P0 | App workspace | /image/[appId] or /apps/[appId] | Contextual tool title; task inputs; output settings and Generate; preview/result; task activity. One shared renderer and existing eight catalog IDs. Route names proposed for D7, not implemented. |
| N5 P0 | Mask editor | Workspace overlay or focused subview | Original reference, mask canvas, brush/erase, undo/reset, apply/cancel; only eligible one-reference edit. Returns to the same draft. |
| N6 P0 | Library | /library | Owner's newest archived records and grouped batches; thumbnails, app/variant or legacy label, date and verified/partial status. Empty/loading/error states. **Owner revision 2026-12-05:** separate Outputs and Inputs; user folders with breadcrumb, move, rename (display name only) and guarded delete, single and multi-select; search, filters and sort now P0; continuous loading on scroll (no Load more); Pinterest-style media viewer. Folders, rename and move need new backend support (not implemented). |
| N7 P0 | Run detail | /library/runs/[runId] | Verified output viewer; original(s) if available; app and run metadata; download; guarded delete. Recreate/Use In/compare P1. |
| N8 P0 | Batch detail | /library/batches/[batchId] | Parent status, output strip/grid and child status; selected result; shared originals/settings; verified downloads and guarded parent delete. No direct child delete. |
| N9 P0 | Activity panel | Global utility in authenticated shell | Current/pending/recoverable actions; actual status, progress if supported, cancel or recover where allowed, link to detail. |
| N10 P0 | Activity detail | /activity/[actionId] | Durable action status, run/batch identity when available, child states, error/recovery and link to verified result. Can be reopened after reconnect; no new run on navigation. |
| N11 P0 | Account/settings | /settings | Session/account and sign out; appearance preferences P1. No invented profile editing or account management API. |
| N12 P0 | Not found/unavailable/access denied | Contextual screen or safe redirect | Human-readable recovery path to Explore/Library/sign-in; no existence leakage for foreign objects. |

Activity is a utility and contextual surface, not a fourth primary navigation item. Active actions can exist before run metadata or archive; do not invent a Library image for a reservation. Activity detail remains valid for a recoverable action, then links to run/batch detail when verified; no duplicate archive views. Library remains available during jobs if the integration permits; audit history writer contention before promising immediate responses. No separate frontend per template or model; each tool route renders one shared workspace. Mask, viewer and job configuration stay contextual.

## 3. Navigation hierarchy and rules

Persistent authenticated shell: brand -> Explore; Explore and Library fixed above Creative Tools; Image and Apps flyouts; global Activity and Account. Image workspace routes select Image; specialized routes select Apps; Library run/batch routes select Library. Header and navigation placement to be decided in the new D4. Open Image: Create Image and Edit Image as visual cards; Features: Remove Background, Enhance & Upscale; Models: FIBO 2.0 (Create default / Edit separately), BiRefNet (Remove Background), Kandinsky ImageSR 2.0 (Enhance & Upscale). Models are contextual shortcuts; no new model pages or APIs. Apps groups: Products & Fashion, Lighting, Enhancement. Specialized release review remains required; no unavailable execution. Only supported media categories visible. Flyouts support click/toggle, Escape, outside dismissal; keyboard/focus, narrow layout and spring transitions to qualify in D6/D7. Preserve drafts and running actions when navigating.

Contextual navigation: Explore card -> corresponding app workspace; Image/Apps flyout -> another eligible app route; Studio result -> Library detail; Library row/card -> run/batch detail; batch child selection stays inside parent view; Activity panel -> action detail or verified result. App info/help belongs in context, not a separate technical documentation page. Back/close returns to originating screen where possible, with safe fallback to Library/Explore. The browser Back button must not resubmit. Provide clear active destination and keyboard/focus navigation.

App switching and leaving workspace: preserve safe same-session draft when feasible; warn before discarding unsaved inputs, do not silently reuse incompatible source/controls across apps. No raw input persistence in URL or unreviewed browser storage. Session/reload draft persistence details require privacy and storage review in D3/D7. Active action identity must survive navigation/reload through trusted server/session mapping, not rely on unsaved client form. Switching does not cancel or replay jobs; deliberate new action only. Signed-out/expired sessions require reauthentication; no raw private cache shared between owners.

## 4. Content hierarchy by destination

### Explore


1. Page title and short purpose; primary core tools first: Create (Create Image), Edit (Edit Image, Remove Background), Enhance (Enhance & Upscale).
2. Specialized Tools: Product Photography, Image Relighting, Ghost Mannequin, Faithful Upscale, ordered as listed. Cards contain name, outcome, input type, eligibility and optional approved example; use neutral placeholders where needed, no fabricated outputs/timings/quality claims. Action opens workspace; not a separate detail page.
3. Optional P1 recent work preview (few verified items, click through to Library); no separate dashboard or duplicated library management.
4. Empty/unavailable catalog, stale catalog and loading/error state at discovery level; keep accessible return path.

### Studio — shared workspace

One task surface with three logical regions: (A) app identity/switcher and input controls; (B) main media/result viewport; (C) generation activity/results strip and contextual actions. On desktop, proposed left input panel, larger right media region, activity/status adjacent to media; not a wireframe or final proportions. Form scrolls independently if needed; Generate stays reachable without losing context. Output controls only for supported app. No fixed UI that assumes every app has prompt, mask, seed, model picker or batch.

Input content hierarchy: app title and purpose -> required/primary input (prompt or image; allow supported optional inspiration) -> contextual controls (mask/style/lighting/scale etc.) -> supported implementation/variant and output options -> collapsed advanced fields -> inline validation/summary -> primary Generate. Required inputs remain visible; field visibility/defaults/validation from server catalog. Model is read-only info if only one implementation; variant selector only if choices exist; batch selector only if capability allows and is release-qualified. Manual VGL JSON is a developer capability, not a required or default studio control; proposed omission from consumer MVP, retain native/playground support. Supported seed/steps/negative prompt in Advanced where relevant. Do not force prompt if inspiration satisfies canonical condition. Existing defaults remain server-owned. No new parameters.

Media hierarchy: empty guidance -> source preview / mask entry -> actual job state (including preview if available) -> verified result; selected child and child results for batches. Result controls: fit/zoom, transparency, download verified output, view in Library; P1 compare/Recreate/Use In contextual actions only. A preview before archive verification is not a durable download. Do not replace input draft automatically after generation. Generation failure/recovery notice stays with relevant action; preserve last verified result without mistaking it for current pending output.

### Library and detail

**Owner revision 2026-12-05:** see N6. The media viewer (overlay with details, inputs used, batch members, more from the folder) replaces separate page navigation for browsing; N7/N8 remain the detail and deletion contracts behind it. [Requirements checklist](WIREFRAMES.md#library--requirements-checklist-for-stitch).


Library grid/list choice and exact card layout D4; default newest first by server-provided time, parent batches as single groups, legacy model-first records honestly labeled. Primary thumbnail, app name or legacy workflow label, time, status/count; metadata secondary. Do not display unverified output objects as finished media. P1 search and filters belong above gallery; app/date filters and search subject to integration audit; no fake favorites.

Detail prioritizes verified result (or partial/failed state), then originals and app/variant/settings, then download and guarded delete. Batch detail prioritizes parent state, children including skipped/failed, selected verified result, shared original(s); delete through parent guard, not individual child. No direct R2 URL or unauthorized content. Recreate/Use In/Compare (P1) are local contextual actions, not navigation destinations.

### Activity and account

Activity panel shows live/recoverable jobs by actual known state (reserved, preparing, running, archive pending, completed/partial/failed/canceled/skipped/uncertain, mapped only when supported). Current action first, other relevant unresolved or recent actions if supported. Cancel is requested until confirmed; show recovery for eligible original action, no automatic retry. Activity detail provides status even if no archive exists. Preserve retained guarded records; explain when deletion/recovery is unavailable. Do not promise percentages or global simultaneous job list until audited.

Account menu contains Settings and Sign out. Settings P0 is session/account information and sign-out; P1 display/accessibility preferences (dark only), no billing, profile/public account management or speculative fields. Authentication error and expired session recover through sign-in, not resubmission.

## 5. App-specific content placement

Verified local catalog at f741635, revision aa4d39b7f07c3a4cbf0ed8605946c49ea186b7d029c3512cdafd87b461781f5e (read-only catalog command). All eight app IDs below are existing identifiers; labels/groups and field placements are proposed. This is a source snapshot, not a new live inference or visual quality test.

| App / route suffix | Explore group | Primary task inputs | Output/settings and Advanced |
|---|---|---|---|
| Create Image / create-image | Create | Instruction, optional inspiration image | Width/height, Lite/Full, supported count 1–4; Advanced seed, steps, negative prompt |
| Edit Image / edit-image | Edit | 1–4 ordered reference images, instruction, optional mask when exactly one reference | Lite/Full, supported count 1–4; Advanced seed, steps, negative prompt |
| Remove Background / remove-background | Edit | One image | Full only (info); single result, RGBA checkerboard |
| Enhance & Upscale / enhance-upscale | Enhance | One image | x1/x2/x4 and creativity; Full only; single result |
| Product Photography / product-photography | Specialized | One source, clean/editorial style | Lite/Full; Advanced seed; inherited batch only if template batch qualified |
| Image Relighting / image-relighting | Specialized | One source, soft/dramatic lighting | Lite/Full; Advanced seed; inherited batch only if template batch qualified |
| Ghost Mannequin / ghost-mannequin | Specialized | One garment source | Lite/Full; Advanced seed; inherited batch only if template batch qualified |
| Faithful Upscale / faithful-upscale | Specialized | One source, double/quadruple scale | Full only; creativity locked to zero; single result |

Current FIBO template catalog inherits max batch count 4; A6 did not qualify all template batch combinations. For release, show batch only where catalog AND documented release eligibility support it; otherwise explain single-run restriction or withhold the template, not fake a different backend capability. All four specialized tools need visual review. No hidden prompt, steps or creativity overrides in templates. For base FIBO, Lite default; current dimension default 1024 x 1024 where exposed. Inspiration and manual JSON obey canonical conditional rules. Do not hardcode model routes, max bytes/pixels, numeric limits or conditional requirements as client authority. Catalog revision refresh requires revalidation, not rerun.

## 6. Responsive hierarchy

Desktop: labeled primary rail, persistent utility region, wider media viewport and inputs beside it. Explore and Library use available width for cards/gallery; details may use inspector alongside viewer. Smaller web viewports: collapse rail to accessible navigation menu or compact labeled controls (exact pattern D4); primary destinations remain discoverable, Activity and Account always reachable; workspace stacks task inputs then output, with Generate adjacent to inputs and status/result reachable without horizontal scrolling. Large media/mask can use focused full-width subview. Detail stacks output then metadata/actions; batch child selection remains reachable. Do not hide essential controls in hover-only UI. Keyboard order follows content hierarchy and returns focus after closing overlay. No native mobile app or mobile feature-parity promise. Exact breakpoints, rail orientation and visual grid are D4/D5 choices.

## 7. D1 traceability — feature to location

| D1 requirement | Priority | Primary surface |
|---|---|---|
| App discovery | P0 | Explore, app switcher |
| Dynamic creative workspace | P0 | Shared contextual tool route |
| Image uploads and mask editing | P0 | Studio task form, mask subview |
| Model and variant selection | P0 | Studio settings only where catalog supports choices |
| Single and supported batch generation | P0 | Studio output settings and Generate |
| Generation progress and cancellation | P0 | Studio status, Activity panel/detail |
| Result preview and download | P0 | Studio viewer, Library run/batch detail |
| Generation history and library | P0 | Library, run and batch detail |
| Interrupted execution recovery | P0 | Activity detail, Studio status link |
| Authentication and private access | P0 | Sign-in, shell session/account, every private route |
| Recreate | P1 | Run/batch child result detail, Studio result; restore draft only |
| Use In | P1 | Result actions, compatible app chooser; restore draft only |
| Before/after comparison | P1 | Run detail and Studio paired viewer |
| Library search and filters | P1 | Library toolbar |
| Display/accessibility preferences | P1 | Settings |

D1 six exclusions and seven release gates are unchanged. No public galleries, advanced graph editors, video/audio, extra models/apps, native mobile, billing/usage controls. D1 keyboard/accessibility and truthful-state requirements apply across every screen; no placeholder controls passed off as functional.

## 8. Planning dependencies and handoff

[![Planning roadmap D2](../visuals/studio-planning-roadmap-d2.svg)](../visuals/studio-planning-roadmap-d2.svg)

D2 decisions: three primary destinations; default Explore after sign-in; shared app route; utility Activity and Settings; separate library run/batch detail; desktop rail and input/media hierarchy; contextual actions and responsive content priority. These are proposed IA decisions, not owner-approved visual styling or implemented API routes.

Open for D3/D4/D7: exact auth and studio hosting; draft persistence/privacy; active-action discovery and progress/cancel correlation with serialized history writer; safe server route mapping for stable opaque action IDs and private media; availability gates for templates and batch; recreate from canonical versus template-original inputs; exact small-screen navigation pattern, layout, typography and component system. No promise that native history already exposes a browser-friendly global activity list, search endpoint or persisted template draft. D7 must audit contracts and propose only necessary safe adapter work. No feature expansion or backend implementation now.

**Original D2 next step (now completed): D3 — user flows.** [D3 specification](USER-FLOWS.md); D4 wireframes were subsequently completed, then withdrawn on 2026-12-05. Original scope: map sign-in, discovery, app switching, upload/mask/validation, single/batch submission, progress/cancel/recovery, failure/uncertain states, library/detail/download/guarded deletion and P1 recreate/Use In/compare. Specify return paths and explicit new action versus recover. D4 wireframes only after flows, D5 design system, D6 high-fidelity screens, D7 implementation plan. Historical D2 checkpoint: 2 of 7 planning stages (29%, rounded), not implementation progress. [Current design checkpoint](CURRENT-STATUS.md).

D2 source/catalog inspection only; no new GPU jobs, deployments, security scan, regression suite or UI code. Visual style remains unselected; existing Stitch explorations retained. Documentation checks, Git synchronization and exact next action recorded in handoff.

[Chat-to-repository completeness register](CHAT-ARTIFACT-REGISTER.md) — all D2 requirements and illustrations retained.




**Owner constraint (D5 revision 3):** true black/dark only; no theme switch, light/system appearance or replacement logo. Honor reduced motion and transparency. This supersedes earlier appearance variants; functional scope unchanged.

**Layout reset:** Prior navigation design is withdrawn; retain independent Library, scalable creative categories and global utilities as functional requirements. Presentation to be reviewed with each new wireframe.
