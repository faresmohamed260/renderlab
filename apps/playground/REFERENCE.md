# RenderLab internal playground

> [Back to visual overview](README.md) · Detailed engineering reference retained from the previous README. Historical commissioning notes are not current status.


[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Visual library](../../docs/visuals/README.md)

**🟢 Current: P1–P6 and follow-up cleanup implemented.** [Open local playground](http://127.0.0.1:3300) when running; loopback only, no reboot startup. [Phase index](../../docs/playground/README.md) · [Latest results](../../docs/playground/CLEANUP-FOLLOWUP.md) · [Planned batch](../../docs/architecture/BATCH.md). Earlier phase notes are historical.

**Sections:** [Local use](#local-use) · [Trusted diagnostics](#trusted-diagnostics) · [Verification (P2)](#verification-p2) · [P3 forms and offline validation](#p3-forms-and-offline-validation) · [P4 lifecycle](#p4-lifecycle) · [P5 history and diagnostics](#p5-history-and-diagnostics) · [P6 qualification](#p6-qualification) · [Post-P6 cleanup](#post-p6-cleanup) · [Follow-up cleanup](#follow-up-cleanup)


P1–P6 managed inference, registry-driven forms, history, diagnostics and offline validation. Next.js 16.5.0, React 19.2.0, Astryx core/theme/CLI 0.7.17, StyleX 0.19.0, Tailwind 4.3.5. Exact versions are pinned in package.json and package-lock.json. Astryx precompiled CSS, neutral theme and token bridge follow the installed core README's Next.js + Tailwind instructions. No separate StyleX compilation.

## Local use

On WANDA, from this directory:

    npm ci
    npm run build
    npm start

Open http://127.0.0.1:3300. The production process binds IPv4 loopback only. npm run dev uses the same address/port. Do not expose the playground on LAN, via reverse proxy or public deployment without a separately approved access boundary. On 2026-12-03 the production shell was launched as a hidden local Node process; logs and PID are in B:\homelab\renderlab-inference\cleanup3-server.*. It is not a boot-persistent service. Do not stop an unrelated process if the port is occupied.

## Trusted diagnostics

GET /api/diagnostics runs tools/modal_diagnostics.py through a bounded server-only child process, using the existing authenticated WANDA Modal Python SDK profile. No secrets are copied into the app, client bundle or browser. Only safe handle resolution and committed volume checkpoint sizes are returned; no GPU calls. Fixed loopback Host and Origin checks reject foreign origins. Python must be on PATH (or set RENDERLAB_PYTHON server-side) with the authenticated Modal SDK available. Representative native inspect_models RPC and direct committed volume size checks passed in prior qualification. Handle hydration does not prove the functions are responsive. CPU diagnostics latency/failure is explicitly displayed, not a fake connected indicator. No arbitrary command execution or browser-selected backend URLs.

P3–P6 are implemented. Generate requires validation and no active action. For historical P2 evidence see the section below.

## Verification (P2)

Production build and TypeScript check passed. Real Edge headless smoke: navigation, theme toggle, disabled inference, actual diagnostic response (three native handles, all six checkpoint files by size), foreign Origin rejection (403), no page errors. No new Modal deployment or GPU rendering. Actual shell reference: ../../docs/visuals/playground-shell-p2.png. P1 contract remains authoritative for later phases.

## P3 forms and offline validation

GET /api/catalog projects the validated model registry, deriving direct-workflow forms from app manifests and reading model-owned form.json for preprocessors. FIBO uses schema/form.schema.json and models/fibo-2/form.json. The catalog excludes graph bindings, secrets and local paths; variants use checked-in qualification evidence, staged status remains unknown until inspected. POST /api/validate accepts multipart envelope and ordered file parts, uses bounded local Python/Pillow/jsonschema checks, checks dimensions, MIME/signature and encoded preparation-body size, and exercises the existing FIBO preprocessor with an offline writer stub. It does not invoke Gemini, Modal, R2 or inference. Validation returns workflow identity and counts, not a prepared graph or rendered image.

Local Python must have Pillow and jsonschema available. Run python -m unittest discover -s tools -p 'test_form_contract.py'. New preprocessed models require a model-owned form declaration and offline validation adapter; direct workflows use existing manifests. Current validation supports images only; audio/video validation remains unqualified. Mask upload only; drawing tools are not implemented. Variant and conditional form fields are functional. P4 enables actual managed generation after validation; a valid form alone does not guarantee inference.

## P4 lifecycle

See ../../docs/playground/P4-LIFECYCLE.md for implemented action routes, journal location, security boundaries, exact live tests and remaining qualification. Run local tests with python -m unittest discover -s tools -p 'test_*.py'. No new GPU backend or archive writer. Do not resubmit an uncertain action. Use New run only after committed terminal state. Live preview frame and newly interrupted archive recovery through the adapter remain unqualified. P5 history UI next.

### P4 hotfix

Inventory startup issue repaired and live CPU inventory verified; diagnostics now checks representative BiRefNet inventory RPC and direct size checks across all packs. Status polling is independent of optional live relay. Cold start can exceed inference duration. See HANDOFF.md. Current server logs p4-hotfix-server.*.

## P5 history and diagnostics

See ../../docs/playground/P5-HISTORY.md for the owner-filtered committed history, verified media routes, guarded deletion, per-pack diagnostics and scope. Original-reference bytes do not have a persisted checksum. Media is image-only with a 24 MiB limit. Recovery reopens the original correlated action. No cloud changes.

## P6 qualification

See ../../docs/playground/P6-QUALIFICATION.md and p6-workflow-results.json in that directory. Six real image workflow HTTP tests passed, including live deletion and preview; isolated R2 interrupted-archive recovery passed using synthetic GPU evidence. 23 regression tests. Opt-in qualification scripts and synthetic PNGs are under tools; preserve existing action IDs on resume, do not rerun uncertain actions. Production fault/other media limits remain.

## Post-P6 cleanup

See ../../docs/playground/CLEANUP.md. New references have independent history size/SHA-256 in addition to R2 object checksums. Legacy records are not rewritten. Real GPU-evidence isolated recovery passed. No boot persistence per owner. Current logs cleanup-server.*.

## Follow-up cleanup

See ../../docs/playground/CLEANUP-FOLLOWUP.md for the mask painter, measured browser acknowledgment, history performance, isolated live scratch qualification and Full/Lite evidence. The playground remains loopback-only and does not start on reboot. The mask uses registry media.paintOver, remains optional and single-reference only, and is cleared when its source changes. Upload masks remain supported. The browser reads the submission JSON and correlates its action ID; status and recovery still use the original action independently. A 202 acknowledgment is not a successful render. Use tools/qualify_browser.cjs without --execute for offline browser checks; explicit --execute with a new RL_BROWSER_JOURNAL authorizes one synthetic Full edit, never a replay. --references=1..4 selects the graph. tools/verify_browser_action.cjs --verify-and-delete verifies an existing synthetic journal and never submits. RL_PLAYWRIGHT may point to a local Playwright package. Current server logs cleanup3-server.*.
