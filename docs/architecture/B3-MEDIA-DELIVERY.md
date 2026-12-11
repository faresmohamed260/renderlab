# B3 · Media delivery - 2026-12-10

[Checklist](AUTH-READINESS.md#active-to-do-list) | [Gap audit](ENTERPRISE-GAP-AUDIT.md) (gap 6) | [Earlier proposal](STORAGE-PERFORMANCE.md) | [P1 index](P1-LIBRARY-INDEX.md)

**Status: 🟢 complete and live (2026-12-10).** Owner resumed B3 and approved this design on 2026-12-10.

| Piece | Where | Status |
|---|---|---|
| Signing (AWS SigV4, matches AWS reference vectors) | [r2_signing.py](../../model-infra/r2_signing.py) | 🟢 tests |
| Object keys per run, paging, signed links, redirect, connection reuse | [library_index.py](../../model-infra/library_index.py), Node `History.projection` | 🟢 tests |
| Thumbnails/previews (own function, own role/table, deletion-safe) | [media_derive.py](../../model-infra/media_derive.py), `media_derive` + daily `media_derive_sweep` in [history_app.py](../../model-infra/history_app.py) | 🟢 tests |
| API: `/v1/media` 302, `list` paging (`before`, `limit` ≤ 100), links in list/get, 20 containers | [auth_api.py](../../model-infra/auth_api.py), [auth_boundary.py](../../model-infra/auth_boundary.py), [production_host.py](../../archive/model-infra/production_host.py) | 🟢 tests |
| Job receipts: reused connections (role checked once, closed on any error, pinged after 30 s idle) | [postgres_jobs.py](../../model-infra/postgres_jobs.py) | 🟢 tests |
| Additive migration (`runs.objects`, `derivatives`, role `renderlab_media_writer`; schema version stays 1) | [library-index-v2.sql](../../model-infra/library-index-v2.sql) | 🟢 applied 2026-12-10 (owner allowed the tool) |
| Read-only R2 token → Modal secret `renderlab-r2-read` (Object Read, renderlab-media only, no IP filter) | Cloudflare + Modal dashboards | 🟢 owner, 2026-12-10 |
| Media login (limited role, probe: cannot write runs, read users/jobs or change schema) + secret `renderlab-media-db` | agent | 🟢 |
| History deploy, index rebuild (112 runs, 11 with stored files), backfill sweep: 13 thumbs (avg 2.9 KB) + 2 previews, 0 errors; one run in 5.9 s | agent | 🟢 live |
| Key probe (ephemeral `renderlab-r2-read-check`, stopped): signed GET 200 image/webp, expired link 403, PUT 403, DELETE 403 | agent | 🟢 |
| API deploy (signed links, 302, paging, 20 containers); smoke: anonymous media/actions 401, 1 API container | agent | 🟢 live |
| Signed-in check: two accounts, cross-owner refusal, link expiry, deletion, before/after timing | agent + owner sign-in | 🟢 passed |

Fix found live: the slim container had no CA bundle for R2 TLS; `r2_signing` now uses pinned `certifi`.

Offline: regression gate all OK (281 + 9 + 34 + 5 + 9 + 8), Node 23/23; new: 11 library/derive/signing tests, API redirect test, connection-reuse test.

## Today 🔴

```
browser ─► API ─► ✍️ history writer (single, busy) ─► Node reads R2 ─► base64 ─► API decodes ─► browser
```

Every picture view (including each grid tile) waits behind the one writer, is copied twice and arrives full size. A single 0.5 MB image took 3.3 s in the API log (2026-12-09); there are no thumbnails and nothing is cached (`no-store`).

## Standard design 🟢

```
browser ─► API: "may I see run X / file Y?"  (session + owner check against the P1 index, no writer)
        ◄─ 302 to a signed R2 link for exactly that object, valid 5 min
browser ─────────────────────────────► R2 (private bucket) ─► bytes straight to the browser
```

This is the usual pattern (S3/R2 presigned URLs, CloudFront signed URLs): the app decides who may see what, and the storage service delivers the bytes.

| Piece | What | Why |
|---|---|---|
| 1 · Signed links | `list`/`get` return ready-signed thumbnail/preview/original links for the whole page in one response (one index query, signing is local math, no network). `/v1/media/...` keeps its URL and checks and answers 302 to a presigned R2 GET (5 min, exact key, content-type and filename fixed in the signature). | Writer out of every image view; no per-image round trip (50 tiles = 1 request, not 50); no 32 MB cap. |
| 2 · Read-only storage key | New R2 API token limited to object read on this bucket, used only by the API; the writer keeps its own read-write key. | Least privilege: the API can never change or delete media. |
| 3 · Thumbnails + previews | A separate, parallel `media_derive` function (not the single writer) makes WebP `thumb` (~256 px) and `preview` (~1280 px) after an image is archived and stores them beside the original (same run prefix, so deletion removes them). Deterministic names, idempotent, retried by a daily sweep; it records them in its own table `renderlab_library.derivatives` (own role) so the writer stays the only writer of run rows. Missing derivative → link to the original. Backfill for existing runs. Originals stay byte-exact. | Grid ~30 KB per tile; no extra work on the bottleneck. |
| 4 · Caching | Signed responses carry `Cache-Control: private, max-age=300`; the browser reuses them until the link expires. | Repeat views are instant; nothing shared between users. |
| 6 · API capacity | Reuse database connections inside each API container (today each read opens a new TLS connection, ~1.7 s); raise API `max_containers` 4 → 20 (scales to zero, CPU only). | Reads in tens of ms; 100 users polling fit comfortably. |
| 5 · Paging | `list` gets a cursor (`before=<run id>`, 50 per page) on the P1 index. | Large libraries load the first screen fast; the UI lazy-loads the rest. |

## Coupling and scale check (owner ask 2026-12-10)

| Question | Answer |
|---|---|
| Loosely coupled? | 🟢 Image bytes: storage ↔ browser only. Permission: API + P1 index only. Thumbnails: own function, own table. The writer is not on any image path (fallback only if the index is down). |
| Scales? | 🟢 Links are signed locally (no shared state); API scales out; R2 serves any volume; derivatives scale out. No new single point. |
| 100 users at once? | 🟢 for browsing and images after B3 + item 6. 🔴 not for 100 renders at once: see below, outside B3. |

### 100 users at once: whole system (measured config, 2026-12-10)

| Part | Today | 100 users at once | Fix |
|---|---|---|---|
| Library list/details | P1 index | 🟢 | done |
| Images | single writer, base64 | 🔴 wait behind renders | B3 |
| API | 4 containers × 8 = 32 in flight; ~1.7 s per read | 🟠 saturates when 100 poll | B3 item 6 |
| Submit/run | `history_action` max 1 container, no concurrency; each render holds it for the whole job (~45–90 s) | 🔴 renders strictly one after another: the 100th waits ~75 min | Parallel job runners: writer keeps short state updates, each render gets its own scalable runner (P4) |
| GPU | `Inference` max 1 A10G (jobs run one at a time) | 🔴 same ~75 min | Raise GPU max containers (owner cost decision; scales to zero, no user quotas) (P4) |
| Database | Supabase pooler | 🟢 with connection reuse | B3 item 6 |
| Proof | none | — | 100-user load test (reads CPU-only; renders with a small GPU sample) (P4) |

## Rules kept

- Bucket stays private; links are per object, per owner check, short-lived, never logged (`no-referrer`).
- Ownership: link issued only if the run is the caller's (P1 index, with writer fallback) and the file is in that run's view.
- Deletion: nothing changes; after delete, no new links; an already issued link stops working within 5 minutes (and the object is gone anyway).
- Exact originals and SHA-256 checks unchanged; derivatives are extra files, never replacements.

## Not in B3

- CDN with an auth Worker: only if measurements show R2 direct is too slow (R2 already serves from Cloudflare's network).
- Direct uploads (presigned PUT): belongs with U2 standalone uploads.
- Live preview frames while generating: P5.

## Build order (after OK)

1. Baseline: time and size of today's image, list and grid loads.
2. Signed links + read-only key (owner creates the R2 token in Cloudflare; the agent stores it in a Modal secret).
3. Thumbnails/previews + backfill.
4. Paging.
5. Live check: two accounts, cross-owner refusal, expiry, deletion, before/after timing.


## Signed-in live check - 2026-12-10

Relay `auth-runtime/prod_b2_qa.py` step G, accounts A (renderlab-qa) and B, no GPU work. Run 1 stopped on an over-strict test assertion (altered link expected exactly 403) before any change; fixed and re-run.

| Check | Result |
|---|---|
| A's list carries thumb/preview/original links | 🟢 |
| Thumbnail straight from R2 | 🟢 2,146 B in 0.33 s (run 1: 0.62 s) |
| Original straight from R2 | 🟢 546,764 B in 1.36 s (run 1: 1.05 s) |
| `/v1/media/...?size=thumb` → 302 private link, no-store, no-referrer | 🟢 1.61 s |
| Altered signature / link reused for another file | 🟢 403 / 403 |
| B: library, run and media address for A's image | 🟢 absent / hidden / 404 without link |
| Paging: page of 1, cursor continues, limit 101 refused | 🟢 |
| Link from the list after 5 minutes | 🟢 403 |
| Delete A's test job → thumbnail 404 in R2, media 404, gone from library | 🟢 |
| Signed-out tokens refused afterwards | 🟢 |

**Library list timing (from the owner's PC):** 2.77, 3.73, 4.11, 4.33, 1.80, 3.67 s vs 1.95, 1.84, 1.86 s before B3. Server logs show list execution ~1 s and ~0.35–0.44 s even for refused (signed-out) requests, so most time is distance and sign-in checking: API in us-east, database in eu-west, plus container cold starts. Not a B3 regression in function; tracked as P4 request speed.

**Note:** the deleted run's index row stays `deleting` (hidden; R2 objects gone) until the writer's daily reconcile (03:10 UTC) removes it; its derivative row cascades then. Verify after the next reconcile.

Closeout: relay stopped; Modal apps inference/history/auth-qualification/account-worker 0 tasks, api 1; 1 container (renderlab-api).
