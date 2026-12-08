"""One-off CPU check of hosted configuration, not an HTTP proxy auth test."""
import os
import tempfile
import modal
from auth_host import image, secret

app = modal.App("renderlab-auth-config-check")
probe_image = image.add_local_file(
    __file__.replace("qualify_protected_host.py", "auth_host.py"), "/root/auth_host.py")


@app.function(image=probe_image, secrets=[secret], cpu=1, memory=1024, timeout=60)
def check():
    from auth_host import validate_host_config, normalize_ca_pem
    from auth_api import build_runtime
    from postgres_jobs import PostgresJobStore
    from auth_boundary import SupabaseIdentity, AuthError
    from unittest.mock import Mock
    stage = "configuration"
    try:
        pem = normalize_ca_pem(validate_host_config(os.environ))
        with tempfile.TemporaryDirectory() as d:
            from pathlib import Path
            ca = Path(d) / "ca.pem"
            ca.write_text(pem, encoding="ascii")
            os.environ["RENDERLAB_AUTH_JOB_DB_CA"] = str(ca)
            stage = "database TLS and schema"
            store = PostgresJobStore(
                dsn=os.environ["RENDERLAB_AUTH_JOB_DSN"],
                project_ref=os.environ["RENDERLAB_SUPABASE_REF"],
                expected_host=os.environ["RENDERLAB_AUTH_JOB_DB_HOST"],
                ca_file=str(ca), transport=Mock())
            with store.transaction() as db:
                row = db.execute("SELECT current_user AS role, (SELECT count(*) FROM jobs) AS jobs, (SELECT count(*) FROM attempts) AS attempts").fetchone()
                assert row["role"] == "renderlab_job_writer"
            stage = "ASGI construction"
            api = build_runtime()
            assert any(route.path == "/health" for route in api.routes)
            stage = "provider denial"
            provider = SupabaseIdentity(os.environ["RENDERLAB_SUPABASE_REF"], os.environ["RENDERLAB_SUPABASE_PUBLISHABLE_KEY"])
            try:
                provider.authenticate("Bearer invalid.invalid.invalid")
                raise RuntimeError("Invalid bearer accepted")
            except AuthError as e:
                assert e.status == 401
            return {"ok": True, "role": row["role"], "jobs": row["jobs"], "attempts": row["attempts"], "asgiConstructed": True, "invalidBearerDenied": True}
    except Exception as e:
        message = str(e).lower()
        labels = {
            "password authentication failed": "password rejected",
            "tenant or user not found": "pooler tenant or role not found",
            "certificate verify failed": "certificate verification failed",
            "root certificate file": "root certificate file invalid",
            "no certificate or crl found": "certificate PEM invalid",
            "timeout expired": "connection timeout",
            "connection refused": "connection refused",
            "could not translate host name": "DNS resolution failed",
            "network is unreachable": "network unreachable",
            "server closed the connection": "server closed connection",
            "invalid connection option": "invalid DSN option",
        }
        category = next((v for k,v in labels.items() if k in message), "unclassified")
        return {"ok": False, "stage": stage, "errorType": type(e).__name__, "category": category}


@app.local_entrypoint()
def main():
    result = check.remote()
    print(result)
    if not result["ok"]:
        raise SystemExit(1)
