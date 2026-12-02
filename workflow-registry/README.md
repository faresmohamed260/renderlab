# RenderLab workflow registry

This is a selective adoption of Freefield at `b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb` (MIT). The original `server/registry.ts`, `server/variants.ts`, `schema/app.schema.json`, and `tools/catalog.py` are retained. `server/runner.ts` differs only by accepting a caller-provided idempotency key and passing it to the official Comfy SDK 0.5.0. The package lock pins upstream dependencies; package scripts are scoped to this registry. Original upstream tests are preserved under `upstream-tests/` for reference but need Freefield's original application fixtures; they are not represented as passing RenderLab tests.

## Add a workflow

1. Add `apps/<id>/app.json` using the upstream schema and a native `workflow.api.json` graph. Declare every dependency, controls, input bindings, output nodes and qualification status.
2. Pin model repository revisions in `model-revisions.json`. Run `python build-packs.py` (Freefield's catalog deduplication, with revision locks appended). `python stage-pack.py <pack>` plans downloads; `--execute` explicitly stages the pack through the existing Modal CPU function. Check model licenses and custom node requirements before staging. Custom nodes still require an explicit image update; automatic pack-driven node installation is not enabled.
3. Run `npm ci` and `npm test`; qualify actual GPU output before marking a draft ready. Three- and four-reference FIBO manifests remain draft until independently exercised on GPU.

## Server-side integration

Import `RenderLabRunner` from `renderlab.ts` in a trusted Node server. Construct it once for the intended GPU and CPU HTTPS origins and pass existing Modal proxy credentials and gateway bearer. This uses Freefield's generic input resolution, asset handling and submission, plus raw SSE frames and SDK jobs. For FIBO, call `prepareFibo(data)` to obtain VGL, workflow ID, values and preprocessed input assets, then `submitPrepared(prepared, stableActionKey)`. For other models use `submit(workflowId, values, stableActionKey)`. Credentials never belong in a browser. A new user action gets a new key; retries reuse the original key and recover the existing job ID on duplicate errors. Never automatically resubmit ambiguous outcomes.

The existing `/prepare` response is backwards compatible; requesting `format: registry` omits the filled graph. Both paths share the exact same declarative manifests and graph files. FIBO-specific Gemini, mask and image preprocessing remains on the existing CPU endpoint. No new service, GPU, UI, or model files are introduced. The upstream runner's optional `/freefield/prepare` model-unloading hook currently receives 404 (supported upstream fallback); multi-model switching/unloading must be qualified when another model is integrated. The upstream history/UI server has not been adopted; existing durable job records and Modal holds remain in use.

The validation client `validate-fibo.ts` requires the local operator credential directory and uses bundled synthetic test PNGs. It performs paid GPU renders; do not run against live user inputs or automatically retry submissions.
