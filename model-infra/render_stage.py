"""P4 parallel renders, M4: hand one app run to the render queue (runs inside the single history writer).

Order (each step is safe to stop after):
  1. the app action is already reserved (committed) by AppActions
  2. the Node writer records the run (inputs archived, status "starting") and returns the exact graph
     `submit` would have sent, with file inputs renamed `input-N.ext`  -> action "render_stage"
  3. inputs, then request.json (last) are written to v1/staged/<task>/ in private R2
  4. the task is queued (idempotent per job)
A stop between 2 and 4 leaves a run with no task: app_recover settles it as "Could not finish" (nothing
started, nothing re-run). The task ID is derived from (owner, action key), so the writer can check that a
recorder request belongs to that action without trusting the caller.
"""
import base64
import hashlib
import json
import re

from render_worker import EXT_TYPES, INPUT_NAME, MAX_INPUT_BYTES, MAX_INPUTS, staged_key
from render_record import job_id


def task_for(owner, key):
    if not isinstance(owner, str) or not owner or not isinstance(key, str) or not key:
        raise ValueError("Owner and action key required")
    # JSON encoding is unambiguous (no separator a key could contain).
    material = json.dumps(["renderlab-render-task", owner, key], separators=(",", ":")).encode()
    return hashlib.sha256(material).hexdigest()[:32]


def bundle(task, stage):
    """(request.json bytes, [(name, bytes, content_type)]) from the writer's staged graph."""
    if not isinstance(stage, dict) or not isinstance(stage.get("graph"), dict) or not isinstance(stage.get("files"), list):
        raise ValueError("Invalid staged graph")
    if len(stage["files"]) > MAX_INPUTS:
        raise ValueError("Too many inputs")
    files, inputs = [], []
    for item in stage["files"]:
        name, ctype = item.get("name"), item.get("type")
        if not isinstance(name, str) or not INPUT_NAME.fullmatch(name) or EXT_TYPES.get(name.rsplit(".", 1)[1]) != ctype:
            raise ValueError("Invalid staged input")
        data = base64.b64decode(item.get("data_base64", ""), validate=True)
        if not 0 < len(data) <= MAX_INPUT_BYTES:
            raise ValueError("Invalid staged input size")
        files.append((name, data, ctype))
        inputs.append({"name": name, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)})
    request = json.dumps({"version": 1, "task": task, "graph": stage["graph"], "inputs": inputs},
                         separators=(",", ":"), allow_nan=False).encode()
    return request, files


def queue_run(owner, key, payload, route, invoke, queue, put_object):
    """Queue one single (non-batch) app run when its model has a render pool. Returns False to use the
    existing path (batches, models without a pool). Raises on failure after the run was recorded."""
    pool = route.get("modelId")
    if route.get("batchCount") != 1 or not isinstance(pool, str) or not queue.has_pool(pool):
        return False
    task = task_for(owner, key)
    out = invoke({**payload, "action": "render_stage", "owner": owner, "key": key})
    if not isinstance(out, dict) or not isinstance(out.get("entry"), dict) or not isinstance(out.get("stage"), dict):
        raise RuntimeError("Render staging unconfirmed")
    request, files = bundle(task, out["stage"])
    for name, data, ctype in files:
        put_object(staged_key(task, name), data, ctype)
    put_object(staged_key(task), request, "application/json")  # last: the worker reads only this first
    queue.enqueue(job_id=job_id(task), owner=owner, pool=pool, input_ref=task, task_id=task, action_key=key)
    return True


RECORD_ENVELOPE = {"action", "owner", "key", "task", "outcome"}


def check_record_request(request):
    """render_record envelope: the task must be the one derived from this owner and action key."""
    if not isinstance(request, dict) or set(request) != RECORD_ENVELOPE:
        raise ValueError("Invalid render record envelope")
    if request["outcome"] not in ("succeeded", "failed", "interrupted", "lost"):
        raise ValueError("Invalid render outcome")
    if not isinstance(request["task"], str) or not re.fullmatch(r"[0-9a-f]{32}", request["task"]) \
            or request["task"] != task_for(request["owner"], request["key"]):
        raise ValueError("Render task does not belong to this action")
    return request
