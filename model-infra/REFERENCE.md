# RenderLab inference infrastructure

> [Back to visual overview](README.md) · Detailed engineering reference retained from the previous README. Historical commissioning notes are not current status.


[Dashboard](../docs/README.md) · [Handoff](../HANDOFF.md) · [Visual library](../docs/visuals/README.md)

**🟢 Current: managed image inference on Modal.** Private R2 and durable CPU history are implemented; the previous local frontend is retired. Generic batching is implemented in the existing CPU history service; A1–A6 creative app execution and template routes are qualified within representative scope. [Batch implementation](../docs/architecture/BATCH-IMPLEMENTATION.md) · [App abstraction](../docs/architecture/APP-ABSTRACTION.md). No new execution engine. Older commissioning notes below are historical.

**Sections:** [Submission contract](#submission-contract) · [FIBO 2.0 integration](#fibo-20-integration) · [Shared workflow registry](#shared-workflow-registry) · [Operational adaptations](#operational-adaptations) · [Consolidated interface](#consolidated-interface) · [Managed media lifecycle](#managed-media-lifecycle) · [Durable pack tracking](#durable-pack-tracking) · [Reliability qualification commands](#reliability-qualification-commands) · [Durable output recovery and quarantine](#durable-output-recovery-and-quarantine) · [Section 2 operator qualification](#section-2-operator-qualification)


Based on Freefield (MIT), upstream commit b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb.
Current scope and next steps: see [living handoff](../HANDOFF.md). Model infrastructure includes private R2 managed history and trusted service authentication; the previous loopback frontend is retired; no final product frontend, product accounts, billing or separate job dispatcher.

- Modal single on-demand A10G GPU, minimum 0 / maximum 1, 120-second idle window.
- Pinned ComfyUI and official Comfy API Proxy 0.1.6.
- Freefield-derived bearer-token HTTP forwarding with streaming and HTTPS link rewriting.
- Model volume `renderlab-models`; input/output and proxy SQLite volume `renderlab-inference-state`.
- Operator-only pinned model staging; no large model packs downloaded by default.
- API v2 supports submit, poll, cancel and SSE. Keep bearer token server-side.
- State records and output bytes are separate from the ComfyUI process-local execution queue.
  Completed-job receipts are captured by the native in-container Modal hold and stored on the state volume;
  direct job-ID lookup and output download after GPU recycle passed. Volume commits run every 20 seconds.
  Each accepted job spawns a native Modal hold method in the same single-GPU container.
  The hold is an active Modal input and records completion even if the browser closes. It never resubmits a render.
  GPU crashes, forced termination, redeploys and the 23-hour hold limit can still interrupt active jobs. No multi-GPU routing.
  Modal native proxy authentication rejects unauthenticated traffic before reaching
  the GPU. A dedicated Modal proxy token must be supplied by a trusted client. Usage limits are explicitly removed from project scope.

Deploy (from repository root, explicitly authenticated to intended workspace):
```
python -m modal deploy model-infra/modal_app.py --env main
```
Provision `renderlab-inference-auth` with key `RENDERLAB_INFERENCE_TOKEN` using a secret manager.
Do not place secret values in this repository. See THIRD_PARTY_LICENSE.

See QUALIFICATION.md for observed tests and remaining durability limitations. Stage new models before starting the GPU, or allow the idle GPU to recycle so it sees the new volume state. After enabling edge auth, both Modal-Key / Modal-Secret and the existing gateway Authorization bearer are required. Store the Modal proxy headers in a private JSON file outside the repository and pass its path to the smoke tests with --proxy-secret-file.

## Submission contract

All POST /api/v2/jobs requests require a unique Idempotency-Key (1-200 characters). The trusted client must keep the same key for retries of one user action. A durable claim is committed to the existing state volume before sending the workflow to ComfyUI. Key reuse returns HTTP 422 idempotency_key_reuse, with the original job_id when known. If submission status is uncertain, the key remains claimed: do not create another key automatically. A new intentional generation uses a new key. Claims and receipts currently have no automatic expiry; no render retry or scheduled monitor is added. A maximum of 16 active holds is admitted per worker. The endpoint URL is unchanged; the Python Modal handle is now Inference().serve rather than a standalone serve function.

The lifecycle regression script validate_unattended.py submits a real long test render, verifies duplicate rejection, disconnects, then can verify original output and duplicate rejection after scale-down. It incurs GPU compute charges. See QUALIFICATION.md for actual results.

## FIBO 2.0 integration

FIBO 2.0 Edit Turbo INT8 uses the Studio-equivalent ComfyUI graph, pinned native FIBO-capable ComfyUI revision dea870e1a36614b3614c0008a820734d0fecdf4f, and the three pinned Comfy-Org/Fibo-2.0 weight files (13.60 GB total). The Qwen encoder is part of the renderer; there is no local Qwen VGL-writer service on Modal. The shared CPU-only prepare_workflow endpoint (renderlab-prepare, GET /health, POST /prepare) requires existing Modal proxy credentials and server-side bearer. Pass {model_id: fibo-2, inputs: {...}}; the model definition and preprocessor determine the appropriate registered workflow. The shared response contains workflow ID, values, named uploads and metadata. Use the common SDK runner and stable per-action idempotency key. FIBO qualification scripts are in workflow-registry/models/fibo-2/tests.

The Gemini writer is enabled by default using the owner-provisioned Modal secret renderlab-gemini (GEMINI_API_KEY). Set the Gemini secret declaration enabled=false in workflow-registry/models/fibo-2/model.json for a manual-only deployment. Do not place the secret in Git or GPU containers. The CPU-only writer uses the official bria-vgl 0.10.2 SDK, the tested narrow Gemini sampling-parameter compatibility shim, and fails explicitly on provider errors. Selected references are sent to Google; manual JSON bypasses the provider. Both manual VGL and cloud Gemini rendering are deployed and validated for generation, single-reference editing, two-reference editing and masked editing. No change to local Studio, application frontend, billing or Supabase.

## Shared workflow registry

The graph definitions now live in ../workflow-registry/apps. Trusted Node clients use RenderLabRunner and the official Comfy SDK to bind inputs to the registered workflows. See ../workflow-registry/README.md for model integration and pack generation. Existing GPU execution, authentication, persistence and native holds are unchanged.

## Operational adaptations

The model manager hook (derived from Freefield Pantry), model inventory and pack staging, custom-node image installation, workflow importer and isolated qualification lab are now integrated. See workflow-registry/README.md for operator commands. The lab uses its own persistent renderlab-lab volume and an on-demand GPU function; no extra web service or scheduler. See QUALIFICATION.md for verified results and outstanding live tests.

## Consolidated interface

Shared CPU preparation: preparation_api.py and preparation_contract.py. Shared GPU model management: model_manager.py. Hugging Face access: huggingface_access.py. Registered models, optional processors, dependencies and qualification cases live under workflow-registry/models. Model-specific execution details belong there, not in the common gateway or deployment declarations. The original registry and pack generator remain the implementation basis, attributed in source and license files.

## Managed media lifecycle

The deployed native `renderlab-history` service is the managed generation path. It archives original uploads and selected outputs to R2, commits history metadata and writes an archive acknowledgment matched to the accepted submission claim. New GPU working files use `/data/scratch-v1`, with a committed scratch epoch. The worker reclaims the whole batch at graceful exit or before the next boot only when all jobs are resolved and verified. Receipts and submission claims remain outside scratch. Unacknowledged jobs, ambiguous submissions, and partial failed outputs retain the batch for recovery. Historic root-level media/proxy files remain preserved; historical raw output URLs are no longer guaranteed to resolve. Do not run raw GPU submission tools for ordinary user media; they have no archival acknowledgment and retain scratch. Automatic scratch reclamation passed live normal-path shutdown qualification on 2026-12-03; failure cases remain regression-tested only. See QUALIFICATION.md before deleting legacy data.
### Storage recovery and retention (operator)

- Inspect committed scratch metadata while both services are idle: python model-infra/inspect_scratch.py. It reads only control-plane records, never media, and starts no GPU. A retained batch is not eligible for deletion.
- For a known accepted managed action with an incomplete archive, use native history_action with action=recover and the original trusted owner/key. Verify the same job ID and archive acknowledgment. Never resubmit an uncertain action with a fresh key. Recovery may wake the inference GPU if the output has not been archived.
- Ambiguous reservations, missing receipts, unacknowledged raw jobs, failed jobs with partial media, corrupt evidence and interrupted archives require operator review. Keep the entire batch; never force-delete scratch, fabricate acknowledgments or remove claim/receipt records. An interrupted verified retirement is resumed before worker reuse. If a batch cannot be resolved, review an explicit discard/recovery policy with the owner; no automatic expiry is enabled. Preserve idempotency records and deletion tombstones indefinitely until an approved bounded retention policy exists.
- For already archived jobs, read/delete through the native history service, not the GPU. Deletion verifies the run prefix is empty. The cold-GPU qualification verifies that both actions work after natural shutdown and scratch reclamation. The isolated R2 fault test exercises an actual child-process exit after verified output write, then an injected outage and same-job recovery with synthetic fixtures. This is not a forced termination test of the deployed Modal GPU or a real provider outage.

## Durable pack tracking

The CPU download function checkpoints per-file pack status into the existing model volume at `/models/.renderlab-downloads/<pack>.json`. `python workflow-registry/stage-pack.py fibo-2 --status` reads it together with inventory; an explicit `--execute` resumes by checking installed sizes and fetching only missing files. It records queued/downloading/installed/failed and completed file counts. A stale running record becomes interrupted after four hours. This does not start a GPU or automatically download anything. Adapted from Freefield's local backend status, without its public gateway routes.

## Reliability qualification commands

Operator-only, synthetic fixtures. Run from repository root; no automatic retries. `python model-infra/qualify_concurrent_history.py --execute` submits two unique jobs plus a duplicate through the single-writer native history, waits for natural shutdown, then verifies cold R2 retrieval/deletion. `python -m modal run --env main model-infra/qualify_media.py --prolonged` tests a bounded 60-second injected archive outage against real R2 with partial output and same-job recovery. `python -m modal run --env main model-infra/qualify_isolated_gpu.py --execute` runs two overlapping jobs and intentionally kills only its isolated ComfyUI subprocess; no production state mounts or secrets. Both GPU commands incur paid test work. Actual provider-wide outages and physical host failures are not deliberately induced. For unresolved claims, use the original owner/action key and native recover; do not resubmit an ambiguous action or manually purge unacknowledged scratch.

## Durable output recovery and quarantine

Use native history recover with the original owner and action key. If a successful job has committed recovery evidence, the CPU history service restores and verifies the exact bytes from active or quarantined scratch without waking the GPU; it does not regenerate. If evidence is unavailable or inconsistent, preserve the existing run. Legacy jobs without evidence use the prior recovery path. Offline recovery is limited to 256 MiB per output and 512 MiB total. Unknown submissions or ambiguous outputs are quarantined on replacement when safe to relocate; new epochs do not reuse those files. Inspect with python model-infra/inspect_scratch.py while idle. Review-only quarantines retain all evidence and are not automatically deleted. Fully attributable quarantines become reclaimable on the next GPU lifecycle when every claim and exact output hash matches verified archive acknowledgments. No manual purge or new action key for ambiguous work. To qualify the aged recovery path use python -m modal run --env main model-infra/qualify_media.py --aged-offline (isolated synthetic real R2, simulated seven-day age, no provider outage).

## Section 2 operator qualification

RenderLab is a non-commercial personal portfolio and research project. The installed FIBO weights are CC BY-NC 4.0; commercial use requires a separate Bria agreement. The BiRefNet model is MIT. Retain upstream attribution.

- python -m modal run --env main model-infra/qualify_custom_node.py --execute : isolated pinned CPU custom-node install and execution.
- python -m modal run --env main model-infra/qualify_gated_download.py --execute : isolated authenticated pinned 336 MB download, no production weights changed. Requires authorized access and renderlab-huggingface secret containing HF_TOKEN. Never commit tokens. The provisioned secret is bound only to operator model management functions; no environment toggle.
- python -m modal run --env main model-infra/qualify_gpu_tier.py --execute : isolated L40S qualification, paid GPU. The default production GPU remains A10G.
- python model-infra/qualify_fibo_extended.py --execute : synthetic managed three/four-reference and inspiration qualification, paid GPU and Gemini requests. All three passed. FIBO Full/Lite is now qualified for generation and single-reference editing on A10G; INT8 remains the default. See workflow-registry/lite/README.md for exact weight and scope details.
