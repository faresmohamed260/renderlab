# Post-P6 follow-up cleanup and image qualification

[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Visual library](../../docs/visuals/README.md)

**🟢 Verified:** 98 regression tests at 420e5ea, representative 5/5 per FIBO variant, mask drawing, browser acknowledgment and isolated Modal scratch relocation. 🟠 Real provider/host failure and production worker relocation unverified. [Visual checkpoint](../visuals/qualification-status.svg).

**Sections:** [Completed cleanup](#completed-cleanup) · [Live cloud scratch quarantine](#live-cloud-scratch-quarantine) · [Real Full masked and two-reference runs](#real-full-masked-and-two-reference-runs) · [Remaining qualification](#remaining-qualification) · [Final Full/Lite graph coverage](#final-fulllite-graph-coverage)


Date: 2026-12-03 (Africa/Cairo). Scope remains Modal-only, internal playground, non-commercial personal research. Automatic startup after WANDA reboot remains explicitly excluded. No new database, inference provider, model download, local GPU or product account frontend.

## Completed cleanup

- **Browser submission acknowledgment:** prior harness observed real HTTP 202 headers in 3893 ms but its Playwright response-body read stalled. Native run succeeded; no replay. ModelForm now consumes JSON and checks the matching action ID before showing "Submission acknowledged"; a failed/uncertain acknowledgment never permits auto-replay. Active status/recovery remains independent. Second real Edge submission measured 3101 ms request-to-response headers, 3132 ms click-to-headers, 3502 ms click-to-visible parsed JSON acknowledgment. Exactly one POST and stable localStorage action ID, reload, verified image, output/original checksums and guarded deletion passed. This measures one representative live browser response, not a latency SLA.
- **Mask painter:** driven by registry media.paintOver rather than a model-specific page. Native-size PNG canvas, red preview-only overlay, brush/erase/clear, optional upload still supported. Single-reference only; changing source clears stale mask and validation. Real browser verified center=255, corner=0 at 512x512, erase center=0, paint again, export and two-file validation; source replacement clears mask and returns one-file validation. Actual Full/BF16 masked edit succeeded; archived mask dimensions/polarity, original and output SHA-256, browser reattachment all verified. First synthetic cleanup deletion response was interrupted by stopping a slow qualification harness; subsequent committed tombstone had deleted=true, empty inputs/outputs/values and history HTTP 404. No replay or second delete. The second Full run completed its guarded delete normally.
- **History performance:** bounded ordered batches of up to 12 concurrent committed metadata reads instead of five, no caching/owner bypass, same 40-entry scan/20-item result limits. Initial same-endpoint comparisons with no visible owned runs: 9394 ms baseline, 7098 ms after (24.4% reduction). Single observation each; provider/network variability and larger-history scaling are unmeasured. Regression with 73 mixed owned, foreign and tombstoned entries confirms newest-first pagination without duplicate/skipped visible IDs. Detail/claim/ack checks and single writer unchanged.
- **Tests:** 26 playground Python regression tests (including 20 Full/Lite positive boundary combinations: seed 1/max, steps 1/8, generation dimensions 256x256 and 1536x1024, 1–4 references), TypeScript and production build passed. Offline browser mask + source replacement passed. Runtime remains http://127.0.0.1:3300, hidden Node process logs/PID B:/homelab/renderlab-inference/cleanup3-server.*. No cloud app redeploy.

## Live cloud scratch quarantine

Operator-only model-infra/qualify_scratch_volume.py --execute uses local Python 3.12 with Modal 1.4.2 and an ephemeral volume mounted exclusively in a temporary CPU app. Production scratch/history volumes are never mounted; no GPU launch or credentials for R2. First attempt failed before execution because local Python 3.10 could not serialize a 3.12 worker; preflight now refuses mismatched Python. Corrected run used actual production ScratchBatch code in three single-use containers. A replacement worker identified unresolved output, committed quarantine marker and moved the directory, then the harness injected an exception **after** the actual volume commit. A separate fresh worker resumed from that marker, verified exact input/output/proxy bytes, retained review-only ambiguous reservation and created a distinct new epoch. Third fresh mount independently verified retained manifest and SHA-256. Old epoch f6f8cb0efdfa4223a405ea2b879a2b5f; new epoch 710300452c684330abb3ce727d3c7ccf; output SHA c049d809863eafabc61800431213bd0f20d7f5029a9be3dea4f99cb310f9e187. PASS on real isolated Modal volume relocation and commit-resume. Not actual production GPU-worker replacement, physical host failure, or storage-provider outage. Ephemeral volume/app lifetime ended with context exit.

## Real Full masked and two-reference runs

Configured production tier A10G, four steps, synthetic 512px references. Actual device telemetry/peak VRAM not independently measured; do not record invented values in isolated lab measurements.

| Workflow | Action | Run | Job | GPU execution |
| --- | --- | --- | --- | ---: |
| fibo-edit-1 masked Full | 4a6f1549-b05a-41dd-95a8-7f1b643f5959 | 20261203-172751481-3c61 | bb827c19-928c-45f3-9d18-9a7016f624a3 | 30.3 s |
| fibo-edit-2 Full | 24b8ca16-9cc3-4d55-aedf-68fc7a410d0e | 20261203-173523899-d67f | 43937d94-3983-47d5-a950-23b2cdb59c56 | 43.0 s |

Both archive verification and exact synthetic deletion confirmed by committed tombstones. No owner-created media modified. Existing Full generate/single-ref and Lite generate/1–4 ref qualification remains applicable. See linked evidence JSONs. Representative validation/graph coverage does not establish every dimension, seed, step, GPU tier or model quality.

## Remaining qualification

Actual third-party provider outage and physical host loss remain external limitations; do not deliberately disrupt production. The live isolated Volume test is stronger than local-directory tests but does not claim production worker relocation. Full/Lite exhaustive Cartesian testing is impractical; report bounded representative execution and validation coverage only. No reboot startup.
## Final Full/Lite graph coverage

Full 3-ref run 20261203-173958609-3330 (action 03bafe0e-a754-44d2-9f2c-3123c597b9fa, job cd86444f-b6c4-48b8-a474-0752a8bdfe91) completed in 44.2 GPU seconds. Full 4-ref run 20261203-174349222-14c6 (action 5d467cfc-d531-48a2-a23c-06bc59c37459, job b9028379-86d4-4552-93b1-dcf2aa68aa51) completed in 44.6 GPU seconds with observed live preview. Both used natural prompts, synthetic references, four steps and configured A10G; all original bytes/output checksums and native terminal acknowledgments verified, exact synthetic guarded deletion passed. See cleanup-full-multiref-results.json. All four new Full tests are deleted. No active qualification job remains; idle container scale-down is independent.

Both variants now have representative 5/5 graph coverage (generate, 1–4 references) on A10G through prior isolated lab or managed runs. Registry lab/managed-workflows.json records managed evidence separately from measured GPU telemetry. Catalog combines both sources for graph counts and retains the parameter-coverage caveat. No exhaustive GPU parameter/tier or perceptual quality guarantee. Remaining external/production failure conditions stay explicitly unverified. Next roadmap: video/audio planning on owner instruction.
