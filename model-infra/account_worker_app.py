"""A9 part 3b Modal app for the account deletion/export worker. NOT deployed yet.

Deploy only after both secrets exist: `renderlab-account-worker-db` (role login + pinned CA, created by the agent
2026-12-09) and `renderlab-account-worker` (Supabase secret key only, created by the owner), during the A9 session:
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
    # Owner-provided Supabase secret key for Storage API photo removal (the only owner-held value).
    modal.Secret.from_name("renderlab-account-worker", environment_name="main",
        required_keys=["RENDERLAB_SUPABASE_SECRET_KEY"]),
]
PROJECT_REF = "rashyleshocuvpgcooxy"  # not a secret; the auth host pins the same project
r2_secret = secrets[0]


def build_worker():
    from psycopg.conninfo import conninfo_to_dict
    from auth_host import normalize_ca_pem
    from account_worker import AccountWorker, AvatarStorage, R2Exports, WorkerDatabase

    env = os.environ
    ref = PROJECT_REF
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", prefix="renderlab-db-ca-", suffix=".pem",
                                     delete=False) as f:
        f.write(normalize_ca_pem(env["RENDERLAB_ACCOUNT_WORKER_DB_CA_PEM"]))
    db = WorkerDatabase(conninfo_to_dict(env["RENDERLAB_ACCOUNT_WORKER_DSN"]), f.name, ref)
    history = modal.Function.from_name("renderlab-history", "history_action", environment_name="main")
    return AccountWorker(db, history.remote, AvatarStorage(ref, env["RENDERLAB_SUPABASE_SECRET_KEY"]),
                         R2Exports(env["R2_ACCOUNT_ID"], env["R2_ACCESS_KEY_ID"], env["R2_SECRET_ACCESS_KEY"],
                                   env["R2_BUCKET_NAME"]), ref, scratch="/tmp")


# One pass a day (owner decision 2026-12-09: no 15-minute polling). Deletions are due after a 7-day grace period,
# so daily is enough; exports wait up to 24 hours. Each pass drains its queue (bounded by DAILY_MAX_ITEMS and the
# 1-hour timeout); never concurrent with itself. Summaries carry IDs and counts only.
DAILY_SCHEDULE = "40 2 * * *"  # 02:40 UTC, clear of the 03:17 security-retention and hourly :23 export-expiry jobs
DAILY_MAX_ITEMS = 200


@app.function(image=image, secrets=secrets, cpu=1, memory=2048, timeout=3600,
              max_containers=1, schedule=modal.Cron(DAILY_SCHEDULE))
def account_worker_pass():
    return build_worker().run(max_items=DAILY_MAX_ITEMS)


# On-demand export start (B2, owner decision 2026-12-09): the auth host spawns this after checking the caller has a
# requested export, so most exports are ready in minutes; the daily pass stays the fallback. Exports only, one
# container; claim_export uses SKIP LOCKED, so it can overlap the daily pass without double work.
@app.function(image=image, secrets=secrets, cpu=1, memory=2048, timeout=3600, max_containers=1)
def export_pass():
    return build_worker().run_exports(max_items=DAILY_MAX_ITEMS)


# Download links for the trusted auth host (workspace-internal call, no web endpoint). The host checks ownership
# first; this only presigns an existing export path and never beyond its 7-day expiry. Uses the existing R2
# secret, so no extra key is needed on the host.
@app.function(image=image, secrets=[r2_secret], cpu=0.25, memory=256, timeout=30, max_containers=2)
def export_download_link(ref: str, expires_at: float) -> str:
    from account_worker import R2Exports

    env = os.environ
    return R2Exports(env["R2_ACCOUNT_ID"], env["R2_ACCESS_KEY_ID"], env["R2_SECRET_ACCESS_KEY"],
                     env["R2_BUCKET_NAME"]).download_url(ref, expires_at)



# Read-only preflight (run with `modal run ...::preflight`): proves the secrets work from inside Modal without
# changing anything. Returns booleans only; never secret values.
@app.function(image=image, secrets=secrets, cpu=0.25, memory=512, timeout=120, max_containers=1)
def preflight():
    import json as _json
    from urllib.request import Request, urlopen

    env = os.environ
    out = {"secret_key_format": env.get("RENDERLAB_SUPABASE_SECRET_KEY", "").startswith("sb_secret_")}
    try:
        req = Request(f"https://{PROJECT_REF}.supabase.co/storage/v1/bucket/avatars",
                      headers={"apikey": env["RENDERLAB_SUPABASE_SECRET_KEY"]})
        with urlopen(req, timeout=20) as r:
            bucket = _json.loads(r.read(4096))
        out["storage_api_accepts_key"] = True
        out["avatars_bucket_private"] = bucket.get("public") is False
    except Exception as exc:
        out["storage_api_accepts_key"] = f"failed: {type(exc).__name__}"
    try:
        worker = build_worker()
        out["db_login_as_worker"] = True
        out["expired_export_files"] = len(worker.db.export_files(None))
    except Exception as exc:
        out["db_login_as_worker"] = f"failed: {type(exc).__name__}"
    try:
        from account_worker import R2Exports
        import time as _time
        url = R2Exports(env["R2_ACCOUNT_ID"], env["R2_ACCESS_KEY_ID"], env["R2_SECRET_ACCESS_KEY"],
                        env["R2_BUCKET_NAME"]).download_url(
            "exports/00000000-0000-4000-8000-000000000000/00000000-0000-4000-8000-000000000000.zip", _time.time() + 60)
        out["r2_presign_builds"] = "X-Amz-Signature=" in url
    except Exception as exc:
        out["r2_presign_builds"] = f"failed: {type(exc).__name__}"
    try:
        modal.Function.from_name("renderlab-history", "history_action", environment_name="main").hydrate()
        out["history_function_found"] = True
    except Exception as exc:
        out["history_function_found"] = f"failed: {type(exc).__name__}"
    return out


@app.local_entrypoint()
def main():
    print(preflight.remote())
