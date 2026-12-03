# P1 — Playground integration contract audit

[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Visual library](../../docs/visuals/README.md)

**🟢 Historical P1 audit:** implementation followed in P2–P6. [Current status](CLEANUP-FOLLOWUP.md). Proposed sections are original design evidence, not current blockers.

**Sections:** [1. Verified reuse and gaps](#1-verified-reuse-and-gaps) · [2. Model-facing form contract](#2-model-facing-form-contract) · [3. Proposed browser contract (typed, implementation pending)](#3-proposed-browser-contract-typed-implementation-pending) · [4. Asynchronous identity and consistency design](#4-asynchronous-identity-and-consistency-design) · [5. Acceptance gate and implementation boundaries](#5-acceptance-gate-and-implementation-boundaries) · [6. Audit verification record](#6-audit-verification-record)


Date: 2026-12-03, Cairo. Audited implementation baseline 391e38d; documentation baseline c79d256. Status: design contract for P2–P6, NOT implemented API. No new service, deployed endpoint, UI code, model download or GPU render authorized by this audit. Keep the owner-approved Next.js/React/TypeScript/Astryx/Tailwind stack and Modal-only architecture.

## 1. Verified reuse and gaps

| Concern | Existing implementation / evidence | Required addition |
|---|---|---|
| Discovery | preparation_contract.catalog() validates model ownership; /health exposes workflow IDs, preprocessing flag. registry.ts validates graphs, inputs, variants. | Local safe catalog DTO and model-owned user-facing form metadata. |
| Input preparation | prepare_model + model preprocessor + protected /prepare. | Expose actual preprocessing fields, conditional forms, strict server validation; don't expose raw Comfy graph controls as public inputs. |
| Variant selection | variants.ts, app.default_variant, pinned packs and CPU inspect_models. | Catalog displays qualified vs unqualified combinations; distinguish staged weights from qualification. |
| Submission | Native history_action.spawn(request) returns a FunctionCall; FunctionCall.from_id(id).get(timeout) can reattach. Existing writer archives and tracks one run until terminal. | Trusted adapter, persistent local action/handle mapping, nonblocking acceptance/status. |
| Identity | history-service.ts owner-scoped SHA-256 gateway key; history.ts persisted actionHash; submission_keys.py committed reserved/accepted/refused claim. history_app.read_claim(owner,key) reads without GPU. | Read-only projection of exact committed metadata/claim while writer is busy. Never infer identity from a global queue. |
| Progress / preview | Runner.frames() parses SSE; History.Meter computes monotonic graph progress; History.follow keeps ephemeral live preview. | Owner-verified job event relay independent of writer, reuse Meter, latest preview or indeterminate state. |
| Cancellation | GPU SDK Job.cancel(), History.cancel() in-process; no native cancel action. | Safe accepted-job cancellation only after owner/claim match; pre-accept cancel requires separate writer cooperation and race tests. |
| History / recovery | Native run/recover/list/get/file/delete; verified R2 readback, ack, committed evidence. | Read-only list/get/media path that does not queue behind active writer. Preserve native writes/recovery/deletion. |
| Diagnostics | CPU inventory and preparation health; native execution timestamps; lab GPU compatibility map. | Display observed values, not estimates or lab timings as live metrics. |
| Credentials | trusted native Modal SDK, protectedFetch fixed HTTPS origin, Modal edge + bearer auth, private R2. | Local server-only credential boundary; no direct browser-to-Modal access. |

Source files: model-infra/preparation_contract.py, preparation_api.py, history_app.py, gateway.py, submission_keys.py, recovery_evidence.py, modal_app.py; workflow-registry/renderlab.ts, server/{registry,runner,history,history-service,variants,media-storage}.ts; models/*/model.json and preparation.py, apps/*/app.json.

Freefield reference at B:\Documents\GitHub\_handoff\freefield-reference is pinned b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb. server/server.ts startRun uses in-process async execution, and /api/history routes expose list, get, files, preview, cancel, delete; adapt route semantics and reuse Meter, registry and runner. Do NOT copy its void background promise, always-on assumptions, admission limits, public demo controls or direct local history writer: RenderLab already uses a durable native Modal invocation and one archive writer. Its web/js/workspace.js, views.js, catalog.js, media.js and paint.js are reference for field/preview behavior, not UI styling to replace Astryx.

## 2. Model-facing form contract

Separate model-owned request schema from existing graph app schema. A future model adds a validated form declaration with fields, modes, constraints and transport mapping in its model folder, not a new page or hardcoded React branch. For non-preprocessed models, derive scalar/file fields from existing app manifest and omit graph paths, raw node bindings, requirements, secret declarations and storage URLs. Proposed P3: schema-validated model-owned form metadata with a common field renderer and generic server mapping. Backend remains authoritative; conditional constraints validated both locally and by existing preparation. Unknown browser fields rejected.

FIBO 2.0 (model_id fibo-2):

| Request field | Type / rule |
|---|---|
| mode | generate or edit |
| instruction | text, <=16000 characters, required unless manual VGL or generation inspiration |
| vgl_json | advanced optional nonempty JSON object; string form <=100000 chars; bypass Gemini. Hide raw graph VGL field from ordinary form. |
| vgl_writer | gemini only if using writer; manual determined by vgl_json |
| images | ordered 1–4 edit references; none for generate; count maps to fibo-edit-1..4 |
| mask | optional image, edit with exactly one reference; backend thresholds luminance >8, resizes and gray-fills masked region; all-black mask ignored |
| inspiration | optional generation-only image for Gemini VGL, not diffusion reference; with manual VGL it does not affect generation, so hide/disable in manual mode |
| width, height | generate only; integers 256–1536 multiples of 16; default 1024 each; area <=1536*1024 |
| seed | integer 1–2147483647; default 42. Random option resolves once server-side, persisted before spawn; don't send -1 (preprocessor rejects). |
| steps | integer 1–8, default 4 |
| negative_prompt | <=4000 chars; backend sets CFG 2.0 if nonempty, 1.0 otherwise. No arbitrary CFG/prefix control. |
| variant | request envelope (not inputs); default lite, full explicit. |

Edit uses source graph dimensions rather than accepting generation size; don't show unsupported width/height controls. Mask, inspiration and original unmodified references must be archived independently of prepared graph uploads. Metadata vgl_json/vgl_writer/vgl_model/vgl_seconds is returned by preparation, but native managed path currently discards metadata except resolved values (VGL included). Preserve selected original instruction, exact resolved seed, requested mode/variant and safe preparation diagnostics in a future generic extension; do not claim preparation timing currently exists in history. Current history.total begins after preparation, not at UI submission. End-to-end latency requires a separately measured adapter timestamp.

BiRefNet (model_id birefnet):
- Single workflow birefnet-remove-background; one required image, output image with original dimensions and alpha. Full only; no variant selector beyond Full.
- Native no-preprocessor input envelope: workflow_id, values {}, uploads [{input_id:"image",file_path:safe_basename,content_type, data_base64}]. Send matching original in originals. Current prepare_model validates binding names, not actual media bytes; adapter must verify MIME/signature, dimensions and safe name before mapping. Never accept a caller-supplied prepared object.

All FIBO images: PNG/JPEG/WebP, max 24 MiB original bytes and 16 MP; graph inputs independently enforce decimal max_mb=24 (24,000,000 bytes), including converted PNGs. Preparation HTTP request body <=32 MiB including base64 + JSON. Enforce exact aggregate encoded body size; don't promise four 24 MiB images simultaneously. Validate prepared upload sizes before GPU submit; reject clear preflight errors. Modal native request/result transport may have additional limits; confirm with bounded synthetic tests in P4/P6. No broad video/audio transfer claim; current recovery evidence caps 256 MiB/file and 512 MiB/job.

## 3. Proposed browser contract (typed, implementation pending)

The browser speaks only to the local Next.js server. Reuse upstream history route pattern. Use multipart input with JSON envelope and referenced file parts; the adapter translates to native run request, not a generic browser proxy. Keep one fixed trusted personal owner for loopback-only playground (not a user-supplied owner), fixed allowlisted service origins, CSRF/Origin and Host checks for writes, private no-store responses. Do not bind to LAN without a separately approved access design.

See contract.ts for proposed DTOs; no code currently serves these routes. Proposed API:
- GET /api/catalog: safe model/mode/field metadata, workflow status, default/allowed variants, qualification warnings. No secret metadata. Derive staged status from CPU inspection when explicitly refreshed; default to unknown, no GPU wake.
- POST /api/history: validate multipart submission, resolve selected seed once, store stable action ID and spawn native history_action. Return 202 with actionId and known state; same key returns same action, changed payload under same key returns conflict. No await full render.
- GET /api/actions/:actionId: poll committed action/claim + function handle state, return known runId/jobId and phase. Read-only, no GPU wake when no accepted active job.
- GET /api/history and GET /api/history/:id: committed owner-scoped snapshots; no GPU wake. GET /api/history/:id/files/:file: verified private archive only; implement range support only when verified, avoid buffering large media blindly.
- GET /api/history/:id/events and /preview: owner-checked SSE or last live frame via trusted adapter; only for accepted active job, don't open new GPU connection for terminal history. Reuse Meter and parsing. Disconnect stops relay, never stops job.
- POST /api/history/:id/cancel: verify owner, exact accepted job and nonterminal state, invoke pinned SDK Job.cancel(); cancellation requested is not terminal confirmation. During pre-accept phases expose unavailable with explanation until safely supported. No whole-worker cancel/kill or FunctionCall.cancel() for generation cancellation.
- POST /api/actions/:actionId/recover: original owner/key only; native recover, not run. DELETE /api/history/:id: existing native terminal+ack guard, no bypass.
- GET /api/diagnostics: safe service/config/inventory observations; no automatic GPU wake or spend limits. Never return raw exception traces or credential values.


## 4. Asynchronous identity and consistency design

Use the existing Modal Python SDK on the trusted server side. A small local CLI bridge called by Next.js may invoke the native SDK without opening another HTTP listener (P2 prototype must confirm deployment credential mounting and call timeouts). Reuse TS runner for event/cancel. No new database or always-on cloud service. Keep a minimal local atomic action journal on B: outside git (metadata, opaque native call handle, resolved seed, request digest; no raw secret or unnecessary image copies). This is a transport correlation journal, not a new history store or scheduler. Serialize action reservation within the single local server; atomic writes and crash/restart validation. An action key must be a stable random UUID, scoped to configured owner.

Sequence:
1. Validate fields and file bytes. Allocate stable action ID, digest canonical request including ordered media hashes and resolved seed, and atomically record dispatching BEFORE native spawn. Duplicate key/payload returns existing; conflicting digest rejected. Do not persist base64 or secrets in logs.
2. Spawn existing native history_action once. Persist returned FunctionCall.object_id in journal, return 202. A lost response between spawn and durable handle is uncertain, NOT proof of failure. Reattach by handle using FunctionCall.from_id and get(timeout=0) only when supported; use bounded timeouts and distinguish not-ready from error. Never cancel the native call as a UI shortcut. Before any explicit recovery use committed metadata and claims. If no claim/metadata exists, queued preprocessing may still be underway; absence is not proof it never started. No automatic respawn; unresolved pre-accept cancellation/retry needs explicit evidence or operator review.
3. Native writer validates/prepares, persists history entry and verified original copies before submit. It can wait through Gemini preparation/queueing, GPU and archive. It does not expose a progress method. Do not call native get/list/recover behind the same busy writer as a polling mechanism.
4. Proposed read-only projection: trusted server reads committed volume files with Modal Volume read APIs (no writer mount mutation). Compute gatewayKey = SHA256(UTF-8 JSON.stringify([owner, actionId])). History actionHash = SHA256(UTF-8 JSON.stringify([owner, gatewayKey])). The GPU claim filename is SHA256(UTF-8 gatewayKey) + .json; it is a different hash from history actionHash. Reuse the exact encoding, and test the cross-language hash vectors. Validate run ID, owner, action hash, status, accepted job UUID, matching job ID if entry already has one. A claimed job without matching owned metadata is not eligible for relay/cancel. Use bounded scanning/index strategy; don't expose or mutate raw volume contents. P4 must prove cross-volume visibility, races and atomic snapshots with real synthetic running jobs; add narrow read-only CPU function only if existing SDK reads cannot meet the contract. No second writer.
5. Once accepted owned job is known, relay existing Runner.frames() / SDK job status and cancel. Meter is graph-derived approximate progress, never elapsed-time fabrication; terminal completion determined by committed history. SSE is not durable and may miss previews, queue state or progress during reconnect; return snapshot with null when unknown. Cancel may race with GPU success; show requested until committed terminal. If no job ID, cancel disabled until a safe cooperative mechanism is implemented.
6. GPU succeeded does not equal managed succeeded. Show archiving until native writer verifies all declared bytes and R2 and commits. Preserve archive_pending, lost, expired, reserved-only and recovery-blocked states as recoverable/uncertain (not regenerate). Recovery uses original key, same job and exact committed evidence. Delete only native terminal+ack path. Do not call read-only status in a way that wakes GPU for idle/archived jobs.
7. Browser refresh/restart reconnects through local action ID and committed history. Handle lost local journal gracefully via owned committed records; before accepted identity is established cannot guarantee restart recovery. No automatic retry with a new key. Existing managed history does not currently retain original natural-language request metadata beyond prepared values and media; P4 must address safe persistence if needed for diagnostics.

## 5. Acceptance gate and implementation boundaries

P2: pin compatible Next.js/React/Astryx/Tailwind versions after checking docs, build local loopback-only shell and prototype native bridge (read-only handle/inventory calls; no exposed secrets). Decide exact project path and local hosting; do not launch a public endpoint. P3: model-owned validated form metadata and dynamic Astryx controls; use actual constraints, selected variant availability/warnings and server mapping. P4: implement correlation journal, read-only committed projection, event relay, cancel and recovery; test duplicate/changed payload, lost response before/after spawn, refresh, ambiguous claim, ownership mismatch, cancel races, archive pending, no cold GPU wake, size limits. P5: list/get/download/preview and diagnostics; safe field redaction, bounded media handling, correct native versus end-to-end timings. P6: one representative run per existing graph, masked/inspiration paths, variant switch, refresh/cancel/recovery and original media integrity. Do not run unqualified large BF16 workloads implicitly. Existing 84-test baseline and 11 CPU graph variants remain historical evidence, not a playground qualification.

Decisions requiring verification during implementation: exact Modal SDK payload/return limits, cloud volume live-read freshness, native FunctionCall timeout/not-ready behavior, production credential storage and access from local container, large media streaming, and Astryx package/API versions. None is assumed implemented. P1 closes the source audit and proposed contract, not the P4 live acceptance gate.

## 6. Audit verification record

- Local regression: 52 infrastructure + 8 model + 5 lab + 19 Node = 84 passed. Registry and pack declaration checks passed. Proposed DTO syntax checked using Node's TypeScript stripping; DTOs are not runtime validators.
- Deployed native handles resolved for history_action, prepare_workflow and inspect_models. Local SDK signatures confirmed spawn, FunctionCall.from_id/get, Volume.listdir/read_file.
- Direct Modal volume listing confirmed all six expected checkpoint paths and expected byte sizes, including both BF16 files, both INT8 files, shared VAE and BiRefNet. This is presence/size verification, not a new hash check.
- Read-only committed metadata inspection confirmed the known rejected synthetic lost history entry without changing it. A fresh synthetic owner/key had no claim, and Python/Node gateway, history actionHash and claim-path hash vectors matched. No live-run visibility or cancel race is claimed.
- CPU inspect_models invocation did not return within the audit window (doctor timed out/failed BiRefNet status; direct invocation also stalled). Local audit clients stopped; direct volume reads still worked. Keep CPU inventory/health response behavior as an open P2 diagnostics check; no evidence of missing weights and no redeploy or GPU activation warranted. Last container list was empty.
- No application changes, cloud deployment, model staging or generation during P1. P1 source/design audit complete; P2 next, subject to verifying CPU diagnostics and native bridge behavior. P4/P6 live lifecycle acceptance remains pending.
