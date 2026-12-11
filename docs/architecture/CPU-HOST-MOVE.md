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
| H2 ✅ | Security review: open ports (443 only + SSH by key), firewall, updates, secrets storage, least-privilege keys | agent | [review recorded](#h2-security-review---2026-12-11) ✅ |
| H3 ✅ | Server setup: Python 3.12 venv with the same pins (`tools/requirements-auth.txt`, `pip check` clean), Caddy, services restart on boot, logs. Prompt-writer packages come from the registry in H5 | agent | `https://79-72-92-247.sslip.io/healthz` ✅ (Let's Encrypt), api → prompt private health ✅, both back by themselves after reboot (41 s) ✅ |
| H4 ✅ | Secrets: database writer, R2, Gemini, Modal token placed on the server without passing through chat. Method (owner, 2026-12-11): [local file, agent copies](#h4-keys---method) | owner + agent | files installed + hash-verified, nothing printed ✅ (2026-12-11) |
| H5 ✅ | Run API + writer + prompt writer on the server; render still spawned on Modal (phases [5a](#5a-results---prompt-writer-kept-loaded-2026-12-11), [5b](#5b-results---api-on-oracle-2026-12-11), [5c](#5c-results---job-writer-on-oracle-isolated-2026-12-11)) | agent | offline tests pass ✅, signed-in QA check 6/6 ✅, writer isolated until H7 |
| H6 ⏭️ | Canary: QA account only, live Studio bridge pointed at the new API; measure press-Generate → image | agent | **skipped by owner 2026-12-11** ("no skip render tests"): no real render through Oracle before the switch |
| H7 ✅ | Switch real users; Modal CPU apps kept stopped-ready for rollback, then retired | owner OK | owner approval 2026-12-11 ✅, [switched](#h7-switch---2026-12-11) |

## H2 security review - 2026-12-11

Scripts (rerunnable, in the repo): [harden.sh](../../deploy/oracle/harden.sh), [setup.sh](../../deploy/oracle/setup.sh).

| Check | Found (image default) | Now | Status |
|---|---|---|---|
| Open to the internet (Oracle network rules) | SSH 22 only | `renderlab-api`: **443** + SSH. `renderlab-prompt`: SSH only; port 8080 accepted **only from the API server's private IP** (10.0.0.244) | 🟢 |
| Host firewall (iptables, saved across reboots) | 22 allowed, everything else rejected | same plus 443 (api) / 8080 from 10.0.0.244 (prompt) | 🟢 |
| SSH login | key only, root allowed by key, X11 on, 6 tries | key only, **root off**, X11/agent forwarding off, 3 tries, only user `ubuntu`; fresh login re-tested | 🟢 |
| Unneeded services | `rpcbind` listening on :111 | disabled and masked | 🟢 |
| Security updates | daily unattended upgrades on | kept on (no automatic reboot: it could cut a job mid-way; kernel reboots done by hand) | 🟢 |
| Disk filling with logs | no cap | journald capped at 200 MB; Caddy access log rolls at 10 MB × 5 | 🟢 |
| Services run as | — | unprivileged `renderlab` user, systemd sandbox (read-only system, no home, private tmp, no new privileges) | 🟢 |
| Secrets storage (for H4) | — | `/etc/renderlab/` owned by root, readable only by the `renderlab` group; files `0640`; loaded by systemd, never in the repo, logs or chat | 🟡 ready, empty |
| Least-privilege keys (for H4) | — | database: job-writer role only (not the service key where avoidable); R2: token limited to the one bucket; Modal: token able to spawn `renderlab-render` only; Gemini: separate key | 🟡 to do in H4 |
| Always Free idle reclaim | Oracle may reclaim servers idle 7 days (95th-percentile CPU < 20 %) | real traffic after cutover; until then a check is needed before day 7 | 🟠 watch |

### Verified from outside (WANDA, 2026-12-11)

| Server | Open | Closed (tested) |
|---|---|---|
| `renderlab-api` 79.72.92.247 | 22 (key only; root refused), 443 | 80, 111, 8000 |
| `renderlab-prompt` 145.241.222.74 | 22 (key only) | 80, 111, 443, 8080 (8080 answers only the API server privately) |

Memory idle after setup: ~730–750 MB available of 952 MB, swap unused. The health service is a placeholder ([health.py](../../deploy/oracle/health.py)) replaced by the real services in H5.

## H4 keys - method

Owner chose: **local file, agent copies** (2026-12-11).

| Key group | Source | Who |
|---|---|---|
| 5 database logins (job writer, library, render queue, media) + DB CA + publishable key + project ref | already on this PC, DPAPI-encrypted in `auth-runtime/` (agent-made earlier) | automatic |
| R2 read/write token (job writer), R2 read-only token (API) | **reused** from Modal secrets `renderlab-r2`, `renderlab-r2-read` (owner OK 2026-12-11) | automatic |
| Modal token `renderlab-oracle` (start GPU renders) | **new** Modal API token | owner |
| Gemini key (prompt writer) | **reused** from Modal secret `renderlab-gemini` | automatic |

Reuse (owner choice): Modal never displays stored values, so a one-off ephemeral Modal function (`renderlab-oracle-key-handoff`, 0.25 CPU, stops itself) reads the three secrets and returns only the listed keys over Modal's encrypted channel into the push script's memory. Trade-off: Modal and Oracle share these keys, so rotating one affects both. The Modal SDK token is new because no Modal secret holds one.

[`tools/oracle_push_secrets.py`](../../tools/oracle_push_secrets.py): builds each service's file in memory with **only its own keys** (`api.env`, `writer.env` on renderlab-api; `prompt.env` on renderlab-prompt), installs as `root:renderlab 0640`, checks SHA-256 + owner/mode, prints only key names and ok/missing, then overwrites and deletes the owner file. Check-only run 2026-12-11: 18/20 OK (11 from this PC, 7 from Modal); only `MODAL_TOKEN_ID`/`MODAL_TOKEN_SECRET` missing. Closeout: no `renderlab-oracle-key-handoff` app left running.

**Pushed 2026-12-11:** `api.env` (11 keys) + `writer.env` (12) on renderlab-api, `prompt.env` (1) on renderlab-prompt; all `root:renderlab 0640`, SHA-256 matched; user `ubuntu` cannot read them without sudo; owner file overwritten and deleted; Modal token checked from the server as the `renderlab` user (looked up `renderlab-history` function: ok). Handoff app closeout: 0 running.

Known limit: a Modal token can reach the whole Modal workspace (Modal has no narrower token); it lives only in root-owned files read by the RenderLab services.

## H5 design - 2026-12-11

What ties the CPU code to Modal today (from `history_app.py`, `auth_api.py`, `modal_app.py`):

| Coupling | Today | On Oracle |
|---|---|---|
| Job-writer state (runs, archive acks, library outbox) | Modal Volume `renderlab-history-state`, group commits | local disk on renderlab-api + R2 backup; one-time copy with a short write freeze |
| Claims / receipts | Modal Volume `renderlab-inference-state` (also read by the legacy GPU `Inference` app) | stays readable from Modal until legacy readers are confirmed unused |
| One-writer rule | `history_action`, one container | one systemd service with an in-process queue |
| Prompt writer | Modal `prepare_workflow`, new process per request; called by URL from the writer's Node child (`renderlab.ts`) | renderlab-prompt service kept loaded (`bria-vgl 0.10.2`, `litellm 1.112.0`, `openai 3.62.2`, Pillow); URL points at 10.0.0.208:8080 |
| API → writer | Modal SDK calls (`history_action`, `render_wait`, `batch_cancel`, `history_inspect`) | local call on the same server |
| Scheduled jobs | Modal cron (library rebuild 03:10, media sweep, render dispatch) | systemd timers |
| Account worker | Modal app calling `history_action` | unchanged for now; points at the Oracle writer in phase 3 |
| GPU render | `renderlab-render` spawn | **unchanged**, via Modal token; **stubbed in tests** |

Phases (each ends with offline tests + a check that live users are untouched):

| Phase | What | Risk | GPU |
|---|---|---|---|
| **5a** | Prompt writer on renderlab-prompt, kept loaded; measure memory on 1 GB and prompt-step time (Gemini only) | low: no user data | none |
| **5b** | API on renderlab-api behind Caddy, writer calls still going to Modal | low: same database, read paths first | stubbed |
| **5c** | Job writer + timers on renderlab-api; state copy with write freeze; account worker repointed | **high**: durable runs/acks, no-replay rules; owner OK before the copy | stubbed |

Open risk: 1 GB on renderlab-api for API + writer + Node child; measured in 5b/5c. Fallback: A1 Arm server when London has room.

## 5a results - prompt writer kept loaded (2026-12-11)

No GPU, no user data, live users untouched (Modal `prepare_workflow` still serves the real app).

| Prompt (same 4 as [P0](PROMPT-MODEL-PLAN.md#p0-results---2026-12-11)) | Modal today (P0) | Oracle 1st round | Oracle 2nd round |
|---|---|---|---|
| generate, 8 words | ~10.1–10.9 s | 5.03 s | **2.11 s** |
| generate, 18 words | ~10.1–10.9 s | 5.19 s | **3.57 s** |
| generate, 23 words | ~10.1–10.9 s | 10.64 s | **4.98 s** |
| edit, 6 words | ~10.1–10.9 s | 2.74 s | **1.67 s** |

- Wall time ≈ Gemini time: the 6–7 s process start-up is gone (overhead 0.01–0.2 s). Remaining time is Gemini itself, which varies call to call (one 10.6 s first-round call).
- Checks: no password → 401; health OK, `gpu_required: false`; manual VGL 0.01 s.
- Memory on renderlab-prompt (1 GB): API 45 MB + kept writer 278 MB; ~434 MB still available after the run, swap unused. Room for a second kept writer if load needs it (`RENDERLAB_VGL_KEPT`).
- How: `vgl_worker.py --serve` (one long-lived child, same isolation and sanitized errors), `preparation_contract.py` caches loaded processors and a generic `warm_processors()` start-up hook; Modal behaviour unchanged (kept mode is off unless `RENDERLAB_VGL_KEPT` is set). Service: [renderlab-prep.service](../../deploy/oracle/renderlab-prep.service), check: [prep_check.py](../../deploy/oracle/prep_check.py).
- New Oracle-only internal password (`RENDERLAB_INFERENCE_TOKEN`, not Modal's) generated on this PC, DPAPI copy, added to `prompt.env` + `writer.env` with `oracle_push_secrets.py --add`.

## 5b results - API on Oracle (2026-12-11)

Deployed, **not switched**: the live site still calls the Modal API. Job-writer calls still go to Modal until 5c.

| Check (from this PC, over the internet) | Result |
|---|---|
| `https://79-72-92-247.sslip.io/health` | 🟢 `{"status":"ok"}` |
| `/v1/session`, `/v1/jobs` GET/POST without or with a bad token | 🟢 401 |
| Browser preflight from the production site | 🟢 200, origin allowed |
| Browser preflight from any other site | 🟢 403 |
| `Server` header | 🟢 hidden |
| Memory (1 GB server) | 🟢 API 84 MB, ~497 MB available |
| Signed-in QA read check (session, job list, app catalog, Oracle vs Modal) | 🟢 6/6 pass: same account, same 3 jobs, same catalog revision ([oracle_read_check.py](../../model-infra/qualification/oracle_read_check.py), no render) |

Signed-in speed from Egypt (ms, 3 calls each; first call includes start-up):

| Call | Oracle (London) | Modal (Dublin) |
|---|---|---|
| Who am I | 859 / 509 / 532 | 780 / 632 / 613 |
| Job list | 560 / 533 / 550 | 733 / 724 / 741 |
| App list (goes on to the Modal job writer) | 4770 / 847 / 842 | 1890 / 1169 / 1185 |

- Warm: Oracle is about 100–330 ms faster per call. The first app-list call (4.8 s) is the Oracle API's first Modal connection after start; later calls are 0.85 s. That hop goes away in 5c.
- Owner note (2026-12-11): there is no real user data; all jobs and media are disposable test data. That lowers the risk of the 5c state copy.

- How: [oracle_api.py](../../model-infra/oracle_api.py) reuses `production_host.production_env` and `validate_production_config` (same fixed production rules, pinned CA); [renderlab-api.service](../../deploy/oracle/renderlab-api.service) (uvicorn on 127.0.0.1:8000, behind Caddy, sandboxed); [api_setup.sh](../../deploy/oracle/api_setup.sh). The placeholder health service is disabled.
- Not yet measured: per-request speed. The quick curl timing from this PC only had 1 s resolution, so it is not evidence.

## 5c results - job writer on Oracle, isolated (2026-12-11)

Deployed and tested, **isolated and not switched**: live users still use the Modal writer.

```text
browser ─HTTPS─▶ Caddy ─▶ API (127.0.0.1:8000) ─Unix socket─▶ job writer ─┬─ history files (/var/lib/renderlab/history)
                                                                          ├─ Node helper ─HTTPS (private CA)─▶ prompt server
                                                                          └─ GPU: Modal (stubbed: queue off, legacy GPU address *.invalid)
```

| Check (writer on Oracle vs live Modal writer, QA account) | Result |
|---|---|
| App catalog revision | 🟢 same (Oracle 543 ms, Modal 4543 ms cold) |
| QA run list | 🟢 same 2 runs (Oracle 2532 ms first call incl. Node start, Modal 1010 ms) |
| Newest run details | 🟢 identical (Oracle 219 ms, Modal 470 ms) |
| Stubbed render (remove background) | 🟢 prepared, then stopped at the GPU boundary in 6.0 s → **lost** (the safe "unsure" state); no GPU contacted |
| Same action key sent again | 🟢 not re-run (still lost) |
| Memory (API + writer + Node helper) | 🟢 ~410 MB used, ~540 MB available, swap unused |
| Signed-in check through the Oracle API (owner QA sign-in) | 🟢 6/6: same account, same 3 jobs, same catalog revision |

Signed-in speed from Egypt, API with the writer on the same server (ms, 3 calls; first may include start-up):

| Call | Oracle | Modal |
|---|---|---|
| Who am I | 852 / 1358 / 513 | 2007 / 610 / 639 |
| Job list | 575 / 540 / 549 | 737 / 761 / 1381 |
| App list (now answered by the local writer) | 728 / 600 / 588 | 4796 / 1163 / 1169 |

The app list is about 2× faster than on Modal now that the API → writer hop is local (5b: 0.85 s via Modal).

- **How**: [oracle_host.py](../../model-infra/oracle_host.py) runs `history_app.py` unchanged in shape (`RENDERLAB_HOST=oracle`): local stand-ins for Modal app/volume/calls (spawned results kept on disk; a call cut by a restart is reported lost, never re-run), schedules off while isolated. API uses `WriterClient` over a Unix socket (`RENDERLAB_WRITER=local`); progress reads local history files. Service [renderlab-writer.service](../../deploy/oracle/renderlab-writer.service), setup [writer_setup.sh](../../deploy/oracle/writer_setup.sh) (Node 22.12.0, checksum verified), check [writer_check.py](../../deploy/oracle/writer_check.py). Offline tests: `model-infra/test_oracle_host.py`.
- **Isolation**: `RENDERLAB_WRITER_ISOLATED=1` removes the render-queue login at start, so this copy cannot queue, dispatch or record renders owned by the live writer (both share one database). Changing that is the switch (H7, owner approval).
- **Prompt link now HTTPS**: the Node runner only accepts HTTPS. Caddy on renderlab-prompt serves 10.0.0.208:8080 with its own local authority ([Caddyfile.prompt](../../deploy/oracle/Caddyfile.prompt), [prompt_tls.sh](../../deploy/oracle/prompt_tls.sh)); prompt writer moved to 127.0.0.1:8081. Plain HTTP now refused. No firewall change.
- **State copy**: snapshot of `renderlab-history-state` (124 app actions, 214 runs, 210 acks, 28 batches; 3.2 MB, 27 s), read-only from Modal. It goes stale; the switch needs a short write freeze and a fresh copy.
- **Side effects (QA account, disposable)**: the stub run archived its input to R2 and appears as "lost" in the QA library index (shared database).
- **Known before the switch**: Node helper error details are hidden by design (debugged with a throwaway copy); legacy single-GPU path is off on Oracle (render queue only); account worker still calls the Modal writer.

## H6 skipped - what the switch then carries (2026-12-11)

Owner decision: no real render test. Verified without a GPU: API, auth, CORS, job list, catalog, run details, prompt writer, durable reservation, safe stop at the GPU boundary, no re-run. **Not verified on Oracle**: the render queue path itself (queue, GPU start, recording the result, delivery) and press-Generate → image time. The first real render after H7 is that test.

| Before H7 (agent) | Why |
|---|---|
| Write freeze on the Modal writer, fresh history copy | the 5c copy is a snapshot and goes stale |
| Un-isolate the Oracle writer (render queue login, timers on) and stop the Modal writer's dispatcher together | two dispatchers on one queue must never record into two histories |
| Point the site and account worker at Oracle | today both still call Modal |
| Keep Modal CPU apps stopped-ready | rollback in minutes if the first renders fail |

## H7 switch - 2026-12-11

Owner approval: "Yes, switch (H7)". **Live API: `https://79-72-92-247.sslip.io`** (Oracle). Downtime ≈ 2 min (freeze 16:25:52 → live 16:27:51 Cairo time).

| Step | Result |
|---|---|
| Before: render tasks / job receipts in flight | 🟢 none (99 settled + 1 canceled tasks; 15 jobs all settled) |
| Stop Modal `renderlab-history` (writer, dispatcher, timers) and `renderlab-api` | 🟢 both stopped, 0 tasks |
| Fresh history copy from Modal (after the stop) | 🟢 124 app actions, 214 runs, 210 acks, 28 batches, 4 batch-cancel |
| Oracle writer live: render queue on, timers on (`RENDERLAB_WRITER_ISOLATED=0`, `RENDERLAB_SCHEDULES=on`) | 🟢 `isolated: false`, no errors |
| Oracle API: same render routing as Modal (QA account on the direct path) | 🟢 health 200 |
| Library index rebuilt from history (removes the 5c stub row) | 🟢 214 rows = 214 runs |
| Catalog / QA runs through the live writer | 🟢 8 apps, same revision; QA 2 |
| Fibo Studio bridge (QA tool) → Oracle API; catalog version read via the API at sign-in | 🟢 running on 127.0.0.1:7875 |
| Memory after switch | 🟢 ~484 MB used, ~467 MB available, swap unused |
| Offline tests | 🟢 all pass |

Modal after the switch: `renderlab-render` (GPU) and `renderlab-inference` deployed (GPU renders and the old `prepare_workflow`); `renderlab-account-worker`, `renderlab-auth-qualification` deployed; `renderlab-history`, `renderlab-api` **stopped**.

**Not yet verified**: a real render through Oracle (H6 skipped by owner). The first one is the test; watch `journalctl -u renderlab-writer`.

**Open gaps**

| Gap | Effect | Next |
|---|---|---|
| 🔴 Found 2026-12-11 (after the switch): only the QA account's **single** runs use the direct render path (`renderlab-render`). Everything else (the other 2 accounts, and every batch) goes through the old GPU path in `renderlab-inference`, which the Oracle writer has turned off (`legacy-gpu-disabled.invalid`) | those renders would fail | owner choice: point the Oracle writer at the old GPU path again (needs Modal proxy keys on Oracle), or send every account's single runs to the direct path (batches still need the old path) |
| ✅ Account worker moved to Oracle (2026-12-11, [below](#account-worker-on-oracle---2026-12-11)) | daily pass uses the live local writer | first real pass 02:40 UTC 12 Dec |
| ✅ `prepare_workflow` no longer kept warm (owner 2026-12-11) | live autoscaler set to `min_containers=0` (no rebuild; source matches for the next deploy); 0 Modal containers running | if rolling back to the Modal writer, set it to 1 again |
| 🟡 Old QA scripts (`p4_*`, `qualify_*`) still name the Modal API/writer | historical tools only | update when next used |

### Account worker on Oracle - 2026-12-11

Owner: "Yes, move it". Same worker code and limits as the Modal app; only the history call and the host changed.

| Part | Now | Check |
|---|---|---|
| Daily pass (exports + deletions) | [`renderlab-account.timer`](../../deploy/oracle/renderlab-account.timer) 02:40 UTC → [`oracle_account_worker.py`](../../model-infra/oracle_account_worker.py), history via the local writer socket | 🟢 read-only check: DB login, Supabase key format, writer reachable, 0 expired exports |
| Keys | `/etc/renderlab/account.env` (7 keys, root:renderlab 0640), pushed with `oracle_push_secrets.py --file account.env` | 🟢 all ok, values never shown |
| Export download links | Oracle API signs the GET itself with its **read-only** R2 key (`RENDERLAB_EXPORT_SIGNING=local`); no Modal call | 🟢 offline test; API health 200 |
| Modal `renderlab-account-worker` | **stopped** | 🟢 0 tasks |

Not yet seen: a real pass (first run 02:40 UTC 12 Dec) and a real export link.

### Modal cleanup plan (proposal, 2026-12-11; nothing done)

Each step needs a separate owner OK. Deletes are permanent; stops are reversible (redeploy).

| Step | What | Who still uses it | Risk | When |
|---|---|---|---|---|
| 1 ✅ | Stop app `renderlab-auth-qualification` (old QA login host) | nobody live; likely broken anyway (calls the stopped Modal writer) | 🟢 reversible | **done 2026-12-11** (owner OK): stopped, 0 tasks |
| 2 ✅ | Empty the 7 old `qualification-*` folders in volume `renderlab-lab` (keep the volume: the live `renderlab-inference` app names it) | nobody | 🟡 permanent | **done 2026-12-11** (owner OK): 7 deleted, volume empty |
| 3 | Delete rollback-only keys: `renderlab-history-edge`, `-api-production-config`, `-render-rollout`, `-account-worker`, `-account-worker-db`, `-library-db`, `-media-db`, `-render-queue`, `-r2`, `-r2-read` | only the stopped Modal apps | 🟠 ends the quick rollback | after ~2 calm weeks on Oracle |
| 4 | Remove the rollback code paths' Modal leftovers (`renderlab-history-state` volume contents, `prepare_workflow`) via a source change + redeploy | rollback only | 🟠 needs image rebuild (builder 2025.06) | with step 3 |

**Keep:** `renderlab-render`, `renderlab-inference` (model tools), volumes `renderlab-models` + `renderlab-inference-state` (uploads, outputs, ownership claims read by the Oracle API), keys `renderlab-r2-render`, `-huggingface`, `-inference-auth`, `-gemini` (until step 4). Stopped one-off apps (`renderlab-oracle-key-handoff`) cost nothing and cannot be deleted.

**Rollback (minutes)**: on renderlab-api `sudo systemctl stop renderlab-api renderlab-writer`; copy `/var/lib/renderlab/history` back with `modal volume put renderlab-history-state <dir> / --force`; from this PC `modal deploy model-infra/history_app.py` and `modal deploy model-infra/production_host.py`; set the bridge `API` back. Never run both writers live at once.

## Test rule: no real renders until ready

Owner direction 2026-12-11: P7 tests **skip the actual GPU render** to save Modal credits. H5/H6 tests replace the `renderlab-render` call with a stub that returns a fixed test image, so the API, writer, queue, prompt writer and delivery are proven with no GPU spawn. One real render (and the press-Generate → image timing) only after everything else passes and the owner says go.

## Rules that still apply

No quotas or paid tiers, no local GPU inference, ownership checks, durable receipts and **no automatic replay** of uncertain jobs, verified R2 archives, sign-ups stay off. Nothing switches for real users before the canary passes and the owner approves.
