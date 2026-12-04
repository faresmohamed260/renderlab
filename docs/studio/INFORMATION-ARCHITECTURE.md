# RenderLab Studio — information architecture (D2)

[Dashboard](../README.md) · [Living handoff](../../HANDOFF.md) · [D1 product definition](MVP-PRODUCT-DEFINITION.md) · [App contract](../architecture/APP-ABSTRACTION.md)

**Status:** D2 complete as a proposed planning baseline, 2026-12-04. D1 scope unchanged. Proposed routes, names, navigation and content placements are design decisions for owner review, not implemented routes, approved visual styling or authorization to build. D3 user flows subsequently documented; [current D3 specification](USER-FLOWS.md), D4 wireframes next.

![Studio information architecture](../visuals/studio-information-architecture.svg)

![Application structure — original chat hierarchy](../visuals/studio-chat-d2-application-structure.svg)

## 1. Architecture decisions

Three primary destinations: **Explore, Studio, Library**. Each answers a distinct question: what can I do, what am I working on, and what have I made? Explore is the authenticated landing page. Studio is one reusable app-driven workspace, not eight separate frontends. Library is the authoritative user-facing collection of archived work. Generation activity and account/settings are persistent utilities, not more creative sections. No separate Dashboard, Home gallery, Models page, or admin/infrastructure navigation in MVP. RenderLab branding links back to Explore. No dead Video/Audio or pricing tabs.

Organize apps by user intent, not model family: four core tools grouped as Create / Edit / Enhance in Explore, with Remove Background in Edit; four specialized apps in Specialized Tools. Categories are presentation labels only, not new catalog IDs. Each app appears once in the directory. A template may be experimental/withheld after visual quality review; show its true release state, no clickable unavailable generation action. The current catalog is not the final release eligibility list.

## 2. Sitemap and page inventory

Proposed logical routes (not API endpoints or framework commitments). All studio/library/activity content is private; sign-in and signed-out/error surfaces reveal no private metadata. Session/access mechanism remains open for D7. Opaque owner-scoped identifiers in routes; no credentials, raw prompts, file paths or input bytes in URLs.

| ID / priority | Screen or surface | Proposed route / placement | Content in priority order |
|---|---|---|---|
| N0 P0 | Entry | / | Resolve session; signed-in -> Explore, signed-out -> sign-in. No separate marketing homepage. |
| N1 P0 | Sign in | /sign-in | Brand, authentication, access/error feedback. No signup/billing/community. |
| N2 P0 | Explore | /explore | Purpose heading; essential app cards grouped by intent; specialized tools; optional recent work preview (P1 only, links to Library). |
| N3 P0 | Studio entry | /studio | Open last eligible app in session; otherwise Create Image. Never automatically execute. |
| N4 P0 | App workspace | /studio/[appId] | App switcher/title; task inputs; output settings and Generate; preview/result; task activity. Eight catalog IDs share this route pattern. |
| N5 P0 | Mask editor | Workspace overlay or focused subview | Original reference, mask canvas, brush/erase, undo/reset, apply/cancel; only eligible one-reference edit. Returns to the same draft. |
| N6 P0 | Library | /library | Owner's newest archived records and grouped batches; thumbnails, app/variant or legacy label, date and verified/partial status. Empty/loading/error states. Search/filter P1. |
| N7 P0 | Run detail | /library/runs/[runId] | Verified output viewer; original(s) if available; app and run metadata; download; guarded delete. Recreate/Use In/compare P1. |
| N8 P0 | Batch detail | /library/batches/[batchId] | Parent status, output strip/grid and child status; selected result; shared originals/settings; verified downloads and guarded parent delete. No direct child delete. |
| N9 P0 | Activity panel | Global utility in authenticated shell | Current/pending/recoverable actions; actual status, progress if supported, cancel or recover where allowed, link to detail. |
| N10 P0 | Activity detail | /activity/[actionId] | Durable action status, run/batch identity when available, child states, error/recovery and link to verified result. Can be reopened after reconnect; no new run on navigation. |
| N11 P0 | Account/settings | /settings | Session/account and sign out; appearance preferences P1. No invented profile editing or account management API. |
| N12 P0 | Not found/unavailable/access denied | Contextual screen or safe redirect | Human-readable recovery path to Explore/Library/sign-in; no existence leakage for foreign objects. |

Activity is a utility and contextual surface, not a fourth primary navigation item. Active actions can exist before run metadata or archive; do not invent a Library image for a reservation. Activity detail remains valid for a recoverable action, then links to run/batch detail when verified; no duplicate archive views. Library remains available during jobs if the integration permits; audit history writer contention before promising immediate responses. No need for separate pages for each template, model, mask, viewer, or job configuration.

## 3. Navigation hierarchy and rules

Persistent authenticated shell: brand -> Explore; primary items Explore / Studio / Library; global Activity indicator/panel; account menu -> Settings, sign out. On desktop, use a compact primary rail (icons plus labels) as the proposed structural placement; activity and account in the same shell utility region, not inside app-specific forms. Exact rail width, colors, icon set, interaction motion, headers and chrome styling are D4–D6 decisions. Studio route family selects Studio; Library run/batch routes select Library; activity detail highlights utility, keeps return destination. Settings is a utility, not a primary item.

