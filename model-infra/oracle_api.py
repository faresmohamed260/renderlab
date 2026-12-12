"""The RenderLab API on the Oracle host (renderlab-api), served by uvicorn behind Caddy.

Fixed rules: production origin only, every signed-in account served, shared PostgreSQL receipts, pinned
database CA, job writer = the local service on this server.

  uvicorn oracle_api:make_app --factory
"""
import os
import re
from pathlib import Path

PRODUCTION_ORIGIN = "https://renderlab.faresuniform.uk"  # owner decision 2026-12-09


def production_env(env):
    """Fixed settings; the server's key file may not override them."""
    fixed = {"RENDERLAB_AUTH_MODE": "production", "RENDERLAB_AUTH_ALLOWED_ORIGINS": PRODUCTION_ORIGIN,
             "RENDERLAB_AUTH_JOB_MANAGEMENT": "production"}
    for key, value in fixed.items():
        if env.get(key, value) != value:
            raise RuntimeError(f"{key} is fixed for production")
    return {**env, **fixed}


def validate_production_config(env):
    """Fail closed before writing a CA file or connecting to a database."""
    if env.get("RENDERLAB_AUTH_QUALIFICATION_USERS", "").strip():
        raise RuntimeError("Every signed-in account is served; no allow list")
    if env.get("RENDERLAB_AUTH_DELETION_JOB_IDS", "").strip():
        raise RuntimeError("Deletion is not scoped")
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


def make_app():
    from db_ca import normalize_ca_pem

    os.environ.update(production_env(dict(os.environ)))
    # FMEA F0: submit-time validation reads the writer's checked-in apps and registry (read-only here).
    os.environ.setdefault("RENDERLAB_APP_ROOT", "/opt/renderlab/writer/apps/creative")
    os.environ.setdefault("RENDERLAB_REGISTRY", "/opt/renderlab/writer/registry")
    pem = normalize_ca_pem(validate_production_config(os.environ))
    ca = Path(os.environ.get("RUNTIME_DIRECTORY", "/tmp")) / "renderlab-db-ca.pem"
    ca.write_text(pem, encoding="ascii")
    os.environ["RENDERLAB_AUTH_JOB_DB_CA"] = str(ca)
    from auth_api import build_runtime
    return build_runtime()
