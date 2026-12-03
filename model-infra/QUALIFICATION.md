# Inference qualification — 2026-12-02

Observed on Modal A10G, single GPU container, ComfyUI pinned e3bee7f, proxy 0.1.6.

| Check | Observed result |
| --- | --- |
| Authenticated API and invalid bearer | 200 and 401, respectively |
| Real diffusion generation | 512×512, 12 steps; ComfyUI execution 4.85s |
| Download | PNG, 488197 bytes |
| Active-job reconnect | GET same job ID after closing SSE, status running |
| Live preview | SSE preview event containing node_id, content_type and data_base64 |
| Cancellation | POST returned canceling, subsequent GET returned canceled |
| Scale to zero | Modal container list empty after idle |
| Completed status after GPU restart | GET returned 200 expired; original PNG still on persistent volume |
| Newly staged model visibility | Warm worker did not see new checkpoint; fresh worker did |

Source evidence: validation logs stored on WANDA in B:/homelab/renderlab-inference.
The tests ran before enabling edge authentication. The API's current history cannot be treated as a durable job database.
The proxy's state-dir retains proxy metadata but ComfyUI's in-memory execution history is lost on GPU restart.
A Freefield-style durable observer/receipt store is still needed if the application must recover finished jobs by ID after a GPU stop.
No automatic render retries or durable active job recovery have been proven; polling while a render is active is required.
Do not claim production readiness or multi-GPU scaling.

Security: enable Modal native proxy authentication to block unauthenticated GPU startups.
A Modal proxy token must be provisioned by the workspace owner; keep both proxy headers and gateway bearer on trusted server-side clients.
Never put credentials in frontend JavaScript, Git, or logs.

## Follow-up: edge authentication and durable completion receipts

- Protected access, preview (52231 bytes), reconnect to running job and cancellation verified with operator-provisioned proxy credentials.
- Unauthorized access rejected before any GPU started (401; zero containers before and after).
- Receipt unit tests: 5/5 passed.
- Diffusion job 0603813d-9091-4422-bee3-c057c7deb0bf submitted and client disconnected without polling. ComfyUI completed it in 4.51s; receipt verified on mounted Modal Volume.
- Test GPU recycled after receipt committed. A distinct new GPU returned the original job with status succeeded, and the original 500420-byte PNG was downloaded and verified (SHA256 c7278052cad25ee5da639baf85c7e0b2e521522bb628f345e1fb886485640a6e).
- The earlier expired-after-restart finding is addressed for captured terminal receipts via GET /api/v2/jobs/{id}; existing jobs before this change are not retroactively restored. List endpoints and SSE history replay are not covered by the receipt layer. A long render still needs ongoing trusted client requests to prevent idle scale-down; no crash retry or durable queue has been added. Commit interval leaves a short exposure to abrupt worker loss. Retrieving archived jobs currently wakes the GPU; no additional CPU service has been introduced.
- No production video or image-edit workflow, concurrent-user load, or spend-limit test yet.

## Follow-up: native unattended holds and durable duplicate protection

- Runtime deployed at the same protected URL; native Modal class pool has one GPU and zero minimum containers, with 120s idle scale-down.
- CPU-only probe verified native hold and web request shared a container beyond the 10s test idle window; temporary probe app stopped.
- 12/12 local tests passed, including concurrent duplicate claims, restart, missing key, uncertain claim, commit failure, hold setup failure and distinct intentional keys.
- Protected short diffusion smoke and output download passed on revised runtime.
- Real unattended test job 4b0f0a89-f3d0-44c4-9d2f-2df47ca9ddcf: 1024x1024, 1200 sampling steps, A10G. Client disconnected after same-key duplicate was rejected (422). ComfyUI finished in 296.00s; native hold finished succeeded after 297.3s, exceeding the 120s idle window. Receipt and key were present in persistent volume.
- Recycled the idle test GPU. Distinct fresh worker returned succeeded for the original job, downloaded original PNG (1909098 bytes), and rejected reused key (422 with original job ID). No extra render submitted.
- Protected live preview (54163 bytes), reconnect and cancellation regression passed on revised runtime.
- Limitations: active jobs can still be lost during crashes, forced termination or redeploy; no render auto-retries/health-alert scheduler. A committed claim with unknown outcome rejects reuse rather than risking duplicate billing; client must preserve keys per user action. Historical job/asset lookup may wake the GPU. Video/edit workflows and load tests remain separate qualification tasks. No frontend or application features added.

