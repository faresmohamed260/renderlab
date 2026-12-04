# Creative app abstraction — proposed migration

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [Freefield audit](FREEFIELD-COMPARISON.md) · [Visual library](../visuals/README.md)

**Direction:** owner wants to adapt Freefield's app model. The existing playground is a temporary developer qualification client, never the permanent studio. The detailed migration below is a proposal, not an implemented or approved file/schema contract.

![Proposed creative app architecture](../visuals/renderlab-app-architecture.svg)

## Source audit

Freefield's pinned [Create Image](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/apps/create-image/app.json), [Edit Image](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/apps/edit/app.json), [Relight](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/apps/relight/app.json) and [Upscale](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/apps/upscale/app.json) manifests were reread. Each declares id/name/section, graph, inputs/bindings, outputs, model pack/dependencies, credits and test metadata. Its [template generator](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/tools/template_apps.py) derives app folders from base pipelines and prompt/preset bindings. It does not require a separate server per app or promise interchangeable model support per app.

RenderLab already has seven executable manifests under workflow-registry/apps, three model families, model-owned form modes and preparation, and the shared managed runner. The current playground projects the model/mode catalog. Keep that developer capability; do not turn it into the final studio.

## Proposed ownership

| Layer | Responsibility |
|---|---|
| Creative app | Stable app ID, name, category, description, user-facing form, defaults, allowed model implementations and workflow routing |
| Model | Model-specific preparation and capabilities; weights and variants through existing registry/packs |
| Workflow | Existing executable graph, native inputs, bindings, outputs and dependencies |
| Shared infrastructure | Trusted validation, execution, durable batch, claims, ownership, recovery, R2 and history |

Proposed permanent app definitions under apps/creative/<id>/ (manifest and form/presets as needed); keep apps/playground as an explicitly temporary dev client and keep workflow-registry/apps as existing execution manifests. Do not move or rename qualified workflow IDs just for aesthetics. Exact location/schema subject to owner review. No duplicate graph, pack or model weights. Later a product frontend can consume the same app catalog. An app is a declarative tool, not a new deployable service.

| App ID (proposed) | Existing execution |
|---|---|
| create-image | FIBO generate |
| edit-image | FIBO edit 1–4, routed by reference count |
| remove-background | BiRefNet remove-background |
| enhance-upscale | Kandinsky x1/x2/x4 |

Freefield normally maps one app to one workflow; routing multiple compatible workflows through one app is a deliberate RenderLab extension for FIBO reference-count routing and future model options. Do not invent a universal parameter schema or assume every model supports every field. Existing model-specific validation and limits remain authoritative; separate common app fields from implementation-specific options, with explicit bindings and resolved defaults. Start with one model implementation per app.

## Migration sequence

1. Define and validate a small app contract and build a read-only app catalog from the four existing capabilities. Avoid copying entire forms or graph definitions.
2. Move user-facing field descriptions/defaults into a single canonical app-facing contract (reuse existing form definitions where practical); retain model-owned validation, preparation and executable graph bindings. Test capability and reference routing, masks, exact scale/creativity, variant and batch restrictions.
3. Add trusted app-based submission resolution above the existing managed runner. Validate app/model/workflow/variant and inputs server-side; preserve legacy model/mode clients. Record resolved app identity alongside existing model/workflow IDs in new history records; never rewrite historical claims, keys or archives. Include app identity in new request correlation as appropriate; no replay.
4. Adapt only the developer testing surface necessary to exercise the app contract, retaining direct model diagnostics. Verify compatibility with existing workflows, batch, archive, recovery and old history; qualify representative app submissions and update docs.
5. Add Freefield-style derived template apps/presets after the core contract is stable; publish reviewed examples later. Build the permanent studio separately, after owner direction. Video/audio and additional models can then extend the same app abstraction.

No new runtime/deployment/database, no product UI redesign, no paid GPU tests or code changes this discussion turn. The app-first direction is owner requested; exact file paths, routing contract, app names and sequencing are proposed decisions. Await implementation instruction. Earlier CI recommendation remains relevant as a regression gate.
## A1 readiness checkpoint — 2026-12-04

| Check | Result |
|---|---|
| Baseline before documentation update | 747c3c0; clean main matching origin/main |
| Local regression suites | 122/122 passed (69 infrastructure, 32 playground, 21 registry) |
| Registry and stored node schemas | Seven workflows, zero errors/warnings; 14 node definitions, zero graph problems |
| Documentation validation | Zero errors |
| Live Modal state | Two production deployments, zero tasks and zero containers; no live ephemeral apps |

**Ready for A1.** No blocking leftover found. Comprehensive CI remains a recommended companion to A1: extend the automated gate to cover the new app contract, existing infrastructure and playground tests, and appropriate offline build/schema checks. Do not require paid GPU jobs in routine CI. Physical host/provider outage, live production scratch relocation, exhaustive device/parameter qualification and separate browser cancellation-click qualification remain known nonblocking boundaries. Video/audio, templates and the permanent studio are later work. No inference, deployment or implementation changes during this check. Await owner instruction to begin A1; settle canonical app definitions, identity and ownership without duplicating model forms or renaming qualified execution IDs.
