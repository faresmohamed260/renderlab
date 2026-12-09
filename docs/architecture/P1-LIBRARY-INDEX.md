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
| Table, roles, row security | [library-index.sql](../../model-infra/library-index.sql): writer role `renderlab_library_writer` (write), API role `renderlab_job_writer` (SELECT only); no anon/authenticated access | 🟢 written · ⚪ not applied |
| Index code | [library_index.py](../../model-infra/library_index.py): validated rows, upsert/delete, full rebuild, owner-scoped reads, fallback | 🟢 tests |
| Writer projection + outbox | [history_app.py](../../model-infra/history_app.py) `outbox_add`, `library_drain`, `library_reconcile`; Node `History.projection` and `library_project` | 🟢 tests |
| Stateless inspector | `history_inspect` (catalog, form checks) | 🟢 tests |
| API routing | [auth_api.py](../../model-infra/auth_api.py) production: list/get → index, catalog/validate → inspector, rest → writer | 🟢 tests |
| Deploy + backfill + live timing | migration, writer login secret `renderlab-library-db`, deploy history + API, run rebuild once, two-account timing | ⚪ needs owner go-ahead |

## Rules kept

- History volume stays the source of truth; rows are rebuilt from it at any time. Only the single writer writes rows, so rows never race.
- Deletion, recovery and archive checks still read the files, never the index.
- Rows hold exactly what the library already returned (`owner` and `actionHash` excluded from the view); `status = deleting` stays hidden, as before.
- Still on the writer in P1: images (`/v1/media`, moves with B3), `app_get`, `batch_get` (status/recovery reads).

## Offline evidence

`test_library_index.py` (9): row validation, owner isolation and ordering, hidden deletes, update/delete, full rebuild, fallback on index failure (log has no owner), outbox survives a database failure and clears only after rows are written, internal actions unreachable from the API, inspector has no volume. Node: projection equals the library view and reports every save. Regression gate: all suites OK.
