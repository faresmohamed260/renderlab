# Web app hosting — decided: option A (2026-12-11)

**Status: 🟢 Owner chose option A (static app on Vercel) on 2026-12-11. ⚪ Nothing built yet.** Building or deploying the web app needs the owner's approval and a security/contract review first (AGENTS.md). [Target system](../visuals/target-system.svg) · [Stack today](DEV-STACK.md)

## Today

| Piece | State |
|---|---|
| `renderlab.faresuniform.uk` | Vercel, static files from `site/` (maintenance page + `/auth/confirm` email-link page, strict CSP, no libraries) |
| API | Oracle, `https://79-72-92-247.sslip.io` (Caddy, Let's Encrypt). Accepts browser calls **only** from `https://renderlab.faresuniform.uk` |
| Sign-in | Supabase (email/password, Google, 2-step); the API checks the token on every call |

## Options

| | A · Static app on Vercel (✅ chosen) | B · Everything on Oracle | C · Next.js server app on Vercel |
|---|---|---|---|
| How | Browser app (React + TypeScript, built once) on Vercel; it calls the Oracle API directly | Caddy on the Oracle API server also serves the web app files | Vercel runs server code that sits between browser and API |
| Fits what exists | 🟢 domain, email-link page and API origin rule already match | 🟡 new origin rule, site moves off Vercel | 🟡 adds a server layer |
| Speed | 🟢 files from a global CDN; API calls go straight to Oracle | 🟡 files from London only | 🔴 extra hop on every call (against the direct-path rule) |
| Risk | 🟢 site stays up if the Oracle server is lost | 🔴 one server = site and API down together | 🟡 two server layers to secure |
| Cost | 🟢 free tier | 🟢 free | 🟡 free tier limits on server code |
| Extra work | Own API address (e.g. `api.renderlab.faresuniform.uk`, one DNS record + Caddy) | Origin rule + deploys over SSH | Server code + secrets on Vercel |

## Sub-decisions for option A

| Decision | Recommendation |
|---|---|
| Framework | React + TypeScript + Vite + Tailwind (Stitch designs are Tailwind-based); rebuilt as components, never Stitch HTML pasted in |
| API address | `api.renderlab.faresuniform.uk` → Oracle (Caddy gets its own certificate); sslip.io retired after |
| Sign-in tokens | Supabase JS in the browser, short-lived tokens, strict CSP (like the email-link page) |
| Deploys | Vercel builds from GitHub `main`; preview links for checking before going live |

## Could Vercel do Oracle's job? (checked 2026-12-11)

Vercel Hobby (free) limits, from Vercel's docs: functions run at most **300 s**, up to 2 GB; **no persistent disk** (functions or daemons); monthly free pool **4 CPU-hours + 360 GB-hours of memory**; cron jobs **once a day** at most, ±59 min; always-on "daemons" exist (public beta) but use the same memory pool for every hour they run.

| Oracle job today | On Vercel Hobby | Verdict |
|---|---|---|
| API (sign-in checks, jobs, library) | Functions; short calls fit. A render wait holds a call ~40–70 s (under 300 s) | 🟡 possible, but each waiting call uses the memory pool |
| Job writer (the one durable writer, history files) | Needs one always-on process + its own disk. Daemon would use ~0.5 GB × 720 h = all 360 GB-hours; no disk, so the history must be rebuilt on Postgres/R2 | 🔴 big rewrite and uses the whole free pool |
| Prompt writer (kept loaded so prompts take 1.7–5 s) | Always-on daemon = same pool problem; as functions it cold-starts again (~10 s before Oracle) | 🔴 slower or not free |
| Daily account pass | Daily cron fits | 🟢 fits |

**Recommendation:** keep Oracle for the writers (always-on, own disk, free). Use Vercel for the web app (option A). The API could move to Vercel later only if measurements (P4) show a reason.

## Research: AWS Amplify (2026-12-11, owner asked; no decision)

Read from [AWS Amplify pricing](https://aws.amazon.com/amplify/pricing/) on 2026-12-11 (plans relaunched 2026-11-30, per a secondary source).

| | Amplify Basic ($0) | What RenderLab needs |
|---|---|---|
| Static web app hosting + CDN | 🟢 25 apps, 100 GB transfer, 1M requests; never bills (pauses at the limit) | 🟢 fits the static app (same role as Vercel, option A) |
| Server compute | 🟠 5 vCPU-hours / month for hosting compute (incl. builds) | 🔴 the API, job writer and prompt writer run all day: not a fit |
| Backend (PostgreSQL + auth + data API) | 🟠 1 GB, sleeps after 5 min idle, wakes "in seconds" | 🔴 we already use Supabase; a sleeping backend adds wait time to press-Generate |
| Long-running daemons, Unix sockets, keep-busy, local history disk | 🔴 not offered | 🔴 needed by the job writer |

Verdict: Amplify could replace Vercel for the static app only; it cannot replace the Oracle servers. Paid Pro is $20/month (owner rule: no paid plans unless approved).

## Research: other free all-in-one options (2026-12-11, owner asked; no decision)

Need: always-on CPU for the API + job writer + prompt writer, no sleeping (sleep adds wait after pressing Generate), no paid plan.

| Option | Always on? | Fit | Notes |
|---|---|---|---|
| **Oracle Always Free** (current) | 🟢 yes | 🟢 already live | Arm A1 (4 cores / 24 GB) is the big free allowance; retry job running |
| [Northflank Sandbox](https://northflank.com/pricing) | 🟢 "always on, no sleeping" (official page) | 🟠 possible backup | 2 services + 2 jobs + 1 database, up to $20/mo of resources; card for identity check reported by third parties (unverified) |
| Google Cloud free e2-micro | 🟢 yes | 🟠 weaker than now | 1 small VM, US regions only (third-party source); same class as our E2 Micro |
| Google Cloud Run free tier | 🔴 scales to zero | 🔴 | 240k vCPU-s/month ≈ 67 h; long-running writer does not fit |
| Cloudflare Workers free | 🔴 per-request only | 🔴 | 10 ms CPU per request, no background daemon |
| Render free | 🔴 sleeps after 15 min | 🔴 | |
| Railway / Koyeb | 🔴 sleep or no free plan for new users (sources conflict) | 🔴 | |
| AWS Amplify Basic | 🔴 | 🔴 | see section above |

Verdict: nothing free beats Oracle for always-on CPU. Northflank Sandbox is the only credible free backup (2 always-on services). Supabase (DB/auth), R2 (files), Vercel (static app) and Modal (GPU) remain separate pieces.

### Northflank free plan in detail (2026-12-11, official pages)

Sources: [pricing](https://northflank.com/pricing), [billing docs](https://northflank.com/docs/v1/application/billing/pricing-on-northflank), [quotas](https://northflank.com/docs/v1/application/billing/resource-plans-and-quotas).

| Item | Free "Developer Sandbox" |
|---|---|
| Runs | 2 services (always on), 2 scheduled jobs (one run at a time), 1 database add-on |
| Size | up to $20/month of resources: about 0.5 core + 1 GB ($12) plus one smaller service; their price is $0.01667 per core-hour, $0.00833 per GB-hour |
| Card | 🔴 required for every user (identity check, not charged; free plan says "no unexpected charges") |
| GPU | none on free projects (fine: GPU stays on Modal) |
| Their own warning | free tier "should not be used for production applications" |
| Extra | 1 bring-your-own-cloud cluster (your cloud bills you) |

RenderLab fit: 🟠 backup only. Our API, job writer and prompt writer are 3 programs (2 allowed), and the API and writer share one machine's disk and local socket, so they would have to be packed into one container (code change). Roughly the same CPU as the current Oracle E2 Micro, far less than the free Oracle Arm server. Needs the owner's card.
