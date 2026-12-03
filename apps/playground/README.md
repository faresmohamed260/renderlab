# RenderLab internal playground

P2 shell only. Next.js 16.5.0, React 19.2.0, Astryx core/theme/CLI 0.7.17, StyleX 0.19.0, Tailwind 4.3.5. Exact versions are pinned in package.json and package-lock.json. Astryx precompiled CSS, neutral theme and token bridge follow the installed core README's Next.js + Tailwind instructions. No separate StyleX compilation.

## Local use

On WANDA, from this directory:

    npm ci
    npm run build
    npm start

Open http://127.0.0.1:3300. The production process binds IPv4 loopback only. npm run dev uses the same address/port. Do not expose the playground on LAN, via reverse proxy or public deployment without a separately approved access boundary. On 2026-12-03 the production shell was launched as a hidden local Node process; logs and PID are in B:\homelab\renderlab-inference\p2-server.*. It is not a boot-persistent service. Do not stop an unrelated process if the port is occupied.

## Trusted diagnostics

GET /api/diagnostics runs tools/modal_diagnostics.py through a bounded server-only child process, using the existing authenticated WANDA Modal Python SDK profile. No secrets are copied into the app, client bundle or browser. Only safe handle resolution and committed volume checkpoint sizes are returned; no GPU calls. Fixed loopback Host and Origin checks reject foreign origins. Python must be on PATH (or set RENDERLAB_PYTHON server-side) with the authenticated Modal SDK available. Native inspect_models RPC is not yet verified; direct committed volume list succeeds. Handle hydration does not prove the functions are responsive. CPU diagnostics latency/failure is explicitly displayed, not a fake connected indicator. No arbitrary command execution or browser-selected backend URLs.

P3: replace provisional navigation/form content with validated model-facing registry metadata and dynamic Astryx controls. P4: implement managed submit, progress, preview, cancel, recovery. P5: history/media/diagnostics. Disabled Generate is intentional; no inference action exists in P2.

## Verification (P2)

Production build and TypeScript check passed. Real Edge headless smoke: navigation, theme toggle, disabled inference, actual diagnostic response (three native handles, all six checkpoint files by size), foreign Origin rejection (403), no page errors. No new Modal deployment or GPU rendering. Actual shell reference: ../../docs/visuals/playground-shell-p2.png. P1 contract remains authoritative for later phases.
