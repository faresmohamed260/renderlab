# CPU work moves to an always-on Oracle server (P7)

**Owner direction 2026-12-11:** all CPU work leaves Modal for a free always-on host; Modal only renders, starting from GPU snapshots. **Host chosen: Oracle Cloud Always Free** (owner, 2026-12-11).

![Move plan](../visuals/cpu-host-move.svg)

## Why

| Today (Modal CPU) | Cost to the user |
|---|---|
| Prompt writer starts a new Python process per request | **6–7 s** of a ~10.5 s prompt step ([P0](PROMPT-MODEL-PLAN.md#p0-results---2026-12-11)) |
| CPU containers scale to zero | cold starts on the first request after idle |
| API → writer → render are separate Modal apps | extra hops on every job |

An always-on server keeps everything loaded: the prompt step should drop to ~4 s (Gemini only), with no CPU cold starts. Estimate until measured live.

## What moves, what stays

| Part | Today | After |
|---|---|---|
| Public API (`auth_api.py` / `production_host.py`) | Modal `renderlab-api` | Oracle server |
| Job writer: reserve, queue, delivery (`history_app.py`, `render_wait`, `_deliver`) | Modal `renderlab-history` | Oracle server |
| Prompt writing (`prepare_workflow`, Bria SDK + Gemini) | Modal `renderlab-inference`, new process per request | Oracle server, **kept loaded** (delivers P1) |
| GPU rendering (`Render`, A10G, GPU snapshot) | Modal `renderlab-render` | **unchanged**, spawned with a Modal token |
| Database (Supabase, eu-west-1 Ireland), media (private R2) | — | unchanged |

## Oracle server (owner sign-up)

| Item | Choice |
|---|---|
| Account | Oracle Cloud Free Tier, created by the owner (card check at sign-up; agent never handles card or password) |
| Home region (permanent) | **UK South (London)** — nearest to the database (Ireland) and Modal eu-west |
| Server | Ampere A1 Arm, Always Free shape (currently 2 OCPU / 12 GB), Ubuntu 24.04 |
| Login | SSH key made on WANDA; owner pastes only the **public** key at server creation |
| HTTPS | Caddy with an automatic certificate on a free hostname for the server's IP (no domain needed) |
| Free-tier limits to respect | home region only; servers idle for 7 days (<20 % CPU, network and memory) can be reclaimed: real traffic plus a light health check keep it in use; no SLA |

Sources (secondary, confirm on Oracle's page at sign-up): [2026 guide](https://www.metamorphosis.com.bd/insights/oracle-cloud-always-free-hosting-guide), [limits](https://leanopstech.com/blog/oracle-cloud-always-free-limits/).

## Steps

| # | Step | Who | Done when |
|---|---|---|---|
| H0 | Plan, SSH key, sign-up steps | agent | this page ✅ |
| H1 ✅ | Oracle account (owner, London) + servers. A1 Arm was out of capacity, so (owner OK 2026-12-11) two Always Free `VM.Standard.E2.1.Micro` servers: `renderlab-api` (API + job writer) and `renderlab-prompt` (prompt writer, kept loaded), AD-1, Ubuntu 24.04 Minimal, 1 GB RAM + 2 GB swap each; shape verified on the review page and from instance metadata. Move to one A1 server later when London has room. | owner + agent | agent logs in by key ✅ |
| H2 | Security review: open ports (443 only + SSH by key), firewall, updates, secrets storage, least-privilege keys | agent | review recorded here |
| H3 | Server setup: Python 3.12 venv with the same pins, Caddy, services restart on boot, logs | agent | health check over HTTPS |
| H4 | Secrets: database writer, R2, Gemini, Modal token placed on the server without passing through chat (method agreed with owner) | owner + agent | services start, nothing printed |
| H5 | Run API + writer + prompt writer on the server; render still spawned on Modal | agent | offline tests pass |
| H6 | Canary: QA account only, live Studio bridge pointed at the new API; measure press-Generate → image | agent | faster than today, no failures |
| H7 | Switch real users; Modal CPU apps kept stopped-ready for rollback, then retired | owner OK | owner approval |

## Rules that still apply

No quotas or paid tiers, no local GPU inference, ownership checks, durable receipts and **no automatic replay** of uncertain jobs, verified R2 archives, sign-ups stay off. Nothing switches for real users before the canary passes and the owner approves.
