"""P7 5b: the production API on the Oracle host (renderlab-api), served by uvicorn behind Caddy.

Same fixed production rules as production_host.py (Modal): production mode and origin, every signed-in
user admitted, shared PostgreSQL receipts, pinned database CA. Job-writer calls still go to Modal
(`renderlab-history`) with the Modal token from /etc/renderlab/api.env until phase 5c.

  uvicorn oracle_api:make_app --factory
"""
import os
from pathlib import Path


def make_app():
    from auth_host import normalize_ca_pem  # one approved CA fingerprint for every host
    from production_host import production_env, validate_production_config

    os.environ.update(production_env(dict(os.environ)))
    pem = normalize_ca_pem(validate_production_config(os.environ))
    ca = Path(os.environ.get("RUNTIME_DIRECTORY", "/tmp")) / "renderlab-db-ca.pem"
    ca.write_text(pem, encoding="ascii")
    os.environ["RENDERLAB_AUTH_JOB_DB_CA"] = str(ca)
    from auth_api import build_runtime
    return build_runtime()
