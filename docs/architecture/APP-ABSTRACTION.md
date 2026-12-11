# Creative app abstraction — migration

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [Freefield audit](FREEFIELD-COMPARISON.md) · [Visual library](../visuals/README.md)

**Direction:** the existing Freefield-derived app model remains the backend foundation. The former developer playground has been retired; the current UI is being designed externally in Google Stitch, with integration not yet started. A1–A6 are complete within documented qualification scope; eight apps (four canonical, four derived) use seven execution workflows. Earlier checkpoints remain historical context.

![Proposed creative app architecture](../visuals/renderlab-app-architecture.svg)

## Source audit

Freefield's pinned [Create Image](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/apps/create-image/app.json), [Edit Image](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/apps/edit/app.json), [Relight](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/apps/relight/app.json) and [Upscale](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/apps/upscale/app.json) manifests were reread. Each declares id/name/section, graph, inputs/bindings, outputs, model pack/dependencies, credits and test metadata. Its [template generator](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/tools/template_apps.py) derives app folders from base pipelines and prompt/preset bindings. It does not require a separate server per app or promise interchangeable model support per app.

RenderLab already has seven executable manifests under workflow-registry/apps, three model families, model-owned form modes and preparation, and the shared managed runner. Headless model-form qualification remains available without a frontend.

## Ownership (implemented through A1–A6)

| Layer | Responsibility |
|---|---|
| Creative app | Stable app ID, name, category, description, user-facing form, defaults, allowed model implementations and workflow routing |
| Model | Model-specific preparation and capabilities; weights and variants through existing registry/packs |
| Workflow | Existing executable graph, native inputs, bindings, outputs and dependencies |
| Shared infrastructure | Trusted validation, execution, durable batch, claims, ownership, recovery, R2 and history |

Permanent app definitions are under apps/creative/<id>/ (manifest and form/presets as needed); retain headless qualification utilities in model-infra/qualification and keep workflow-registry/apps as existing execution manifests. Do not move or rename qualified workflow IDs just for aesthetics. Current manifest and template schemas are in [apps/creative](../../apps/creative/README.md). No duplicate graph, pack or model weights. Later a product frontend can consume the same app catalog. An app is a declarative tool, not a new deployable service.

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

**Historical pre-A1 checkpoint (superseded).** No blocking leftover found. Comprehensive CI remains a recommended companion to A1: extend the automated gate to cover the new app contract, existing infrastructure and playground tests, and appropriate offline build/schema checks. Do not require paid GPU jobs in routine CI. Physical host/provider outage, live production scratch relocation, exhaustive device/parameter qualification and separate browser cancellation-click qualification remain known nonblocking boundaries. Video/audio, templates and the permanent studio are later work. No inference, deployment or implementation changes during this check. Await owner instruction to begin A1; settle canonical app definitions, identity and ownership without duplicating model forms or renaming qualified execution IDs.

## A1 implementation — 2026-12-04

![Implemented A1 contract](../visuals/creative-app-contract.svg)

| Phase | Status |
|---|---|
| Expanded CI gate | 🟢 Implemented; local and full GitHub CI passed |
| A1 contract/schema and read-only catalog | 🟢 Implemented and locally tested |
| A2 app registrations | 🔵 Next; zero production app manifests |
| A3–A6 routing, submission/history, qualification and templates | 🟢 Complete within documented qualification scope |

### Canonical contract v1

[Schema](../../apps/creative/schema/app.schema.json) · [Catalog validator](../../model-infra/creative_apps.py) · [Shared forms](../../model-infra/model_forms.py) · [Tests](../../apps/creative/tests/test_contract.py) · [App namespace](../../apps/creative/README.md).

| Field | Ownership |
|---|---|
| version, id, name, description, category, status | Creative app; stable slug convention, directory must match ID |
| defaultImplementation | Selects one declared implementation |
| implementations[].id | Stable ID within the app, independent from model ID |
| modelId, modeId, workflowIds | Existing model ownership; complete exact mode graph set, not arbitrary paths |
| form | model-mode (inherits canonical fields, defaults, constraints and batch capability) |
| variants, defaultVariant | Allowed subset of existing declared variants; default must be allowed |

