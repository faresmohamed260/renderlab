# P1 · Library index (read model) - 2026-12-09

[Checklist](AUTH-READINESS.md#active-to-do-list) | [Gap audit](ENTERPRISE-GAP-AUDIT.md) | [Runbook](OPERATIONS-RUNBOOK.md)

Owner decision 2026-12-09: build P1 the standard way, serving library reads from database rows rather than files.

```
✍️ history_action (single writer, unchanged rules)
   save run → outbox marker → volume commit → upsert row ─► renderlab_library.runs (Postgres)
   start of every writer call: drain leftover outbox     │
   daily 03:10 UTC: full rebuild from the volume          │
📖 API list / get ─────────────────────────────────────────┘  (owner-scoped SELECT; falls back to the writer if the index is down)
🔎 API catalog / form check ─► history_inspect (no volume, up to 4 containers × 8)
```

| Piece | Where | Status |
|---|---|---|
| Table, roles, row security | [library-index.sql](../../model-infra/library-index.sql): writer role `renderlab_library_writer` (write), API role `renderlab_job_writer` (SELECT only); no anon/authenticated access | 🟢 applied 2026-12-09 (migration `renderlab_library_index_v1`) |
| Index code | [library_index.py](../../model-infra/library_index.py): validated rows, upsert/delete, full rebuild, owner-scoped reads, fallback | 🟢 tests |
| Writer projection + outbox | [history_app.py](../../model-infra/history_app.py) `outbox_add`, `library_drain`, `library_reconcile`; Node `History.projection` and `library_project` | 🟢 tests |
| Stateless inspector | `history_inspect` (catalog, form checks) | 🟢 tests |
| API routing | [auth_api.py](../../model-infra/auth_api.py) production: list/get → index, catalog/validate → inspector, rest → writer | 🟢 tests |
| Writer login | role made LOGIN, connection limit 3, 15 s statement timeout; password agent-generated, DPAPI copy only (`auth-runtime/library_writer_credential.py`, outside Git), Modal secret `renderlab-library-db` | 🟢 live |
| Deploy + backfill | `renderlab-history` (adds `history_inspect`, `library_reconcile_daily` 03:10 UTC) and `renderlab-api` deployed; first rebuild done | 🟢 live |
| Signed-in two-account timing | list while another account renders | 🟢 passed |

## Rules kept

- History volume stays the source of truth; rows are rebuilt from it at any time. Only the single writer writes rows, so rows never race.
- Deletion, recovery and archive checks still read the files, never the index.
- Rows hold exactly what the library already returned (`owner` and `actionHash` excluded from the view); `status = deleting` stays hidden, as before.
- Still on the writer in P1: images (`/v1/media`, moves with B3), `app_get`, `batch_get` (status/recovery reads).

## Live evidence - 2026-12-09

| Check | Result |
|---|---|
| Writer login probe | 🟢 logs in as `renderlab_library_writer`; refused: `auth.users`, job receipts, deletions, schema-version write, CREATE TABLE |
| Grants | 🟢 API role SELECT only (no INSERT); `anon`/`authenticated` no access; 4 row policies |
| First rebuild | 🟢 111 runs, 33 owners (99 hidden deleting), 20.6 s; no `owner`/`actionHash` inside any stored view |
| Index vs writer | 🟢 one real account: 7 runs, same IDs and order as the writer's own `list` (writer took 9.0 s idle) |
| Inspector | 🟢 `app_catalog` 8 apps in 3.8 s (cold) without the writer |
| API | 🟢 `/health` 200; unsigned `/v1/actions` 401 |
| Supabase security advisor | 🟢 nothing new (only the earlier leaked-password-protection warning) |
| Signed-in timing (job `4698a250…`, 20:56–20:58 UTC) | 🟢 B's list idle 1.95/1.84/1.86 s; during A's render (queued → preparing → generating → saving) 8 samples, all 200, slowest list 1.84 s, catalog 1.88 s; A's new run in A's list at once (1.86 s); B never saw it; 4 signed-out tokens refused |
| Index kept current by the writer | 🟢 new run row `succeeded` projected 20:58:06 UTC at completion, no rebuild (112 rows) |
| Fallback used | 🟢 none (no fallback lines in API logs, no deferred index writes in history logs) |
| Modal closeout | 🟢 5 deployed apps, no ephemeral apps; after the timing test 3 containers of deployed apps scaling down, none stopped by me; relay stopped |

## Offline evidence

`test_library_index.py` (9): row validation, owner isolation and ordering, hidden deletes, update/delete, full rebuild, fallback on index failure (log has no owner), outbox survives a database failure and clears only after rows are written, internal actions unreachable from the API, inspector has no volume. Node: projection equals the library view and reports every save. Regression gate: all suites OK.
