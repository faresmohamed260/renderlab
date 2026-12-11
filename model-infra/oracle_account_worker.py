"""P7: the daily account worker pass (exports + deletions) on the Oracle host, run by a systemd timer.

Same worker and limits as account_worker_app.py (Modal); history access goes through the live local job
writer (single writer, Unix socket) instead of Modal `renderlab-history`. Prints IDs and counts only.

  python oracle_account_worker.py          # one pass (renderlab-account.service)
  python oracle_account_worker.py --check  # read-only: logins work, nothing changed
"""
import json
import os
import sys
import tempfile

PROJECT_REF = "rashyleshocuvpgcooxy"  # not a secret; same project as the auth host
DAILY_MAX_ITEMS = 200  # same as account_worker_app.DAILY_MAX_ITEMS


def build_worker(history_call=None):
    from psycopg.conninfo import conninfo_to_dict
    from auth_host import normalize_ca_pem
    from account_worker import AccountWorker, AvatarStorage, R2Exports, WorkerDatabase

    env = os.environ
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", prefix="renderlab-db-ca-", suffix=".pem",
                                     delete=False) as f:
        f.write(normalize_ca_pem(env["RENDERLAB_ACCOUNT_WORKER_DB_CA_PEM"]))
    db = WorkerDatabase(conninfo_to_dict(env["RENDERLAB_ACCOUNT_WORKER_DSN"]), f.name, PROJECT_REF)
    if history_call is None:
        from oracle_host import WriterClient
        history_call = WriterClient().function("history_action").remote
    return AccountWorker(db, history_call, AvatarStorage(PROJECT_REF, env["RENDERLAB_SUPABASE_SECRET_KEY"]),
                         R2Exports(env["R2_ACCOUNT_ID"], env["R2_ACCESS_KEY_ID"], env["R2_SECRET_ACCESS_KEY"],
                                   env["R2_BUCKET_NAME"]), PROJECT_REF, scratch=tempfile.gettempdir())


def check():
    """Booleans and counts only; changes nothing."""
    out = {"secret_key_format": os.environ.get("RENDERLAB_SUPABASE_SECRET_KEY", "").startswith("sb_secret_")}
    try:
        worker = build_worker()
        out["db_login_as_worker"] = True
        out["expired_export_files"] = len(worker.db.export_files(None))
    except Exception as exc:
        out["db_login_as_worker"] = f"failed: {type(exc).__name__}"
    try:
        from oracle_host import WriterClient
        out["writer_reachable"] = "backlog" in WriterClient().http.get("/stats").json()
    except Exception as exc:
        out["writer_reachable"] = f"failed: {type(exc).__name__}"
    return out


if __name__ == "__main__":
    result = check() if sys.argv[1:] == ["--check"] else build_worker().run(max_items=DAILY_MAX_ITEMS)
    print(json.dumps(result, default=str))
