# RenderLab vs. Freefield — December 4, 2026

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [Earlier batch audit](BATCH.md) · [Visual library](../visuals/README.md)

**Source audit, not a new implementation or GPU qualification.** RenderLab baseline e3ea17d; upstream main verified against GitHub at b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb (November 30, 2026). Upstream is unchanged from the previous audit. The comparison is of the main Freefield studio repository, not its separate ComfyUI extension.

![Workflow inventory comparison](../visuals/freefield-current-comparison.svg)

## Already implemented — do not rebuild

| Capability | RenderLab evidence |
|---|---|
| Manifest-driven registry, node discovery and model packs | [Registry](../../workflow-registry/README.md) |
| Diagnostics, downloads, variants, unified CLI, import and GPU lab | [Operator guide](../../model-infra/README.md), [CLI](../../workflow-registry/server/cli.ts), [Importer](../../workflow-registry/tools/import_workflow.py), [Lab](../../workflow-registry/run-lab.py) |
| History, mask drawing, image forms and progress | [Playground](../../apps/playground/README.md) |
| Persistent batch parent, deterministic child identities, shared preparation and storage, durable stop and recovery | [Batch hardening](BATCH-HARDENING.md) |
| Nested checksum-pinned model bundles | [ImageSR qualification](KANDINSKY-IMAGESR.md) |

RenderLab has stronger documented managed batch/claim/archive safeguards than the corresponding Freefield paths inspected. This is a feature-level observation, not a general performance or reliability ranking. Freefield has its own history and job resumption.

## Remaining gaps and priorities

| Priority | Gap | Actual difference and recommendation |
|---|---|---|
| P1 | Video/audio end-to-end | Registry/history recognize media types, but playground validation explicitly permits image only and output preview is image-only, capped at 24 MiB; current preparation envelope is 32 MiB. Add safe typed validation, scalable upload/download, playback, archive checks and representative video/audio model qualification on Modal. |
| P1 | CI coverage | Current registry.yml checks manifests, stored node schemas, Node and lab tests. It does not run all model-infra/playground/model-owned tests, playground typecheck/build, docs or CPU ComfyUI prompt validation in CI. Adapt upstream CPU validation and expand local CI without paid GPU jobs by default. |
| P2 | Reusable creative templates/presets | Existing importer drafts workflows; no comparable template generator or published template catalog found. Adapt upstream template pattern to model-neutral base workflows and preset overlays, not duplicate inference engines. |
| P2 | Lab-to-studio publication | Existing isolated lab and review tooling; no equivalent reviewed example publisher and example reload in studio found. Publish approved synthetic inputs/outputs/settings, timings and measured memory. Optional explicit operator-run queue; no autonomous spending. |
| P2 | Richer workflow/model catalog | Current registry already supports model details, readiness, packs and diagnostics. Freefield presents app examples, licenses, VRAM by phase, install/run commands, model download progress and workflow export in studio. Surface relevant existing metadata rather than create another registry. |
| P3 | History reuse and comparisons | RenderLab can inspect, download, attach and delete verified history; no equivalent full Recreate/Use In, side-by-side or wipe comparison, rich media viewer or synchronized video playback found. Adapt after multimodal media contract. Recreate is a new intentional action only, not retry of an uncertain request. |
| P3 | Final studio/product UI | Freefield has Explore, search/navigation, app galleries, visual option previews and persistent form settings. RenderLab intentionally uses an internal playground; defer polished studio to product phase with product auth/access control (RenderLab roadmap, not asserted as upstream parity). |
| Owner-selected | Catalog expansion | Freefield has 120 manifests, 119 ready per upstream README, including 72 templates; RenderLab 7 registered graphs across FIBO, BiRefNet and Kandinsky. Select capabilities/models by usefulness and cost rather than blindly porting 120 apps. Candidate areas: image utilities/control, video creation/edit/motion/VFX, music/voice/SFX. |

## Evidence

- Upstream [README at audited revision](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/README.md) and [apps tree](https://github.com/neuregex/freefield/tree/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/apps): 120 app manifests counted from recursive tree; README readiness and template counts, upstream lab reports 48 runs and 710/733 successful cases (historical, not independently rerun).
- Upstream [template generator](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/tools/template_apps.py), [example publishing](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/lab/publish.py), [lab queue](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/tools/lab_queue.py).
- Upstream [workspace/recreate/use-in](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/web/js/workspace.js), [comparison](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/web/js/compare.js), [media](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/web/js/media.js), [catalog](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/web/js/catalog.js).
- Local [form validator](../../apps/playground/tools/form_validate.py), [action bridge](../../apps/playground/tools/action_bridge.py), [history panel](../../apps/playground/app/history-panel.tsx), [history implementation](../../workflow-registry/server/history.ts), [current CI](../../.github/workflows/registry.yml), [lab review](../../workflow-registry/lab/review.py).

## Scope and next decision

Exclude RunPod, Vast.ai, local GPU inference, custom quantization, usage limits, billing, subscriptions and reboot persistence per owner decisions. GPU tier selection remains an optional future Modal-only feature, not required now; existing qualification and configured tier remain. Actual physical host/provider outage and exhaustive parameter coverage remain unverified. No feature implementation, inference, service change, or regression rerun during this audit. Live Modal check: two deployed production apps, zero containers. Prior test evidence remains historical.

Recommendation: expand the automated CI gate first, then plan the generic video/audio media contract and first representative model(s). Follow with template/example publication and later studio UX. Await owner decision before implementation.
## App-centric abstraction discussion — 2026-12-04

![Freefield app-centric abstraction](../visuals/freefield-app-abstraction.svg)

Owner observed that Freefield organizes its studio and repository around creative apps/tools, rather than around model names. The existing RenderLab registry already has apps/*/app.json and workflow.api.json; the playground projects model/mode navigation from the model catalog. A creative tool could instead be the user-facing abstraction over one or more registered model workflows. This is a conceptual distinction, not an approved repository restructure, new app schema, model selection contract or frontend redesign. Keep the shared inference infrastructure and model-owned preparation. No code or runtime changes requested; await owner direction.
