"""Protected Modal CPU hosting candidate. Source only; not deployed.

Never pass Modal proxy credentials or the PostgreSQL DSN to a browser. Public
hosting and production mutation admission require a separate release review.
"""
import os
import tempfile
from pathlib import Path
import modal

root = Path(__file__).resolve().parent
app = modal.App("renderlab-auth-qualification")
image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "fastapi==0.137.2", "modal==1.4.2", "psycopg[binary]==3.3.9",
    "uvicorn==0.55.0",
).run_commands("pip check")
for name in ("auth_boundary.py", "auth_api.py", "async_jobs.py", "postgres_jobs.py", "managed_batch.py"):
    image = image.add_local_file(root / name, "/root/" + name)

secret = modal.Secret.from_name(
    "renderlab-auth-qualification-config",
    environment_name="main",
    required_keys=[
        "RENDERLAB_SUPABASE_REF", "RENDERLAB_SUPABASE_PUBLISHABLE_KEY",
        "RENDERLAB_AUTH_QUALIFICATION_USERS", "RENDERLAB_AUTH_JOB_DSN",
        "RENDERLAB_AUTH_JOB_DB_HOST", "RENDERLAB_AUTH_JOB_DB_CA_PEM",
    ],
)


def validate_host_config(env):
    """Fail closed before creating a CA file or connecting to a database."""
    from auth_boundary import uuid_text

    users = tuple(x.strip() for x in env.get("RENDERLAB_AUTH_QUALIFICATION_USERS", "").split(",") if x.strip())
    if not users:
        raise RuntimeError("Explicit qualification identities required")
    for user in users:
        uuid_text(user)
    if not env.get("RENDERLAB_AUTH_JOB_DSN") or env.get("RENDERLAB_AUTH_JOB_DB"):
        raise RuntimeError("Shared private PostgreSQL receipts required")
    if env.get("RENDERLAB_AUTH_ALLOWED_ORIGINS", "").strip():
        raise RuntimeError("Protected host is server-to-server only")
    if not env.get("RENDERLAB_AUTH_JOB_DB_HOST"):
        raise RuntimeError("Explicit database host required")
    pem = env.get("RENDERLAB_AUTH_JOB_DB_CA_PEM", "")
    if "-----BEGIN CERTIFICATE-----" not in pem or len(pem) > 65536:
        raise RuntimeError("Database CA certificate required")
    return pem


@app.function(image=image, cpu=1, memory=1024, timeout=120,
              min_containers=0, max_containers=2, scaledown_window=30,
              secrets=[secret])
@modal.concurrent(max_inputs=4)
@modal.asgi_app(requires_proxy_auth=True)
def api():
    from auth_api import build_runtime

    pem = validate_host_config(os.environ)
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii",
                                     prefix="renderlab-db-ca-", suffix=".pem",
                                     delete=False) as f:
        f.write(pem)
        os.environ["RENDERLAB_AUTH_JOB_DB_CA"] = f.name
    return build_runtime()
