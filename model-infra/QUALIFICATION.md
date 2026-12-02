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
