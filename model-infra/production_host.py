"""Public production API host (B2). Source only: NOT deployed.

Deploying this creates an internet-facing endpoint. It needs an explicit owner go-ahead, a
security review and the owner-created Modal secret `renderlab-api-production-config`.

Differences from the protected qualification host (auth_host.py), which stays unchanged:
- no Modal proxy auth: the Supabase session bearer is the only credential, checked on every request;
- browser origin allowlist is exactly the production site;
- every signed-in user is admitted (no QA allowlist), creative work only through durable
  receipts, with batch stop and job deletion; no usage quotas (owner decision 2026-12-08).
"""
import os
import re
import tempfile
from pathlib import Path

import modal

PRODUCTION_ORIGIN = "https://renderlab.faresuniform.uk"  # owner decision 2026-12-09

root = Path(__file__).resolve().parent
app = modal.App("renderlab-api")
image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "fastapi==0.137.2", "modal==1.7.0", "psycopg[binary]==3.3.9",
    "uvicorn==0.55.0", "cryptography==51.0.1",
).run_commands("pip check")
for name in ("auth_boundary.py", "auth_api.py", "async_jobs.py", "postgres_jobs.py", "managed_batch.py", "job_progress.py", "library_index.py", "r2_signing.py",
             "auth_host.py"):
    image = image.add_local_file(root / name, "/root/" + name)

secret = modal.Secret.from_name(
    "renderlab-api-production-config",
    environment_name="main",
    required_keys=[
        "RENDERLAB_SUPABASE_REF", "RENDERLAB_SUPABASE_PUBLISHABLE_KEY", "RENDERLAB_AUTH_JOB_DSN",
        "RENDERLAB_AUTH_JOB_DB_HOST", "RENDERLAB_AUTH_JOB_DB_CA_PEM",
    ],
)
# B3: read-only R2 token (Object Read, this bucket only) used solely to sign short-lived image links.
# The API still cannot write or delete media; the writer and account worker keep their own keys.
r2_read = modal.Secret.from_name(
    "renderlab-r2-read",
    environment_name="main",
    required_keys=["R2_ACCOUNT_ID", "R2_BUCKET_NAME", "R2_READ_ACCESS_KEY_ID", "R2_READ_SECRET_ACCESS_KEY"],
)


def production_env(env):
    """Fixed production settings; the secret may not override them."""
    fixed = {"RENDERLAB_AUTH_MODE": "production", "RENDERLAB_AUTH_ALLOWED_ORIGINS": PRODUCTION_ORIGIN,
             "RENDERLAB_AUTH_JOB_MANAGEMENT": "production", "RENDERLAB_EXPORT_LINKS": "worker"}
    for key, value in fixed.items():
        if env.get(key, value) != value:
            raise RuntimeError(f"{key} is fixed for production")
    return {**env, **fixed}


def validate_production_config(env):
    """Fail closed before writing a CA file or connecting to a database."""
    if env.get("RENDERLAB_AUTH_QUALIFICATION_USERS", "").strip():
        raise RuntimeError("Production serves every signed-in user; no qualification list")
    if env.get("RENDERLAB_AUTH_DELETION_JOB_IDS", "").strip():
        raise RuntimeError("Production deletion is not scoped")
    if env.get("RENDERLAB_AUTH_JOB_DB"):
        raise RuntimeError("Shared private PostgreSQL receipts required")
    if not env.get("RENDERLAB_AUTH_JOB_DSN") or not env.get("RENDERLAB_AUTH_JOB_DB_HOST"):
        raise RuntimeError("Shared private PostgreSQL receipts required")
    if not re.fullmatch(r"[a-z0-9]{20}", env.get("RENDERLAB_SUPABASE_REF", "")):
        raise RuntimeError("Supabase project ref required")
    if not env.get("RENDERLAB_SUPABASE_PUBLISHABLE_KEY", "").startswith("sb_publishable_"):
        raise RuntimeError("Publishable key required (never a secret key)")
    pem = env.get("RENDERLAB_AUTH_JOB_DB_CA_PEM", "")
    if "-----BEGIN CERTIFICATE-----" not in pem or len(pem) > 65536:
        raise RuntimeError("Database CA certificate required")
    return pem


# P4 M4 canary: account IDs whose single app runs use the render queue (RENDERLAB_RENDER_QUEUE_OWNERS,
# comma-separated; empty = nobody). Changing it needs no code change, only new containers.
render_rollout = modal.Secret.from_name("renderlab-render-rollout", environment_name="main")
@app.function(image=image, cpu=1, memory=1024, timeout=120,
              min_containers=1, max_containers=6, scaledown_window=60,
              # P4 phase 4 (owner 2026-12-10): run next to the Supabase database (eu-west-1) and keep one
              # container warm. Region pinning costs ~1.15x CPU price for the API only.
              region="eu",
              # P4 (owner 2026-12-10, option B with the GPU work): requests also enter Modal in Dublin
              # (measured 257 -> 107 ms per request from Egypt). Modal client >= 1.4.3, Public Beta; the
              # routing region is fixed at a function's first deploy, hence the new function name and URL
              # https://faresmohamed260-main--renderlab-api.eu-west.modal.run (old `api` function retired).
              routing_region="eu-west",
              secrets=[secret, r2_read, render_rollout])
# P4 phase 1: 6 containers x (2 job + 2 library connections) = 24 database connections at most,
# inside Supabase Free's 60. 8 requests per container so Modal adds containers before requests queue
# for a database connection (load test 2026-12-10).
@modal.concurrent(max_inputs=8)
@modal.asgi_app(label="renderlab-api")
def api_eu():
    from auth_api import build_runtime
    from auth_host import normalize_ca_pem  # one approved CA fingerprint for both hosts

    os.environ.update(production_env(dict(os.environ)))
    pem = normalize_ca_pem(validate_production_config(os.environ))
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", prefix="renderlab-db-ca-",
                                     suffix=".pem", delete=False) as f:
        f.write(pem)
        os.environ["RENDERLAB_AUTH_JOB_DB_CA"] = f.name
    return build_runtime()
