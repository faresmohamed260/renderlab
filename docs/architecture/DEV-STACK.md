# RenderLab stack (as of 2026-12-11, one setup)

Everything RenderLab uses today, checked live on 2026-12-11 (servers, cloud accounts, repo pins). One setup: no QA/test split. [Finished-system target](../visuals/target-system.svg) · [Cleanup](ONE-SETUP-CLEANUP.md) · [Checklist](AUTH-READINESS.md)

```
Browser ──HTTPS──► Oracle "renderlab-api" (Caddy ► API) ──socket──► job writer ──► Modal GPU pools ──► Cloudflare R2
                                                              │                         (renderlab-render)
                                                              ├──private HTTPS──► Oracle "renderlab-prompt" (prompt writer ► Gemini)
                                                              └──► Supabase Postgres (accounts, jobs, library)
```

## Services (cloud accounts)

| What | Used for | Plan / size |
|---|---|---|
| 🟢 **Oracle Cloud** (London) | 2 servers: `renderlab-api` (API, job writer, daily account pass) and `renderlab-prompt` (prompt writer, private only) | Always Free AMD Micro, 1 GB RAM + 2 GB swap each |
| 🟢 **Modal** | GPU renders only: app `renderlab-render` (pools fibo-2, kandinsky-imagesr-2, birefnet). Volumes `renderlab-models` (weights), `renderlab-inference-state` (empty) | A10G, up to 4 GPUs, 0 when idle, memory + GPU snapshots |
| 🟢 **Supabase** (eu-west) | Sign-in (email/password, Google, 2-step codes), Postgres 17.6 (jobs, library index, account tables) | Free plan; sign-ups off |
| 🟢 **Cloudflare R2** | Private image storage (owner-only 5-minute links) | one private bucket (empty since the 2026-12-11 wipe) |
| 🟢 **Google Gemini** | Prompt writing (`gemini-3.5-flash-lite`) | API key |
| 🟢 **Hugging Face** | Downloading model weights into the Modal volume (on demand) | token |
| 🟢 **Resend** | Account emails (reset, codes) sent through Supabase | sender set up |
| 🟢 **Vercel** | `renderlab.faresuniform.uk`: maintenance page + `/auth/confirm` email-link page (`site/`) | — |
| 🟢 **GitHub** | Code, Actions CI (offline regression gate), CodeQL security scan | — |
| 🟢 **Google Stitch** | UI design workspace (not wired to the backend) | — |
| 🟢 **sslip.io + Let's Encrypt** | API address `79-72-92-247.sslip.io` with a real HTTPS certificate (via Caddy) | free |

## Software (pinned versions, live)

| Layer | Pieces |
|---|---|
| Servers | Ubuntu 24.04.5 · Caddy 2.11.9 · systemd units (api, writer, account timer 02:40 UTC, prep) · Python 3.12.3 venv |
| API / writers (Python) | FastAPI 0.137.2 · Starlette 1.10.0 · Uvicorn 0.55.0 · Pydantic 2.14.4 · psycopg 3.3.9 · httpx 0.28.1 · aiohttp 3.14.5 · cryptography 51.0.1 (token checks) · Pillow 13.0.0 · jsonschema 4.26.0 · modal 1.7.0 (to call the GPU) |
| GPU image (Modal) | ComfyUI (pinned rev `dea870e`) · PyTorch 2.10.0 (CUDA 12.8) · comfy-api-proxy 0.1.6 · pinned custom nodes from `workflow-registry/packs` |
| Models | FIBO 2 (+ Lite), Kandinsky ImageSR 2, BiRefNet — 8 creative apps, 7 workflows (`apps/creative`, `workflow-registry`) |
| Registry tooling (Node) | Node 22 · TypeScript 7 · @comfyorg/sdk 0.5.0 · @aws-sdk/client-s3 · ajv |
| Checks | `tools/check_regressions.py` (Python unittest + creative app + docs checks), registry Node tests, CodeQL |
| This PC | Python 3.12 security venv (Modal CLI, tests) · Streamlit status dashboard on `127.0.0.1:8790` (auto-starts at login) · SSH key for Oracle |

## Leftovers spotted (not changed)

| Item | Note |
|---|---|
| 🟠 `deploy/oracle/health.py` + `renderlab-health.service` | Placeholder from setup step H3; disabled on both servers, still installed by `setup.sh` |
| 🟠 `typer`/`click` pins in `tools/requirements-ci.txt` | Comment says "Modal 1.4.2 compatibility"; Modal is now 1.7.0 |
| 🟠 `huggingface-hub` on both Oracle servers | Only the Modal model tools use it; not needed on Oracle |
| 🟢 Added 2026-12-11 | Hourly history backup to R2 (B4) and keep-busy on both Oracle servers (B5): [Server safety](SERVER-SAFETY.md) |
| 🟠 `renderlab-inference-state` volume | Empty; kept because older reads still name it |
