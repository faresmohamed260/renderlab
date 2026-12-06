# Storage and media delivery — optimization proposal

[Dashboard](../README.md) | [Handoff](../../HANDOFF.md) | [Infrastructure reference](../../model-infra/REFERENCE.md)

**Status: proposed, not implemented or benchmarked (2026-12-06).** Retain private Cloudflare R2 and Modal-only inference. No provider migration, runtime changes, frontend implementation or live GPU work is authorized by this documentation task. Existing archive, ownership, recovery and checksum contracts remain authoritative.

| Recommendation | Priority |
|---|---|
| Direct presigned uploads and result downloads | High |
| Automatic WebP thumbnails and previews | High |
| Authenticated CDN delivery and browser caching | High |
| Lazy loading and cursor pagination | High |
| R2 Local Uploads | Test first |
| Modal GPU regional alignment | Test first |
| Change storage provider | Not recommended without evidence |

## Input uploads

![Proposed direct upload path](../visuals/storage-upload-proposal.svg)

Prefer short-lived, scoped presigned PUT URLs issued after owner authentication for direct browser-to-R2 transfer rather than proxying bytes through an application server. Restrict CORS to intended origins, enforce input limits, verify object identity, size/type and checksums before GPU admission, and handle incomplete uploads safely. Consider multipart for larger media only if justified. Audit existing contracts before changing anything.

Test R2 Local Uploads if available. A faster upload may trade off against time until a distant Modal worker reads the object. Measure both upload completion and upload-to-worker-read.

## Result downloads

Prefer direct authorized original downloads via short-lived presigned GET or an authenticated delivery layer. Avoid unnecessary proxying through inference workers or application servers. Verify actual bucket configuration (previously Western Europe) and GPU region placement; compare transfer speed, availability, cold starts and overall job completion.

R2 S3 presigned URLs are not custom-domain CDN URLs. Edge caching for private media may require a Worker or equivalent authorization layer that checks access before serving cached content. Never publicize the private bucket or allow cross-owner cache leakage. Preserve original quality, archive checksums and durable identities.

## Library media

![Illustrative transfer comparison](../visuals/storage-media-size-comparison.svg)

| Representation | Purpose | Example size |
|---|---|---:|
| Original | Exact download and editing | 5 MB |
| Preview | Media viewer | 250 KB |
| Thumbnail | Library grid | 30 KB |

For 100 images: 500 MB originals vs 25 MB previews vs 3 MB thumbnails (99.4% less data). Hypothetical decimal sizes, not measurements or fixed targets.

Generate appropriately sized WebP derivatives, preserving transparency and checking quality. Keep original bytes immutable. Make derivative generation idempotent, model-agnostic and independently retryable without weakening archive verification or unnecessarily delaying durable completion. Track versions, dimensions and ownership; remove derivatives consistently with guarded media deletion.

Return paginated metadata rather than image bytes. Load visible thumbnails first, lazy-load offscreen images, use stable dimensions, and load previews/originals only when requested. Limit concurrent requests and cancel stale requests. Test browser/CDN caching for logout, revoked access, URL expiry, invalidation and deletion. Avoid persistent caching of sensitive content when required by the threat model.

## Benchmark plan

![Theoretical transfer time](../visuals/storage-transfer-time-example.svg)

1. Audit current contracts/configuration; identify already implemented features.
2. Measure cold/warm upload, upload-to-worker-read, archive completion, download TTFB and throughput across realistic locations and speeds.
3. Test libraries of 100 and 1,000 items: first visible grid load, bytes, requests, p50/p95 latency, cache hit ratio and memory. Measure derivative encoding, storage and R2 operation costs.
4. Compare standard versus Local Uploads and available Modal regions; live tests require separate authorization.
5. Verify cross-owner access denial, expired links, deletion, exact original checksums and interrupted-archive recovery. Establish a baseline before setting targets.

Theoretical seconds = decimal MB × 8 / Mbps. At 30 Mbps: 5 MB original 1.33 s; 100 originals 133.33 s; previews 6.67 s; thumbnails 0.80 s. Excludes latency, overhead, encoding and contention. Use upstream speed for uploads, downstream for downloads.

## References

- [R2 presigned URLs](https://developers.cloudflare.com/r2/api/s3/presigned-urls/)
- [R2 Local Uploads](https://developers.cloudflare.com/r2/buckets/local-uploads/)
- [R2 custom domains](https://developers.cloudflare.com/r2/buckets/public-buckets/) (not permission to publicize private media)
- [Modal region selection](https://modal.com/docs/guide/region-selection)

**Next action when separately authorized:** read-only audit and baseline measurements, then prioritize evidenced gaps. No implementation or benchmark performed for this proposal.
