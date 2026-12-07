# RenderLab vs. Freefield — post-A6 audit, 2026-12-04

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [Earlier batch audit](BATCH.md) · [Visual library](../visuals/README.md)

**Source comparison, not new implementation or GPU qualification.** RenderLab main a681ee4b6cc28dc01b061286e159ebc4b9e48097, clean and matched to origin/main at audit start. Freefield main b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb (2026-11-30), verified unchanged via GitHub commits endpoint and complete recursive tree. The previous pre-A1 report is available at [e3ea17d-era audit](https://github.com/faresmohamed260/renderlab/blob/a681ee4b6cc28dc01b061286e159ebc4b9e48097/docs/architecture/FREEFIELD-COMPARISON.md). Current findings supersede its pending A1–A6 and CI recommendations.

![Post-A6 comparison](../visuals/freefield-post-a6-comparison.svg)

## Inventory and closed gaps

| Capability | RenderLab today | Freefield |
|---|---|---|
| Creative app catalog | 4 base + 4 derived; native API | 120 manifests, 119 ready per README |
| Templates | 4 derived entries, no graph copies | 72 template apps per README |
| Model coverage | 3 model families, 7 execution graphs | Image, video, VFX and audio; not 120 distinct models |
| Model packs, variants, diagnostics, download tracking, CLI/import | Implemented | Implemented |
| GPU lab and review | Implemented, measured compatibility evidence | Implemented, published examples |
| Batch/history | Durable owner-scoped reservation, shared preparation, archive/claim recovery | Browser batch submission, history and job resumption |
| CI | 187 prior passing tests; expanded offline gate, clean playground build/typecheck, CodeQL | Manifest tests/typecheck, generated catalog consistency, fresh CPU ComfyUI validation |
| Studio | Temporary model-first developer client; no permanent studio | Full app-first studio |

The app abstraction, template compiler and expanded automated regression gate are complete within their qualified scope. Do not reopen A1–A6. RenderLab has additional managed durability safeguards in the inspected paths, not evidence of universally superior performance or reliability. Freefield readiness and lab statistics (48 historical runs, 710/733 successful cases) are upstream reported, not independently rerun.

## Remaining gaps, ranked

| Priority | Gap | Concrete difference / proposed adaptation |
|---|---|---|
| P1 | Multimodal media contract | Current shared form_validation requires image type and validates PNG/JPEG/WebP; encoded request max 32 MiB; temporary history bridge recognizes image MIME only, max 24 MiB. Registry/history have video/audio type support but no end-to-end app qualification. Implement typed media validation, duration/resolution/size limits, safe transfer and verified original/output storage without giant base64 requests; retain current image compatibility. |
| P1 | First video/audio model integration | Freefield has text/image-to-video, motion, video editing/VFX, music, speech/dubbing and sound effects. RenderLab has no qualified video/audio creative app. Select a representative Modal-compatible model/workflow per medium with explicit license, resource/cost and compatibility qualification. Do not port the whole upstream catalog. |
| P1 | Fresh CPU workflow validation and generated consistency in CI | Current gate uses stored node definitions and extensive offline suites; actual ComfyUI CPU validation exists via fresh_schemas.py --remote-validate but is not routine CI. Upstream validate.yml boots a pinned CPU ComfyUI and checks all graphs/lab cases with placeholders, typechecks registry and checks generated packs/VRAM map. Adapt a reproducible CPU-only lane, registry typecheck and relevant generated-artifact checks; no paid GPU jobs on ordinary pushes. |
| P2 | Lab-to-app example publication | Lab and review exist, but no equivalent publisher/index of reviewed, reloadable examples and per-option previews found. Add explicit approval, verified synthetic/licensed media, parameter snapshots, timing/VRAM and app/model/variant/revision lineage. Freefield's publisher selects successful examples and tracks quality marks; RenderLab should distinguish successful execution from approved aesthetics. |
| P2 | App-facing catalog richness | Current native app_catalog exposes projected inputs, variants, outputKinds and routing; packs/diagnostics/lab contain additional data. Expose relevant license/size, measured GPU compatibility, provenance, examples and readiness through shared contract; avoid duplicating metadata and leaking internal operator credentials. |
| P2 | Operator lab queue | Existing lab sharding and opt-in qualification harnesses; no equivalent durable directory job queue with per-day/job case caps found. Optional controlled operator queue, explicit spend approval; no autonomous GPU spending or product billing. |
| P3 (studio) | Recreate / Use In and comparison | Freefield reloads examples/history into forms, routes results into compatible apps, compares images side-by-side/wipe and videos with synchronized playback. RenderLab has image history, preview, attach/download/delete and durable recovery; no complete product-facing app reuse/comparison UX. Define new intentional action semantics, never replay unknown jobs. |
| P3 (studio) | Explore, galleries, navigation, richer viewers and localization | Freefield has app-first forms, search/categories, featured apps, option media previews, persistent workspace settings, localized UI, model-download status and How it works panels. RenderLab playground is deliberately temporary. Build these in future permanent studio only; product auth/access control is our own roadmap, not a claim of upstream parity. |
| Owner-selected | Catalog breadth and quality | 8 RenderLab apps versus 120 upstream manifests, many are preset templates rather than unique models. Add capabilities selectively. Current four templates have representative functional qualification, not aesthetic sign-off; review examples before presenting as polished tools. |

## Recommended next sequence (proposal only)

1. Close the remaining CPU CI reproducibility gap; reuse existing validator and stored schema contracts.
2. Design the shared video/audio input/output and archive transfer contract.
3. Qualify one useful video model/app and one audio model/app on Modal, with explicit owner selection and budget.
4. Add reviewed lab-example publishing and catalog enrichment; optional operator lab queue.
5. Build studio UX, app chaining/recreate and comparison in the separate product phase.

No additional hosting, RunPod/Vast.ai/local GPU, custom quantization, usage limits, billing/subscriptions or automatic reboot persistence. Freefield is open-weight workflow-first (no API/partner nodes); RenderLab FIBO natural-prompt preparation uses Gemini, an intentional current dependency rather than a requested parity gap. Preserve model licenses and the existing personal research scope. Dynamic GPU tier selection and physical provider/host outage testing are optional/unverified, not blockers for the proposed work. No feature implementation authorized by this audit.

## Source evidence

- [Freefield README](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/README.md), [app tree](https://github.com/neuregex/freefield/tree/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/apps) and [template generator](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/tools/template_apps.py).
- [Upstream CPU CI](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/.github/workflows/validate.yml), [example publisher](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/lab/publish.py), [lab queue](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/tools/lab_queue.py).
- [Workspace](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/web/js/workspace.js), [compare](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/web/js/compare.js), [media](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/web/js/media.js), [catalog](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/web/js/catalog.js).
- RenderLab [A5](A5-QUALIFICATION.md), [A6](A6-TEMPLATES.md), [security](SECURITY-REMEDIATION.md), [app catalog](../../model-infra/creative_apps.py), [shared validation](../../model-infra/form_validation.py), [history bridge (historical)](https://github.com/faresmohamed260/renderlab/blob/df0069f/apps/playground/tools/history_bridge.py), [registry history](../../workflow-registry/server/history.ts), [CI](../../.github/workflows/registry.yml), [CPU validator](../../workflow-registry/tools/fresh_schemas.py), [lab review](../../workflow-registry/lab/review.py), [batch safeguards](BATCH-HARDENING.md).

Local app catalog validation rerun: eight valid apps. No full regression or GPU rerun for this documentation audit; 187/187 and zero alerts are last A6 qualification evidence, not new test results. Live Modal inspection found two deployed apps, zero tasks/containers and zero ephemeral apps.

## App-centric abstraction discussion — 2026-12-04

![Freefield app-centric abstraction](../visuals/freefield-app-abstraction.svg)

Historical pre-A1 discussion: owner observed that Freefield organizes its studio and repository around creative apps/tools, rather than around model names. The existing RenderLab registry already has apps/*/app.json and workflow.api.json; the playground projects model/mode navigation from the model catalog. A creative tool could instead be the user-facing abstraction over one or more registered model workflows. This is a conceptual distinction, not an approved repository restructure, new app schema, model selection contract or frontend redesign. Keep the shared inference infrastructure and model-owned preparation. No code or runtime changes requested; await owner direction.

**2026-12-06 frontend retirement:** References to the previous temporary client, browser qualification and design plans above are historical; that frontend is removed. Native contracts and historical backend qualification evidence remain valid within their documented scope. The current Stitch frontend has not been integrated; the earlier Freefield frontend plan is superseded. [Cleanup record](FRONTEND-RETIREMENT.md).