## Follow-up: FIBO 2.0 model integration

- Three pinned model weights staged and size-verified (8,408,562,474 + 4,858,559,240 + 336,211,292 bytes). Native FIBO-capable ComfyUI revision deployed on the existing protected A10G service; CPU workflow-preparation endpoint deployed in the same app.
- 20/20 local regression tests passed (eight new workflow-preparation tests).
- Real manual-VGL synthetic renders: text-to-image 512x512, 210140 bytes, 39.8s end-to-end (includes cold GPU startup); single-reference 1024x1024, 265111 bytes, 32.3s; two-reference 1024x1024, 427300 bytes, 45.0s; masked edit 1024x1024, 324442 bytes, 30.6s. All output PNGs decoded and verified. These establish execution, not subjective editing fidelity.
- CPU prepare health: manual_vgl=true, gemini_configured=false, gpu_required=false. Gemini worker code ported from the locally verified official-SDK integration; live cloud Gemini remains blocked on owner-created Modal secret renderlab-gemini (GEMINI_API_KEY). No credential values transferred or logged. Four-reference live render, inspiration-mode live Gemini call and cloud VGL quality comparisons remain untested.

## Gemini cloud qualification (2026-12-02)

Owner provisioned renderlab-gemini in main; enabled by default on CPU preparation only. Health confirmed gemini_configured=true. All four synthetic four-step end-to-end tests generated VGL with gemini/gemini-3.5-flash-lite and returned decoded PNGs: generation 512x512, 194464 bytes, 46.2s; single-reference 1024x1024, 243934 bytes, 37.6s; two-reference 1024x1024, 430964 bytes, 52.6s; masked edit 1024x1024, 327949 bytes, 45.5s. Times include CPU preparation, any startup, upload, render and download. No private images used. No GPU change, frontend change or new model downloads. Four-reference and inspiration-mode cloud quality remain untested; passing these tests establishes execution rather than subjective visual parity with the official Space.

## Freefield registry qualification (2026-12-02)

- Adopted registry.ts, variants.ts, app.schema.json and catalog.py from Freefield b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb. runner.ts adds only a stable caller-supplied idempotency key; official Comfy SDK 0.5.0 handles submission/assets/jobs. All five FIBO manifests validated; generated pack deduplicates three weight files (13.6 GB), with pinned revisions, deterministic output. No weight downloads or new service.
- Existing Python regression suite 20/20; registry-specific Node suite 4/4. Ten exact graph comparisons to the previous deployed builder passed (generation and 1-4 references, each with/without negative prompt). Original Freefield tests requiring upstream fixtures are retained as reference, not counted.
- Real cloud Gemini-to-SDK renders on existing A10G: generation 196071 bytes 57.9s; single-reference 243934 bytes 44.8s; two-reference 430964 bytes 60.6s; mask 327949 bytes 45.5s. All PNG signatures verified; all used Gemini 3.5 Flash-Lite. No render was resubmitted.
- Legacy API remains compatible and reads the same manifest/graph files; registry-only response and trusted server-side runner are preferred for new integrations. Three/four-reference render cases are still drafts pending live tests. Upstream model-unload hook returns 404; multi-model switching needs qualification before introducing additional models. No frontend or GPU lifecycle changes.

## Freefield operational adaptations (2026-12-02)

