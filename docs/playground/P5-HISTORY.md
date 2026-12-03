# P5 — history and diagnostics

[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Visual library](../../docs/visuals/README.md)

**🟢 Implemented:** follow-up increased bounded history reads to 12 concurrent workers and added original reference SHA-256/size for new runs. [Latest evidence](CLEANUP-FOLLOWUP.md). Original P5 descriptions below are historical.


The local Next.js playground now provides History without creating another history database or writer. The trusted Python bridge reads committed Modal volume metadata, filters by the configured playground owner, and returns projected fields only. List requests scan at most 40 metadata entries per page, at most 20 owned runs, using five concurrent read workers. Refresh restarts pagination; a moving archive can shift scan offsets. No inference/GPU endpoint is called for list or detail.

Routes:
- GET /api/history?offset=0: owner-filtered page.
- GET /api/history/:id: committed run identity, variant, status, actual timing, allowlisted resolved parameters, media manifest, recovery eligibility and terminal acknowledgement.
- GET /api/history/:id/file?file=...: native history writer's existing file action, fixed owner and listed file only. Check image signature and 24 MiB limit; output byte size and SHA-256 must match metadata. Existing original-reference records do not have stored checksums; original bytes are retrieved, not claimed checksum-verified.
- DELETE /api/history/:id: requires an explicit UI confirmation and a fresh server-side terminal-state/claim/acknowledgment check. Uses the existing native guarded deletion action; removes the run and its archived media together, not individual files. No deletion of another owner's data, active runs, reserved-only jobs or unacknowledged archives.
- Recovery links reopen the matching local action only; no new job submission. Existing P4 recovery path remains authoritative.
- Diagnostics includes each of the three existing model packs' observed file counts/sizes, with actual representative inventory RPC result. The counts are not newly computed checkpoint hashes or inference tests.

Image preview/download only (24 MiB maximum); native file and delete calls share the serialized CPU history writer and may wait while it is busy. No new cloud deployment, downloads or GPU renders. Older uncorrelated history may not have a local action ID; recovery is disabled in that case. Resolved VGL is available; original natural-language prompt, preparation latency and per-run GPU type are not fabricated if not stored.

Tests: 20 local playground tests passed (15 prior + 5 P5 ownership/metadata redaction, ack/claim, media integrity, deletion and recovery correlation tests). TypeScript and production build passed. During live verification, parallelized the initial slow list scan (25 metadata entries, 8.4s direct observation) and fixed successful run detail incorrectly returning 404 when error:null. Live deletion of owner data is not part of this qualification. Remaining P4/P6 gates retained.

Final real browser qualification passed: list/detail for the saved FIBO run, actual original and verified output images displayed, deletion confirmation and cancel (no delete sent), unrelated run rejected 404, foreign-origin deletion rejected 403, per-pack diagnostics and zero page errors. Fixed catalog-load/navigation race and rebuilt. Screenshot masks user media, filenames and run metadata. Live synthetic deletion via this new route remains a P6 gate; no user data changed.
