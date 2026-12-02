"""Durable submit claims: one writer; reject reuse rather than replay."""
import hashlib
import json
import os
import uuid
from pathlib import Path

CLAIMS = Path(os.environ.get("RENDERLAB_CLAIMS", "/data/submission-keys"))

def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(value, f, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None

def claim_path(key):
    if not isinstance(key, str) or not 1 <= len(key) <= 200:
        raise ValueError("Invalid Idempotency-Key")
    return CLAIMS / (hashlib.sha256(key.encode("utf-8")).hexdigest() + ".json")

def reserve(key, scratch_epoch=None):
    """Caller holds submit lock and commits the returned file before forwarding."""
    path = claim_path(key)
    existing = load_json(path)
    if existing is None:
        atomic_json(path, {"phase": "reserved", **({"scratch_epoch": scratch_epoch} if scratch_epoch else {})})
    return path, existing
