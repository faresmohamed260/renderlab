"""G7 / FMEA F20, CPU only (no GPU, no Modal call): the REAL GPU worker code (render_pool_app.Render.render and
.direct, unbound from Modal) against the REAL R2 bucket with a deliberately wrong secret key.

Run on the Oracle host as the renderlab user with writer.env (gives the account, bucket and a real key ID):
  python probes/g7_cpu_probe.py
Prints one JSON line. Writes nothing to R2 (the wrong key cannot), which it then checks with the writer's own key.
"""
import json
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from r2_signing import Signer  # noqa: E402
import render_pool_app  # noqa: E402
from render_worker import render_key, staged_key  # noqa: E402

e = os.environ
task = secrets.token_hex(16)
bad = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_ACCESS_KEY_ID"], secrets.token_hex(20))  # wrong secret
good = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_ACCESS_KEY_ID"], e["R2_SECRET_ACCESS_KEY"])

raw_status = bad.request("PUT", render_key(task, "accepted.json"), b"{}", "application/json", timeout=30)[0]

cls = render_pool_app.Render._get_user_cls()
out = {"task": task, "raw_put_status": raw_status}
for method in ("render", "direct"):
    w = cls.__new__(cls)
    w.r2, w.pool, w.worker, w.limit = bad, "fibo-2", "g7-probe", 60
    w._render = lambda t: (_ for _ in ()).throw(AssertionError("must not render"))
    result = type(w).__dict__[method]._get_raw_f()(w, task)
    out[method] = {k: result.get(k) for k in ("status", "error")}

leftovers = [k for k in (render_key(task, "accepted.json"), render_key(task, "failure.json"), staged_key(task))
             if good.request("HEAD", k, timeout=30)[0] != 404]
out["r2_leftovers"] = leftovers
out["pass"] = (raw_status == 403 and not leftovers
               and all(out[m] == {"status": "failed", "error": "storage_unavailable"} for m in ("render", "direct")))
print(json.dumps(out))
