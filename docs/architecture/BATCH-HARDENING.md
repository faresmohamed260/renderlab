# Managed batch hardening

[Dashboard](../README.md) · [Implementation](BATCH-IMPLEMENTATION.md) · [Handoff](../../HANDOFF.md)

**🟢 Implemented, deployed and qualified in representative live scope.** The existing single trusted history writer and single GPU worker remain unchanged.

## What changed

![Current batch architecture](../visuals/batch-architecture.svg)

| Capability | Behavior |
|---|---|
| Full variant | Same model-agnostic orchestrator as Lite |
| Shared preparation | Explicit model opt-in; VGL and transformed inputs prepared once; graph seed varies |
| Original storage | Owner/batch-scoped content-addressed original media, independent checksums per child |
| Durable cancellation | Immutable stop marker in existing history Volume; no additional children admitted after stop observed |
| Worker recovery | Reattach to the existing accepted claim/job only; no automatic regeneration |

The native control function writes only the cancellation marker and never changes run metadata. The last pre-dispatch marker check is the admission boundary. An already-admitted child may finish; the retired client historically attempted active GPU cancellation. The original history writer alone owns parent and child lifecycle transitions. All shared originals are removed only after every eligible child has been guardedly deleted. Old batch records and ordinary single runs retain their original layout.

## Measured evidence

![Managed batch hardening results](../visuals/batch-hardening.svg)

| Case | Live result |
|---|---|
| Full generate ×2 | 🟢 Outputs verified, parent deleted |
| Full masked edit ×2 | 🟢 Outputs and exact original bytes verified; 2 shared originals instead of 4 copies; parent deleted |
| Invalid cancellation fixture | 🟢 Rejected before child admission; empty parent deleted |
| Durable cancellation | 🟢 First child canceled; three skipped; parent deleted |
| Controlled GPU-worker stop and recovery | 🟢 Same job output recovered; three skipped; parent deleted |

Local test checkpoint: 64 infrastructure, 30 playground and 21 registry tests passed (115 total). Production build passed. No physical cloud-host or storage-provider outage is deliberately induced. The controlled stop qualification is gated to an exact active synthetic worker and its sole outstanding claim. All five synthetic parents (including the invalid fixture) were deleted and their scoped R2 listings verified empty. [Machine-readable evidence](batch-hardening-results.json).

## Scope

No added execution engine, database, GPU worker, global cache, cross-owner deduplication or automatic replay. Shared preparation remains in memory for the admitted parent; original media is durable in R2. The user may request video/audio work after the qualification is closed.
### Actual worker interruption

- Parent ffb8ae23-cb90-4cf5-ba57-9ee15d93ea10; accepted job 0baf716a-b5a6-4fd6-8939-063d69d796db, run 20261203-192046148-0761. The actual Modal stop was issued only after verifying the sole outstanding claim and exact worker ta-01M8YNFWJMGYD8W5BTHBMBMBHR. Replacement worker ta-01M8YNNNY5K0CSK7B62NABFA3R observed.
- Parent entered recoverable, child archive_pending, three skipped. Explicit same-parent recovery returned partial: original child succeeded with original job/run ID, committed receipt and matching archive acknowledgment, output 988011 bytes SHA-256 5353b6bbb40065fb3c633b5c8c257dd2964a9c5466c8ce98f8bbe237a2520bb4. Guarded deletion and empty R2 scope confirmed. No new render was submitted.
- This proves recovery after an actual controlled Modal GPU container stop during an admitted batch and archive interruption, not abrupt physical host loss before output creation. Live cancellation used the native stop-marker function plus the existing trusted GPU relay; the new browser cancel control was built/typechecked, not separately browser-click-qualified. No exhaustive Full settings matrix or global deduplication is claimed.

**2026-12-06 frontend retirement:** References to the previous temporary client, browser qualification and design plans above are historical; that frontend is removed. Native contracts and historical backend qualification evidence remain valid within their documented scope. The current Stitch frontend has not been integrated; the earlier Freefield frontend plan is superseded. [Cleanup record](FRONTEND-RETIREMENT.md).
