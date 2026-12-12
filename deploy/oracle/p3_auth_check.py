"""P3 F0: authenticated check of request validation through the real public API (TLS, Caddy, sign-in, session
check), run by the OWNER on the API host. The owner types the test account's email and password (hidden); this
script never prints, stores or logs them or the session token. It sends INVALID requests only (nothing can
render, no GPU), checks each is refused with `invalid_request` before any job exists, measures latency, then signs
the session out and checks the API refuses it at once.

  sudo systemd-run --quiet --wait --pty -p User=renderlab -p EnvironmentFile=/etc/renderlab/api.env \
       /opt/renderlab/venv/bin/python /opt/renderlab/ops/p3_auth_check.py

Results (no secrets, no email): /var/lib/renderlab/p3-auth-check.json and stdout.
"""
import getpass
import json
import os
import statistics
import time
import urllib.error
import urllib.request
import uuid

API = os.environ.get("RENDERLAB_PUBLIC_API", "https://79-72-92-247.sslip.io")
OUT = "/var/lib/renderlab/p3-auth-check.json"


def call(method, url, body=None, token=None, apikey=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    if apikey:
        req.add_header("apikey", apikey)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    ms = (time.perf_counter() - t0) * 1000
    try:
        value = json.loads(raw or b"null")
    except ValueError:
        value = None
    return status, value, ms


def main():
    ref, publishable = os.environ["RENDERLAB_SUPABASE_REF"], os.environ["RENDERLAB_SUPABASE_PUBLISHABLE_KEY"]
    auth = f"https://{ref}.supabase.co/auth/v1"
    email = input("Test account email: ").strip()
    password = getpass.getpass("Test account password (hidden): ")
    status, value, _ = call("POST", auth + "/token?grant_type=password", {"email": email, "password": password},
                            apikey=publishable)
    password = None
    if status != 200 or not isinstance(value, dict) or "access_token" not in value:
        print(f"Sign-in failed (HTTP {status}). Nothing was sent to the API.")
        return 1
    token, user = value["access_token"], str(value.get("user", {}).get("id", ""))[:8]
    report = {"t": time.time(), "api": API, "user_prefix": user, "checks": [], "ok": True}

    def check(name, ok, **detail):
        report["checks"].append({"name": name, "ok": bool(ok), **detail})
        report["ok"] &= bool(ok)
        print(("PASS " if ok else "FAIL ") + name + " " + json.dumps(detail))

    try:
        s, v, ms = call("GET", API + "/v1/session", token=token)
        check("session accepted", s == 200, status=s, ms=round(ms, 1))
        s, before, _ = call("GET", API + "/v1/jobs", token=token)
        n_before = len(before.get("items", [])) if isinstance(before, dict) else None
        s, cat, _ = call("POST", API + "/v1/actions", {"action": "app_catalog"}, token=token)
        rev = (cat or {}).get("catalogRevision") or (cat or {}).get("revision") if isinstance(cat, dict) else None
        base = {"appId": "create-image", "files": {}, "variant": "lite", "catalogRevision": rev,
                "values": {"instruction": "a red ceramic cube on a wooden table", "seed": 1, "steps": 4,
                           "width": 1024, "height": 1024}}
        cases = {
            "steps out of range": {**base, "values": {**base["values"], "steps": 9}},
            "too many pixels": {**base, "values": {**base["values"], "width": 1536, "height": 1536}},
            "unknown app": {**base, "appId": "no-such-app"},
        }
        for name, request in cases.items():
            times = []
            for _ in range(5):
                s, v, ms = call("POST", API + "/v1/jobs", {"key": "p3-invalid-" + uuid.uuid4().hex[:12],
                                                           "request": request}, token=token)
                times.append(ms)
            ok = s == 400 and isinstance(v, dict) and v.get("code") == "invalid_request"
            check("rejected: " + name, ok, status=s, code=(v or {}).get("code") if isinstance(v, dict) else None,
                  detail=(v or {}).get("detail") if isinstance(v, dict) else None,
                  ms_median=round(statistics.median(times), 1), ms_max=round(max(times), 1))
        s, after, _ = call("GET", API + "/v1/jobs", token=token)
        n_after = len(after.get("items", [])) if isinstance(after, dict) else None
        check("no job created", n_before is not None and n_before == n_after, before=n_before, after=n_after)
    finally:
        s, _, _ = call("POST", auth + "/logout?scope=local", {}, token=token, apikey=publishable)
        report["signed_out_http"] = s
        time.sleep(1)
        s2, _, _ = call("GET", API + "/v1/session", token=token)
        check("signed-out session refused at once", s2 == 401, status=s2)
        token = None
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    print("ALL PASS" if report["ok"] else "SOME CHECKS FAILED", "->", OUT)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
