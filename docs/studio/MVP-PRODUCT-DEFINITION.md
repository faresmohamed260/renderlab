# RenderLab Studio — MVP product definition (D1)

[Dashboard](../README.md) · [Living handoff](../../HANDOFF.md) · [App contract](../architecture/APP-ABSTRACTION.md) · [Templates](../architecture/A6-TEMPLATES.md)

**Status:** Product definition complete as a proposed planning baseline, 2026-12-04. Owner authorized planning/design of the image MVP before further feature or model expansion. Detailed product choices are proposed, not approved visual designs or implementation instructions. No code, prototypes, deployments or inference changes in D1.

**Current:** [Design reset status](CURRENT-STATUS.md) — requirements retained; D4 restarted, D5 brand/tokens approved, D6 per screen after wireframe approval (Home, formerly Explore, approved). All earlier layout approvals and placement diagrams superseded.

## 1. Product vision — purpose and audience

RenderLab is a non-commercial personal research and technical portfolio project: a unified creative image workspace that exposes existing managed inference as useful tools, not a model testing console. A user discovers a capability, supplies an image or instruction, generates a result and returns to previous work without understanding ComfyUI, GPU allocation, graph IDs or storage. A potential employer should be able to understand the product and engineering through a coherent demonstration.

**Value proposition:** One place to create, edit, refine and revisit images, with approachable app-specific controls and trustworthy generation history. Optimize clarity, continuity and visual craft, not number of tools.

**Proposed initial audience:** Owner as primary operator, desktop-first web application with responsive core layouts. A small authenticated invited audience is a later possibility, not authorization for public access. Respect FIBO CC BY-NC 4.0 and all model/asset terms. No commercial service. Separate permanent studio from apps/playground; preserve playground as developer qualification client.

**Product vision:** RenderLab is a unified AI creative studio for creating, editing, enhancing and managing images through specialized creative apps. Abstract away models, workflows, GPU infrastructure and storage.

| Product characteristic | Direction |
|---|---|
| Product type | Creative web application |
| Initial audience | Personal use and portfolio demonstration |
| Platform | Desktop-first, responsive web |
| Initial medium | Images |
| Visual identity | Premium, minimal, image-focused; exact style not selected |
| Inference provider | Existing Modal infrastructure |
| Business model | Non-commercial |

## 2. MVP creative tools — existing capability baseline

![MVP creative tools — chat cards](../visuals/studio-chat-d1-app-cards.svg)

Catalog owns supported inputs, implementations, variants, constraints and output kinds. Eight apps, three models and seven workflows were qualified in A1–A6; last recorded GitHub regression checkpoint 187/187 (185 offline-job tests, reproduced locally, plus 2 playground build-job tests; see [audit](../DOCS-AUDIT-2026-12-05.md)). These are prior results, not new verification. Studio integration and aesthetic quality are not yet qualified.

| App | Proposed MVP role | Interaction |
|---|---|---|
| Create Image | Essential base | Instruction, supported dimensions/settings, FIBO Full/Lite |
| Edit Image | Essential base | 1–4 references, optional mask where allowed, instruction, Full/Lite |
| Remove Background | Essential base | One source, RGBA transparency, BiRefNet Full |
| Enhance & Upscale | Essential base | Source, x1/x2/x4 and creativity, Kandinsky Full |
| Product Photography | Template candidate | Source, studio style, seed |
| Image Relighting | Template candidate | Source, lighting preset, seed |
| Ghost Mannequin | Template candidate | Garment source, seed |
| Faithful Upscale | Template candidate | Source, x2/x4, fixed creativity zero |

Design for all eight apps; four specialized templates are candidates for initial release subject to reviewed visual outputs and honest descriptions. Withhold or mark experimental if quality review fails. No claim of exact preservation or photographic quality from functional tests alone. No new models, templates or workflows required.

## 3. Feature priorities — scope and priorities

P0 is essential for end-to-end MVP release, P1 desirable if it does not delay the core, P2 later. Page names are working labels for D2, not approved navigation.

| Priority | Capability | Outcome |
|---|---|---|
| P0 | Explore/app discovery | Discover eligible apps by purpose, inputs and availability; reviewed examples or neutral placeholders |
| P0 | Shared image workspace | Catalog-driven form, prompt/reference upload, preview, supported settings and variant, validation, Generate; basic controls first, advanced disclosed |
| P0 | Masked editing | Optional mask editor where supported, preview, undo/reset, preserve original |
| P0 | Generation lifecycle | Single and catalog-supported batch (1–4 FIBO where allowed), truthful status, preview if available, cancellation, partial results and recovery |
| P0 | Result viewer | Focused preview, zoom/fit, transparency checkerboard, verified output download, basic metadata |
| P0 | Private library | Owner-scoped history, grouped batch children, inspect original/result, app/variant/settings where safe, download and guarded deletion |
| P0 | Access | Owner-only authenticated session for real GPU use and private library; trusted server derives owner and holds credentials; sign-in/out |
| P0 | Accessibility/reliability | Keyboard, labeled inputs, accessible errors, safe draft retention, empty/unavailable/uncertain states, responsive core layout |
| P1 | Recreate | Restore available original settings/files into editable draft; explicit new Generate creates new key; template control reconstruction needs audit |
| P1 | Use In | Verified result becomes compatible app input after explicit user action |
| P1 | Comparison | Simple before/after paired images; advanced wipe/batch compare later |
| P1 | Library refinements | App/date filters and grouping; favorites only if persisted |
| P1 | Appearance | Dark-only display/accessibility preferences if feasible; no light/system theme |
| P2 | Lab publication/catalog enrichment | Reviewed reusable examples, richer model metadata; manual approved examples sufficient for MVP |
| P2 | Public showcase, advanced canvas, mobile-native client, richer accounts | Separate later phase |

