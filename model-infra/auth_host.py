"""Protected Modal CPU qualification host. Deployed for qualification, not public production.

Never pass Modal proxy credentials or the PostgreSQL DSN to a browser. Public
hosting and production mutation admission require a separate release review.
"""
import os
import tempfile
import base64
import hashlib
import re
import textwrap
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


# Public CA certificate fingerprint obtained from the project's dashboard.
# A certificate rotation requires explicit operator verification and an update.
QUALIFICATION_CA_SHA256 = "807025ad50d4ed219d2c9c7d299c004f824eb00cf7f65afef607d07b72e6cafa"


def normalize_ca_pem(pem, expected_sha256=QUALIFICATION_CA_SHA256):
    """Restore PEM line wrapping only; require the exact approved DER bytes."""
    match = re.fullmatch(r"\s*-----BEGIN CERTIFICATE-----([A-Za-z0-9+/=\s]+)-----END CERTIFICATE-----\s*", pem)
    if match is None:
        raise ValueError("Expected exactly one approved CA certificate")
    encoded = "".join(match[1].split())
    der = base64.b64decode(encoded, validate=True)
    if hashlib.sha256(der).hexdigest() != expected_sha256:
        raise ValueError("Unapproved CA certificate fingerprint")
    return "-----BEGIN CERTIFICATE-----\n" + "\n".join(textwrap.wrap(encoded, 64)) + "\n-----END CERTIFICATE-----\n"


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
    mode=env.get("RENDERLAB_AUTH_JOB_MANAGEMENT","off")
    scope=env.get("RENDERLAB_AUTH_DELETION_JOB_IDS","")
    if mode not in ("off","cancel_qualification","qualification"):
        raise RuntimeError("Unknown management mode")
    if mode=="qualification":
        ids=[x.strip() for x in scope.split(",")]
        if not ids or any(not re.fullmatch(r"[0-9a-f]{32}",x) for x in ids) or len(ids)!=len(set(ids)):
            raise RuntimeError("Hosted deletion not yet qualified: explicit synthetic job IDs required")
    elif scope:
        raise RuntimeError("Deletion scope requires explicit qualification mode")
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

    # Only this protected qualification deployment, never public production.
    os.environ.setdefault("RENDERLAB_AUTH_JOB_MANAGEMENT","cancel_qualification")
    os.environ.setdefault("RENDERLAB_EXPORT_LINKS","worker")
    os.environ.setdefault("RENDERLAB_EXPORT_START","worker")
    pem = normalize_ca_pem(validate_host_config(os.environ))
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii",
                                     prefix="renderlab-db-ca-", suffix=".pem",
                                     delete=False) as f:
        f.write(pem)
        os.environ["RENDERLAB_AUTH_JOB_DB_CA"] = f.name
    return build_runtime()
