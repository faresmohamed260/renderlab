# Managed batch implementation

[Dashboard](../README.md) · [Design / upstream audit](BATCH.md) · [Handoff](../../HANDOFF.md)

**🟢 Implemented and deployed; representative Lite and Full renders and archives verified.** Model-agnostic orchestration resides in the existing native Modal history service. No GPU service redeploy or additional backend/database.

![Managed batch architecture](../visuals/batch-architecture.svg)

## Contract

| Item | Initial implementation |
|---|---|
| Opt-in | Mode-owned form contract: batch.maxCount, optional batch.seedField and sharedPreparation.seedValue |
| Count | 1–4; omitted/1 uses unchanged single-run path |
| Enabled modes | FIBO generate and edit; both Full/Lite; BiRefNet opted out |
| Seed | Base + zero-based child index, wraps within declared integer range; seedless modes supported |
| Identity | Owner-scoped SHA-256 parent, deterministic UUIDv5 child keys |
| Execution | One native batch request, serial managed child invocations, existing single GPU worker |
| Storage | Committed /history/batches parent; batch-scoped shared originals; independent child metadata, claims, receipts and outputs |

One request contains shared originals and inputs. Modes explicitly opting into sharedPreparation prepare once using the base seed and then override only the reviewed graph seed value per child. FIBO generate/edit opt in: the VGL instruction and transformed references are common; the render seed differs. Other models keep independent preparation unless they opt in. Shared prepared bytes exist only in the active trusted invocation, not a permanent cache. No raw media is added to the parent record. Recovery never starts unadmitted children. Originals use private batch-scoped SHA-256/file keys in R2; each child retains an independent checksum/size manifest and separate outputs. No cross-owner/cross-batch deduplication or output deduplication.

## Lifecycle and guarantees

| Event | Behavior |
|---|---|
| New batch | Commit parent + planned child identities before any dispatch |
| Child start | Commit dispatching marker, then call managed run once |
| Success | Existing archive acknowledgment committed before admitting next child |
| Non-success / uncertain | Stop further admissions; retain successful children; later children skipped |
| Duplicate parent | Matching request fingerprint returns existing parent; changed payload rejected |
| Interrupted parent | Explicit batch_recover only checks/recover existing children by original keys; no replay or automatic launch of untouched children |
| Cancel | Commit an immutable owner-scoped stop marker via native batch_cancel; check before preparation and before each child admission. The retired client historically attempted best-effort cancellation of the accepted GPU job. |
| Delete | Preflight all children against ownership, claim, acknowledgment and manifest; delete exact child outputs then shared originals, commit progress and parent tombstone; interrupted removal retries exact identities. Direct shared-child deletion refused. |

Cancellation is acknowledged only after the immutable marker is read back. The last marker check is the admission boundary: no additional child is admitted after the stop is observed; an already-admitted child may settle, and GPU interruption is best-effort. Stop markers live in the existing history Volume; the control-plane function never writes run or parent metadata. Recovery cannot regenerate a missing result. Batch deletion is logically grouped, not transactional across R2 objects; the parent retains progress for safe retry. Historical grouping in the retired client used the local stable action correlation journal and committed child records, with a group link to its parent; each visible page can contain a subset of children. Native parent status is independent of the playground journal.

## Trusted native API

Use the existing authenticated Modal history_action handle. Example (new intentional user action only):

```python
import modal, uuid
h = modal.Function.from_name("renderlab-history", "history_action", environment_name="main")
key = str(uuid.uuid4())
call = h.spawn({
    "action": "batch_run", "owner": "trusted-owner", "key": key,
    "model_id": "fibo-2", "mode_id": "generate", "variant": "lite",
    "batch_count": 4,
    "inputs": {"mode": "generate", "instruction": "A geometric cube",
               "seed": 42, "steps": 4, "width": 512, "height": 512},
    "originals": []
})
# Persist key and call.object_id in the trusted application.
# Do not submit again if the response is uncertain.
# When settled: call.get(), or h.remote({"action": "batch_get", "owner": ..., "key": key})
```

For edit use the ordinary managed model inputs/originals/bindings envelope with mode_id edit. Native batch_get/batch_recover/batch_delete/batch_archive_inspect are serialized on the existing single writer; use committed Volume projections for active status (the retired client used this approach). Keep trusted identity and credentials server-side. The independent authenticated Modal function batch_cancel(owner,key) writes only a stop marker and returns after readback; unlike the long history writer it is not blocked by an executing batch.

## Historical retired-client qualification

[Actual batch count control (historical)](https://github.com/faresmohamed260/renderlab/blob/df0069f/docs/visuals/playground-batch-controls.png)

[Actual read-only batch reattachment (historical)](https://github.com/faresmohamed260/renderlab/blob/df0069f/docs/visuals/playground-batch-progress.png)

[Actual grouped history with synthetic runs (historical)](https://github.com/faresmohamed260/renderlab/blob/df0069f/docs/visuals/playground-batch-history.png)

Select count, validate, submit once. View aggregate settled count and current child progress, child seeds/status, verified outputs after batch settlement, and grouped history. Cancel/recover/delete the batch through the parent. UI screenshots are synthetic qualification captures; not product UI.

## Qualification

![Managed batch GPU qualification](../visuals/batch-qualification.svg)

The existing archive writer remains authoritative. The retired client historically parallelized at most four independent committed child projections, and an output download resolves only the requested exact child before existing archive retrieval. No caching of owner/claim/ack state.

- Local core and bridge tests cover opt-in and bounds, wraparound, another seedless model, commit-before-admission, duplicate/restart no-replay, uncertainty, cancel, ownership, per-child archive acknowledgment, mixed outcomes and deletion preflight/retry.
- Actual Edge browser: count 4 validation; unsupported BiRefNet hides count; read-only reattachment to live parent displays four children. Grouped history expands owned synthetic children and links to the parent. No second POST.
- Historical, retired browser harness: [`qualify_batch.mjs --execute` (retired)](https://github.com/faresmohamed260/renderlab/blob/df0069f2f71b06727148872e6f88ec5981f527f3/apps/playground/tools/qualify_batch.mjs); unique RL_BATCH_JOURNAL required. Three synthetic Lite batches: generation, masked single-ref and two-ref edit. --resume inspects only recorded actions; does not start subsequent unrecorded batches. Generation ×4, masked single-reference edit ×4 and two-reference edit ×4 succeeded (25.1, 65.1, 96.5 GPU seconds respectively). All 12 output downloads and exact original inputs/masks passed verification. All three guarded parent deletions passed. [Checkpoint evidence](batch-qualification-results.json).
- Hardening follow-up: [Full variants, shared storage and stop/recovery qualification](BATCH-HARDENING.md). Local tests do not imply production outage behavior.
**2026-12-06 frontend retirement:** References to the previous temporary client, browser qualification and design plans above are historical; that frontend is removed. Native contracts and historical backend qualification evidence remain valid within their documented scope. The current Stitch frontend has not been integrated; the earlier Freefield frontend plan is superseded. [Cleanup record](FRONTEND-RETIREMENT.md).
