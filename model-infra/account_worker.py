"""A9 part 3b: account deletion and data-export worker (server only, never browser-reachable).

Steps (database functions from account-lifecycle.sql + account-worker.sql, run as role renderlab_account_worker):
- Deletion: claim a due account -> purge job history through history_action `account_purge` (existing safe
  delete paths only) -> remove the Storage profile photo -> remove export files -> finish. Each step is
  recorded; a step that is not fully done records an error and is retried later. Finishing is refused by the
  database while any job receipt is unsettled, a photo/export file remains or a step is unconfirmed.
- Export: claim -> zip (account snapshot, each run's record, its original inputs and outputs, profile photo)
  -> private R2 object `v1/exports/<user>/<export>.zip` with a payload-hash-verified PUT -> complete.
  Download links are presigned on demand and never outlive the 7-day expiry.
- Expiry: delete expired export files from R2, then clear their reference.
No usage limits: one in-progress export per account is idempotency only.
"""
import base64
import datetime as dt
import hashlib
import hmac
import json
import re
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, build_opener

ROLE = "renderlab_account_worker"
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
REF = re.compile(r"exports/([0-9a-f-]{36})/([0-9a-f-]{36})\.zip")
MEDIA = re.compile(r"(input|out)-[a-z0-9_-]+\.[a-z0-9]{1,5}")
EMPTY_SHA = hashlib.sha256(b"").hexdigest()
MAX_LINK = 7 * 24 * 3600


def _hmac(key, msg):
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _enc(value):
    return quote(value, safe="-_.~")


def sigv4(method, host, path, query, headers, payload_hash, amz_date, key_id, secret, region, service="s3"):
    """AWS Signature V4 (also used by Cloudflare R2). Returns (signature, signed_headers, scope)."""
    day = amz_date[:8]
    scope = f"{day}/{region}/{service}/aws4_request"
    canonical_query = "&".join(f"{_enc(k)}={_enc(v)}" for k, v in sorted(query.items()))
    lower = {k.lower(): " ".join(str(v).split()) for k, v in {**headers, "host": host}.items()}
    signed = ";".join(sorted(lower))
    canonical_headers = "".join(f"{k}:{lower[k]}\n" for k in sorted(lower))
    canonical_path = "/".join(_enc(part) for part in path.split("/"))
    request = "\n".join([method, canonical_path, canonical_query, canonical_headers, signed, payload_hash])
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(request.encode()).hexdigest()])
    key = _hmac(_hmac(_hmac(_hmac(("AWS4" + secret).encode(), day), region), service), "aws4_request")
    return hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest(), signed, scope


def export_key(ref):
    if not isinstance(ref, str) or not REF.fullmatch(ref):
        raise ValueError("Invalid export reference")
    return "v1/" + ref


