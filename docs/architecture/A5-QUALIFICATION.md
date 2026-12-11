# A5 — Live creative app compatibility qualification

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [Native app contract](APP-ABSTRACTION.md) · [Evidence](a5-qualification-results.json)

![A5 qualification](../visuals/a5-qualification.svg)

## Scope and method

Actual native Modal history_action app_run, app_get and app_recover on the patched production deployments from security checkpoint e995440. Isolated synthetic owners, unique stable keys, serialized GPU jobs, exact archive checks and guarded deletion. No product UI or runtime implementation changes; no extra service, new model, A6 or alternative inference provider. The temporary playground is not the permanent studio.

[Single harness](../../archive/model-infra/qualify_a5.py) · [Batch harness](../../archive/model-infra/qualify_a5_batch.py) · [Archive interruption harness](../../archive/model-infra/qualify_a5_archive.py). All require explicit execute flags and refuse existing journals. Controlled interruptions require an additional explicit flag; never automatically replay an uncertain action.

## Single-run qualification

| Case | GPU seconds | Output |
|---|---:|---|
| FIBO generate Lite | 13.9 | 512 × 512 RGB |
| FIBO edit 1 Lite, masked | 14.8 | 1024 × 1024 RGB |
| FIBO edit 2 Lite | 22.0 | 1024 × 1024 RGB |
| FIBO edit 3 Lite | 29.7 | 1024 × 1024 RGB |
| FIBO edit 4 Lite | 38.2 | 1024 × 1024 RGB |
| FIBO generate Full | 17.9 | 512 × 512 RGB |
| FIBO edit 1 Full, masked | 9.0 | 1024 × 1024 RGB |
| FIBO edit 2 Full | 13.9 | 1024 × 1024 RGB |
| FIBO edit 3 Full | 19.5 | 1024 × 1024 RGB |
| FIBO edit 4 Full | 26.1 | 1024 × 1024 RGB |
| BiRefNet | 1.2 | 512 × 512 RGBA |
| Kandinsky x4, creativity 4 | 7.8 | 1028 × 772 RGB |

12/12 passed, all four apps and all seven workflows. Manual VGL for single FIBO runs, natural prompt for batches. All input/output archive bytes verified against SHA-256 and size, originals matched exact uploaded bytes, route metadata matched resolver, independent owner reads returned null, all twelve archives removed with tombstones retained. Generate Lite same-key identical request and terminal recovery returned original run, changed request and direct legacy key collision were rejected. Timings are observed per-case GPU seconds, not a controlled performance benchmark.

## Batch qualification

Two Full generation children and two Full masked-edit children succeeded; each parent used one preparation call, seeds 42/43, distinct jobs and exact creative route identity in all children. Exact original/output reads, temporary history projection with synthetic owner, batch grouping and request-hash omission verified. Duplicate app batch returned original parent; legacy child-key reuse and direct child deletion rejected. Masked edit shared exactly two original objects (1903-byte reference, 783-byte mask). Both parents and all archive objects removed.

Live Lite batch cancellation: first admitted child canceled, remaining three skipped with no run/job IDs; no archive outputs, guarded batch deletion and deleted app status verified.

## Interruption and recovery boundaries

Controlled GPU worker stop: sole unresolved accepted synthetic claim verified before stopping exact worker. The job did not have a committed receipt or recovery manifest; initial child lost, subsequent child uncertain, parent recoverable. Same job/run/app identity retained, three later children skipped. Read-only inspection found no archive objects and no ack. Guarded deletion refused. This is a successful fail-closed safety check, NOT a successfully recovered render. The original harness expected terminal recovery and stopped on that assertion; separate inspection verified the correct safe behavior, and the harness now recognizes this guarded outcome. One synthetic unresolved record and retained scratch evidence intentionally remain; do not bypass safeguards to remove them.

Separate committed-output archive interruption: synthetic 640 × 640 input, Kandinsky x4. Verified successful GPU receipt and recovery manifest before canceling the exact synthetic native history call, not the whole app. app_get returned archive_pending. app_recover restored the same run 20261204-025447582-1d51 and job 3d3cb6b7-956b-45e1-bf14-a645c1b66ff7 without re-rendering. Recovered 2560 × 2560 output, 18,132,952 bytes, SHA-256 e41720d69c5aa2359fc26a717060098f53a07a1d56e63c854f459ec65f657f22 matched committed GPU manifest and archive ack. Exact original readback verified; synthetic archive deleted.

## Offline and compatibility gates

176/176 offline regression tests, seven workflows and 14 stored node schemas valid. Existing security remediation verified 12/12 deployed CPU graph configurations and five representative legacy renders on this same runtime. Fresh legacy BiRefNet model-based native submission also passed; no creative metadata or app reservation, exact archive readback and deletion verified. GitHub CI evidence recorded at closeout. No permanent studio or template app changes. Actual physical host or provider outage, exhaustive media/parameter/GPU combinations and browser cancellation-click qualification remain outside this representative scope.
At this checkpoint: two production Modal deployments, no ephemeral qualification apps; 1 running containers. All verified synthetic archives deleted, except the unverified lost action whose guarded metadata/scratch evidence is retained (no archive objects). No production deployment changes in A5.

## Final closeout

[Regression gate](https://github.com/faresmohamed260/renderlab/actions/runs/47256020936) and [CodeQL](https://github.com/faresmohamed260/renderlab/actions/runs/47256021111) both succeeded at d79b92d. GitHub open alerts: Dependabot 0, CodeQL 0, secrets 0. Two deployed Modal apps; final running containers: 0. No ephemeral qualification apps. A5 complete within stated scope; A6 next.

**2026-12-06 frontend retirement:** References to the previous temporary client, browser qualification and design plans above are historical; that frontend is removed. Native contracts and historical backend qualification evidence remain valid within their documented scope. The current Stitch frontend has not been integrated; the earlier Freefield frontend plan is superseded. [Cleanup record](FRONTEND-RETIREMENT.md).
