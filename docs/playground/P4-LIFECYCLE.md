# P4 — managed inference integration

[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Visual library](../../docs/visuals/README.md)

**🟢 Implemented:** managed lifecycle, stable action identity and guarded recovery. [Latest browser verification](CLEANUP-FOLLOWUP.md). Phase-specific outstanding items may be superseded.

**Sections:** [Execution path](#execution-path) · [UI and routes](#ui-and-routes) · [Qualification record](#qualification-record)


Date: 2026-12-03. Implementation is local to apps/playground. Existing Modal deployments, model packs, native history writer, R2 and gateway are unchanged.

## Execution path

The browser validates the model form, allocates an action UUID and retains it in localStorage before POST /api/actions. The trusted loopback adapter revalidates multipart inputs using the existing model-owned form contract, then tools/action_bridge.py reserves an exclusive per-action directory and atomically writes a digest and dispatch state. It calls the existing history_action.spawn exactly once. The native function call handle is persisted separately from media; original media goes to the existing managed archive. Same action and same inputs return the existing action; changed inputs conflict. No browser owner, raw workflow, prepared request, token, or backend URL is accepted. Owner is fixed renderlab-playground-personal.

A crash between cloud acceptance and saving the handle leaves an uncertain action; never auto-resubmit. A missing history entry is not proof that a render never started. The adapter projects committed history and claim state via Modal volume reads, verifies owner, action hash, exact job identity and terminal archive acknowledgment. It can reattach by native call ID, then uses a verified run-ID hint. Cold scans are bounded to 32 recent metadata files (five-minute timestamp margin); unresolved identities fail closed. Pending native calls can raise either builtin TimeoutError or modal.exception.TimeoutError. A terminal GPU receipt disables cancellation/live access and is not itself archival success. Ack output identity compares canonical fields, ignoring derived view URLs. Output retrieval uses native history file action and verifies byte count and SHA-256; current image preview/download limit is 24 MiB.

## UI and routes

- POST /api/actions: stable multipart action submission.
- GET /api/actions/:id: owner-checked committed state.
- GET /api/actions/:id/live: bounded window of existing protected GPU SSE for an owned accepted active job, using the Freefield-derived Meter. Latest available progress/preview, not invented elapsed-time progress. Browser polls snapshots; it does not receive an unrestricted proxy stream. A terminal-state race between committed reads and the relay is possible; cancellation is restricted to exact job ID and refuses terminal SDK status.
- POST /api/actions/:id/cancel: once-per-action attempt recorded locally; requests specific job cancellation via existing SDK; only committed managed result confirms canceled.
- POST /api/actions/:id/recover: explicit once-per-action same-key native recover, never run. No new job.
- GET /api/actions/:id/file?file=out-XX.png: owned verified archive bytes.
- Browser refresh restores the action UUID and continues status polling. Model input form resets on refresh; the output belongs to the retained action, not necessarily the selected model. One displayed action per browser context; New run releases the UI only after terminal state. Full history browsing is P5.
- Server-only bridge uses existing authenticated local Modal profile and existing B:/homelab/renderlab-inference/inference-secret.json and proxy-secret.json; no credentials are copied into repo/browser. Journal B:/homelab/renderlab-inference/playground-actions (not a new database). Fixed service origins. Loopback host and origin checks. Pre-accept cancellation, arbitrary cloud access, retry by generating a new key, and cancellation of entire worker are not implemented.

## Qualification record

Local 15 Python tests (6 P3 + 9 P4) passed, TypeScript and production build passed. Cases include duplicate and changed payload, lost spawn response, rejected input without dispatch, owner/claim mismatch, reserved claim failure, archive-ack gate, receipt gating, derived URL normalization and same-key recovery dispatch. Read-only native action status and real archive file retrieval succeeded. Explicit paid smoke scripts tools/qualify_actions.py --execute and tools/qualify_live.py --execute; do not run without opt-in.

Real synthetic jobs, all cleaned via native guarded deletion:
- BiRefNet job b1242ad1-b5f6-439d-80f0-1877d8303334, run 20261203-150925344-fdca: native spawn, duplicate prevention, exact committed result and archived SHA/size passed. First harness misclassified pending TimeoutError; retrieved same native call result rather than replaying.
- FIBO job d91e8377-ac93-49b4-953e-572369a0f660, run 20261203-151259105-f47a: completed before cancel; archive verified, terminal cancel refused.
- FIBO job 3055ea07-703b-47b8-9930-59fe5fd6adf1, run 20261203-151617610-c173: cached 0.2s render; ack URL projection mismatch corrected, original archive verified.
- FIBO fresh-seed job 747aafb8-90c4-44fa-9ade-568f5dd6428c, run 20261203-151813865-1dbd: live committed starting/queued/accepted identity observed; actual SSE progress frame (fraction 0) relayed. Specific cancel accepted, committed canceled confirmed. No preview emitted in observation window; not a positive live preview qualification.
- Browser-created BiRefNet action b8dbb9b9-5eae-4981-bbf9-b17b5e9f9101, run 20261203-152025818-2e62, job 817d6c1d-be8d-4ba3-9db8-6cdfed423aed: actual native managed success, 2s execution, one verified archived PNG. Initial browser harness stalled awaiting POST response; stopped only its own test process after original result verified. Independent browser reattached and refreshed with the same action UUID, displayed verified output and download link, zero page errors. Duplicate HTTP POST returned 202 for same action without replay; foreign Origin 403; terminal cancellation refused. Synthetic run deleted, local correlation retained as evidence. Screenshot docs/visuals/playground-p4-result.png.

Open qualification: real preview frame delivery was not observed, real interrupted-archive recovery via the new local adapter is not yet exercised (existing backend recovery previously qualified, adapter same-action dispatch tested locally). Re-run original-submit browser response timing under P6; no new submit needed for ambiguous lost response. Bounded status/relay calls are not continuous streaming and may miss short jobs. CPU inventory RPC remains independently unverified. Large-output, audio/video streaming, pre-accept cancel and full history interface not qualified. No automatic replay or broad qualification claim.

P4 implementation and principal live execution/cancel path are working. P5 history and diagnostics next; carry remaining P4 acceptance items into P6. No cloud redeploy. Zero active Modal containers at final pre-commit check. Local server at http://127.0.0.1:3300, hidden Node process p4-server.* under B:/homelab/renderlab-inference.
