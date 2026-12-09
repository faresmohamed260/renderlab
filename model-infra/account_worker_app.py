"""A9 part 3b Modal app for the account deletion/export worker. NOT deployed yet.

Deploy only after both secrets exist: `renderlab-account-worker-db` (role login + pinned CA, created by the agent
2026-12-09) and `renderlab-account-worker` (Supabase ref + secret key, created by the owner), during the A9 session:
    modal deploy model-infra/account_worker_app.py
No public endpoint. History access goes through the existing single-writer history_action.
"""
import os
import tempfile
from pathlib import Path

import modal

root = Path(__file__).resolve().parent
app = modal.App("renderlab-account-worker")
image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "modal==1.4.2", "psycopg[binary]==3.3.9",
).run_commands("pip check")
for name in ("account_worker.py", "auth_host.py"):
    image = image.add_local_file(root / name, "/root/" + name)

secrets = [
    modal.Secret.from_name("renderlab-r2", environment_name="main",
        required_keys=["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME"]),
    # Database login for role renderlab_account_worker (created 2026-12-09; password only in DPAPI + this secret).
    modal.Secret.from_name("renderlab-account-worker-db", environment_name="main",
        required_keys=["RENDERLAB_ACCOUNT_WORKER_DSN", "RENDERLAB_ACCOUNT_WORKER_DB_CA_PEM"]),
    # Owner-provided Supabase secret key for Storage API photo removal.
    modal.Secret.from_name("renderlab-account-worker", environment_name="main",
        required_keys=["RENDERLAB_SUPABASE_REF", "RENDERLAB_SUPABASE_SECRET_KEY"]),
]


def build_worker():
    from psycopg.conninfo import conninfo_to_dict
    from auth_host import normalize_ca_pem
    from account_worker import AccountWorker, AvatarStorage, R2Exports, WorkerDatabase

    env = os.environ
    ref = env["RENDERLAB_SUPABASE_REF"]
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", prefix="renderlab-db-ca-", suffix=".pem",
                                     delete=False) as f:
        f.write(normalize_ca_pem(env["RENDERLAB_ACCOUNT_WORKER_DB_CA_PEM"]))
    db = WorkerDatabase(conninfo_to_dict(env["RENDERLAB_ACCOUNT_WORKER_DSN"]), f.name, ref)
    history = modal.Function.from_name("renderlab-history", "history_action", environment_name="main")
    return AccountWorker(db, history.remote, AvatarStorage(ref, env["RENDERLAB_SUPABASE_SECRET_KEY"]),
                         R2Exports(env["R2_ACCOUNT_ID"], env["R2_ACCESS_KEY_ID"], env["R2_SECRET_ACCESS_KEY"],
                                   env["R2_BUCKET_NAME"]), ref, scratch="/tmp")


# One pass every 15 minutes; never concurrent with itself. Summaries carry IDs and counts only.
@app.function(image=image, secrets=secrets, cpu=1, memory=2048, timeout=3600,
              max_containers=1, schedule=modal.Cron("*/15 * * * *"))
def account_worker_pass():
    return build_worker().run()
