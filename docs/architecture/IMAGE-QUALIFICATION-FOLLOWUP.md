# Image qualification follow-up (historical, 2026-12-03)

[Native qualification log](../../model-infra/QUALIFICATION.md) | [Managed workflow evidence](../../workflow-registry/lab/managed-workflows.json)

The retired temporary client was used to qualify representative Full/Lite image routes. Both variants have 5/5 graph coverage across isolated lab and managed evidence. Full 1-reference masked and 2-reference runs took 30.3 and 43.0 GPU seconds; Full 3/4-reference runs took 44.2 and 44.6 seconds. Exact archive readback, independent original/output checksums and guarded synthetic deletion were verified. The last two runs are preserved in [raw evidence](full-multiref-results.json). Actual device telemetry was not independently recorded for managed tests; no exhaustive quality or parameter coverage.

The original cleanup also verified one exact orphaned synthetic input deletion, independent reference checksums, committed recovery using the same original GPU job, and three isolated CPU volume mounts exercising scratch quarantine and post-commit interruption. Production provider outage and physical host loss were not tested. See native qualification log for chronological evidence.

Original detailed reports and browser-specific evidence are historical at [cleanup](https://github.com/faresmohamed260/renderlab/blob/df0069f/docs/playground/CLEANUP.md), [follow-up](https://github.com/faresmohamed260/renderlab/blob/df0069f/docs/playground/CLEANUP-FOLLOWUP.md). The frontend was removed on 2026-12-06; prior evidence is not a claim that a frontend is currently available.