Contextual navigation: Explore card -> corresponding app workspace; Studio app switcher -> another eligible app route; Studio result -> Library detail; Library row/card -> run/batch detail; batch child selection stays inside parent view; Activity panel -> action detail or verified result. App info/help belongs in context, not a separate technical documentation page. Back/close returns to originating screen where possible, with safe fallback to Library/Explore. The browser Back button must not resubmit. Provide clear active destination and keyboard/focus navigation.

App switching and leaving workspace: preserve safe same-session draft when feasible; warn before discarding unsaved inputs, do not silently reuse incompatible source/controls across apps. No raw input persistence in URL or unreviewed browser storage. Session/reload draft persistence details require privacy and storage review in D3/D7. Active action identity must survive navigation/reload through trusted server/session mapping, not rely on unsaved client form. Switching does not cancel or replay jobs; deliberate new action only. Signed-out/expired sessions require reauthentication; no raw private cache shared between owners.

## 4. Content hierarchy by destination

### Explore

![Explore — chat content hierarchy](../visuals/studio-chat-d2-explore.svg)

1. Page title and short purpose; primary core tools first: Create (Create Image), Edit (Edit Image, Remove Background), Enhance (Enhance & Upscale).
2. Specialized Tools: Product Photography, Image Relighting, Ghost Mannequin, Faithful Upscale, ordered as listed. Cards contain name, outcome, input type, eligibility and optional approved example; use neutral placeholders where needed, no fabricated outputs/timings/quality claims. Action opens workspace; not a separate detail page.
3. Optional P1 recent work preview (few verified items, click through to Library); no separate dashboard or duplicated library management.
4. Empty/unavailable catalog, stale catalog and loading/error state at discovery level; keep accessible return path.

### Studio — shared workspace

One task surface with three logical regions: (A) app identity/switcher and input controls; (B) main media/result viewport; (C) generation activity/results strip and contextual actions. On desktop, proposed left input panel, larger right media region, activity/status adjacent to media; not a wireframe or final proportions. Form scrolls independently if needed; Generate stays reachable without losing context. Output controls only for supported app. No fixed UI that assumes every app has prompt, mask, seed, model picker or batch.

Input content hierarchy: app title and purpose -> required/primary input (prompt or image; allow supported optional inspiration) -> contextual controls (mask/style/lighting/scale etc.) -> supported implementation/variant and output options -> collapsed advanced fields -> inline validation/summary -> primary Generate. Required inputs remain visible; field visibility/defaults/validation from server catalog. Model is read-only info if only one implementation; variant selector only if choices exist; batch selector only if capability allows and is release-qualified. Manual VGL JSON is a developer capability, not a required or default studio control; proposed omission from consumer MVP, retain native/playground support. Supported seed/steps/negative prompt in Advanced where relevant. Do not force prompt if inspiration satisfies canonical condition. Existing defaults remain server-owned. No new parameters.

Media hierarchy: empty guidance -> source preview / mask entry -> actual job state (including preview if available) -> verified result; selected child and child results for batches. Result controls: fit/zoom, transparency, download verified output, view in Library; P1 compare/Recreate/Use In contextual actions only. A preview before archive verification is not a durable download. Do not replace input draft automatically after generation. Generation failure/recovery notice stays with relevant action; preserve last verified result without mistaking it for current pending output.

### Library and detail

![Library — chat content hierarchy](../visuals/studio-chat-d2-library.svg)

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
| Dynamic creative workspace | P0 | Studio shared app route |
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

**Original D2 next step (now completed): D3 — user flows.** [D3 specification](USER-FLOWS.md); D4 wireframes next. Original scope: map sign-in, discovery, app switching, upload/mask/validation, single/batch submission, progress/cancel/recovery, failure/uncertain states, library/detail/download/guarded deletion and P1 recreate/Use In/compare. Specify return paths and explicit new action versus recover. D4 wireframes only after flows, D5 design system, D6 high-fidelity screens, D7 implementation plan. Historical D2 checkpoint: 2 of 7 planning stages (29%, rounded), not implementation progress. [Current D3 checkpoint](USER-FLOWS.md#8-handoff-and-next-stage): 3/7 (43%).

D2 source/catalog inspection only; no new GPU jobs, deployments, security scan, regression suite or UI code. Visual style remains unselected; existing Stitch explorations retained. Documentation checks, Git synchronization and exact next action recorded in handoff.

[Chat-to-repository completeness register](CHAT-ARTIFACT-REGISTER.md) — all D2 requirements and illustrations retained.

**Current planning checkpoint:** [D4 wireframes](WIREFRAMES.md) completed as proposed layouts, 4/7 (57%); D5 design system next. Earlier progress figures above are historical. [Actual editable boards](../visuals/studio-wireframes/README.md).


**Current planning checkpoint:** [Interference D5 v0.3](DESIGN-SYSTEM.md) revised using owner-provided brand and dark-only direction; 5/7 drafted (71%); owner review before D6. [Actual editable specimens](../visuals/studio-interference/README.md). Earlier checkpoints are historical.

**Owner constraint (D5 revision 3):** true black/dark only; no theme switch, light/system appearance or replacement logo. Honor reduced motion and transparency. This supersedes earlier appearance variants; functional scope unchanged.
