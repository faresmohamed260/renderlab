# RenderLab inference infrastructure

Based on Freefield (MIT), upstream commit b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb.
Only model infrastructure. No frontend, billing, auth/accounts, Supabase, R2, or job dispatcher.

- Modal single on-demand A10G GPU, minimum 0 / maximum 1, 120-second idle window.
- Pinned ComfyUI and official Comfy API Proxy 0.1.6.
- Freefield-derived bearer-token HTTP forwarding with streaming and HTTPS link rewriting.
- Model volume `renderlab-models`; input/output and proxy SQLite volume `renderlab-inference-state`.
- Operator-only pinned model staging; no large model packs downloaded by default.
- API v2 supports submit, poll, cancel and SSE. Keep bearer token server-side.
- State records and output bytes are separate from the ComfyUI process-local execution queue.
  Completed-job receipts are captured by a lightweight in-container observer and stored on the state volume;
  direct job-ID lookup and output download after GPU recycle passed. Volume commits run every 20 seconds.
  Active jobs are not durable across GPU failure or shutdown. Keep a trusted client polling or streaming
  while long jobs run; the observer does not prevent idle shutdown. No multi-GPU routing.
  Modal native proxy authentication rejects unauthenticated traffic before reaching
  the GPU. A dedicated Modal proxy token must be supplied by a trusted client. Spend limits are pending.

Deploy (from repository root, explicitly authenticated to intended workspace):
```
python -m modal deploy model-infra/modal_app.py --env main
```
Provision `renderlab-inference-auth` with key `RENDERLAB_INFERENCE_TOKEN` using a secret manager.
Do not place secret values in this repository. See THIRD_PARTY_LICENSE.

See QUALIFICATION.md for observed tests and remaining durability limitations. Stage new models before starting the GPU, or allow the idle GPU to recycle so it sees the new volume state. After enabling edge auth, both Modal-Key / Modal-Secret and the existing gateway Authorization bearer are required. Store the Modal proxy headers in a private JSON file outside the repository and pass its path to the smoke tests with --proxy-secret-file.
