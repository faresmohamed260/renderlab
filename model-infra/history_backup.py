"""B4: hourly copy of the job writer's history files to private R2 (backups/history/), 30 days kept.

Runs on the Oracle API host (renderlab-backup.timer) as the renderlab user with the writer's R2 key.
  python history_backup.py                 back up now, then delete copies older than 30 days
  python history_backup.py --check         download the newest copy and compare it with the live files
  python history_backup.py --restore DIR   unpack the newest copy (or --key K) into an empty DIR
Backups are never served to browsers: media links only sign v1/ media keys (r2_signing.KEY).
"""
import argparse
import hashlib
import html
import io
import os
import re
import sys
import tarfile
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen

PREFIX = "backups/history/"
KEEP_DAYS = 30
NAME = re.compile(r"backups/history/(\d{8}-\d{4})\.tar\.gz")
ROOT = Path(os.environ.get("RENDERLAB_HISTORY_DIR_LOCAL", "/var/lib/renderlab/history"))


def key_for(now: datetime) -> str:
    return PREFIX + now.strftime("%Y%m%d-%H%M") + ".tar.gz"


def stamp(key: str):
    m = NAME.fullmatch(key)
    return datetime.strptime(m.group(1), "%Y%m%d-%H%M").replace(tzinfo=timezone.utc) if m else None


def expired(keys, now: datetime, keep_days: int = KEEP_DAYS):
    """Backup keys older than keep_days. Anything not named like a backup is never touched."""
    cutoff = now - timedelta(days=keep_days)
    return sorted(k for k in keys if stamp(k) is not None and stamp(k) < cutoff)


def newest(keys):
    named = [k for k in keys if stamp(k) is not None]
    return max(named, key=stamp) if named else None


def _files(root: Path):
    return sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink())


def pack(root: Path) -> bytes:
    """gzip tar of every regular file under root, relative paths, sorted (same input -> same members)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for path in _files(root):
            data = path.read_bytes()
            info = tarfile.TarInfo(path.relative_to(root).as_posix())
            info.size, info.mtime, info.mode = len(data), int(path.stat().st_mtime), 0o640
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _members(blob: bytes):
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        for m in tar.getmembers():
            name = PurePosixPath(m.name)
            if not m.isfile() or name.is_absolute() or ".." in name.parts or not name.parts:
                raise ValueError(f"Unsafe backup member: {m.name!r}")
            yield m.name, tar.extractfile(m).read()


def compare(blob: bytes, root: Path) -> dict:
    """Backup vs live files: same / changed since / only live (newer) / only in backup."""
    backup = {n: hashlib.sha256(d).hexdigest() for n, d in _members(blob)}
    live = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in _files(root)}
    return {"backup_files": len(backup), "live_files": len(live),
            "same": sum(1 for n, h in backup.items() if live.get(n) == h),
            "changed_since": sum(1 for n, h in backup.items() if n in live and live[n] != h),
            "only_live": len(live.keys() - backup.keys()), "only_backup": len(backup.keys() - live.keys())}


def restore(blob: bytes, dest: Path) -> int:
    if dest.exists() and any(dest.iterdir()):
        raise ValueError("Restore target must be empty")
    count = 0
    for name, data in _members(blob):
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        count += 1
    return count


class Store:
    """The few R2 calls this needs, signed with r2_signing.Signer."""

    def __init__(self, signer):
        self.s = signer

    def put(self, key, body):
        status, _, _ = self.s.request("PUT", key, body, content_type="application/gzip",
                                      metadata={"sha256": hashlib.sha256(body).hexdigest()}, timeout=120)
        if status not in (200, 201):
            raise RuntimeError(f"Upload failed: HTTP {status}")

    def get(self, key):
        status, body, _ = self.s.request("GET", key, timeout=120)
        if status != 200:
            raise RuntimeError(f"Download failed: HTTP {status}")
        return body

    def delete(self, key):
        status, _, _ = self.s.request("DELETE", key)
        if status not in (200, 204):
            raise RuntimeError(f"Delete failed: HTTP {status}")

    def keys(self, prefix=PREFIX):
        out, token = [], None
        while True:
            now = datetime.now(timezone.utc)
            payload = hashlib.sha256(b"").hexdigest()
            headers = {"host": self.s.host, "x-amz-content-sha256": payload,
                       "x-amz-date": now.strftime("%Y%m%dT%H%M%SZ")}
            query = {"list-type": "2", "max-keys": "1000", "prefix": prefix}
            if token:
                query["continuation-token"] = token
            path = "/" + self.s.bucket
            scope, signed, sig, cq = self.s._sign("GET", path, query, headers, payload, now)
            headers["authorization"] = (f"AWS4-HMAC-SHA256 Credential={self.s._access}/{scope}, "
                                        f"SignedHeaders={signed}, Signature={sig}")
            req = Request(f"https://{self.s.host}{path}?{cq}",
                          headers={k: v for k, v in headers.items() if k != "host"})
            body = urlopen(req, timeout=60).read().decode()
            out += [html.unescape(k) for k in re.findall(r"<Key>([^<]+)</Key>", body)]
            nxt = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", body)
            if not nxt:
                return out
            token = html.unescape(nxt.group(1))


def _store():
    from r2_signing import Signer
    e = os.environ
    return Store(Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_ACCESS_KEY_ID"], e["R2_SECRET_ACCESS_KEY"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--restore", metavar="DIR")
    ap.add_argument("--key")
    a = ap.parse_args(argv)
    store = _store()
    if a.check or a.restore:
        key = a.key or newest(store.keys())
        if key is None:
            print("No backup found")
            return 1
        blob = store.get(key)
        if a.restore:
            print(f"Restored {restore(blob, Path(a.restore))} files from {key} into {a.restore}")
        else:
            print(key, compare(blob, ROOT))
        return 0
    now = datetime.now(timezone.utc)
    blob = pack(ROOT)
    key = key_for(now)
    store.put(key, blob)
    old = expired(store.keys(), now)
    for k in old:
        store.delete(k)
    print(f"Backed up {len(_files(ROOT))} files ({len(blob)} bytes) to {key}; removed {len(old)} older than {KEEP_DAYS} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
