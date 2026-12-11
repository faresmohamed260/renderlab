# Server safety — 2 gaps (decided and built, 2026-12-11)

**Status: 🟢 Gap 1 live (B4, option A). 🟠 Gap 2: owner chose prevention (B5): a scheduled keep-busy job, now running on both servers; proven after 7 days of CPU log.** Found while reviewing the [finished-system target](../visuals/target-system.svg). [Stack](DEV-STACK.md) · [Checklist](AUTH-READINESS.md)

## Gap 1 · The job history has no copy

The job writer's history files (`/var/lib/renderlab/history` on `renderlab-api`) are the main record of every run. They exist on one disk only. Images in R2 would survive a lost server; the list of runs and recovery records would not. (The library table in Supabase is rebuilt *from* these files.)

| Option | What | Loss window | Cost | Verdict |
|---|---|---|---|---|
| **A · Copy to R2 (recommended)** | Every hour, the server packs the history and uploads it to a private `backups/` folder in R2; keep 30 days; one restore script, tested once | ≤ 1 hour | free (tiny files, R2 free tier) | 🟢 |
| B · Oracle disk backups | Whole-server disk snapshot; 5 backups free in total; the docs don't say scheduled backups are free, so it would be manual | days–a week | free | 🟡 good extra, not enough alone |
| C · Move history into Postgres | Rewrite the writer around the database | — | free, but Supabase Free has no backups either (P6) | 🔴 big rewrite, same problem moves |

## Gap 2 · Oracle may take back idle free servers

Oracle's Always Free rules: a server counts as idle if, over 7 days, **CPU (95th percentile) < 20% and network < 20%** (memory too, A1 shapes only). Ours sit near 0% most of the time, so they match. The docs don't say whether the server is stopped or deleted.

| Option | What | Verdict |
|---|---|---|
| **A · Detect + rebuild fast (recommended)** | Alert the owner when either server stops answering (part of P2); a written rebuild runbook using the existing setup scripts (`deploy/oracle/`) + restore from Gap 1's copy; target: back in under 1 hour | 🟢 |
| B · Upgrade the account to Pay As You Go | Oracle's page doesn't say this stops reclaiming, and it breaks the owner's rule "never upgrade Oracle to paid" | 🔴 not allowed |
| C · Keep the CPU busy on a schedule | **Owner's choice 2026-12-11 (B5):** prevent instead of wait. Agent's earlier caution kept for the record: it works around Oracle's idle rule and Oracle's terms were not checked | ✅ chosen |

## Built (2026-12-11)

| Piece | Where | Check |
|---|---|---|
| `history_backup.py` + `renderlab-backup.timer` (hourly, ±5 min) | `renderlab-api` | `history_backup.py --check` (newest copy vs live files), `--restore DIR` (empty DIR only) |
| `keep_busy.py` + `renderlab-keepbusy.service` (Nice 19, CPU weight 1, no network, 64 MB) | both servers | `sudo env STATE_DIRECTORY=/var/lib/private/renderlab-keepbusy python3 /opt/renderlab/ops/keep_busy.py --report` |

Measured: one busy thread = 51% of the 2 vCPUs, of which 26% is taken back by the hypervisor (burstable shape), so ~25% counts as ours. First hour p95 22.7% (48.4% with steal): over the line, thin margin. Oracle's docs don't say whether its metric counts steal. Network is not raised (CPU alone breaks the "all true" idle rule). Two busy threads give the same ~24% for us and 73% steal, so the margin cannot be raised on this shape. Oracle's monitoring agent (`gomon`, oracle-cloud-agent 1.64) runs inside each server, so Oracle reads the same CPU counters; whether it counts steal is shown by its CPU graph (owner check). The dashboard's "Server safety (Oracle)" line shows backup age and each server's p95 (over SSH, every 5 minutes).

## Checklist change (owner OK 2026-12-11, gap 2 changed by owner to prevention)

| New | Task | Acceptance |
|---|---|---|
| B4 | Job history backup | Hourly copy to R2, 30 days kept, restore tested once on a copy |
| B5 | Keep the servers out of "idle" | Keep-busy on both servers; 7-day CPU p95 above 20% from its own log |

Count after adding: 16/34 (B4 complete, B5 in progress).
