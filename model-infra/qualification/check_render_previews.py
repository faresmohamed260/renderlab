"""Stage 2 live check (direct path): do finished images appear as preview links while history records them?

Runs the API's own preview code (library_index.render_previews) with the API's own read-only database role
and read-only R2 key, in a short-lived Modal app (stopped when the caller's `with app.run()` ends).
For every image it records when its link first appeared and checks that the downloaded bytes match the
GPU's SHA-256. Used by qualify_render_batch.py --previews; nothing here writes anything.
"""
import os
import tempfile
from pathlib import Path

import modal

root = Path(__file__).resolve().parents[1]
image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "modal==1.7.0", "psycopg[binary]==3.3.9", "cryptography==51.0.1", "fastapi==0.137.2").run_commands("pip check")
for name in ("library_index.py", "managed_batch.py", "r2_signing.py", "auth_host.py", "auth_boundary.py"):
    image = image.add_local_file(root / name, "/root/" + name)
app = modal.App("renderlab-preview-check")
secrets = [modal.Secret.from_name("renderlab-api-production-config", environment_name="main"),
           modal.Secret.from_name("renderlab-r2-read", environment_name="main")]


@app.function(image=image, secrets=secrets, region="eu", timeout=900)
def watch(owner: str, key: str, count: int, seconds: int = 600) -> dict:
    import hashlib
    import json
    import time
    import urllib.request
    from auth_host import normalize_ca_pem
    from library_index import READER_ROLE, LibraryReader, connection_config, render_previews
    from r2_signing import Signer
    e = os.environ
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", suffix=".pem", delete=False) as f:
        f.write(normalize_ca_pem(e["RENDERLAB_AUTH_JOB_DB_CA_PEM"]))
    config = connection_config(e["RENDERLAB_AUTH_JOB_DSN"], e["RENDERLAB_SUPABASE_REF"], e["RENDERLAB_AUTH_JOB_DB_HOST"],
                               f.name, READER_ROLE, "renderlab-preview-check")
    reader = LibraryReader(config, READER_ROLE, pool_size=1)
    signer = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_READ_ACCESS_KEY_ID"], e["R2_READ_SECRET_ACCESS_KEY"])
    t0, seen = time.monotonic(), {}
    while time.monotonic() - t0 < seconds and len(seen) < count:
        for p in render_previews(reader, signer, owner, key):
            if p["index"] in seen:
                continue
            with urllib.request.urlopen(p["url"], timeout=30) as r:
                data = r.read()
            seen[p["index"]] = {"at": time.time(),
                                "bytes_match": hashlib.sha256(data).hexdigest() == p["sha256"] and len(data) == p["size"]}
        time.sleep(0.5)
    return {"previews": {str(k): v for k, v in sorted(seen.items())}}