### Feature-priority traceability (D1 chat summary)

| Feature | MVP priority |
|---|---|
| App discovery | Essential (P0) |
| Dynamic creative workspace | Essential (P0) |
| Image uploads and mask editing | Essential (P0) |
| Model and variant selection, where supported | Essential (P0) |
| Single and supported batch generation | Essential (P0) |
| Generation progress and cancellation | Essential (P0) |
| Result preview and download | Essential (P0) |
| Generation history and library | Essential (P0) |
| Interrupted execution recovery | Essential (P0) |
| Authentication and private access | Essential (P0) |
| Recreate | Desirable (P1) |
| Use In | Desirable (P1) |
| Before/after comparison | Desirable (P1) |
| Library search and filters | Required (P0, owner revision 2026-12-05) |
| Library folders, move, rename; Outputs vs Inputs | Required (owner revision 2026-12-05); needs new backend support |
| Display/accessibility preferences | Desirable (P1) |

Search and filters are both intended P1 refinements, not a promise of an existing search endpoint. Model and variant selection is conditional on catalog support; do not invent alternative implementations.

## Intended experience

Premium creative tool, not administrative dashboard. Images lead; calm, consistent controls; discovery does not distract from result. Shared shell and workspace, adaptable forms and common actions. Approachable defaults with supported advanced settings. Full/Lite does not guarantee quality or speed; describe real measured tradeoffs.

Primary journey: discover -> select -> upload/describe -> validate -> generate -> see actual state -> inspect verified result -> download or revisit. Secondary: reopen library -> inspect -> recreate or Use In (P1). Recovery: return to same action after reload/disconnection, never silently start another paid render. Preserve original work on failure.

Visual style is not selected. Keep existing Stitch Studio Quiet, Gallery First and Workbench concepts (see handoff), mock content illustrative. Shell layout, design system, components, typography, motion and high-fidelity screens belong to later stages. Astryx is existing playground technology, not a finalized studio decision.

## 4. Product boundaries and technical constraints

Explicitly outside this MVP (not necessarily permanently excluded):

- Video and audio generation.
- Additional models and creative apps.
- Advanced node-based workflow editors.
- Billing, subscriptions and usage limits (also excluded by existing owner decisions).
- Native mobile applications.
- Public community galleries.

The temporary playground remains separate from the permanent studio.

- Native API: app_catalog, app_validate, app_run, app_get, app_recover; existing history/batch and protected progress/cancel paths separate. Browser cannot call privileged native Modal directly, supply arbitrary owner or receive secrets. Trusted web/session integration is a prerequisite for real studio execution. Audit single CPU writer contention and progress/cancel correlation before promising real-time UX.
- App request contains appId, values, files and optional implementationId, variant, batchCount, catalogRevision. Catalog-supported controls only; explicit stale catalog refresh, canonical server validation and actual prepared-workflow guard. Templates expose only their bindings.
- Image-only input/output scope. Shared form request cap 32 MiB encoded body and existing image history bridge cap 24 MiB; inspect individual limits and transfer before implementation. No arbitrary format or large-file streaming promise. Server-side validation and private media access required.
- Generate is intentional: persist stable key before dispatch, prevent duplicate submission, recover original action with same key, changed input requires explicit new action. Never automatically retry reserved/ambiguous/lost jobs. Truthful queued/preparing/running/archiving states where observable, no invented percentages. Preview is not verified archive. Cancellation is requested until settled; preserve completed batch outputs and distinguish skipped children. No parallel GPU guarantee.
- Preserve app/implementation/model/workflow/variant identity and original action; legacy records remain viewable without invented metadata. Guarded deletion only. Retain earlier lost synthetic evidence. R2 archive private, not a public gallery.
- Modal-only inference, no new inference service, local GPU, alternate hosting, quantization, billing/subscriptions/usage limits or automatic reboot startup. Video/audio and additional app/model expansion deferred. Fresh CPU CI, lab publisher and richer catalog remain separate backlog. Essential safe studio integration work may be proposed later, not authorized now.

