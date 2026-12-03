# Image-scope cleanup — 2026-12-03

[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Visual library](../../docs/visuals/README.md)

**🟢 Closed within scope:** subsequent follow-up completed browser timing, history optimization, mask drawing and isolated live scratch relocation. [Current evidence](CLEANUP-FOLLOWUP.md). Boot persistence excluded.

**Sections:** [Closed](#closed) · [Current state](#current-state) · [Next](#next)


Owner explicitly excluded automatic playground startup after WANDA reboot. Do not configure it. A normal manual restart of the existing process after building the updated frontend is not a boot-startup change.

## Closed

1. **Orphaned P6 synthetic original:** audited all four R2 history objects using an isolated CPU function and the existing credential. Exactly one candidate matched the failed v3 invocation window (16:56:57–16:57:08 UTC), the original synthetic fixture SHA-256, byte size, sole object under its prefix, and absence of committed run/ack references. Rechecked before exact-key conditional delete. Key v1/history/20261203-165705652-d0f4/input-image-1.png, 1903 bytes, SHA-256 9f1c92bb1099122383e0684bf141c769001275204da2a9bb837ab1350a92d8fb; last modified 16:57:06.138 UTC. Delete confirmed prefix empty. No broad R2 cleanup. tools/audit_orphan.py is read-only by default; --delete-verified requires the exact saved candidate and a fresh match. Do not repeat deletion once confirmed.
2. **Independent original-reference checksum:** History.start now records size_bytes and sha256 for direct graph files and model-owned originals in committed metadata. History.file checks stored size and SHA-256 against the returned bytes; R2MediaStore already verifies the object's own SHA-256. The playground validates the manifest and exposes/checks both original and output hashes. Partial/malformed manifests fail closed. Legacy originals have R2 object checksum verification only; no retrospective claim that their original pre-upload bytes were independently recorded. No migration or rewriting of historical records. History app redeployed, local playground rebuilt and restarted on loopback. 20 registry Node tests and 24 playground Python tests passed; TypeScript and production build passed.
3. **Recovery using real GPU evidence:** one opt-in synthetic BiRefNet production render, run 20261203-171326116-cd7b, job ae677e95-d3c0-4cc9-acdb-80058b60eef9, action 6c46959e-a246-4205-8fa2-48764ee2dcbd. Verified the actual committed original-reference size/SHA and exact original bytes via the history bridge. Captured the real accepted claim, native receipt, committed recovery manifest and exact archived output bytes, whose SHA matches the GPU manifest. Native deletion confirmed for the synthetic production run. Reused that evidence in isolated CPU history run 20261203-171455846-b1ff: real R2 output write followed by injected error, incomplete archive hidden, original action adapter recovery dispatch, actual manifest/receipt/claim verification with original GPU job ID, matching isolated ack, exact original and output bytes, and guarded deletion. No additional GPU execution. The isolated run has a separate run ID; production history and GPU volumes were not mutated by the isolated fault injection. The output bytes came from the checksum-matching archived result, not a newly interrupted production scratch volume. Not a production crash/outage qualification.

## Current state

Playground http://127.0.0.1:3300, hidden Node process logs/PID B:/homelab/renderlab-inference/cleanup-server.*. No automatic reboot restart. Existing history app was the only production cloud redeploy. Inference app unchanged. Final history check found no currently visible owned runs; the earlier FIBO run 20261203-155202656-29a8 has a pre-existing deletion tombstone and ack, not a run changed by this cleanup. Only explicitly scoped synthetic IDs/key deleted here. The one qualification GPU worker was still within its existing idle scale-down interval at the last observation; do not claim it had already stopped.

## Next

- Fully instrument actual browser initial POST timing (P6 measured real HTTP API, prior browser response harness incomplete).
- Improve history list performance while keeping owner isolation and committed reads.
- Mask drawing UI (upload-only remains functional).
- Live cloud scratch quarantine relocation and bounded Full/Lite coverage review. Actual external provider outage / physical host loss remain unverified limitations; do not deliberately disrupt production or claim exhaustive parameter qualification.
- No automatic WANDA reboot startup, per owner. No new hosting, local GPU inference, custom quantization, usage limits, billing or subscriptions.

All listed follow-up cleanup items have been addressed within bounded scope; see [CLEANUP-FOLLOWUP.md](CLEANUP-FOLLOWUP.md) for actual tests and remaining external limitations. No reboot startup.
