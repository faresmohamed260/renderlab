# RenderLab — living handoff
[**Dashboard**](docs/README.md) · [Visual library](docs/visuals/README.md) · [Documentation rules](docs/DOCUMENTATION.md) · [Latest Freefield comparison](docs/architecture/FREEFIELD-COMPARISON.md)

## Resume here — latest checkpoint

**Checkpoint (2026-12-06, Home additions P1+P2):** The owner chose P1 and P2 from the [Home fullness analysis](docs/studio/HOME-FULLNESS-ANALYSIS.md#5-owner-choice-and-stitch-prompt-2026-12-06). Claude wrote the Stitch prompt there and gave it in chat. It adds six sections: featured apps, in progress, continue with, start from a template, per-app template rows, and a larger Recent work. It keeps all existing components unchanged and restores the three broken thumbnails. Claude made no Stitch change. Next action: the owner runs the prompt; Claude then reviews the result for consistency, missing sections and unchanged components.

**Checkpoint (2026-12-06, Home fullness analysis):** The owner ran the width prompt in Stitch and confirmed "it worked". On review, the components are unchanged. Three Recent work thumbnails (ceramic vase, navy jacket, sports car headlight) render as broken images showing alt text, so Stitch dropped those media. Read higgsfield.ai live: 19 titled sections, ≈19,400px tall, mostly media rows. The RenderLab Home is about one screen with 5 sections. Analysis and allowed additions are in [HOME-FULLNESS-ANALYSIS](docs/studio/HOME-FULLNESS-ANALYSIS.md): P1 In progress, Start from a template (A6), larger Recent work with load on scroll; P2 Continue with, per-app template rows, featured apps band. No Stitch change by Claude. Next action: owner picks the sections; Claude writes the Stitch prompt; the owner runs it.

**Checkpoint (2026-12-06, width fix stopped; owner runs Stitch):** After the go-ahead, Claude downloaded the Home (`node_296e70ae…`, 2293×1315) and Library (`node_9275245117287523018`) HTML through the WANDA bridge. In both screens the outer container is `max-w-[1440px] mx-auto px-6`. Claude prepared a local width-only patch (1440→1760px plus `lg:px-[5vw]`) and rendered it, but **uploaded nothing**. The owner interrupted ("Don't do it yourself, you're using Stitch wrong"). New rule: no hand-edited HTML uploads; Claude gives the owner a compact Stitch prompt and the owner runs it. Stitch screens are unchanged. Next action: owner runs the size-only width prompt in Stitch; Claude then reviews the result for size-only changes and consistency.

**Checkpoint (2026-12-06, owner rule: sizes only):** Owner clarified that sizes may change (container width, card dimensions, aspect ratios, columns, gaps), but how components behave and how their internal elements display may not. Examples: text overlaid on a card stays overlaid, and hover-only details stay hover-only. Captions are never moved below the media. Any proportion fix must be a dimension-only edit. No Stitch screen changed this turn. Next action: on owner go-ahead, apply a size-only proportion fix (fluid outer width) to the Home and Library Stitch screens.

**Checkpoint (2026-12-06, owner decision: keep current components unchanged):** Owner shared the same Home and Library previews at a 1707px-wide window and said to maintain the current components unchanged. The proposal to change cards to one shared 16:9 ratio is withdrawn. Card shapes, the Library sidebar, folder cards and the masonry gallery stay exactly as Stitch drew them. At this window size the content column is 1393px (≈82% of the viewport), so the proportions look close to Higgsfield. The narrow look in the earlier screenshots comes only from the fixed `max-w-7xl` container on a wider window. Next action: only if the owner asks, widen the outer container (layout width only, no component change). Otherwise continue the Library review for consistency and missing components. No Stitch screen changed this turn; no production implementation.

**Checkpoint (2026-12-06, proportion diagnosis vs Higgsfield; no design or runtime change):** Owner shared screenshots of the Stitch preview (project `11783223975389654191`, Home and Library) next to higgsfield.ai and asked why the aspect ratio feels wrong. Measured on the owner's 2000px-wide screenshots: Higgsfield content column 1475px (74% of the viewport), with four equal 16:9 cards (400×225) and text below the media. RenderLab content column 1050px (52%), matching the `max-w-7xl` cap in the repository Home HTML (`docs/studio/stitch/home/home.html:140`). RenderLab mixes five card shapes: Create ≈1.14:1, Edit/Remove strips ≈4.9:1 with square thumbnails, Enhance banner ≈7.6:1, Specialized ≈1.18:1, Recent 4:3. The Library puts its sidebar inside the same capped column, so the gallery gets ≈800px (three columns). Diagnosis: (1) the fixed-width container leaves ≈24% empty gutters on each side; (2) inconsistent card aspect ratios, with wide strips that are mostly empty text area; (3) text overlaid on media instead of a consistent media-plus-caption rhythm. The live Stitch CSS is still not read back (see the previous checkpoint). Next action: on owner go-ahead, edit the Stitch screens via the WANDA bridge with a fluid content width (about 92% of the viewport, capped near 1760px, sidebar outside the gallery width) and one shared media ratio (16:9) for tool cards. Review for consistency only; no production implementation.

**Checkpoint (2026-12-05, Stitch desktop proportions audit; no design or runtime change):** Owner reported the migrated Stitch preview remained visually narrow and directed API-only access through WANDA. Authenticated `list_screens` for project `11783223975389654191` returned Home `2493 × 1315`, Create Image `1280 × 1108`, Edit Image `1280 × 1045`, Library `1280 × 1188`; none is the claimed `1920 × 1080` baseline. A fixed 1440px cap is only 57.8% of the Home canvas. Earlier repository Home HTML uses `max-w-7xl` (1280px), which is historical evidence rather than a readback of the migrated screen. Current `get_screen` provided the HTML resource name; `download_file` timed out then returned service unavailable. Exact current CSS remains unverified. Next action: obtain current HTML with the WANDA Stitch bridge and inspect actual ancestor widths; adopt a responsive desktop layout measured against the real viewport instead of relying on a fixed 1920px reference. Do not change any screen until diagnosis is reviewed; no production implementation.

| Area | Status |
|---|---|
| Studio design | D4 restarted; 1 approved wireframe (Explore). D1–D3 requirements and D5 brand retained; D6 per screen, Home (formerly Explore) approved 2026-12-05; D7 pending |
| Creative app abstraction A1–A6 | 🟢 Eight apps; template execution qualified; migration complete |
| Automated CI | 🟢 A6 187/187 recorded (GitHub run 47277177348); = 185 offline job (163 Python + 22 Node, reproduced locally) + 2 playground build-job tests |
| Security alerts | 🟢 74 to 0 open; deployed versions verified |
| Image infrastructure and playground | 🟢 Implemented / qualified within representative scope |
| FIBO Full + Lite | 🟢 5/5 each; prior 98/98 regression-test checkpoint |
| Kandinsky ImageSR 2.0 | 🟢 Activated; 10/10 isolated A10G, all 3 managed scales and switching verified |
| Mask drawing | 🟢 App-owned, optional mask is a normal model input |
| Generic batch infrastructure | 🟢 12 Lite + 4 Full representative outputs; shared prep/storage, live cancel and controlled recovery verified |
| Actual host/provider outage and production worker relocation | 🟠 Unverified; isolated Volume relocation qualified |
| Auto-start, alternate hosting, local GPU, quantization, billing | ⚪ Excluded |

**Exact next action:** owner runs the Library prompt in Stitch personally (compact prompt given in chat, from the [requirements checklist](docs/studio/WIREFRAMES.md#library--requirements-checklist-for-stitch)); then Claude reviews the result only for consistency and missing components. No production implementation.

[![Studio information architecture](docs/visuals/studio-information-architecture.svg)](docs/studio/INFORMATION-ARCHITECTURE.md)

[![Primary creative journey — chat layout](docs/visuals/studio-chat-d3-primary-journey.svg)](docs/studio/USER-FLOWS.md)

[Cancel and recovery decisions](docs/visuals/studio-recovery-flows.svg)




[Managed batch architecture](docs/architecture/BATCH-IMPLEMENTATION.md)

**Latest turn (2026-12-05):** Owner rejected dashboard-like layouts and ordered scrapping current designs from repository and Stitch. Deleted verified private RenderLab project 12211594650434054590; absent from owned project list. Removed old layout artifacts; preserve original Interference brand, tokens, requirements and backend. [Current status](docs/studio/CURRENT-STATUS.md).

**Checkpoint (2026-12-05, Library prompt handed to owner):** owner will run Stitch for Library personally; compact prompt provided from the checklist. No repo design change.

**Checkpoint (2026-12-05, design process change):** owner rejected Library draft 4 as ugly: wireframes must not dictate the look. New process recorded (AGENTS, WIREFRAMES, STITCH-WORKFLOW): requirements checklist per screen, Stitch designs freely, Claude reviews only consistency and missing components. Library drafts 1–4 withdrawn; Library checklist ready for Stitch.

**Checkpoint (2026-12-05, Library draft 4 + no colored tags):** owner added Library requirements: separate inputs and outputs, folders like a file manager (move, rename, delete), search and filters, load on scroll (no Load more), Pinterest-style media viewer; and no colored tags on Library, Home or any screen. Drew draft 4 (Library + viewer). Recorded requirements in IA N6, MVP and D5; folders/rename/move need new backend support (not implemented). Home chips made neutral in repo and Stitch (verified readback); Stitch design system rules updated. Awaiting review.

**Checkpoint (2026-12-05, Library wireframe draft 3):** owner asked to discuss layout options before designing; options presented (justified rows, uniform grid, run rows, feature + grid). Owner chose masonry gallery with Pinterest-style hover details. Draft 3: masonry wall, hover overlay (Download, status, name/time/size, Open, More), columns S/M/L; layout switch dropped pending owner answer. Awaiting review.

**Checkpoint (2026-12-05, Library wireframe draft 2):** owner rejected draft 1's card design and asked for something more natural like Pinterest, with grid options. Draft 2: borderless masonry wall, details on hover, Masonry/Grid and S/M/L options, visible partial/unverified/legacy states, batch stacks. Awaiting review.

**Checkpoint (2026-12-05, Library wireframe draft 1):** owner said "library first". Drew the Library gallery wireframe (editable SVG) from IA N6 and flows F14/F16/F20: type chips, P1 search/filters, day groups, batch/partial/legacy labels, unverified items without preview, hover Open/Download, Load more. Awaiting review; detail pages and states not drawn.

**Checkpoint (2026-12-05, Home approved):** owner approved the Home Stitch design (3 states, commit b597165). Card media remain illustrative placeholders. Next: Create Image wireframe.

**Checkpoint (2026-12-05, Home media cards, design only):** owner asked for richer tool cards with media (keep landscape) and for Stitch itself to draw with the chosen background. Stitch `edit_screens` redesigned the cards (new default screen 296e70ae) and kept the embedded background/mark byte-identical in both edits; trademark sneaker replaced. Added tools/stitch_localize.py (brand-asset check + local media). Menu screens updated locally to match, all three uploaded self-contained; canvas = design system + 3 Home screens. Media are illustrative Stitch images, not RenderLab outputs (D5 conflict recorded). Not approved. [Record](docs/studio/stitch/home/README.md).

**Checkpoint (2026-12-05, Home cards under header, design only):** owner said a gap remained; cards now start 88 px from the top, right under the header, on all three screens. Uploaded to Stitch and verified by readback (layout and embedded assets); canvas frames 1280×1280. Not approved.

**Checkpoint (2026-12-05, Home assets in Stitch, design only):** owner asked to upload the background and logo into Stitch, fix the empty space and remove old Explore designs. Hero band reduced (background now behind the page top, cards start at 232 px). The three Home screens updated via `update_screen` with HTML embedding the real assets plus 1280 px screenshots; readback confirms embedded assets, no Stitch substitutes. Six Explore screens removed from the canvas; project renamed RenderLab — Home (D6). Repo Explore files kept as superseded history. Not approved. [Record](docs/studio/stitch/home/README.md).

**Checkpoint (2026-12-05, no change):** owner located the Home screens on the Stitch canvas; explained that Stitch shows its substitute image and the repo renders show the real brand assets. Home still awaiting approval.

**Checkpoint (2026-12-05, Home revision, design only):** owner renamed Explore to Home, asked for a transparent header, no headline, the supplied background and logo with a typographic wordmark. Stitch v3 screens 146ee229/4ea10e1d/45828928; Stitch substituted generated images, so the two image sources were pointed locally at web copies of the repo originals (disclosed, raw exports kept). Rendered in headless Chrome; fixed UTF-8 mojibake in all bridge downloads (Explore v2 HTML re-saved). Not approved. [Record](docs/studio/stitch/home/README.md).

**Checkpoint (2026-12-05, Explore in Stitch, design only):** owner directed finishing Explore in Stitch before the next wireframe (supersedes "no Stitch until the wireframe set is approved"). Private project 11302625025765802401, design system Interference v0.3; default, Image-menu and Apps-menu screens v2 exported (PNG + HTML) to [docs/studio/stitch/explore](docs/studio/stitch/explore/README.md). Gaps: brand mark/background are placeholders, list_screens shows only v1, no motion/a11y check. Not approved.

**Checkpoint (2026-12-05, Explore approved, docs only):** owner replied "Approve Explore"; draft 2 recorded as approved as drawn. Carried forward: click-vs-hover behavior, touch, state/responsive variants. D4 status updated everywhere to one approved wireframe. No Stitch, no code.

**Checkpoint (2026-12-05, Explore wireframe draft 2, docs only):** owner asked for Higgsfield-style hover-expanding navigation; drew [explore-draft-2.svg](docs/studio/wireframes/explore-draft-2.svg) (Image panel with visual cards, Features, Models; Apps panel with four cards; page dims). Draft 1 superseded. Not approved. Prior checkpoint below.

**Checkpoint (2026-12-05, Explore wireframe draft 1, docs only):** drew [explore-draft-1.svg](docs/studio/wireframes/explore-draft-1.svg), a low-fidelity top-bar layout with Image/Apps flyouts, intent-grouped tiles, specialized row and optional recent strip. Text-fit check passed in Chromium (0 overflows). Not approved; loading/empty/error/small-viewport states not drawn. No Stitch, no code.

**Checkpoint (2026-12-05, readiness question, no changes):** no blockers for the Explore wireframe. Open, non-blocking: owner has not approved the proposed screen order or the navigation pattern; DESIGN-SYSTEM still cites retired W-numbers; HANDOFF.md body not fully re-read in the audit; no approved app thumbnails (placeholders). Next action unchanged.

**Checkpoint (2026-12-05, documentation audit, docs only, no code or runtime changes):** reviewed all 44 pages and 40 SVGs against the repo. Fixed 6 contradictions/gaps (stale A1–A6/A5 statuses in docs/README, test-count record, visual index, missing current studio visual). Evidence and remaining gaps: [audit](docs/DOCS-AUDIT-2026-12-05.md). Follow-up: the 187-vs-185 test gap is explained from the CI log and all 42 SVGs passed a rendered text-overflow check. Next action unchanged: Explore wireframe.

**Checkpoint (2026-12-05, read-only repo review, no design or code changes):** local main equals origin/main at fd8eb5f, clean. Live Stitch check: `list_projects` returns none and `get_project` on `projects/14776950261586675775` returns not-found, so the 2026-12-04 concept project below no longer exists; its IDs are historical and not a design source. Awaiting owner instruction; next action unchanged: Explore wireframe.

**Design exploration (2026-12-04, superseded and deleted; proposals only, no source changes):** private Google Stitch project **RenderLab** (`projects/14776950261586675775`) holds three desktop dashboard concepts for the future permanent studio, based on the A1–A6 app catalog (Create Image, Edit Image, Enhance & Upscale, Remove Background) and the verified-archive and batch lifecycle. They are not implemented and do not change the temporary playground.

| Concept | Direction | Stitch screen ID |
|---|---|---|
| A — Studio Quiet | Light, Inter, indigo accent, app tiles and recent-work gallery | `f6629906eb314e8e9280c0d81053f5a5` |
| B — Gallery First | Dark, Geist and Inter, warm-white accent, masonry gallery | `097693ca801b45d2b05f15ef5b3bc523` |
| C — Workbench | Light, Newsreader, Inter and JetBrains Mono, green accent, batch timeline and inspector | `ac44fa72b5dc4a08ba298c6394b08c1d` |

Stitch sample content (names, batch titles, "Studio v2.4" model label, timings) is illustrative, not real RenderLab data. Screenshots and HTML were not downloaded or saved under `docs/visuals/`; they stay in Stitch pending owner review. Visual concept selection deferred to later design stage; no implementation authorized.

**Previous turn:** post-A6 Freefield audit at RenderLab a681ee4 and upstream b9540bc (unchanged). Eight creative apps validated, seven workflows, three model families; A1–A6 closed. Remaining gaps ranked in [current comparison](docs/architecture/FREEFIELD-COMPARISON.md). Two deployed Modal apps, zero tasks/containers/ephemeral apps. Last A6 evidence 187/187 tests, CI/CodeQL passed and zero open alerts; no new full regression, security rescan, GPU or runtime changes during this audit.

## Navigate the handoff

[Decisions and scope](#owner-decisions-and-roadmap) · [Current state](#current-state) · [Access](#current-access) · [Historical playground plan](#historical-internal-playground-plan) · [Source map](#source-map) · [Continuity](#continuity-rule) · [Visuals](#visual-references) · [Latest image qualification](#follow-up-cleanup-and-qualification--2026-12-03) · [Batch audit checkpoint](#batch-audit-and-documentation-checkpoint--2026-12-03)

The sections below retain historical phase evidence. Latest checkpoints supersede older descriptions and next-action notes.


Updated: 2026-12-04 (Africa/Cairo).
Current branch: main; verify actual HEAD, remote and live state. Historical baseline 391e38dd4f5fac6d60613e90928813f0725c9e36, CI run 47096208217 passed; newer commits and evidence below supersede that baseline. Both Modal apps deployed. Do not infer active-container state from earlier observations.
Read AGENTS.md and this file before continuing. Verify git and live state. Detailed historical evidence: model-infra/QUALIFICATION.md (later entries supersede old status).

## Owner decisions and roadmap

Non-commercial personal research and technical portfolio for potential employers. Modal is the exclusive inference provider. Preserve the Freefield-derived architecture (MIT, b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb), generic model contracts and managed history. No independent inference backend.

Explicitly removed from scope (2026-12-03): alternative hosting (RunPod/Vast.ai), local GPU inference, custom quantization, usage limits, billing and subscriptions. Retain video/audio integration, additional image models as agreed, final frontend and product authentication/access control. Existing service authentication and ownership safeguards remain mandatory.

Roadmap superseded on 2026-12-04: internal playground complete; plan/design image MVP before further model/feature expansion. [D1 product definition](docs/studio/MVP-PRODUCT-DEFINITION.md). Owner requested planning before implementation and explicitly added Astryx. P1–P6 complete within image scope; follow-up cleanup and bounded qualification documented in the latest section. Local loopback playground is implemented; no final product visual design approved. Later historical phase notes are retained as evidence, not current next actions.

## Current state

- Repo: B:\Documents\GitHub\renderlab, GitHub faresmohamed260/renderlab, main. WANDA-616: keep project/persistent data on B:, avoid visible terminals; prefer containerized local services when practical. No local GPU inference.
- Modal profile faresmohamed260, environment main. Apps renderlab-inference (ap-8bVTbCvrqB6LOT288ZrGDF) and renderlab-history (ap-kfrFkxuGZlQdljQUDadbK1). Default A10G, 2 vCPU/16 GB configured RAM, min 0 max 1, 120s idle. ComfyUI dea870e1a36614b3614c0008a820734d0fecdf4f, Comfy API Proxy 0.1.6, @comfyorg/sdk 0.5.0.
- Volumes renderlab-models (/models), renderlab-inference-state (/data), renderlab-history-state (/history), renderlab-lab (/lab). Private R2 renderlab-media. Single trusted CPU history writer. No parallel GPU workers.
- Section 1 addressed within tested scope: durable claims/receipts, native holds, GPU event streaming, interruption recovery, R2 verification, scratch quarantine, no automatic resubmission. Physical host loss and actual provider outage remain unqualified; isolated live cloud scratch relocation is now qualified, not a production worker replacement. Preserve fail-closed recovery.
- Section 2: 7/7 representative qualification complete: real pinned custom node install, gated HF download, Full/Lite, additional L40S tier, FIBO 3/4 references, inspiration, license verification. 84/84 automated tests, 11/11 CPU graph variants, final CI passed.
- FIBO: fibo-generate and fibo-edit-1 through fibo-edit-4. Gemini VGL via Bria SDK; inspiration is VGL preprocessing. Comfy-Org/Fibo-2.0 rev 4742d4bec410034142c8e65559e5f00c6f29eccb, CC BY-NC 4.0. Full = BF16 25.66 GB; Lite = existing INT8 ConvRot 13.60 GB and remains default. Only 25.33 GB additional weights downloaded; VAE reused; five distinct hashes verified. Both variants ran generation and single-reference editing on A10G; live managed Lite -> Full -> Lite passed. BF16 2–4 reference managed A10G cases now qualified, as are masked single-reference and earlier generation/single-reference cases; other BF16 tiers remain unqualified. Earlier INT8 multi-reference and L40S evidence remains valid. Historical Full label used INT8 before variants; receipts unchanged, compatibility rows marked legacy_variant. No broad quality/speed guarantee.
- BiRefNet: birefnet-remove-background, MIT, six-node native graph, original-size RGBA PNG. Comfy-Org/BiRefNet rev 884af709e9b795d89dafbf97f29c8d6a2386f5c6. A10G and L40S qualified; BiRefNet Lite backbone incompatible with pinned native loader.
- Known limitations: rejected synthetic lost history entry 20261203-101834761-5679 retained by recovery guard; never bypass. Old local HF CLI token not replaced; authorized Modal HF secret works. The provisioned HF secret is now bound consistently to the operator CPU functions; no deployment environment toggle.

## Current access

Internal graphical playground http://127.0.0.1:3300 and trusted programmatic API. No final product frontend or product account UI. No automatic WANDA reboot startup.
- Native Python: modal.Function.from_name("renderlab-history", "history_action", environment_name="main"). Creative actions app_catalog/app_validate/app_run/app_get/app_recover; legacy run/recover/list/get/file/delete and batch actions remain supported. .spawn() for long jobs; .remote() for appropriate synchronous operations. History writes serialize on one CPU writer; existing gateway live progress/cancel and native batch cancel paths remain separate. [A4 contract](docs/architecture/APP-ABSTRACTION.md#a4-implementation--2026-12-04).
- Native run takes action, trusted owner, stable key, model_id, inputs, originals, optional variant. Reuse owner/key for retries/recovery; new key only for intentional new render. file retrieves verified archived media. Audit model-owned inputs and upload bindings; do not require end users to author VGL JSON.
- Protected preparation endpoint: https://faresmohamed260-main--renderlab-prepare.us-east.modal.run
- Protected GPU proxy: https://faresmohamed260-main--renderlab-inference-serve.us-east.modal.run
- Trusted HTTP requires Modal-Key/Modal-Secret and gateway bearer Authorization. GPU API supports submission, lookup, cancellation, SSE. TS RenderLabRunner is an adapter; never bypass managed archive/claim lifecycle for playground.
- Secret names only: renderlab-inference-auth, renderlab-gemini, renderlab-r2, renderlab-history-edge, renderlab-huggingface (HF_TOKEN). No secret values in git, logs, browser or chat.

## Historical internal playground plan

Purpose: use all registered models without writing test scripts, and qualify future models through the same interface. This is an internal development/test tool, not the final RenderLab product. Registry-driven UI, generic components, model-specific preprocessing backend-owned. No independent inference backend or new database.

### Stack

| Layer | Choice |
|---|---|
| Framework | Next.js |
| UI runtime | React 19+ |
| Language | TypeScript |
| Primary design system | Astryx (owner requested) |
| Supplementary layout/styling | Tailwind CSS v4 |
| Inference adapter | Existing RenderLab SDK / trusted native Modal functions; choose after audit |
| Inference | Modal CPU/GPU + ComfyUI |
| Storage | Existing private R2 and managed history |
| Hosting | Local-only on WANDA, existing monorepo; exact host/process/URL not chosen |

Prefer native Astryx components and design tokens, Tailwind for supplemental layout. Consult official docs/CLI (https://astryx.atmeta.com/ and https://github.com/meta/astryx). Verify current package API, React/Next/Tailwind compatibility, precompiled styles and exact versions before installing. Pin dependencies. Do not invent replacements for existing Astryx controls. No final polished design approved.

### Proposed functional layout

Three panes: left navigation (registered model families, History, Diagnostics), center dynamic form (mode, prompt, media, variant, parameters, submit), right output/preview and execution details. Connection status in header. Dark/light via Astryx. Functional wireframe only.

### Features and acceptance criteria

- Registry-based discovery of model families, modes, available variants; dynamic reusable controls for text, numbers, selections, switches, seeds and image/video/audio uploads. New model must not require a new frontend page.
- Natural prompts/reference images; model-owned preparation and validation. Advanced parameters and VGL inspection where relevant.
- Async submit with stable action key, durable job identity, refresh/reconnect, real progress, previews, cancellation. P1 must establish how to bridge managed runs safely; do not claim native history currently exposes nonblocking progress/cancel.
- Output viewer and downloads, history list/get/file/delete via verified private R2; actual execution time, GPU and errors where supported. Do not invent metrics.
- Local-only trusted server adapter; validated owner boundary, no browser secrets or unrestricted proxy URLs. Preserve durable claims and archival verification. No public developer API or product account UI yet.
- No implicit downloads; paid cloud qualification remains opt-in.

### Implementation phases

| Phase | Scope | Status |
|---|---|---|
| P1 | Contract audit: model-owned inputs vs workflow bindings, discovery, variants, async run handle and job identity, progress/previews/cancel, serialized history and reconnect/recovery, credentials. Produce precise typed adapter contract and list missing capabilities. | Complete — contract documented |
| P2 | Next.js/Astryx shell, local hosting, secure server adapter. | Complete — local shell and read-only native bridge |
| P3 | Registry-driven forms, uploads, model/mode/variant discovery and validation. | Complete — catalog, forms and offline validation |
| P4 | Async lifecycle, progress/preview/cancel, recovery. Implement only necessary generic bridge gaps identified by P1. | Complete within tested image scope — live run/cancel/preview and isolated recovery passed |
| P5 | History, media viewer/download and execution diagnostics. | Complete within tested image scope |
| P6 | End-to-end qualification of five FIBO workflows and BiRefNet through playground; retain prior scope limits. | Complete — six live workflows and isolated archive recovery |

After playground: video/audio model integration and additional image models as agreed, then final product frontend and authentication/access control. Exclusions remain excluded.

## Source map

- model-infra/modal_app.py, gateway.py: deploy, GPU/proxy, download tools, holds and receipts.
- model-infra/history_app.py, workflow-registry/server/history-service.ts: native managed history and recovery.
- model-infra/preparation_contract.py, preparation_api.py, workflow-registry/models/*/model.json and preparation.py: model-owned contracts and preprocessing.
- workflow-registry/apps/*/app.json and workflow.api.json: manifests and graph bindings.
- workflow-registry/renderlab.ts, server/runner.ts, registry.ts, variants.ts, history.ts, models.ts, media-storage.ts: TS client/history.
- workflow-registry/lite/variants.json, packs/, lab/gpu-compatibility.json: weights and observed compatibility.
- model-infra/QUALIFICATION.md and workflow-registry/lite/README.md: detailed evidence/limits.
- Tests from root: python -m unittest discover -s model-infra -p 'test_*.py'; python -m unittest discover -s workflow-registry/models/fibo-2/tests -p 'test_*.py'; python -m unittest discover -s workflow-registry/lab -p 'test_*.py'. From workflow-registry: npm test, npm run validate, npm run check:nodes. CPU deployed graph check from root: python workflow-registry/tools/fresh_schemas.py --remote-validate. Explicit opt-in for paid GPU/download qualification.
- Baseline CI: https://github.com/faresmohamed260/renderlab/actions/runs/47096208217 (success). Verify newer runs when needed.

## Continuity rule

Before ending every RenderLab project turn, including read-only audits, planning and progress checks, update this handoff with changed decisions or no-change checkpoint, current status, code/deploy references, observed failures and exact next action. Update affected dashboard, docs and illustrations. Follow [documentation rules](docs/DOCUMENTATION.md). Keep detailed evidence in linked technical docs rather than copying logs. Commit handoff with relevant code changes and push per existing authorized workflow. For incomplete work record dirty files, last verified state and next safe step. Never mark pending work complete or rely on chat memory alone. The canonical path stays HANDOFF.md in the repository root; no need for the owner to request updates each time.

## Visual references

[Visual artifact index](docs/visuals/README.md) contains version-controlled editable source diagrams:
- [System overview](docs/visuals/system-overview.svg) — deployed infrastructure and implemented local playground.
- [Inference lifecycle](docs/visuals/inference-lifecycle.svg) — current internal managed run, archival and recovery path.
- [FIBO architecture](docs/visuals/fibo-architecture.svg) — faithful recreation of the green-outlined chat illustration, updated Full/Lite caption.
- [Playground architecture](docs/visuals/playground-architecture.svg) — implemented local UI and trusted adapter.
- [Playground wireframe](docs/visuals/playground-wireframe.svg) — proposed three-pane layout, recreated from the planning illustration.

Owner requested that visual artifacts from project conversations be retained in the repo. Save new diagrams and wireframes under docs/visuals, update the index and affected assets with architectural/design changes, and commit them with the handoff. These are editable documentation references; P1 was the next implementation step at that documentation turn. No application or cloud changes were made in this documentation turn.

Visual style correction (owner feedback): preserve the actual chat illustration layout, centered large typography, rounded containers and simple connectors. FIBO reference recreated from supplied screenshot; overview and lifecycle restyled to match. Keep original SVG source when available, otherwise faithful editable recreations with any updates disclosed. No code/deploy change; P1 was next at that documentation turn.


## P1 audit complete — 2026-12-03

- [Integration contract](docs/playground/P1-CONTRACT.md) and [proposed typed DTOs](docs/playground/contract.ts) are authoritative for playground implementation. Existing backend unchanged.
- Reuse Freefield route semantics, registry, Meter and runner; preserve native Modal writer and R2. Model-facing input metadata is missing; workflow graph fields alone cannot generate user-facing FIBO forms. Native history serializes, so live polling/cancel require an owner-verified read-only committed-state projection and GPU event relay. Use native spawn/reattach, stable action ID, minimal local atomic correlation journal; no second history writer, new database or automatic resubmit. Exact hash domains documented.
- FIBO 32 MiB encoded preparation-body limit, image/seed/dimension constraints, original media archival, legacy INT8 history labels and incomplete timing/metadata explicitly documented. Pre-accept cancellation is not currently supported; only expose after cooperative safety design. Real live cross-volume visibility and cancel races are P4 qualification gates.
- All 84 local tests passed; Modal native handles resolved; direct volume listing verified six checkpoint paths/sizes and a committed synthetic history snapshot; cross-language hash vector passed. CPU inspect_models calls stalled; no GPU containers at last check. P2 must verify CPU diagnostics and bridge credentials/timeout behavior before claiming service health.
- Next: P2 Next.js/Astryx local-only application shell, pin compatible dependency versions and prototype trusted native bridge. Exact path/hosting still to be chosen; no UI or runtime code implemented yet.


## P2 shell complete — 2026-12-03

- Local Next.js application: apps/playground; running production shell at http://127.0.0.1:3300 (IPv4 loopback only). Hidden Node process, logs/PID under B:/homelab/renderlab-inference/p2-server.*. This is not a boot-persistent service. Start via npm ci, npm run build, npm start from apps/playground. No new database or cloud deployment.
- Pinned Next.js 16.5.0, React 19.2.0, Astryx core/neutral theme/CLI 0.7.17, StyleX 0.19.0, Tailwind and PostCSS 4.3.5. Astryx prebuilt stylesheet cascade and Theme, Button, Badge used. Three-pane shell, dark/light switch, placeholder model modes/history/output and read-only diagnostics. Navigation is provisional and hardcoded in P2; P3 replaces it with model-owned catalog. Generation disabled intentionally.
- Server-only GET /api/diagnostics invokes fixed Python Modal bridge with 20-second timeout, no shell, safe projected response and loopback host/origin checks. Uses existing local Modal profile; direct read-only volume metadata confirmed 6/6 checkpoint files by expected sizes, and three deployed native handles resolved. This is not an execution or CPU inventory RPC health test. Previously stalled inspect_models RPC remains unverified; direct volume alternative works. No cloud secrets copied or browser exposed. No submission, active-run or media routes yet.
- Production build and typecheck passed. Headless Edge browser smoke verified model navigation, theme toggle, disabled inference, live diagnostic response and foreign Origin rejection 403, no page errors. Screenshot saved at docs/visuals/playground-shell-p2.png; keep original wireframe distinct. No GPU render or cloud changes.
- Next P3: model-owned input schema/metadata (FIBO natural prompt, edit references/mask/inspiration, BiRefNet), safe catalog route, registry-driven controls and validation. Maintain P1 typed contract and disabled inference until P4. P2's native bridge is read-only; spawn/reattach and live lifecycle still require P4 tests.
- P1 and P2 initially had non-fast-forward push rejections; remote commit 08846c4 updated only system-overview.svg. Fetched and merged it without overriding the visual edit. Local P1 0cc81ea and P2 c0a5adc retained.

## P3 model interfaces complete — 2026-12-03

- Local application still at http://127.0.0.1:3300; production process restarted, hidden Node PID/logs now B:/homelab/renderlab-inference/p3-server.*. No boot persistence.
- Model discovery is now registry-driven. FIBO model-owned form.json with schema/form.schema.json; direct BiRefNet fields derived from graph manifest. Catalog projects mode metadata, validated field conditions, variant availability, defaults and tested A10G workflow coverage. No graph bindings, credentials, raw paths or inferred staged status exposed.
- Native Astryx TextInput/TextArea/NumberInput/Slider/Selector/FileInput/CheckboxInput render generic fields. FIBO natural prompt, optional inspiration, generation size, seed randomization, steps, advanced negative prompt and manual VGL, ordered one-to-four references and conditional mask upload. BiRefNet one image. Mask painter not implemented. Audio/video transfer validation not implemented.
- GET /api/catalog and POST /api/validate local-only; bounded multipart reader, Python validation via fixed scripts, strict fields/variants, MIME/signature/size/pixels, conditional rules, dimension/area and preparation body limit. FIBO deterministic preprocessing checked using offline writer stub; no Gemini or cloud calls. Validation is not inference, no prepared graph returned. P4 must revalidate on dispatch and reuse the mapping rather than trusting a browser validation response. Current offline validation supports image models; future preprocessed model must supply compatible validator.
- Typecheck and production build passed; six workflow mappings verified by offline tests including mask/inspiration/manual VGL and invalid cases. Real headless Edge generation/four-reference/BiRefNet validation, ordering, mask visibility, disabled inference, cross-origin rejection passed with zero page errors. Screenshots docs/visuals/playground-p3-generate.png and playground-p3-edit.png. No cloud service or model changes.
- Next P4: durable local action journal, native spawn and reattach, owner-verified committed-state projection, event relay, cancellation, same-action recovery. CPU inventory RPC remains unverified. Preserve single writer, no automatic resubmission, no secret exposure; use P1 contract.

## P4 managed inference implemented — 2026-12-03

- [P4 lifecycle contract and qualification](docs/playground/P4-LIFECYCLE.md) records exact routes, safety design, all live synthetic job/run IDs and unresolved checks. No changes to Modal services or model weights.
- Local server restarted on http://127.0.0.1:3300; hidden Node process p4-server.* in B:/homelab/renderlab-inference. Generation enabled after form validation. Durable local action journal on B:, fixed trusted owner, native spawn exactly once, committed owner/claim identity projection and archive acknowledgment verification. No auto replay, no browser secrets.
- Browser status, output image and download, refresh reattachment, protected active-job event relay, specific cancellation and explicit same-action recovery route implemented. Live cancellation confirmed committed canceled; real BiRefNet and FIBO archived results verified. Current live relay uses bounded SSE observation windows; one actual progress event observed, no preview frame observed.
- 15 local playground tests, typecheck, production build passed. Initial browser harness stalled waiting for POST response, but original browser-created run succeeded; independent reattach/refresh and verified image passed. Duplicate HTTP 202, foreign-origin 403, terminal cancel refusal. All five synthetic runs cleaned via existing guarded native delete. Zero active Modal containers at last check. Screenshot docs/visuals/playground-p4-result.png.
- P4 principal live path qualified; real preview frame, real interrupted archive recovery through adapter and initial browser response timing remain P6 acceptance items. No broad completion claim. Pre-accept cancellation unsupported. Output preview/download currently image only, 24 MiB cap; P5 broader history and diagnostics pending.
- Next P5: owner-scoped committed read-only history list/get, verified archive retrieval and delete via existing guard, history browser and diagnostics. Avoid serial busy-writer polling; do not expose unrelated qualification data. Preserve P4 safety rules and P1 contract.


## P4 hotfix — 2026-12-03

Owner reported playground not working, with Modal inspect_models showing four crash-looping inputs. Logs proved a dependency mismatch: deployment with RENDERLAB_ENABLE_HF=1 bound a secret, but remote module import omitted it (2 code dependencies vs 3 deployed object IDs). Replaced environment-conditional secret declaration with the already-provisioned renderlab-huggingface secret consistently bound ONLY to inspect_models/download_pack operator CPU functions. Redeployed renderlab-inference in main, no model downloads or new services. 52 infrastructure regression tests passed. Live inspect_models RPC succeeded for birefnet, fibo-2 and fibo-2-lite, all ready. Prior CPU inventory limitation superseded. Playground diagnostics now performs a bounded representative real CPU inventory RPC plus direct checkpoint-size check.

Original owner FIBO Lite action a0621e5d-fd3d-4a5a-a5f8-c65f47513fa6 / run 20261203-155202656-29a8 / job 74206822-1ca3-474e-949c-0dc6537aca82 completed successfully, 34.3s native GPU execution; verified archive output 1177527 bytes, HTTP 200. Preserved original action and media; no repeat generation. Actual browser reattachment rendered the original output. Found status polling awaited bounded live relay, which could stall the result display; separated relay from status polling and added truthful cold-start/elapsed feedback. TypeScript and production build passed. Local server restarted at http://127.0.0.1:3300, p4-hotfix-server.* logs/PID. Diagnostic HTTP check returned ready, 6/6 checkpoint files and inventory Reachable. CPU checks can temporarily start CPU containers; no GPU render performed during this hotfix. Original dashboard queue count not separately verified. P5 next; live preview, actual interrupted-archive recovery and original POST timing qualification still pending P6.

## P5 history and diagnostics complete — 2026-12-03

- [P5 implementation and evidence](docs/playground/P5-HISTORY.md). Local production playground remains http://127.0.0.1:3300; current hidden Node logs/PID B:/homelab/renderlab-inference/p5-server-v3.*. No new cloud deploy, checkpoint download, GPU run or database.
- Owner-filtered committed history list/detail with bounded parallel reads and paginated scan; output archive size/SHA-256 and image signature verification; original reference retrieval (no persisted reference checksum); 24 MiB image-only preview/download. Native writer remains sole mutator, media/delete may wait behind busy writer. Guarded whole-run deletion requires confirmation, terminal state and claim/ack check. Recovery opens same correlated action; no automatic replay. Resolved parameter view and actual GPU/managed timings; no fabricated original prompt, prep timing or GPU type.
- Per-pack checkpoint presence/size counts plus representative CPU inventory RPC. 20 local playground tests, production build and TypeScript passed. Fixed slow history list (8.4s observed for 25 metadata paths after bounded parallelization), error:null detail HTTP 404 and initial catalog load overwriting navigation. Final real browser test passed owned history list/detail, displayed original and output images, confirmation/cancel without deleting user data, unrelated run 404, foreign-origin delete 403, per-pack diagnostics and zero page errors. Owner's saved FIBO result preserved. Screenshot docs/visuals/playground-p5-history.png masks user media and metadata. Live destructive delete through new P5 route tested only with local fake native writer; prior native delete qualified.
- Next P6: end-to-end six graph mappings, actual live preview frame, interrupted archive recovery through adapter, initial POST timing, live guarded deletion of synthetic run through P5 and verification of no unexpected GPU activation. Preserve prior Full/Lite scope limits and user media. No video/audio integration until playground qualification scope is addressed.

## P6 qualification complete within image scope — 2026-12-03

- [P6 qualification](docs/playground/P6-QUALIFICATION.md) and [six synthetic workflow results](docs/playground/p6-workflow-results.json). All six real playground HTTP workflows passed, including inspiration, masked edit, 2/3/4 refs and BiRefNet; GPU seconds 21/29.4/43.2/58.8/75/1.7, HTTP POST 2.582–4.565s. Exact original bytes, output checksums, native terminal ack and new P5 live deletion verified; preview frames from FIBO generate and edit-2. All six live synthetic runs deleted; no user media changed.
- Fixed stale archive snapshot race in action_bridge.py; no recoverable projection for a successful handle whose ack is still becoming visible; genuine completed pending archive still recoverable. Three regressions added; 23 playground tests and typecheck passed. Existing local production server invokes updated Python script per request. No cloud deploy.
- Isolated real R2 fault/recovery: partial output write followed by injected failure leaves archive_pending; same synthetic run/job recovered via actual adapter and native history child using verified synthetic GPU receipt/evidence and isolated snapshots, ack committed, exact original/output bytes verified and guarded deletion passed, zero GPU calls. No actual production outage or GPU interruption via this adapter claimed. Two initial harness startup failures did not write media; third archived an original before live guard refusal, possible orphan synthetic original with unknown prefix retained rather than guess-delete. Final run cleaned. Evidence and reproducible opt-in scripts documented in P6.
- All Modal containers scaled down (empty list). Local server remains http://127.0.0.1:3300. P1–P6 complete within tested image scope, not exhaustive variants or production faults. Next: plan video/audio model integration; additional image models per owner decisions. Preserve single Modal backend, existing model contract, and all prior exclusions.

## Post-P6 cleanup — 2026-12-03

- Owner requested loose-end cleanup, explicitly skipping automatic playground startup after WANDA reboots. See [cleanup evidence](docs/playground/CLEANUP.md). Do not configure boot persistence.
- Exact P6 orphan identified by time window, fixture SHA/size, unique unreferenced prefix; rechecked and deleted only v1/history/20261203-165705652-d0f4/input-image-1.png. Empty prefix confirmed.
- Original-reference SHA-256 and byte size now recorded independently in committed history; native and playground reads enforce them. Legacy references retain R2 metadata checksum verification; no historical rewrite. History service redeployed; local UI rebuilt and restarted at http://127.0.0.1:3300, cleanup-server.* logs/PID. 20 Node and 24 playground Python tests plus typecheck/build passed.
- Actual synthetic BiRefNet run 20261203-171326116-cd7b / job ae677e95-d3c0-4cc9-acdb-80058b60eef9 verified original manifest and archive, captured genuine GPU claim/receipt/recovery manifest and matching output, then deleted. Isolated R2 fault/recovery using those actual bytes and evidence passed in run 20261203-171455846-b1ff with same GPU job, no rerender, isolated ack, exact media and guarded delete. Does not simulate production host loss or directly interrupt production scratch archiving. Both synthetic runs removed.
- Current visible owned history empty; prior FIBO record was already tombstoned. No user data modified during cleanup. GPU worker still within its idle scale-down window at final observation.
- Next cleanup: browser POST timing qualification, history-loading performance, mask painter, live scratch quarantine relocation and bounded variant coverage review. Real provider outage/physical host failure documented external limitations. Then resume video/audio planning.

## Follow-up cleanup and qualification — 2026-12-03

- Read [CLEANUP-FOLLOWUP.md](docs/playground/CLEANUP-FOLLOWUP.md) and [browser evidence](docs/playground/cleanup-browser-results.json). Browser acknowledgment fixed and qualified (3.101 s POST headers, 3.502 s click-to-parsed acknowledgment, one POST, same action through reload). First masked Full run received 202 in 3.893 s but automation body read stalled; same run reattached, verified and deleted without replay. Mask painter supports paint, erase, clear, adjustable brush and native-size white-on-black PNG; source replacement clears stale mask. [Actual browser screenshot](docs/visuals/playground-mask-painter.png).
- History metadata scan uses bounded ordered 12-way batches; one observed 9.394 -> 7.098 s comparison, owner isolation, tombstone filtering and cursor ordering preserved. 73-entry pagination regression. 26 playground Python, 52 infrastructure Python and 20 registry Node tests passed; six-workflow registry validation zero errors/warnings, TypeScript/build/browser checks passed.
- Full A10G configured managed path: masked 1-ref and 2-ref actual runs 30.3/43.0 GPU seconds, original/output SHA-256, mask pixel evidence, verified deletion tombstones. No user media modified. Both variants validate boundary steps/seeds/dimensions and 1–4 refs offline; not exhaustive GPU parameter testing.
- Live isolated Modal scratch volume: actual production ScratchBatch relocation, injected exception after commit, fresh worker resume and third fresh mount byte/manifest verification. Ambiguous reservation retained, new epoch isolated. No production volume mount or GPU, no real outage/physical host failure. Script model-infra/qualify_scratch_volume.py --execute requires Python 3.12 and Modal. Initial version mismatch failed before executing; corrected pass.
- Runtime loopback http://127.0.0.1:3300, hidden cleanup3-server.* logs/PID. No automatic reboot startup. No new cloud deployment or weights. Preserve exclusions and single writer.
- Completed Full 3/4-reference qualification: exact synthetic runs 20261203-173958609-3330 (44.2 GPU s) and 20261203-174349222-14c6 (44.6 GPU s), all original and output bytes verified, guarded deletion passed; real preview on 4-ref. [Evidence](docs/playground/cleanup-full-multiref-results.json). Both FIBO variants now have representative 5/5 workflow graph execution coverage on the configured A10G tier (lab or archive-verified managed path). Separate registry/lab/managed-workflows.json records verified managed evidence without fabricating device telemetry; catalog shows 1/1 generate and 4/4 edit each. No active qualification job remains. Actual physical host failure/provider outage and production GPU-worker replacement remain unverified external/production limitations; exhaustive parameters/tiers are not claimed. Historical next action before batch request: plan video/audio. Superseded by the batch audit checkpoint below.

## Batch audit and documentation checkpoint — 2026-12-03

- Owner confirmed batch generation must be model-agnostic infrastructure; modes opt in, playground exposes capability. FIBO generate/edit are first planned consumers, not hardcoded infrastructure dependencies. Mask painter remains app-owned.
- [Freefield audit and proposed architecture](docs/architecture/BATCH.md): pinned upstream b9540bc7 matches upstream main at audit; Freefield uses browser 1–4 independent submissions, random seeds and per-run history. Reuse existing runner/history rather than adding another engine. Parent record, child keys, recovery/cancel/delete semantics remain design work. No runtime implementation.
- [Dashboard](docs/README.md), [documentation standard](docs/DOCUMENTATION.md) and [visual library](docs/visuals/README.md) are the new navigation surfaces. [Freefield flow](docs/visuals/freefield-batch-flow.svg), [planned RenderLab batch](docs/visuals/batch-architecture.svg) and [qualification snapshot](docs/visuals/qualification-status.svg) are editable reconstructions; status snapshot refers to 420e5ea, not the current live Git state. Old phase records retained.
- Every RenderLab project turn must record a handoff checkpoint, including read-only work. Update affected docs and illustration source. Use meaningful color and text labels, clear links and concise summaries. No runtime verification or GPU jobs during docs pass. Documentation check: 20 Markdown pages, 270 internal links and eight editable SVGs parsed, zero errors; git diff --check passed. Reproducible validator: python tools/check_docs.py.
- Next: finalize the file-level generic batch contract, shared input persistence, seed bounds, commit-before-submit, cancellation, mixed-state recovery and guarded deletion. Do not replay ambiguous children. Then implement on owner instruction. Video/audio remains deferred until batch work.
## Visual README follow-up — 2026-12-03

- Owner requested visuals in module directory READMEs themselves, not only a dashboard or links. All eight READMEs now display inline local figures/screenshots. [Infrastructure](model-infra/README.md) · [Registry](workflow-registry/README.md) · [Variants](workflow-registry/lite/README.md) · [Playground](apps/playground/README.md).
- Full prior text preserved in same-directory REFERENCE.md for each of the four module guides. New [registry flow](docs/visuals/registry-flow.svg) and [variant footprint](docs/visuals/variant-comparison.svg) are original editable documentation diagrams. [Documentation standard](docs/DOCUMENTATION.md) and validator enforce visual README presence. No runtime changes, deployment or GPU tests.
- Next: finalize generic batch contract and implement when instructed.

## Batch implementation checkpoint — 2026-12-03

- [Implementation and safety contract](docs/architecture/BATCH-IMPLEMENTATION.md); [Freefield audit](docs/architecture/BATCH.md). New model-agnostic managed_batch.py, native batch_run/get/recover/delete, registry form capability, playground count/progress/outputs/grouped history. Existing single CPU history writer/GPU/claims/R2 remain. One shared request, per-child preparation and archive copies. Stop subsequent admissions after non-success; no replay. Current-child cancellation only after acceptance; cancellation race may allow a later child. Untouched children skipped on recovery.
- History deployment passed; playground production build and browser tests passed. Server http://127.0.0.1:3300, hidden batch-server.* logs/PID, no boot persistence. No GPU redeployment. Local batch regression tests passed; see implementation docs.
- First live batch action 81b920d0-6510-43be-9179-0927e66e0d02, generation ×4, distinct seeds 2147483646/2147483647/1/2, four verified outputs and 25.1 GPU seconds. Generation guarded deletion passed. Masked single-reference batch 9fdaa621-b307-4e86-8d1c-56ae418c178c accepted (3038 ms); two-reference qualification pending at this checkpoint. [Checkpoint evidence](docs/architecture/batch-qualification-results.json). Local journal B:/homelab/renderlab-inference/batch-qualification-evidence.json and batch-qualification.* logs/PID; inspect actual state before any new dispatch. Never replay a recorded batch. No user media modified.

- Qualification checkpoint: generation and masked edit both completed, verified and deleted (25.1 and 65.1 GPU seconds respectively). Two-reference parent 32bfa901-029f-4be0-a957-043ebf1ce96e accepted in 3143 ms; inspect existing journal, never replay. Grouped history actual browser screenshot docs/visuals/playground-batch-history.png. 111 local regression tests (61 infrastructure, 30 playground, 20 registry).

### Batch qualification closure (2026-12-03)

![Batch qualification](docs/visuals/batch-qualification.svg)

Three parents, 12 children, all outputs/inputs verified. GPU totals 25.1 / 65.1 / 96.5 seconds. All three guarded parent deletions passed. Final parent 32bfa901-029f-4be0-a957-043ebf1ce96e. Journal: B:\homelab\renderlab-inference\batch-qualification-evidence.json. Local 111/111 regression tests, registry validation and production build passed. Actual browser result switching not separately verified; readback was performed through the API. Full batch execution and live batch cancellation/recovery remain unqualified. No additional backend/database or GPU service redeploy. Plan video/audio model integration on owner instruction. Full batch and live fault/cancel qualification remain limitations.

## Batch hardening checkpoint — 2026-12-03

- Shared prep is explicitly opted in by FIBO generate/edit: one provider preparation, independent graph seeds. R2 shared original scope is parent SHA-256; per-child checksum manifests remain. Native direct child deletion blocked. New immutable stop marker written by independent control-plane call; single writer retained. [Hardening](docs/architecture/BATCH-HARDENING.md).
- History app redeployed; playground rebuilt and restarted with hidden batch2-server.* logs/PID, no reboot persistence. Full generate parent c72cb0ce-76c8-436c-9b77-492b78904a8d and Full masked edit parent cd8ee231-1c66-4e8a-b235-1b5cd8e97a72 verified and deleted. Invalid 1536-square cancel fixture failed before child admission, empty parent deleted. Valid cancellation parent a48d2cd6-f171-42df-9c77-6b25f3df148d is active; journal B:/homelab/renderlab-inference/batch-hardening-cancel-valid.json. Inspect same identities; never replay. 115 local regression tests passed, build passed.

### Batch hardening closure — 2026-12-03

![Batch hardening](docs/visuals/batch-hardening.svg)

- Full generate and masked edit verified 2/2 each, one preparation call each, independently archived outputs, exact original bytes and R2 two shared originals vs four copies. Direct child deletion blocked; parents and scopes removed.
- Cancellation parent a48d2cd6-f171-42df-9c77-6b25f3df148d: durable marker and GPU relay, first child canceled, three skipped, exact deletion verified. Invalid dimensions fixture parent 21b7833e-0eba-4327-9d11-c66f427fcc1b rejected before any child, empty parent deleted; no replay.
- Controlled GPU stop parent ffb8ae23-cb90-4cf5-ba57-9ee15d93ea10: sole outstanding claim, actual worker ta-01M8YNFWJMGYD8W5BTHBMBMBHR stopped, replacement ta-01M8YNNNY5K0CSK7B62NABFA3R. Same accepted job 0baf716a-b5a6-4fd6-8939-063d69d796db and run 20261203-192046148-0761 recovered archive_pending to succeeded, parent partial and three skipped. Verified receipt/ack and exact deletion. No new render. Actual physical host loss not claimed.
- [Hardening contract](docs/architecture/BATCH-HARDENING.md) · [Machine-readable results](docs/architecture/batch-hardening-results.json). Logs/journals B:/homelab/renderlab-inference/batch-hardening-*. JSON. Deployed history service includes batch_cancel; playground process batch2-server, no boot persistence. Local 115/115 tests; production build passed. Next: video/audio planning when instructed.

## Kandinsky ImageSR candidate — 2026-12-03

![Controls reference](docs/visuals/kandinsky-imagesr-controls.svg)

- Owner chose ImageSR next: x1 Enhance, x2/x4 Upscale and creativity integer 0–8. Default x4 from reference; creativity 4 official. Full BF16 first; MIT runtime/transformer, Apache-2.0 VAE. Model pin 124c46dec91d01085e2f13cb791bb8ca04ff5722; source pin 328b8a2ea9f71b76233439f5e29f07581e754ac3. Five-file bundle 8097600164 bytes. No download or deployment.
- Candidate workflow-registry/candidates/kandinsky-imagesr-2 excluded from active registry. App-owned generic tile options and slider labels added; 118 local regression tests (67 infrastructure, 30 playground, 21 registry), typecheck and existing six-workflow validation passed; 27 Markdown pages, 440 links, 13 SVGs, eight visual READMEs, zero documentation errors. Provisional 1MP input cap. [Integration](docs/architecture/KANDINSKY-IMAGESR.md). Next: nested bundle pack support, pinned runtime isolated CPU gate, A10G smoke and browser qualification before activation. No video/audio started.

## Kandinsky bundle/runtime checkpoint — 2026-12-03

- Nested bundle staging with SHA-256 checks, strict relative paths, duplicate destination rejection and pinned node subdirectory install. Five files staged and verified; CPU node discovery and six existing graph schema checks passed. [Evidence](docs/architecture/kandinsky-imagesr-cpu-results.json). Initial wrapper import failure fixed; actual GPU gate running (imagesr-gpu.* logs and PID under B:/homelab/renderlab-inference). No production changes yet.

## Kandinsky activation checkpoint — 2026-12-03

![Qualification](docs/visuals/kandinsky-imagesr-qualification.svg)

- 10/10 isolated A10G tests, exact odd-size RGB and 1024 square ×4 -> 4096 square at 43.32s wall/12886 MiB sampled. Canonical model/workflow/pack promoted, both Modal apps redeployed; 12/12 graph configurations valid. Playground hidden imagesr-server.* process at 127.0.0.1:3300; no reboot persistence.
- Browser controls verified; one POST 202 in 3187ms, same run output displayed after reload, 11.9 GPU seconds. Fixed bounded registry-driven history parameter projection; verified original/output bytes via trusted bridge, deleted synthetic run 20261203-200144022-c208; no replay. [Browser evidence](docs/architecture/kandinsky-imagesr-browser-results.json). [GPU evidence](docs/architecture/kandinsky-imagesr-gpu-results.json). Additional managed sequence active, journal imagesr-managed.json. 69 infrastructure +32 playground +21 registry tests passed. Source cap 1MP, RGB output; representative coverage.

### Kandinsky managed qualification closure — 2026-12-03

- Native sequence x1 (10.9 s), BiRefNet (1.9 s), x2 (3.7 s), FIBO Lite (16.2 s), FIBO Full (25.6 s) succeeded and exact synthetic archives deleted. Browser ×4 (11.9 s) also verified/deleted. [Managed evidence](docs/architecture/kandinsky-imagesr-managed-results.json). Browser controls captured in docs/visuals/playground-imagesr-controls.png; result screenshot not captured, actual preview/dimensions observed. Two harness reattachments encountered history projection gap and status timeout; corrected projection and used original identity for readback/deletion. No replay. 122/122 tests. Source cap 1MP/24 MB; RGB output. Full BF16 only; no extra GPU or execution engine. No video/audio work started.

## D4 restart — 2026-12-05

Previous wireframes and screen designs withdrawn. No active Stitch project or approved wireframes. [New process](docs/studio/WIREFRAMES.md) and [approved brand foundations](docs/visuals/studio-interference/README.md). Prior Git commits remain historical only; never restore or reuse old layouts. Backend qualification and production restrictions unchanged.

Reset verification: 207 obsolete design files removed from active tree; 44 Markdown pages, 789 links, 40 SVGs, 10 visual READMEs, zero errors. Approved token checks 42/42. No application source modified.