## 5. Definition of a successful MVP — release acceptance gates (future testing)

![Release acceptance checklist — chat layout](../visuals/studio-chat-d1-acceptance-checklist.svg)

- [ ] Users can discover and execute the four essential creative apps.
- [ ] The interface dynamically supports each app's input requirements.
- [ ] Users can track, cancel and recover supported generation jobs.
- [ ] Users can view, download and manage previous results.
- [ ] Authentication and private media access are verified.
- [ ] All approved screens and interaction states are implemented.
- [ ] Existing infrastructure and security safeguards remain intact.

These are future release acceptance criteria, not completed implementation tasks. The detailed gates below elaborate the same requirements.

| Gate | Evidence before MVP declaration |
|---|---|
| Discoverability | All release-eligible apps accessible, catalog-derived supported inputs and honest availability |
| Core tasks | Owner completes all four base tasks in actual studio without developer tools; enabled templates pass same path and reviewed visual quality |
| Input UX | Valid/invalid file, required controls, stale catalog, incompatible variant and masked editing; accessible errors without losing draft |
| Lifecycle | Single/batch, cancel, partial/failed/uncertain state, reconnect, same-key duplicate and recovery; no unwanted extra GPU job |
| Library/result | Exact verified output download, transparency, owner isolation, batch grouping and guarded deletion; no private media leakage |
| Access | Trusted session-derived owner, denied privileged browser/cross-owner access, no exposed credentials |
| Design | Owner-approved high-fidelity screens/states; keyboard/focus/contrast and desktop/smaller viewport checks; no fake working controls |
| Engineering | Existing regressions, security and studio end-to-end qualification pass; playground and deployed services undisturbed |

Success means completion of the core journey, understandable status and repeatable results, not a subjective quality or speed guarantee. Establish performance targets from actual studio measurements later. No arbitrary SLA or release date.

## 6. Planning and design progress

[![Studio planning roadmap: one of seven stages, 14 percent](../visuals/studio-planning-roadmap.svg)](../visuals/studio-planning-roadmap.svg)

Historical D1 checkpoint (roadmap image only): 1 of 7 stages complete (14%, rounded); planning progress only, not MVP implementation progress. [D2 checkpoint](INFORMATION-ARCHITECTURE.md#8-planning-dependencies-and-handoff) records 2/7 (29%); [current D3 checkpoint](USER-FLOWS.md#8-handoff-and-next-stage) records 3/7 (43%).

| Stage | Status |
|---|---|
| D1 — Product definition | Complete as proposed baseline |
| D2 — Information architecture | Complete |
| D3 — User flows | Complete |
| D4 — Wireframes | Restarted; 1 approved (Explore) |
| D5 — Design system | Owner-approved Interference v0.3 |
| D6 — High-fidelity designs | Per screen; Explore in Stitch review |
| D7 — Frontend implementation plan | Pending |

## Documentation and handoff

The initial D1 record, living handoff, project dashboard and engineering instructions were committed and pushed in [954af22](https://github.com/faresmohamed260/renderlab/commit/954af22). Initial validation: 645 local links, zero errors. This is historical evidence; see the current handoff for the subsequent completeness audit. The original chat roadmap is faithfully reconstructed as editable SVG, not a new design concept.

## Decisions and clean handoff

Owner-established: planning/design before implementation and feature/model expansion; separate permanent studio; noncommercial portfolio, Modal-only inference and existing exclusions; preserve safety and ownership.

Proposed D1 decisions: image-first desktop web, owner-first release/P0 auth, four base apps essential and four template candidates, P0/P1 split, Explore/workspace/library/minimal account experience, template quality gate. Product definition complete as planning baseline, not approval to implement.

Open decisions: owner-only versus invited showcase; session/auth mechanism and studio hosting (not inference provider); template visibility after quality review; final visual direction (resolved by D5 Interference approval) and implementation component selection; P1 cut line and responsive scope. No new account or secret created.

**Original D1 next step (now completed): D2 — information architecture.** [D2 specification](INFORMATION-ARCHITECTURE.md); [D3 user flows](USER-FLOWS.md) now documented; D4 wireframes were subsequently completed, then withdrawn on 2026-12-05. Original scope: map pages/navigation, feature placement, shared app-driven workspace, desktop/smaller-screen hierarchy, library detail, account/settings and job status; resolve placement of advanced controls and app switching. D3 user flows, D4 wireframes, D5 design system, D6 high-fidelity screens, D7 implementation plan follow under owner direction. No visual implementation before approval.

No new regression runs, GPU inference, runtime deployment or UI files in D1. Documentation validation and Git synchronization recorded in handoff.

[Chat-to-repository completeness register](CHAT-ARTIFACT-REGISTER.md) — all D1 requirements and illustrations retained.




**Owner constraint (D5 revision 3):** true black/dark only; no theme switch, light/system appearance or replacement logo. Honor reduced motion and transparency. This supersedes earlier appearance variants; functional scope unchanged.
