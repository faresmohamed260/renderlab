# Web app hosting — options (PROPOSAL, 2026-12-11)

**Status: discussion only. Nothing chosen or built.** Building or deploying the web app needs the owner's approval and a security/contract review first (AGENTS.md). [Target system](../visuals/target-system.svg) · [Stack today](DEV-STACK.md)

## Today

| Piece | State |
|---|---|
| `renderlab.faresuniform.uk` | Vercel, static files from `site/` (maintenance page + `/auth/confirm` email-link page, strict CSP, no libraries) |
| API | Oracle, `https://79-72-92-247.sslip.io` (Caddy, Let's Encrypt). Accepts browser calls **only** from `https://renderlab.faresuniform.uk` |
| Sign-in | Supabase (email/password, Google, 2-step); the API checks the token on every call |

## Options

| | A · Static app on Vercel (recommended) | B · Everything on Oracle | C · Next.js server app on Vercel |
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