class R2Exports:
    """Private export objects in the existing R2 bucket, under v1/exports/ only."""

    def __init__(self, account, key_id, secret, bucket, *, opener=None, clock=time.time):
        if not re.fullmatch(r"[a-f0-9]{32}", account or "") or not key_id or not secret \
                or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket or ""):
            raise ValueError("R2 configuration is incomplete")
        self.host = f"{account}.r2.cloudflarestorage.com"
        self.key_id, self.secret, self.bucket = key_id, secret, bucket
        self._open = opener or build_opener().open
        self._clock = clock

    def _date(self):
        return dt.datetime.fromtimestamp(self._clock(), dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def _send(self, method, ref, body=None, payload_hash=EMPTY_SHA, extra=None):
        path = f"/{self.bucket}/{export_key(ref)}"
        amz = self._date()
        headers = {"x-amz-content-sha256": payload_hash, "x-amz-date": amz, **(extra or {})}
        sig, signed, scope = sigv4(method, self.host, path, {}, headers, payload_hash, amz,
                                   self.key_id, self.secret, "auto")
        headers["Authorization"] = (f"AWS4-HMAC-SHA256 Credential={self.key_id}/{scope}, "
                                    f"SignedHeaders={signed}, Signature={sig}")
        req = Request(f"https://{self.host}{quote(path)}", data=body, method=method, headers=headers)
        with self._open(req, timeout=300) as response:
            return response.status

    def put(self, ref, path, size, sha256):
        # R2 checks the body against x-amz-content-sha256, so a corrupted upload is rejected, not stored.
        with open(path, "rb") as body:
            status = self._send("PUT", ref, body, sha256,
                                {"Content-Type": "application/zip", "Content-Length": str(size)})
        if status != 200:
            raise RuntimeError("Export upload not confirmed")

    def delete(self, ref):
        try:
            status = self._send("DELETE", ref)
        except HTTPError as exc:
            if exc.code != 404:
                raise
            return
        if status not in (200, 204):
            raise RuntimeError("Export removal not confirmed")

    def download_url(self, ref, expires_at):
        """Presigned GET that expires no later than the export's own 7-day expiry."""
        remaining = int(expires_at - self._clock())
        if remaining <= 0:
            raise ValueError("Export link expired")
        path = f"/{self.bucket}/{export_key(ref)}"
        amz = self._date()
        query = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256",
                 "X-Amz-Credential": f"{self.key_id}/{amz[:8]}/auto/s3/aws4_request",
                 "X-Amz-Date": amz, "X-Amz-Expires": str(min(remaining, MAX_LINK)), "X-Amz-SignedHeaders": "host"}
        sig, _, _ = sigv4("GET", self.host, path, query, {}, "UNSIGNED-PAYLOAD", amz,
                          self.key_id, self.secret, "auto")
        qs = "&".join(f"{_enc(k)}={_enc(v)}" for k, v in sorted(query.items()))
        return f"https://{self.host}{quote(path)}?{qs}&X-Amz-Signature={sig}"


class AvatarStorage:
    """Supabase Storage API for the private avatars bucket (SQL deletes are blocked by Storage)."""

    def __init__(self, project_ref, secret_key, *, opener=None):
        if not re.fullmatch(r"[a-z0-9]{20}", project_ref or "") or not (secret_key or "").startswith("sb_secret_"):
            raise ValueError("Storage configuration is incomplete")
        self.base = f"https://{project_ref}.supabase.co/storage/v1/object"
        self._key = secret_key
        self._open = opener or build_opener().open

    def _path(self, user):
        if not UUID.fullmatch(user):
            raise ValueError("Invalid user")
        return f"avatars/{user}/avatar"

    def _request(self, method, url):
        return Request(url, method=method, headers={"apikey": self._key})

    def download(self, user):
        try:
            with self._open(self._request("GET", f"{self.base}/authenticated/{self._path(user)}"), timeout=60) as r:
                return r.read(), r.headers.get("Content-Type", "application/octet-stream")
        except HTTPError as exc:
            if exc.code in (400, 404):
                return None
            raise

    def delete(self, user):
        try:
            with self._open(self._request("DELETE", f"{self.base}/{self._path(user)}"), timeout=60) as r:
                if r.status not in (200, 204):
                    raise RuntimeError("Photo removal not confirmed")
        except HTTPError as exc:
            if exc.code not in (400, 404):
                raise


