# Managed batch implementation

[Dashboard](../README.md) · [Design / upstream audit](BATCH.md) · [Handoff](../../HANDOFF.md)

**🟢 Implemented and deployed; representative Lite renders and archives verified.** Model-agnostic orchestration resides in the existing native Modal history service. No GPU service redeploy or additional backend/database.

![Managed batch architecture](../visuals/batch-architecture.svg)

## Contract

| Item | Initial implementation |
|---|---|
| Opt-in | Mode-owned form contract: batch.maxCount and optional batch.seedField |
| Count | 1–4; omitted/1 uses unchanged single-run path |
| Enabled modes | FIBO generate and edit; both Full/Lite; BiRefNet opted out |
| Seed | Base + zero-based child index, wraps within declared integer range; seedless modes supported |
| Identity | Owner-scoped SHA-256 parent, deterministic UUIDv5 child keys |
| Execution | One native batch request, serial managed child invocations, existing single GPU worker |
| Storage | Committed /history/batches parent; normal child metadata, claims, receipts, private R2 archives |

One request contains the shared originals and inputs. Every child uses the existing model-owned preparation and archive path, so provider preprocessing may run again for each child and originals are independently archived per child. No shared-preparation cache or R2 deduplication was introduced. No raw media is added to the parent record.

## Lifecycle and guarantees

| Event | Behavior |
|---|---|
| New batch | Commit parent + planned child identities before any dispatch |
| Child start | Commit dispatching marker, then call managed run once |
| Success | Existing archive acknowledgment committed before admitting next child |
| Non-success / uncertain | Stop further admissions; retain successful children; later children skipped |
| Duplicate parent | Matching request fingerprint returns existing parent; changed payload rejected |
| Interrupted parent | Explicit batch_recover only checks/recover existing children by original keys; no replay or automatic launch of untouched children |
| Cancel | Request cancellation of currently accepted child; a confirmed canceled child stops further admissions. No guaranteed cancellation before acceptance or between children |
| Delete | Preflight all children against ownership, claim, acknowledgment and manifest; delete exact child runs, commit progress and parent tombstone; interrupted removal retry uses same identities |

Cancellation races may allow a later child if the targeted child finishes successfully before cancellation takes effect; there is no separate durable cross-worker cancel flag. Recovery cannot regenerate a missing result. Batch deletion is logically grouped, not transactional across R2 objects; the parent retains progress for safe retry. History grouping in playground uses the local stable action correlation journal and committed child records, with a group link to its parent; each visible page can contain a subset of children. Native parent status is independent of the playground journal.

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

For edit use the ordinary managed model inputs/originals/bindings envelope with mode_id edit. Native batch_get/batch_recover/batch_delete are serialized on the existing single writer; use committed Volume projections for active status (the playground already does). Keep trusted identity and credentials server-side.

## Playground

![Actual batch count control](../visuals/playground-batch-controls.png)

![Actual read-only batch reattachment](../visuals/playground-batch-progress.png)

![Actual grouped history with synthetic runs](../visuals/playground-batch-history.png)

Select count, validate, submit once. View aggregate settled count and current child progress, child seeds/status, verified outputs after batch settlement, and grouped history. Recover/delete the batch through the parent. UI screenshots are synthetic qualification captures; not product UI.

## Qualification

![Managed batch GPU qualification](../visuals/batch-qualification.svg)

The existing archive writer remains authoritative. The playground parallelizes at most four independent committed child projections, and an output download resolves only the requested exact child before existing archive retrieval. No caching of owner/claim/ack state.

- Local core and bridge tests cover opt-in and bounds, wraparound, another seedless model, commit-before-admission, duplicate/restart no-replay, uncertainty, cancel, ownership, per-child archive acknowledgment, mixed outcomes and deletion preflight/retry.
- Actual Edge browser: count 4 validation; unsupported BiRefNet hides count; read-only reattachment to live parent displays four children. Grouped history expands owned synthetic children and links to the parent. No second POST.
- Live harness: apps/playground/tools/qualify_batch.mjs --execute; unique RL_BATCH_JOURNAL required. Three synthetic Lite batches: generation, masked single-ref and two-ref edit. --resume inspects only recorded actions; does not start subsequent unrecorded batches. Generation ×4, masked single-reference edit ×4 and two-reference edit ×4 succeeded (25.1, 65.1, 96.5 GPU seconds respectively). All 12 output downloads and exact original inputs/masks passed verification. All three guarded parent deletions passed. [Checkpoint evidence](batch-qualification-results.json).
- Full variant batch execution, actual cloud-worker interruption during a batch, and actual live cancellation remain unqualified until measured. Local tests do not imply production outage behavior.