# One setup cleanup (done, 2026-12-11)

Owner direction: no production / QA / dev / test split, no "old path / new path", no canary lists. One setup, built the way production should be. Only the owner and the agent use it, and all data is disposable.

**Status: 🟢 steps 1–8 done (2026-12-11).** ⚪ Not yet verified: a real render. The accounts were deleted, so the owner first adds an account in the Supabase dashboard, then does one single render and one batch, timed.

| # | Result |
|---|---|
| 1 | 🟢 Every app run goes to the GPU pools (`RoutingTransport` sends all to `render_wait`); the writer never uses the old GPU path |
| 2 | 🟢 API startup is production-only (refuses QA users, test job lists, non-production modes); writer isolation switch removed; dashboard QA-relay check replaced by an Oracle API health check; Fibo bridge accepts any signed-in account (now `tools/fibo_studio_bridge.py`) |
| 3 | 🟢 56 old scripts, QA pages and Modal host files moved to `archive/`; `model-infra/qualification` renamed `model-infra/contracts` (offline contract tests and SQL suites) |
| 4 | 🟢 `modal_app.py` = GPU image + model-file tools only; app `renderlab-inference` **stopped** (tools run on demand with `modal run`, nothing deployed) |
| 5 | 🟢 Deleted 9 secrets and volumes `renderlab-history-state`, `renderlab-lab`. Kept: `r2-render`, `huggingface` (used by Modal) and `r2`, `r2-read`, `gemini`, `account-worker` (the saved source of Oracle's keys for `tools/oracle_push_secrets.py`) |
| 6 | 🟢 All 3 accounts deleted (owner adds accounts in the Supabase dashboard; sign-ups stay off) |
| 7 | 🟢 Wiped: 15 jobs, 21 attempts, 100 render tasks, 214 runs, 173 derivatives, account rows; Oracle history and call files (and the old isolated copy); 52 R2 media files; the old Modal claims volume (emptied, kept because old-path reads still name it). Config kept: 3 render pools, budget row, schema versions |
| 8 | 🟢 AGENTS.md, checklist, handoff updated |

Live now: Modal = `renderlab-render` only, 0 containers idle. Oracle = API + job writer + account timer (api host), prompt writer (prompt host); health OK, backlog 0.

## Target

```
Browser ──► Oracle API ──► Oracle job writer ──► Modal GPU pools (renderlab-render) ──► R2 storage
                               │
                               └──► Oracle prompt writer
Modal also keeps: renderlab-inference reduced to the model-file tools.
```

| Today | Target |
|---|---|
| 🔴 Only the QA account's renders use the GPU pools; other accounts and batches go to an old GPU path that is switched off | 🟢 Every render (single or batch, any account) uses the GPU pools |
| Canary list `RENDERLAB_RENDER_QUEUE_OWNERS`, QA-only checks, a "qualification users" list | none |
| Old GPU path (`Inference` + `hold` in `renderlab-inference`), old prompt writer on Modal | removed |
| Stopped Modal twins kept for rollback (writer, API, account worker, QA login app) and their keys | deleted |
| 43 qualification scripts and QA pages pointing at stopped services | archived out of active source |

All 8 apps run on fibo-2, kandinsky-imagesr-2 or birefnet. All three already have GPU pools.

## Steps (in order)

| # | Step | Kind | Risk |
|---|---|---|---|
| 1 | **Fix renders now:** every app run goes through the direct GPU path. Remove `RoutingTransport` and the owner list, so the API always uses `render_wait`. Remove the "old path" fallback in the writer: anything that can't go direct is queued for the pools and never sent to the old GPU path. | code + tests, restart Oracle API and writer | 🟡 first real renders through Oracle; batches use the same direct path that was measured at 54.5 s |
| 2 | **Remove QA splits:** `RENDERLAB_AUTH_QUALIFICATION_USERS`, QA-only checks in tools (bridge `QA_USER` becomes "any signed-in account"), and the QA wording in docs and the dashboard | code + docs | 🟢 |
| 3 | **Archive old test harnesses:** move `qualify_*.py`, `model-infra/qualification/` and QA pages into `archive/` (kept in Git history and out of CI and active code); keep the unit tests | repo | 🟢 |
| 4 | **Slim `renderlab-inference`:** keep only the model-file tools (`inspect_models`, `download_pack`, `stage_model`, version checks). Remove `Inference` + `hold`, `prepare_workflow`, the test lab and the `object_info` / validation helpers that only served the old path. Redeploy (image builder 2025.06). | code + Modal deploy | 🟡 one image rebuild (CPU only) |
| 5 | **Delete Modal leftovers:** stopped apps' keys (10: `history-edge`, `api-production-config`, `render-rollout`, `account-worker`, `account-worker-db`, `library-db`, `media-db`, `render-queue`, `r2`, `r2-read`, plus `auth-qualification-config`, `inference-auth`, `gemini` once step 4 is done) and volumes `renderlab-history-state` and `renderlab-lab` | 🔴 permanent | ends any way back to Modal for CPU work (owner OK per delete) |
| 6 | **Accounts:** 3 accounts today (incl. "QA"). Keep the ones the owner uses; delete the rest | 🔴 permanent | owner picks |
| 7 | **Optional fresh start:** wipe the disposable test jobs, history and media | 🔴 permanent | owner OK |
| 8 | **Docs:** rewrite AGENTS.md lines about Modal-only, qualification and QA relay to match; update the checklist, map and handoff | docs | 🟢 |

## How it's checked

- Offline test gate (CI) after every code step.
- After step 1: one real single render **and** one real batch from the owner's account, timed from pressing Generate to the image on screen.
- After steps 4–5: list Modal apps and containers (only `renderlab-render` + slim `renderlab-inference`, 0 idle containers) and the Oracle services.

Links: [CPU host move](CPU-HOST-MOVE.md) · [Direct render path](DIRECT-RENDER-PATH.md) · [Checklist](AUTH-READINESS.md)