Selected category is an output media kind; every implementation must support it. Each implementation has its own inherited form, not a universal parameter mapping. Existing model forms (or graph-derived fallback for BiRefNet) are authoritative. No duplicated form or graph JSON, arbitrary endpoints or secrets, or user-supplied owner field. App IDs and implementation IDs are separate from existing model/mode/workflow IDs; run ownership and request identity remain unchanged in A1. Explicit app-level field overrides and templates are deferred. Ready denotes registered workflow status, not GPU availability. The catalog computes a deterministic SHA-256 revision of projected app/form data, not weights or live deployments. No submission API yet. All four intended capabilities tested as synthetic fixtures; production catalog intentionally empty.

### CI regression gate

[Workflow](../../.github/workflows/registry.yml) · [Python runner](../../tools/check_regressions.py) · [Pinned test dependencies](../../tools/requirements-ci.txt). Push, pull request and manual execution; no path filters. At the A1 checkpoint, two independent Linux jobs ran: contract/regression validation and fresh playground npm install/build/typecheck. The latter is retired; the linked workflow is the current backend-only gate. Python 3.12 and Node 22 in CI. Routine checks use mock/local tests and stored object_info, no secrets, paid GPU runs, live Modal calls or real cloud ComfyUI prompt validation.

| Local suite | Passed |
|---|---:|
| Infrastructure | 69 |
| Playground Python | 32 |
| A1 synthetic contracts | 10 |
| Lab | 5 |
| FIBO model-owned preparation | 8 |
| Node registry | 21 |
| Total | 145/145 |

Seven workflow manifests and fourteen stored node schemas validated without errors; no live inference or runtime deployment changes. Local Windows Python 3.10.6 and Node 25.2.1 used for regression run; Full GitHub workflow success confirmed at closeout. No A2 registrations or frontend redesign. Next: A2 on owner instruction.

### CI closeout