class WorkerDatabase:
    """Dedicated least-privilege role; verify-full TLS with a pinned CA, like the job receipt store."""

    def __init__(self, config, ca_file, project_ref):
        direct = f"db.{project_ref}.supabase.co"
        expected_user = ROLE if config.get("host") == direct else f"{ROLE}.{project_ref}"
        if (set(config) - {"host", "port", "dbname", "user", "password", "sslmode"}
                or config.get("dbname") != "postgres" or config.get("user") != expected_user
                or not config.get("password") or config.get("sslmode", "verify-full") != "verify-full"):
            raise ValueError("Dedicated account-worker database connection required")
        if not Path(ca_file).is_absolute() or not Path(ca_file).is_file():
            raise ValueError("Pinned database CA file required")
        self._config = {**config, "sslmode": "verify-full", "sslrootcert": str(ca_file),
                        "connect_timeout": 5, "application_name": "renderlab-account-worker"}

    def call(self, sql, args=()):
        import psycopg

        with psycopg.connect(**self._config, prepare_threshold=None) as conn:
            with conn.transaction():
                conn.execute("SET LOCAL statement_timeout = '15000ms'")
                if conn.execute("SELECT current_user").fetchone()[0] != ROLE:
                    raise RuntimeError("Unexpected database role")
                return conn.execute(sql, args).fetchall()

    def claim_due_deletion(self):
        row = self.call("SELECT renderlab_private.claim_due_deletion()")[0][0]
        return str(row) if row else None

    def record_step(self, user, step, error=None):
        self.call("SELECT renderlab_private.record_deletion_step(%s, %s, %s)", (user, step, error))

    def finish(self, user):
        return self.call("SELECT renderlab_private.finish_account_deletion(%s)", (user,))[0][0] is True

    def export_files(self, user=None):
        return [(str(i), r) for i, r in self.call("SELECT * FROM renderlab_private.export_files(%s)", (user,))]

    def clear_export(self, export_id):
        self.call("SELECT renderlab_private.clear_export_artifact(%s)", (export_id,))

    def claim_export(self):
        rows = self.call("SELECT * FROM renderlab_private.claim_export()")
        return (str(rows[0][0]), str(rows[0][1])) if rows else None

    def complete_export(self, export_id, ref, size, sha256):
        self.call("SELECT renderlab_private.complete_export(%s, %s, %s, %s)", (export_id, ref, size, sha256))

    def fail_export(self, export_id, error):
        self.call("SELECT renderlab_private.fail_export(%s, %s)", (export_id, error))

    def snapshot(self, user):
        value = self.call("SELECT renderlab_private.account_snapshot(%s)", (user,))[0][0]
        return value if isinstance(value, dict) else json.loads(value)


def _reason(exc):
    # Class name only: never copy remote messages (they may carry paths or provider detail) into the database.
    return type(exc).__name__


