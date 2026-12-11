"""P7 H4: put RenderLab service keys on the Oracle servers without showing them.

Sources (all on this PC, outside Git):
  * Modal secrets   - R2 (write + read) and Gemini keys already saved in Modal, read by a one-off ephemeral function
  * owner-keys.env  - values the owner pasted (new Modal token); deleted after a verified push
  * auth-runtime/   - DPAPI-encrypted database logins + DB CA + publishable key (agent-made, never displayed)

Builds one systemd EnvironmentFile per service in memory (never written locally), each with only the keys
that service needs, and installs it as /etc/renderlab/<name>.env (root:renderlab 0640). Verifies by
SHA-256 comparison. Output shows key names and ok/missing/bad-format only, never values or lengths.

  python tools/oracle_push_secrets.py                 # check only
  python tools/oracle_push_secrets.py --push --delete-owner-file
"""
import argparse, ctypes, ctypes.wintypes as wt, hashlib, importlib.util, json, re, subprocess, sys
from pathlib import Path

HOME = Path("B:/homelab/renderlab-inference")
OWNER = HOME / "oracle/secrets/owner-keys.env"
RUNTIME = HOME / "auth-runtime"
SSH_KEY = HOME / "oracle/renderlab-oracle"
REF = "rashyleshocuvpgcooxy"
DB_HOST = "aws-1-eu-west-1.pooler.supabase.com"
SERVERS = {"api": "79.72.92.247", "prompt": "145.241.222.74"}

FORMATS = {
    "R2_ACCOUNT_ID": r"[0-9a-f]{32}", "R2_BUCKET_NAME": r"[a-z0-9][a-z0-9-]{2,62}",
    "R2_ACCESS_KEY_ID": r"[0-9a-f]{32}", "R2_SECRET_ACCESS_KEY": r"[0-9a-f]{64}",
    "R2_READ_ACCESS_KEY_ID": r"[0-9a-f]{32}", "R2_READ_SECRET_ACCESS_KEY": r"[0-9a-f]{64}",
    "MODAL_TOKEN_ID": r"ak-[A-Za-z0-9]{10,}", "MODAL_TOKEN_SECRET": r"as-[A-Za-z0-9]{10,}",
    "GEMINI_API_KEY": r"[\x21-\x7e]{20,200}",  # Google key styles vary; printable, no spaces
    "RENDERLAB_INFERENCE_TOKEN": r"[A-Za-z0-9_\-]{40,}",
    "RENDERLAB_SUPABASE_SECRET_KEY": r"sb_secret_[A-Za-z0-9_\-]{10,}",
}
# Least privilege: each service file holds only what that service reads.
FILES = {
    ("api", "api.env"): ["RENDERLAB_SUPABASE_REF", "RENDERLAB_SUPABASE_PUBLISHABLE_KEY", "RENDERLAB_AUTH_JOB_DSN",
                         "RENDERLAB_AUTH_JOB_DB_HOST", "RENDERLAB_AUTH_JOB_DB_CA_PEM", "R2_ACCOUNT_ID", "R2_BUCKET_NAME",
                         "R2_READ_ACCESS_KEY_ID", "R2_READ_SECRET_ACCESS_KEY", "MODAL_TOKEN_ID", "MODAL_TOKEN_SECRET"],
    ("api", "writer.env"): ["R2_ACCOUNT_ID", "R2_BUCKET_NAME", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY",
                            "MODAL_TOKEN_ID", "MODAL_TOKEN_SECRET", "RENDERLAB_LIBRARY_DSN", "RENDERLAB_LIBRARY_DB_CA_PEM",
                            "RENDERLAB_QUEUE_DSN", "RENDERLAB_QUEUE_DB_CA_PEM", "RENDERLAB_MEDIA_DSN", "RENDERLAB_MEDIA_DB_CA_PEM",
                            "RENDERLAB_INFERENCE_TOKEN"],
    ("prompt", "prompt.env"): ["GEMINI_API_KEY", "RENDERLAB_INFERENCE_TOKEN"],
    # P7: account worker pass (renderlab-account.service); same keys as its Modal secrets.
    ("api", "account.env"): ["R2_ACCOUNT_ID", "R2_BUCKET_NAME", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY",
                             "RENDERLAB_ACCOUNT_WORKER_DSN", "RENDERLAB_ACCOUNT_WORKER_DB_CA_PEM",
                             "RENDERLAB_SUPABASE_SECRET_KEY"],
}


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _unprotect(data):
    src = _Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    out = _Blob()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("DPAPI decrypt failed")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def _protect(data):
    src = _Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    out = _Blob()
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("DPAPI encrypt failed")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def _internal_token():
    """Oracle-only bearer token between the job writer and the prompt writer (P7 5a). New, not Modal's
    renderlab-inference-auth value. Generated once here and kept DPAPI-encrypted so reruns keep it."""
    import secrets
    path = RUNTIME / "oracle-internal-token.dpapi"
    if not path.exists():
        path.write_bytes(_protect(secrets.token_urlsafe(36).encode()))
    return _unprotect(path.read_bytes()).decode()


