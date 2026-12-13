"""Read-only render progress for an admitted creative job (PP1/PP3/PP4/PP5/PP8, owner 2026-12-13).

Derived only from events the pipeline already commits: the writer's app-action record (route) and the render
queue rows in Supabase (stage, step, PP2 timeline). Never wakes a GPU, never contacts the history writer, never
writes. Stage meanings: perceived.py. Before the writer reserves the action the stage is `received`.

Replaces the old Modal-volume claim reads, which the single path never writes (investigation finding G1: the
stage would have stayed "preparing" for the whole render). ETA and slow flags are None until the owner approves
an EtaPolicy (perceived.ETA_POLICY) and measured samples exist.
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from progress_events import EVENT, topic_for
from render_stage import task_for
import perceived
from managed_batch import child_key, owner_key

HISTORY_VOLUME = "renderlab-history-state"
INFERENCE_VOLUME = "renderlab-inference-state"  # no longer read (kept for VolumeReader compatibility)


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat() if ts else None


def _error(row):
    """A failed image's fixed public reason (never free text)."""
    from render_worker import FAILURE_MESSAGES
    try:
        code = json.loads(row.get("error") or "{}").get("error")
    except (TypeError, ValueError, AttributeError):
        return None
    return {"code": code, "message": FAILURE_MESSAGES[code]} if code in FAILURE_MESSAGES else None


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
    def __init__(self, reader, tasks=None, policy=None, clock=time.time):
        self.reader, self.tasks, self.clock = reader, tasks, clock
        self.policy = policy if policy is not None else perceived.ETA_POLICY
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

    def _segments(self, pool):
        if self.policy is None or self.tasks is None or not pool:
            return {}
        return perceived.segments(self.tasks.samples(pool, self.policy.window))

    def _image(self, index, row, rows, now, segs_for):
        if row is None:
            return {"index": index, "stage": "preparing", "stageSince": None, "step": None, "total": None,
                    "eta": None, "slow": None}
        waiting = None
        stage = perceived.stage_of(row)
        if stage == "starting_gpu":  # published, no GPU yet: is it a start or a wait for a busy pool?
            group = row.get("gpu_group") or row["id"]
            if group not in self._waits:  # one batch = one call: ask once per poll
                self._waits[group] = self.tasks.waiting(row)
            waiting = self._waits[group]
            stage = perceived.stage_of(row, pool_full=waiting["full"])
        since = perceived.stage_since(row, stage)
        elapsed = now - since if since else None
        segs = segs_for(row.get("pool")) if stage != "done" else {}
        image = {"index": index, "stage": stage, "stageSince": _iso(since),
                 "step": row.get("progress_step") if stage == "generating" else None,
                 "total": row.get("progress_total") if stage == "generating" else None,
                 "eta": perceived.eta(stage, elapsed, segs, self.policy),
                 "slow": perceived.slow(stage, elapsed, segs, self.policy)}
        if stage == "waiting_for_gpu":
            image["waiting"] = {"ahead": waiting["ahead"]}  # confirmed earlier requests, not a position
        if stage == "waiting_in_batch":  # exact: one GPU renders this batch's images in order
            group = row.get("gpu_group")
            image["imagesAhead"] = sum(1 for r in rows if r is not None and r is not row and r.get("gpu_group") == group
                                       and r["_index"] < index and perceived.stage_of(r) != "done")
        if stage == "done":
            image["outcome"] = row.get("outcome")
            if row.get("outcome") in ("failed", "interrupted"):
                image["error"] = _error(row)
        return image

    def __call__(self, owner, key, created):
        found = self._route(owner, key)
        if not found:
            return {"stage": "received", "stageSince": _iso(created), "step": None, "total": None, "eta": None,
                    "slow": None, "batch": None}
        route, reserved_at = found
        count = route.get("batchCount", 1)
        keys = [key] if count == 1 else [child_key(owner, key, i) for i in range(count)]
        found_rows = self.tasks.tasks(owner, keys) if self.tasks is not None else {}
        rows = []
        for i, k in enumerate(keys):
            row = found_rows.get(k)
            if row is not None:
                row = {**row, "_index": i}
            rows.append(row)
        now, cache = self.clock(), {}
        self._waits = {}

        def segs_for(pool):
            if pool not in cache:
                cache[pool] = self._segments(pool)
            return cache[pool]
        images = [{**self._image(i, r, rows, now, segs_for), "task": task_for(owner, k)}  # PP6: live messages
                  for (i, r), k in zip(enumerate(rows), keys)]                                # name this id
        if all(r is None for r in rows):  # reserved, nothing admitted to the render queue yet
            images = [{**img, "stageSince": _iso(reserved_at)} for img in images]
        current = next((img for img in images if img["stage"] != "done"), images[-1])
        value = {k: current.get(k) for k in ("stage", "stageSince", "step", "total", "slow")}
        if count == 1:
            value["task"] = current["task"]
        value["live"] = {"topic": topic_for(owner), "event": EVENT} if topic_for(owner) else None
        value["eta"] = current.get("eta") if count == 1 else None  # a batch shows each image's own ETA
        if "waiting" in current:
            value["waiting"] = current["waiting"]
        value["batch"] = None if count == 1 else {
            "done": sum(img["stage"] == "done" for img in images), "total": count, "images": images}
        if count == 1 and current["stage"] == "done" and "error" in current:
            value["error"] = current["error"]
        return value