[GitHub run 47240940065](https://github.com/faresmohamed260/renderlab/actions/runs/47240940065) at eb75111 completed with success, covering the offline contracts/regression job and clean playground npm install/build/typecheck job. [Recorded evidence](a1-ci-results.json). Manual dispatch was used after no immediate push-triggered run was visible. Individual job-list API intermittently returned HTTP 502; overall run result confirmed via run endpoint. Separate Windows archive-based build attempt omitted the tracked docs/playground/contract.ts and failed type checking for that reason; it was not a full checkout and is not counted as a passed local build. Full GitHub checkout succeeded. No production changes or GPU calls. Remaining A2–A6 work is explicitly outside this turn.

## A2 and A3 implementation — 2026-12-04

![Creative app routing](../visuals/creative-app-routing.svg)

| App | Implementation ID / model | Mode | Workflow IDs | Variants (default first) |
|---|---|---|---|---|
| [create-image](../../apps/creative/create-image/app.json) | fibo-2 | generate | fibo-generate | Lite, Full |
| [edit-image](../../apps/creative/edit-image/app.json) | fibo-2 | edit | fibo-edit-1 through fibo-edit-4 | Lite, Full |
| [remove-background](../../apps/creative/remove-background/app.json) | birefnet | birefnet-remove-background | birefnet-remove-background | Full |
| [enhance-upscale](../../apps/creative/enhance-upscale/app.json) | kandinsky-imagesr-2 | upscale | kandinsky-imagesr-upscale | Full |

A2 registers four canonical ready manifests, with one implementation per app and exactly the seven previously qualified execution graphs. Stable initial implementation IDs use existing model IDs; app IDs are separate. No graph, pack, weight, model-mode, history or batch IDs changed. The catalog revision is computed from projected forms and declarations, not deployment state.

### A3 request and result

[Resolver](../../model-infra/creative_routing.py) · [Shared validation](../../model-infra/form_validation.py) · [Routing tests](../../apps/creative/tests/test_routing.py).

Request requires appId, values and files. Optional implementationId, variant, batchCount and catalogRevision select a declared implementation/variant, constrain count, and optionally reject stale catalogs. Defaults are resolved server-side. Reject all unknown envelope properties, draft apps, invalid IDs, disallowed variants, untrusted workflow/model/mode/owner/key overrides, invalid fields, bad media and unsupported batches. Inherited model controls and constraints remain canonical. FIBO preparation dry-run with offline writer selects the graph from reference count; direct mode must have exactly one workflow. Both routes check the selected workflow against the registered mode and app allowlist.

The Python resolver returns contractVersion, catalogRevision, appId, implementationId, modelId, modeId, workflowId, variant, batchCount, validation facts and modelRequest (exact legacy validated native model request, including original bytes). CLI prints route facts without modelRequest. No cloud calls, durable action ID, archive writes, admission or inference. The existing temporary playground validation now calls the shared module and preserves its legacy response/dispatch shapes. Real A4 preparation must check the actual selected workflow against this route/allowlist before GPU admission; preserve trusted owner, idempotency, batch and recovery contracts. No runtime enforcement claim yet.

### Regression evidence

| Suite | Passed |
|---|---:|
| Infrastructure | 69 |
| Temporary playground | 32 |
| Creative contracts and routes | 23 |
| Lab | 5 |
| FIBO preparation | 8 |
| Registry Node tests | 21 |
| Total | 158/158 |

Offline tests cover all seven workflow routes, Full/Lite edit branches, all 27 scale/creativity combinations, original reference ordering, optional masks, inspiration, manual VGL route parity, FIBO batch 1–4, nonbatch restrictions, synthetic multi-implementation selection/narrowing, stale catalog and invalid envelope/media rejection, and exact parity with the legacy model request. Registry 7/7; stored nodes 14/14; docs pass. The initial CLI smoke on a PowerShell pipe failed due to UTF-8 BOM; fixed and retested with BOM input. No live Modal inference or deployment, no product UI redesign, no A4–A6 changes. GitHub push-triggered CI completed successfully: [run 47246407978](https://github.com/faresmohamed260/renderlab/actions/runs/47246407978) at 6769cc9, both offline contract/regression and clean playground build/typecheck jobs passed. [Recorded evidence](a2-a3-ci-results.json). A2 and A3 closed; A4 awaits owner direction.

## A4 scope clarification — 2026-12-04

Owner asked what A4 includes. A4 is the trusted app-based submission and history integration phase, not a new inference engine or permanent studio. Proposed acceptance scope:

- Accept appId, optional implementationId/variant/batchCount/catalogRevision, values and files through a trusted submission entrypoint. Resolve on the server using A3; never trust a client-supplied native plan, workflow, owner or claim key. Validate actual preparation output against the resolved route before GPU admission.
- Persist resolved app/implementation identity and route revision with the existing durable action, then use existing native single-run and batch paths, stable keys, archive and recovery. Preserve original request identity across retries/recovery; changed requests must not silently reuse a claim. No automatic replay of uncertain work.
- Include app/implementation identity in new history records (including batch parent/children as appropriate), retain existing model/workflow/variant metadata and verified media. Legacy entries and direct model requests remain supported without retroactively rewriting archives.
- Add offline regression coverage for route mismatch, stale catalog, owner isolation, duplicate/recovery semantics, batch propagation and legacy compatibility. Minimal developer-client changes only as required to exercise the contract; broader managed/live compatibility qualification is A5. Exact API envelope and storage changes require implementation-time audit.

A4 is not started. No new tests, runtime changes, deployments or GPU calls during this scope discussion. A5 remains qualification, A6 templates; no permanent studio, video/audio expansion or extra backend in A4.

## A4 implementation — 2026-12-04

![Trusted creative app execution](../visuals/creative-app-execution.svg)

[Trusted app actions](../../model-infra/creative_execution.py) · [Native service](../../model-infra/history_app.py) · [Actual preparation guard](../../workflow-registry/server/creative-route.ts) · [Lifecycle tests](../../model-infra/test_creative_execution.py) · [CPU smoke harness](../../archive/model-infra/qualify_a4_cpu.py).

### Native operator/server API

Use the existing authenticated Modal history_action function. No additional public HTTP service, no frontend authentication change. The trusted caller supplies owner and stable key; the untrusted form request contains only A3 fields, never a prepared graph or owner override.

| Action | Additional fields | Result |
|---|---|---|
| app_catalog | owner | Current app definitions and catalog revision |
| app_validate | owner, request | Validated route facts without native input bytes; no reservation or GPU |
| app_run | owner, key, request | Committed route, status and single run or batch parent metadata; use spawn for long actions |
| app_get | owner, key | Existing committed app action view or null |
| app_recover | owner, key | Recover only original existing run/batch, never re-resolve or render again |

The request body is the A3 envelope: appId, values, files, optional implementationId, variant, batchCount, catalogRevision. Strict top-level fields; reject caller creative/prepared/model/workflow overrides. This is a trusted native operator interface, not a browser-facing authentication contract. For example, from a trusted Python environment:

`python
import modal
service = modal.Function.from_name('renderlab-history', 'history_action', environment_name='main')
request = {'appId': 'create-image', 'values': {'instruction': 'A blue cube'}, 'files': {}}
# Read-only; does not render.
route = service.remote({'action': 'app_validate', 'owner': 'trusted-owner', 'request': request})
# A5 will qualify valid submissions via app_run using a unique, durable key.
``n
### Durable admission and history

The same single CPU writer commits /history/app-actions/<owner-key-hash>.json before actual remote preparation or GPU admission. It stores only owner/key, resolved route, canonical request SHA-256, and reserved batch child keys; no raw form payload or original media. Identical retries return the original record even if the catalog changed; any changed canonical request with the same key is rejected. An interrupted reservation without a committed run or parent returns reserved and is not replayed. Existing legacy run/batch keys, child reservations and accepted/refused claim records block app reuse, while legacy submissions cannot claim reserved app keys/children. Recovery remains owner scoped. The native response preserves the existing run ID and batch parent/key. Existing get/list/file/delete and batch_get/batch_recover/batch_delete/cancel still work with the original keys/IDs.

Real prepared model ID, exact predicted workflow ID and variant must match the trusted route at the Node history service and runner before admission. Shared batch preparation has an additional check before child invocation. Persist creative metadata on existing run records, batch parent and child slots; preserve legacy app field as executable workflow ID. Metadata includes contractVersion, catalogRevision, appId, implementationId, modelId, modeId, workflowId, variant, batchCount and requestHash. Legacy records omit it and are not rewritten. Existing owner hash, idempotency claim, R2 key, archive, cancellation, recovery and tombstone rules remain unchanged. New app single-run status with a job requires exact accepted claim, ack identity and output manifest; if proof is missing, app_get reports archive_pending without outputs and app_recover uses the original recovery path. Batch parent success relies on the existing per-child archive acknowledgment and new route identity checks. App reservation tombstones are retained to prevent replay even after media deletion. Temporary history bridge adds only validated app/model/implementation/mode identifiers, never request hash; no product UI redesign.

### Verification and scope

174/174 offline regressions (83 infrastructure, 33 playground, 23 creative, 5 lab, 8 model preparation, 22 registry); includes 14 new lifecycle tests, Node actual-prepared mismatch before admission and archive recovery, and playground history identity projection. Seven registered workflows and fourteen stored node schemas remain valid. CPU history deployment only; existing inference deployment untouched. Initial native CPU smoke passed all 7 routes, 4-app catalog, unknown action/recovery, legacy owner-isolated empty list, invalid app and forged route rejection. Final redeployment adds the terminal acknowledgment guard; final native inspection passed 7/7 routes and all rejection/read-only checks. [Native CPU evidence](a4-cpu-results.json). Push-triggered GitHub CI [run 47248586741](https://github.com/faresmohamed260/renderlab/actions/runs/47248586741) at 77e7fc7 passed both jobs. [CI evidence](a4-ci-results.json). A4 implementation closed; A5 live compatibility qualification pending. No valid app_run invoked on Modal, no new paid GPU tests or live R2 writes; A5 must qualify actual app-based single/batch renders, cancellation, interruption, history and archive readback, including legacy production smoke. No A6 templates or permanent studio work.

## A5 live compatibility qualification — 2026-12-04

[Full qualification report](A5-QUALIFICATION.md) · [Evidence](a5-qualification-results.json). Twelve app single-run configurations covering all four apps and seven workflows; four Full batch children with shared preparation, live Lite cancellation, exact committed archive recovery and fail-closed uncommitted worker interruption. Fresh legacy native compatibility passed. All verified synthetic archives deleted; one guarded lost action intentionally retained without archive objects. 176/176 offline tests. No runtime or studio changes. A6 is next on owner instruction ; CI passed.

![A5 qualification](../visuals/a5-qualification.svg)

## A6 — Template system implementation

[Full implementation and qualification](A6-TEMPLATES.md) · [Evidence](a6-qualification-results.json). Four canonical apps plus four derived templates; deterministic generation, fixed presets and bindings, canonical form and A4 trusted execution reused. 187/187 offline tests; seven native preset validations and four real template runs passed and archived media deleted. Fresh base CPU smoke passed seven routes. CPU history updated; no GPU infrastructure or permanent UI changes. Fresh CI and CodeQL passed; migration complete.

![Template app system](../visuals/template-app-system.svg)

**2026-12-06 frontend retirement:** References to the previous temporary client, browser qualification and design plans above are historical; that frontend is removed. Native contracts and historical backend qualification evidence remain valid within their documented scope. The current Stitch frontend has not been integrated; the earlier Freefield frontend plan is superseded. [Cleanup record](FRONTEND-RETIREMENT.md).