class AccountWorker:
    def __init__(self, db, history, avatars, exports, project_ref, *, scratch=None):
        if not re.fullmatch(r"[a-z0-9]{20}", project_ref or ""):
            raise ValueError("Invalid project reference")
        self.db, self.history, self.avatars, self.exports = db, history, avatars, exports
        self.project_ref = project_ref
        self.scratch = scratch

    def owner(self, user):
        if not UUID.fullmatch(user or ""):
            raise ValueError("Invalid user")
        return f"supabase:{self.project_ref}:{user}"

    # -- deletion -------------------------------------------------------------------------------------------
    def purge_once(self):
        user = self.db.claim_due_deletion()
        if not user:
            return None
        done = {}
        try:
            result = self.history({"action": "account_purge", "owner": self.owner(user)})
            done["history"] = bool(result.get("complete"))
            self.db.record_step(user, "history", None if done["history"] else
                                f"{len(result.get('liveRuns', []))} runs need inspection")
        except Exception as exc:
            done["history"] = False
            self.db.record_step(user, "history", _reason(exc))
        for step, action in (("storage", lambda: self.avatars.delete(user)), ("exports", lambda: self._drop_exports(user))):
            try:
                action()
                done[step] = True
                self.db.record_step(user, step)
            except Exception as exc:
                done[step] = False
                self.db.record_step(user, step, _reason(exc))
        if not all(done.values()):
            return {"user": user, "finished": False, "steps": done}
        try:
            return {"user": user, "finished": self.db.finish(user), "steps": done}
        except Exception as exc:
            # Unsettled job receipts or a leftover file: stays purging and is retried; never forced.
            return {"user": user, "finished": False, "steps": done, "blocked": _reason(exc)}

    def _drop_exports(self, user):
        for export_id, ref in self.db.export_files(user):
            self.exports.delete(ref)
            self.db.clear_export(export_id)

    # -- export ---------------------------------------------------------------------------------------------
    def export_once(self):
        claimed = self.db.claim_export()
        if not claimed:
            return None
        export_id, user = claimed
        ref = f"exports/{user}/{export_id}.zip"
        uploaded = False
        try:
            with tempfile.TemporaryDirectory(prefix="renderlab-export-", dir=self.scratch) as tmp:
                path = Path(tmp) / "export.zip"
                self._build(user, path)
                size = path.stat().st_size
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                self.exports.put(ref, path, size, digest)
                uploaded = True
                self.db.complete_export(export_id, ref, size, digest)
            return {"export": export_id, "ready": True, "size": size}
        except Exception as exc:
            if uploaded:
                try:
                    self.exports.delete(ref)
                except Exception:
                    pass
            self.db.fail_export(export_id, _reason(exc))
            return {"export": export_id, "ready": False, "error": _reason(exc)}

    def _build(self, user, path):
        owner = self.owner(user)
        snapshot = self.db.snapshot(user)
        runs = self.history({"action": "account_runs", "owner": owner})
        index = []
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for run_id in runs:
                entry = self.history({"action": "get", "owner": owner, "id": run_id})
                if not entry:
                    continue
                files = []
                for item in [*entry.get("inputs", []), *entry.get("outputs", [])]:
                    name = item.get("file")
                    if not isinstance(name, str) or not MEDIA.fullmatch(name):
                        continue
                    data = self.history({"action": "file", "owner": owner, "id": run_id, "file": name})
                    if not data:
                        continue
                    z.writestr(f"history/{run_id}/{name}", base64.b64decode(data["data_base64"]),
                               compress_type=zipfile.ZIP_STORED)
                    files.append(name)
                record = {k: v for k, v in entry.items() if k not in ("progress", "queue", "preview")}
                for item in [*record.get("inputs", []), *record.get("outputs", [])]:
                    item.pop("url", None)
                z.writestr(f"history/{run_id}/run.json", json.dumps(record, indent=2, ensure_ascii=False))
                index.append({"run": run_id, "files": files})
            photo = self.avatars.download(user)
            if photo:
                ext = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}.get(photo[1], "bin")
                z.writestr(f"profile-photo.{ext}", photo[0], compress_type=zipfile.ZIP_STORED)
            z.writestr("account.json", json.dumps(snapshot, indent=2, ensure_ascii=False, default=str))
            z.writestr("history/index.json", json.dumps(index, indent=2))
            z.writestr("README.txt", "RenderLab account export (format renderlab-account-export-v1).\n"
                       "account.json: account, profile, sign-in methods, 2-step, devices, security history, job receipts.\n"
                       "history/<run>/: each job's record, its original uploaded images and its results.\n"
                       "Secrets (password hash, 2-step secrets, backup-code hashes, tokens) are never included.\n")

    # -- expiry ---------------------------------------------------------------------------------------------
    def expire_once(self):
        removed = 0
        for export_id, ref in self.db.export_files(None):
            self.exports.delete(ref)
            self.db.clear_export(export_id)
            removed += 1
        return removed

    def run_exports(self, max_items=20):
        """Exports only, started on request (B2); deletions stay on the daily schedule."""
        summary = {"exports": []}
        for _ in range(max_items):
            item = self.export_once()
            if not item:
                break
            summary["exports"].append(item)
        return summary

    def run(self, max_items=20):
        """One bounded pass; the scheduler calls it again later. Returns a content-free summary."""
        summary = {"deletions": [], "exports": [], "expired": self.expire_once()}
        for _ in range(max_items):
            item = self.purge_once()
            if not item:
                break
            summary["deletions"].append(item)
        for _ in range(max_items):
            item = self.export_once()
            if not item:
                break
            summary["exports"].append(item)
        return summary