- Adopted Freefield Pantry, pinned pack-driven custom-node build pattern, HF access probe, workflow importer and UI converter, dependency-state helpers, ComfyUI validator and lab engine/review tool from b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb. Preserved gateway authentication, durable keys, receipts and native holds. Queue-idle guard prevents explicit unloading during running/queued work.
- 26 Python tests and 4 Node tests passed; mocked same-pack, distinct-pack and busy-queue switching verified. Importer reconstructed FIBO generation and two-reference graphs, recognized all three model dependencies and passed upstream registry validation with no errors or warnings. Fixed Windows console/validation and mixed node-ID compatibility (use PYTHONUTF8=1).
- Deployed into existing Modal app. Initial remote import error was fixed and redeployed. CPU inventory found all three pinned FIBO files at expected sizes and HF access ok; pack download no-op returned no fetched files or errors. No new weights downloaded. Custom-node build plan validated using synthetic pinned declarations; FIBO's pack has no custom-node dependencies, so no actual third-party node install was tested.
- Isolated on-demand A10G lab run qualification-c76ab512c03045f28aceccd801c230cc passed FIBO generation (16.4s measured generation, peak VRAM 12.97 GB as reported by lab). PNG and results.jsonl persisted in renderlab-lab. No production media or model modifications. Lab startup is not included in measured generation time.
- Live protected gateway switch regression could not be executed because credential-access safety check blocked the test script. No workaround attempted. New gateway routes are locally tested, not live-qualified; production two-model switching, real gated access and a nonempty custom-node pack still require qualification. No application/frontend changes or additional always-on service.

## RenderLab consolidation (2026-12-02)