def _module_password(name):
    spec = importlib.util.spec_from_file_location(name, RUNTIME / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.USER, mod.password()


def _job_writer_dsn():
    raw = _unprotect(bytes.fromhex((RUNTIME / "job-writer-credential.dpapi").read_text().strip()))
    utf16 = len(raw) >= 2 and raw[1::2].count(0) >= len(raw) // 2 - 1
    plain = raw.decode("utf-16-le" if utf16 else "utf-8").strip()
    if plain.startswith("host="):
        return plain
    quoted = plain.replace("\\", "\\\\").replace("'", "\\'")
    return f"host={DB_HOST} port=5432 dbname=postgres user=renderlab_job_writer.{REF} password='{quoted}' sslmode=verify-full"


def automatic():
    ca = " ".join((RUNTIME / "job-writer-ca.crt").read_text(encoding="ascii").split())
    publishable = json.loads((RUNTIME / "qa-config.json").read_text(encoding="utf-8"))["key"]
    vals = {"RENDERLAB_SUPABASE_REF": REF, "RENDERLAB_SUPABASE_PUBLISHABLE_KEY": publishable,
            "RENDERLAB_AUTH_JOB_DSN": _job_writer_dsn(), "RENDERLAB_AUTH_JOB_DB_HOST": DB_HOST,
            "RENDERLAB_AUTH_JOB_DB_CA_PEM": ca, "RENDERLAB_INFERENCE_TOKEN": _internal_token()}
    for prefix, mod in (("LIBRARY", "library_writer_credential"), ("QUEUE", "render_queue_credential"),
                        ("MEDIA", "media_writer_credential"), ("ACCOUNT_WORKER", "a9_worker_credential")):
        user, pw = _module_password(mod)
        vals[f"RENDERLAB_{prefix}_DSN"] = f"host={DB_HOST} port=5432 dbname=postgres user={user} password={pw} sslmode=verify-full"
        vals[f"RENDERLAB_{prefix}_DB_CA_PEM"] = ca
    return vals


MODAL_SAVED = {  # owner OK 2026-12-11: reuse keys already saved as Modal secrets (Modal never displays them)
    "renderlab-r2": ["R2_ACCOUNT_ID", "R2_BUCKET_NAME", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY"],
    "renderlab-r2-read": ["R2_READ_ACCESS_KEY_ID", "R2_READ_SECRET_ACCESS_KEY"],
    "renderlab-gemini": ["GEMINI_API_KEY"],
    "renderlab-account-worker": ["RENDERLAB_SUPABASE_SECRET_KEY"],
}


def modal_saved():
    """One-off ephemeral Modal function with the secrets attached; returns only the listed keys over Modal's
    encrypted channel into this process's memory. Nothing is printed or written."""
    import os
    os.environ.setdefault("MODAL_IMAGE_BUILDER_VERSION", "2025.06")
    import modal
    app = modal.App("renderlab-oracle-key-handoff")
    keys = [k for ks in MODAL_SAVED.values() for k in ks]

    @app.function(image=modal.Image.debian_slim(python_version="3.12"), cpu=0.25, memory=256, timeout=60,
                  secrets=[modal.Secret.from_name(n, environment_name="main", required_keys=ks) for n, ks in MODAL_SAVED.items()],
                  serialized=True)
    def handoff(names):
        import os
        return {k: os.environ.get(k, "") for k in names}

    with app.run(environment_name="main"):
        return handoff.remote(keys)


def owner_values():
    vals = {}
    if OWNER.exists():
        for line in OWNER.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                v = v.strip().strip('"').strip("'")
                if v:
                    vals[k.strip()] = v
    return vals


def check(vals, files=None):
    status = {}
    for k in sorted({k for keys in (files or FILES).values() for k in keys}):
        v = vals.get(k, "")
        if not v:
            status[k] = "missing"
        elif k in FORMATS and not re.fullmatch(FORMATS[k], v):
            status[k] = "bad format"
        elif k.endswith("_CA_PEM") and "BEGIN CERTIFICATE" not in v:
            status[k] = "bad format"
        elif k == "RENDERLAB_SUPABASE_PUBLISHABLE_KEY" and not v.startswith("sb_publishable_"):
            status[k] = "bad format"
        else:
            status[k] = "ok"
    return status


def render(keys, vals):
    lines = ["# Managed by tools/oracle_push_secrets.py (P7 H4). Do not edit by hand."]
    for k in keys:
        v = vals[k]
        if "\n" in v or "\r" in v:
            raise ValueError(f"{k} contains a line break")
        lines.append(f'{k}="' + v.replace("\\", "\\\\").replace('"', '\\"') + '"')
    return ("\n".join(lines) + "\n").encode()


def push(role, name, body):
    cmd = ["ssh", "-i", str(SSH_KEY), "-o", "BatchMode=yes", f"ubuntu@{SERVERS[role]}",
           f"sudo install -o root -g renderlab -m 0640 /dev/stdin /etc/renderlab/{name} && "
           f"sudo sha256sum /etc/renderlab/{name} | cut -c1-64 && sudo stat -c '%U:%G %a' /etc/renderlab/{name}"]
    r = subprocess.run(cmd, input=body, capture_output=True, timeout=60)
    out = r.stdout.decode().split()
    ok = r.returncode == 0 and len(out) >= 3 and out[0] == hashlib.sha256(body).hexdigest() and out[1:3] == ["root:renderlab", "640"]
    return ok, (" ".join(out[1:3]) if r.returncode == 0 else f"ssh exit {r.returncode}")


ADD_SCRIPT = r'''
import os, sys
path, key = sys.argv[1], sys.argv[2]
line = sys.stdin.read()
assert line.startswith(key + "=\"") and line.endswith("\"\n") and line.count("\n") == 1
old = open(path).read().splitlines(keepends=True)
new = [l for l in old if not l.startswith(key + "=")] + [line]
tmp = path + ".tmp"
with open(tmp, "w") as f:
    f.writelines(new)
os.chown(tmp, 0, os.stat(path).st_gid); os.chmod(tmp, 0o640); os.replace(tmp, path)
'''


def add_key(key, vals):
    """Insert or replace one automatic key in the server files that list it; other keys are left as they are."""
    ok_all = True
    for (role, name), keys in FILES.items():
        if key not in keys:
            continue
        line = render([key], vals).decode().split("\n", 1)[1]
        cmd = ["ssh", "-i", str(SSH_KEY), "-o", "BatchMode=yes", f"ubuntu@{SERVERS[role]}",
               f"sudo python3 -c '{ADD_SCRIPT}' /etc/renderlab/{name} {key} && sudo grep -c '^{key}=' /etc/renderlab/{name}"
               f" && sudo stat -c '%U:%G %a' /etc/renderlab/{name}"]
        r = subprocess.run(cmd, input=line.encode(), capture_output=True, timeout=60)
        out = r.stdout.decode().split()
        ok = r.returncode == 0 and out[:3] == ["1", "root:renderlab", "640"]
        ok_all &= ok
        print(f"  {'added' if ok else 'FAILED'} {key} -> {role}:/etc/renderlab/{name}")
    return ok_all


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--add", metavar="KEY", help="insert one automatically made key into existing server files")
    ap.add_argument("--delete-owner-file", action="store_true")
    ap.add_argument("--no-modal", action="store_true", help="skip reading keys saved in Modal")
    ap.add_argument("--file", metavar="NAME", help="check/push only this server file, e.g. account.env")
    a = ap.parse_args()
    files = {f: k for f, k in FILES.items() if a.file in (None, f[1])}
    if not files:
        sys.exit(f"{a.file}: unknown server file")
    if a.add:
        vals = automatic()
        if a.add not in vals or check(vals).get(a.add) != "ok":
            sys.exit(f"{a.add}: not an automatic key or bad format")
        sys.exit(0 if add_key(a.add, vals) else 1)
    saved = {} if a.no_modal else {k: v for k, v in modal_saved().items() if v}
    owner = owner_values()
    conflicts = sorted(k for k in saved.keys() & owner.keys() if saved[k] != owner[k])
    vals = {**automatic(), **saved, **owner}
    status = check(vals, files)
    for k in conflicts:
        status[k] = "conflict (owner file differs from Modal; clear one)"
    print(f"owner file: {'found' if OWNER.exists() else 'not found'}; from Modal: {len(saved)} keys")
    for k, s in status.items():
        print(f"  {'OK ' if s == 'ok' else '-- '} {k}: {s}")
    if not a.push:
        return
    if any(s != "ok" for s in status.values()):
        sys.exit("not pushed: fix the keys marked -- first")
    results = []
    for (role, name), keys in files.items():
        ok, info = push(role, name, render(keys, vals))
        results.append(ok)
        print(f"  {'pushed' if ok else 'FAILED'} {role}:/etc/renderlab/{name} ({len(keys)} keys) {info}")
    if all(results) and a.delete_owner_file and OWNER.exists():
        OWNER.write_bytes(b"\0" * OWNER.stat().st_size)
        OWNER.unlink()
        print("owner file overwritten and deleted")
    if not all(results):
        sys.exit("some pushes failed; owner file kept")


if __name__ == "__main__":
    main()
