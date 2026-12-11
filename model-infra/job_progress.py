"""Coarse, read-only progress stage for an admitted creative job.

Derived only from state the pipeline already commits; never wakes a GPU, never contacts the
single history writer, never writes. Stages, in order:

  queued      the request is admitted but the history writer has not started it yet
  preparing   app action reserved; inputs being prepared / GPU worker starting
  generating  the GPU accepted the render (committed claim)
  saving      the GPU finished (terminal receipt); output being archived

`typicalSeconds` is the usual duration of the current stage, from measured evidence (see
docs/architecture/OPERATIONS-RUNBOOK.md#progress-stages); None when not measured.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from managed_batch import child_key, owner_key

HISTORY_VOLUME = "renderlab-history-state"
INFERENCE_VOLUME = "renderlab-inference-state"

# Warm GPU seconds per (workflowId, variant), A5 qualification (docs/architecture/a5-qualification-results.json).
WARM_GENERATING = {
    ("fibo-generate", "lite"): 14, ("fibo-generate", "full"): 18,
    ("fibo-edit-1", "lite"): 15, ("fibo-edit-1", "full"): 9,
    ("fibo-edit-2", "lite"): 22, ("fibo-edit-2", "full"): 14,
    ("fibo-edit-3", "lite"): 30, ("fibo-edit-3", "full"): 20,
    ("fibo-edit-4", "lite"): 38, ("fibo-edit-4", "full"): 26,
    ("birefnet-remove-background", "full"): 2,
    ("kandinsky-imagesr-upscale", "full"): 8,
}
# Production observation 2026-12-09 (job fda19363…, cold start): model load inside the first render
# added ~32 s; preparing (inputs + GPU worker start) took ~45 s; archiving took ~10 s.
COLD_MODEL_LOAD = 32
PREPARING = 45
SAVING = 10
STAGES = ("queued", "preparing", "generating", "saving")
CHILD_DONE = frozenset({"succeeded", "failed", "canceled", "skipped"})


def _claim_name(owner, key):
    # Same derivation as history_app.read_claim (gateway key, hashed again).
    gateway = hashlib.sha256(json.dumps([owner, key], ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    return hashlib.sha256(gateway.encode()).hexdigest()


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat() if ts else None


def typical(stage, route):
    if stage == "preparing":
        return PREPARING
    if stage == "saving":
        return SAVING
    if stage == "generating":
        warm = WARM_GENERATING.get((route.get("workflowId"), route.get("variant")))
        return warm + COLD_MODEL_LOAD if warm is not None else None
    return None


class VolumeReader:
    """Modal Volume API reads (no container, no mount). Raises only on unexpected errors."""

    def __init__(self, local_history=None):
        import modal
        self._volumes = {n: modal.Volume.from_name(n, environment_name="main")
                         for n in (HISTORY_VOLUME, INFERENCE_VOLUME)}
        # P7 Oracle host: the job writer's files are on this server (read only here); claims stay on Modal.
        self._local = Path(local_history) if local_history else None

    def _local_path(self, volume, path):
        base = getattr(self, "_local", None)
        if base is None or volume != HISTORY_VOLUME:
            return None
        target = (base / path).resolve()
        if base.resolve() not in target.parents:
            raise ValueError("Path outside history")
        return target

    def json(self, volume, path):
        local = self._local_path(volume, path)
        if local is not None:
            try:
                return json.loads(local.read_bytes())
            except FileNotFoundError:
                return None
        try:
            return json.loads(b"".join(self._volumes[volume].read_file(path)))
        except FileNotFoundError:
            return None

    def mtime(self, volume, path):
        local = self._local_path(volume, path)
        if local is not None:
            try:
                return int(local.stat().st_mtime)
            except FileNotFoundError:
                return None
        import modal
        try:
            entries = self._volumes[volume].listdir(path)
        except (FileNotFoundError, modal.exception.NotFoundError):
            # listdir reports a missing path as modal's NotFoundError (read_file uses FileNotFoundError).
            return None
        return entries[0].mtime if len(entries) == 1 else None


class Progress:
    def __init__(self, reader):
        self.reader = reader
        self.routes = {}  # immutable once committed; cached per (owner, key)

    def _route(self, owner, key):
        cached = self.routes.get((owner, key))
        if cached:
            return cached
        name = "app-actions/" + owner_key(owner, key) + ".json"
        record = self.reader.json(HISTORY_VOLUME, name)
        if not record:
            return None
        if record.get("owner") != owner or record.get("key") != key:
            raise ValueError("App action identity mismatch")
        value = (record["route"], self.reader.mtime(HISTORY_VOLUME, name))
        self.routes[(owner, key)] = value
        return value

    def _single(self, owner, key, reserved_at):
        claim_path = "submission-keys/" + _claim_name(owner, key) + ".json"
        claim = self.reader.json(INFERENCE_VOLUME, claim_path)
        if not claim or claim.get("phase") != "accepted" or not isinstance(claim.get("job_id"), str):
            return "preparing", reserved_at
        receipt = "receipts/" + claim["job_id"] + ".json"
        done = self.reader.mtime(INFERENCE_VOLUME, receipt)
        if done:
            return "saving", done
        return "generating", self.reader.mtime(INFERENCE_VOLUME, claim_path)

    def __call__(self, owner, key, created):
        found = self._route(owner, key)
        if not found:
            return {"stage": "queued", "stageSince": _iso(created), "typicalSeconds": None, "batch": None}
        route, reserved_at = found
        batch = None
        if route.get("batchCount", 1) > 1:
            parent = self.reader.json(HISTORY_VOLUME, "batches/" + owner_key(owner, key) + ".json")
            children = parent.get("children") if parent else None
            if not isinstance(children, list) or not children:
                stage, since = "preparing", reserved_at
                batch = {"done": 0, "total": route["batchCount"]}
            else:
                done = sum(c.get("status") in CHILD_DONE for c in children)
                batch = {"done": done, "total": len(children)}
                current = next((i for i, c in enumerate(children) if c.get("status") not in CHILD_DONE), None)
                if current is None:
                    stage, since = "saving", None
                else:
                    stage, since = self._single(owner, child_key(owner, key, current), reserved_at)
        else:
            stage, since = self._single(owner, key, reserved_at)
        return {"stage": stage, "stageSince": _iso(since), "typicalSeconds": typical(stage, route), "batch": batch}