- Normalized model manager and Hugging Face access names, canonical /models/prepare, /models/status and /models/inventory routes, and RenderLab package identity. Retained upstream licensing and attribution. Legacy /freefield/* routes and renderlab-fibo-prepare are compatibility aliases only.
- Shared preparation API dispatches by checked-in model definitions; FIBO's VGL worker, processor, declared dependencies and secret reference, test cases and fixtures live in workflow-registry/models/fibo-2. Existing native graph manifests remain in the shared apps directory for registry compatibility. The generic runner binds files by explicit input_id. Models without preprocessing can submit directly. No GPU or model-weight changes.
- 23 infrastructure + 8 model + 4 registry tests passed, including a synthetic model without preprocessing and the legacy response adapter. Fixed an initial local/remote Modal declaration mismatch; corrected deployment qualified successfully.
- Real cloud Gemini 3.5 Flash-Lite renders through canonical preparation and shared SDK runner: generation 196071 bytes 53.9s; single-reference 243934 bytes 50.8s; multi-reference 430964 bytes 62.7s; masked edit 327949 bytes 50.6s. All four returned valid PNGs. Times include preparation and end-to-end requests.
- Model-owned lab discovery and fixture loading verified with isolated single-reference FIBO case: 31.3s measured generation, peak VRAM 16.84 GB, result persisted in renderlab-lab/qualification-eb2c7449b1a04aea8c5ee9027aa45cad. No production state or existing model files removed.
- Live switching between distinct model families, actual custom-node installation, gated downloads, and three/four-reference FIBO renders remain unqualified. Legacy endpoint aliases are retained temporarily; no new model should depend on them.

## Compatibility endpoint retirement (2026-12-02)

- Removed the three deprecated /freefield model-management routes, the dedicated prepare_fibo Modal web function, the legacy preparation response builder and its obsolete validation script. Canonical /models/* routes and shared prepare_workflow remain unchanged.
- 24 infrastructure, 8 model and 4 registry tests passed; authenticated requests to the three retired gateway routes return 404 in regression tests. Redeployed the existing Modal app while idle. Verified via Modal function lookup that prepare_fibo no longer exists and prepare_workflow retains its canonical URL. No live GPU render repeated for this endpoint-only cleanup. No model files, job records, storage volumes or secrets changed.

## Private R2 lifecycle qualification (2026-12-03)

- Owner provisioned renderlab-r2 for the new private renderlab-media bucket. CPU-only qualification used the actual Freefield-derived history manager and S3 adapter with synthetic fixtures. All six checks passed: input/output writes and read-back SHA-256, restart-style metadata reopening and retrieval without GPU, owner isolation, and deletion with both test objects confirmed absent. Modal run ap-kJYUFO4qmIZ2msbvdPcU37.
- Shared runner now supports archived runs and prepared original media, records stable action identity and avoids retrying ambiguous submissions. Ten registry tests passed. Real GPU-to-R2 qualification harness staged; requires a CPU-specific proxy token secret. No production deployment, existing media migration, worker cleanup or volume change performed. R2 owner checks are not yet integrated with application accounts.

## Live workflow-to-R2 qualification (2026-12-03)

- Modal proxy authentication initially returned HTTP 401 because the history token had no environment permissions. Owner granted main access. Protected preparation preflight and preparation then passed.
- Operator test ap-kGy24lmWs2967M3tX3zXOd completed a real FIBO edit (job 33314632-5a45-443a-b23f-8d14648df73d, Comfy execution 32.49s). Original upload and generated PNG were verified through R2, metadata reopened, ownership checks and duplicate action identity passed, and synthetic R2 media was deleted and confirmed absent. Retrieval used the storage adapter without job lookup; GPU shutdown was not required or verified during this read.
- This qualifies the shared archival runner, not a persistent production history service. Temporary test metadata was removed; existing inference volume and job records were preserved. No GPU scratch cleanup enabled. Remaining gate: durable metadata, verified-archive acknowledgment and safe cleanup/recovery, including shared input deduplication.

## Durable CPU history service (2026-12-03)

- Deployed `renderlab-history` native Modal app, `history_action`, max one CPU container and serial requests, 15s idle, persistent metadata-only `renderlab-history-state` volume. Native Modal authentication only; trusted owner IDs, existing injected secrets. No public HTTP endpoints or app identity integration. Explicit synchronous volume checkpoints before submission, after accepted job association and after verified R2 archive. Reuses History/RenderLabRunner, source bindings can retrieve owner-scoped R2 media before model preparation. Gateway keys are owner-scoped hashes; recover reads accepted claim directly from existing volume without re-submission. Deletion retains an invisible action tombstone.
- Live synthetic FIBO edit `7a43eb68-e2cb-4cbe-871b-5ac98b43618a`, history `20261202-232949766-4632`, Comfy execution 43.63s, valid archived output 187135 bytes. Verified original archive, persisted metadata, duplicate action and existing claim recovery, owner isolation. Large response pipe initially truncated output retrieval; fixed buffered input and asynchronous complete output write, redeployed, retrieved original and output from existing R2 copy (no second render), deleted the test history. GPU was still warm during retrieval, so GPU-off retrieval remains to be independently demonstrated. All 44 tests passed (24 infrastructure, 8 FIBO, 12 registry). No existing GPU storage was deleted or changed. Raw GPU/SDK routes remain operator interfaces; native CPU history is the archival integration path, not yet a production application service. Abrupt failure and safe scratch reclamation remain to be qualified.
## Managed scratch-batch lifecycle (2026-12-03)

- Deployed history and inference changes while idle. New worker media and proxy working index use `/data/scratch-v1`; existing `/data/input`, `/data/output`, `/data/proxy`, `/data/user` remain untouched. Claims and terminal receipts stay in the durable root. Every new submission reserves a claim carrying the scratch epoch before forwarding. The trusted history service commits output lengths/hashes and an accepted-claim-bound archive acknowledgment after the verified R2 copy. On worker exit or next boot, reclaim the entire batch only if every submitted job is terminal and acknowledged (or definitively refused); no per-file input counting. Pending/ambiguous/raw jobs and failed jobs with partial outputs retain scratch. A durable reclaiming marker prevents reopening a partially deleted batch after interruption. No GPU R2 credentials or new scheduler. Original raw historic media can still be accessed by the operator through the volume; old raw proxy media URLs are not guaranteed to resolve against the new working index.
- 54/54 local tests passed (34 infrastructure including 10 scratch/ack cases, 8 FIBO, 12 registry). Both deployments succeeded; zero running containers and only the preexisting top-level directories observed. The attempted live end-to-end qualification was blocked by the execution environment before it ran. Natural scale-to-zero, live acknowledgment, GPU-off R2 access after reclamation and deletion are therefore **not yet live-qualified**. No new live render, no observed scratch removal, and no legacy media deletion. Do not purge historic media until the managed lifecycle is verified and legacy retention is decided. Ordinary archival jobs must use the native history service; raw operator GPU submissions without a matching acknowledgment intentionally prevent reclamation of their batch.
### Live qualification follow-up (2026-12-03)

- Operator ran the existing `qualify_history_service.py` successfully against `de93bd2`: native call `fc-01M8WKM4PQ85QXST0DM6ZNJ4WM`, history `20261203-000726199-beae`, job `8bd157d0-bd4d-4cac-8eb3-7a14f86ae8ed`. Original/outputs archived and retrieved from R2, persistent metadata, owner isolation, duplicate action and recovery passed; synthetic history deleted. Live Comfy execution 32.82s. Archive acknowledgment and durable receipt independently listed in their respective volumes. At 02:11:38 Cairo, natural worker shutdown confirmed by zero running containers, log `Scratch batch: reclaimed`, and absence of `/scratch-v1` and `/scratch-epoch.json`. Legacy input/output/proxy/user and durable receipt/claim directories remained. Successful normal-path automatic reclamation is now live-qualified. Retrieval itself was performed before shutdown (the test then deleted its R2 objects), so a separate cold-GPU media-read test is not claimed. Failed-archive and interrupted-reclamation handling remain regression-tested only. No legacy media was deleted.
### Legacy media cleanup (2026-12-03)

- Operator authorized removal after live normal-path reclamation passed. Confirmed worker idle and inventory matched exactly 3 legacy input PNGs and 23 legacy output PNGs. Removed those 26 files individually; initial command timed out after nine removals, resumed against fresh inventories in bounded batches. Verified `/input` contains only empty `3d`, `/output` is empty, no managed scratch directory or epoch marker, and receipts, submission claims, proxy and user directories remain. Model and history volumes and R2 were not targeted. Historical raw media URLs are no longer retrievable; legacy test media was deliberately discarded, not migrated. Managed history/R2 path remains the default integration path; raw GPU jobs without acknowledgments retain their scratch for recovery.
### Cold-GPU and recovery qualification (2026-12-03)

- One authorized managed FIBO render, native call fc-01M8WP8M6X6F0RZTV7YN9BH8BH, run 20261203-005332724-1727, job a808457b-a0f2-4eec-b334-746bb9d72a29. Verified archive, owner isolation, duplicate action and same-job recovery. Waited for zero running containers and confirmed scratch directory and epoch marker absent. Retrieved original and output after natural shutdown; original bytes matched fixture, generated PNG length and SHA-256 matched manifest. Deleted synthetic archive via native history and confirmed history/file absent. Only CPU history container active after read/delete (no inference container); later zero active containers. No regeneration.
- Isolated CPU R2 qualification: first test harness erroneously passed a public history view (without owner) into follow; corrected to use existing recover method. Retest passed actual child-process termination after verified R2 output copy with persistent pending metadata and same synthetic job identity, injected archive failure, successful recovery against real R2, owner isolation, and verified 404 for both deleted test objects. No production service interruption or real provider outage induced.
- Actual local Python child exit during scratch removal passed, preserving retirement marker and permitting safe retry without reusing the partially removed batch. 55/55 regression tests passed (35 infrastructure, 8 FIBO, 12 registry). Read-only scratch inspector returned no_batch while idle. Retain unresolved batches and control-plane records without automatic expiry; document operator recovery and explicit review of unresolved/partial jobs. Actual abrupt termination of deployed GPU/container, prolonged provider outage, concurrent managed jobs and approved finite retention policy remain unqualified/open. No application changes or redeploy of production inference/history.

### Actual Modal GPU interruption qualification (2026-12-03)

- One explicitly authorized synthetic managed eight-step FIBO edit, native call fc-01M8WQ08VMZEYYXZ0QB6Y3RZEW, run 20261203-010623392-cb81, job 264eff2a-5180-452d-9681-e7d012c17f25. Verified the accepted durable claim and exclusive scratch epoch before stopping only container ta-01M8WQ0E0V95WMAJ2HS6DA3SBR using Modal container stop. The CLI sends SIGINT and reassigns inputs; this tests real cloud-worker interruption, not ungraceful host power loss. Replacement ta-01M8WQ2FBNNN9664D278WP6PFR observed; native hold reported original GPU worker disappeared.
- History returned expired. Original R2 bytes matched fixture, owner isolation passed, durable claim unchanged, duplicate action returned the same run, explicit recovery returned the same job and expired status. No new generation or fabricated terminal receipt. Committed scratch epoch retained, no terminal receipt/ack, zero committed scratch output directory entries. This demonstrates safe failure but not automatic resolution/reclamation of an expired job. The synthetic run and batch remain retained for explicit resolution; do not force-delete or invent an archive acknowledgment. No unrelated media targeted. A confirmed interrupted/expired-job retirement policy is still needed before automatic reclamation can be claimed for this failure path.
- Repeat only with explicit authorization and idle empty scratch: python -u model-infra/qualify_gpu_interruption.py --execute. Do not launch a new test into the retained epoch. No runtime redeployment. Regression suites reported 35 infrastructure, 8 FIBO and 12 Node passes; combined command timed out after reporting suite results.

### Interruption recovery change (2026-12-03)

- On a replacement GPU worker, a previously committed scratch batch with no output files can receive an interrupted failure receipt for its accepted, unreceipted jobs. The replacement identity and receipts are committed before new submissions. Reserved/ambiguous claims, existing output files and archive acknowledgments remain untouched. Legacy pre-worker-identity batches use the same conservative output and claim checks on their first replacement boot.
- Native CPU history recovery reads this receipt directly from the inference state volume and settles the same run/job as failed with a simple retry message; it does not wake the GPU or resubmit. It then commits the matching archive acknowledgment so the existing whole-batch gate can reclaim scratch. Local suites: 39 infrastructure, 8 FIBO, 13 Node. Live deploy and retained-job recovery to be recorded separately.

### Live retained-job recovery (2026-12-03)

- Deployed updated native history then inference services while both idle. The earlier controlled interruption had exactly one accepted claim in epoch `9b308ecf119044a48ee6769a69316b94`, job `264eff2a-5180-452d-9681-e7d012c17f25`, no terminal receipt or scratch output files. Triggered a native hold for that existing job with its old task ID to boot the replacement worker; it returned lost without resubmitting a render. Replacement recorded and committed the failed `worker_interrupted` receipt, with zero outputs.
- Native `recover` returned the same run `20261203-010623392-cb81` and same job as failed with `Could not finish. Try again.`; matching failed acknowledgment was committed. Deleted only that synthetic run, verified owner get now returns null. Natural GPU shutdown/reclamation confirmation is recorded separately. No new generation or manual volume deletion.

- Follow-up after natural shutdown: inference logs reported `Scratch recovery: interrupted_settled` and `Scratch batch: reclaimed`. Verified no running Modal containers; `scratch-v1` and `scratch-epoch.json` absent from committed inference volume, while durable `submission-keys` and `receipts` directories remain. No additional GPU render was run. This proves the previously retained synthetic interruption is resolved and its scratch reclaimed. Host power loss and output-bearing interrupted jobs still follow the conservative retention rule and are not live-qualified here.

### First seven Freefield tooling adaptations (2026-12-03)

- Adapted read-only Doctor, unified operator CLI, CPU node extraction, schema snapshot and CI validation. Live Modal CPU object_info returned 1013 node definitions; the committed CI snapshot contains the eight classes actually used by RenderLab. Isolated CPU ComfyUI queued and immediately canceled placeholders for all five FIBO graphs: 5/5 valid. No GPU or model weight download for this check.
- Added a measured compatibility map from two preexisting isolated A10G lab runs: FIBO generation (12.97 GB peak VRAM, 16.4s) and single-reference edit (16.84 GB, 31.3s). No cross-GPU support or quality parity is inferred from those two results. GPU tier measurements remain explicit paid qualification.
- Wired Freefield variant swapping through the protected runner and native CPU history action. A Lite request without a reviewed mapping fails before submission; the FIBO registry deliberately has no Lite variant yet. Reviewed pinned variant weights, model license and quality comparison remain required before turning one on.
- Adapted dependency-aware sequential lab groups, pull/merge and local HTML review. Pulling the existing A10G generation run generated review.html without running another render. The lab keeps its existing single GPU writer and isolated volume; sequential groups avoid conflicting volume commits.
- Added durable per-file model download status to the existing model volume. After deploying idle history and inference apps, an explicitly invoked FIBO staging pass found all three files installed and downloaded none; CPU inventory returned progress done 3/3. File status is checkpointed, and explicit re-execution checks sizes before fetching missing files. No GPU wake or weight transfer occurred.
- Local gates: 40 infrastructure Python, 8 FIBO Python, 3 lab Python, 14 Node tests; registry validation and node schema check clean. No public app, user-facing history UI, spending/credit system, additional GPU tiers or new weights were added.

## BiRefNet onboarding (2026-12-03)

- Independent model and pack: birefnet, workflow birefnet-remove-background, exact six-node Studio API graph. No custom nodes, external preprocessing, dedicated endpoint, or GPU class changes. Source checkpoint Comfy-Org/BiRefNet, MIT, ungated, pinned revision 884af709e9b795d89dafbf97f29c8d6a2386f5c6. The local Studio file SHA-256 matches upstream LFS SHA-256 9ab37426bf4de0567af6b5d21b16151357149139362e6e8992021b8ce356a154; cloud pack downloaded that pinned file, expected size 444473596 bytes verified (cloud file was not independently rehashed).
- Deployed existing history and inference apps after idle check. Registry 6 workflows, 0 errors/warnings; exact deployed CPU image 1013 nodes, 12 used nodes snapshotted, 6/6 placeholder graph validations passed. Local regressions: 41 infrastructure + 8 FIBO + 3 lab + 14 Node = 66 passing.
- Isolated A10G run qualification-e740d252b114456aac2989eb0dc1d673: 2.3s GPU execution, 1.99 GB measured peak VRAM. Synthetic 512x512 RGB input produced same-size RGBA PNG with alpha extrema 0 and 255. Imported measurement into compatibility map. No larger-image or alternate-GPU benchmark yet.
- Native managed history qualification via model-infra/qualify_birefnet.py --execute: BiRefNet -> FIBO -> BiRefNet succeeded on the same GPU worker, canonical model preparation and three distinct jobs; managed totals 43.7s (cold), 29.3s, 16.3s respectively. Both BiRefNet outputs preserved original dimensions and transparency. Verified R2 bytes and output hashes, original upload retrieval, owner isolation, repeat-action identity and deletion of all three synthetic runs. This exercises cross-family switching sequentially, not concurrent switching or load. Native idle shutdown and scratch cleanup still follow existing lifecycle; no forced stop or manual scratch deletion.
