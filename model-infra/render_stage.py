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


def prestage(owner, key, route, native, queue, run_prepare, put_object, head_object, direct=False):
    """Outside the writer (render waiter, many in parallel): prepare the run, build its graph and upload
    its inputs. Returns {"prepared", "inputs"} for the writer, or None (the writer then stages itself).
    Nothing here records a run or queues a task; a stop at any point leaves only unreferenced inputs."""
    pool = route.get("modelId")
    if route.get("batchCount") != 1 or not isinstance(pool, str) or not queue.has_pool(pool):
        return None
    task = task_for(owner, key)
    # direct: the caller itself just claimed this task (its row exists); a published request still stops us.
    if (not direct and queue.task_state(owner, key) is not None) or head_object(staged_key(task)) != 404:
        return None  # already queued/finished (staged files may be cleaned up) or staged: never touch it
    out = run_prepare({**native, "creative": route, "action": "render_prepare", "owner": owner, "key": key})
    if not isinstance(out, dict) or out.get("prepared") is None or not isinstance(out.get("stage"), dict):
        return None
    request, files = bundle(task, out["stage"])
    for name, data, ctype in files:
        put_object(staged_key(task, name), data, ctype)
    return {"prepared": out["prepared"], "inputs": json.loads(request)["inputs"]}


def prestage_batch(owner, key, route, native, queue, run_prepare, registry, direct=False):
    """Outside the writer (render waiter): the batch's shared preparation, which can take minutes (e.g. FIBO
    prompt preparation). Returns {"prepared", "inputs": []} for the writer, or None (the writer prepares).
    Pure: records, uploads and queues nothing. The writer still checks the result against its own plan."""
    from managed_batch import capability
    pool = route.get("modelId")
    count = route.get("batchCount")
    if type(count) is not int or not 1 < count <= 4 or not isinstance(pool, str) or not queue.has_pool(pool):
        return None
    from managed_batch import child_key
    if not direct and queue.task_state(owner, child_key(owner, key, 0)) is not None:
        return None  # already queued or finished: a repeat never prepares again (direct: its own claim)
    if any(isinstance(o, dict) and o.get("source") for o in native.get("originals") or []):
        return None  # media from earlier runs needs the history archive: the writer prepares those
    mode, _, _ = capability(registry, native.get("model_id"), native.get("mode_id"))
    if not mode["batch"].get("sharedPreparation"):
        return None
    request = {k: native[k] for k in ("model_id", "inputs", "originals", "bindings", "variant") if k in native}
    prepared = run_prepare({**request, "creative": route, "action": "batch_prepare", "owner": owner,
                            "key": key})
    if not isinstance(prepared, dict) or not isinstance(prepared.get("values"), dict):
        return None
    return {"prepared": prepared, "inputs": []}


def queue_run(owner, key, payload, route, invoke, queue, put_object, staged=None, clock=None, settle_failed=None,
              defer=None, direct=False):
    """Queue one single (non-batch) app run when its model has a render pool. Returns False to use the
    existing path (batches, models without a pool). Raises on failure after the run was recorded.

    staged: the waiter's prestage result. The writer then skips preparation and, when its own bundle
    lists exactly the same inputs (name, checksum, size), skips uploading them.
    defer(fn): runs fn once the recorded run is durable (group commit); default: now.
    direct: the task row already exists and its GPU is waiting for request.json, so the request itself is
    published (not queued) only once the recorded run is durable. A GPU never starts for an unsaved run."""
    import time
    clock = clock or time.monotonic
    t0 = clock()
    pool = route.get("modelId")
    if route.get("batchCount") != 1 or not isinstance(pool, str):
        return False
    try:
        has_pool = queue.has_pool(pool)
    except Exception as exc:  # nothing recorded or staged yet: the existing path is safe
        print("render queue unavailable, existing path: " + type(exc).__name__, flush=True)
        return False
    if not has_pool:
        return False
    task = task_for(owner, key)
    if staged is not None:
        payload = {**payload, "prepared": staged["prepared"]}
    out = invoke({**payload, "action": "render_stage", "owner": owner, "key": key})
    t1 = clock()
    if not isinstance(out, dict) or not isinstance(out.get("entry"), dict) or not isinstance(out.get("stage"), dict):
        raise RuntimeError("Render staging unconfirmed")
    request, files = bundle(task, out["stage"])
    if staged is None or staged.get("inputs") != json.loads(request)["inputs"]:
        for name, data, ctype in files:
            put_object(staged_key(task, name), data, ctype)
    t2 = clock()
    if direct:
        def go():  # the waiting GPU starts on this object
            for attempt in range(3):
                try:
                    put_object(staged_key(task), request, "application/json")
                    return
                except Exception:
                    if attempt == 2:
                        # Recorded but not published: no GPU will render it. Settle "Could not finish" and
                        # tell the waiting GPU to stop (best effort; it also stops at its wait limit).
                        try:
                            put_object(staged_key(task, "abort"), b"{}", "application/json")
                        except Exception:
                            pass
                        if settle_failed is not None:  # FMEA F12: the storage write is what failed
                            settle_failed(task, {"error": "storage_unavailable"})
                        raise
                    time.sleep(1 + attempt)
        (defer or (lambda fn: fn()))(go)
        print(json.dumps({"render_stage_seconds": {"record_and_graph": round(t1 - t0, 2), "inputs": round(t2 - t1, 2),
                          "direct": True, "prestaged": staged is not None}}), flush=True)
        return True
    put_object(staged_key(task), request, "application/json")  # last: the worker reads only this first

    def publish():  # only after the recorded run is durable: a GPU never starts for an unsaved run
        for attempt in range(3):  # enqueue is idempotent per job
            try:
                queue.enqueue(job_id=job_id(task), owner=owner, pool=pool, input_ref=task, task_id=task,
                              action_key=key)
                return
            except Exception:
                if attempt == 2:
                    # The run is recorded but could not be queued: settle it as "Could not finish. Try again."
                    # rather than leave it starting forever. (If the last insert did land, the render's result
                    # is refused later because the run is already final; nothing is replayed.)
                    if settle_failed is not None:  # the render queue (database) write is what failed
                        settle_failed(task, {"error": "database_unavailable"})
                    raise
                time.sleep(1 + attempt)
    (defer or (lambda fn: fn()))(publish)
    print(json.dumps({"render_stage_seconds": {"record_and_graph": round(t1 - t0, 2), "inputs": round(t2 - t1, 2),
                      "request_and_queue": round(clock() - t2, 2), "prestaged": staged is not None}}), flush=True)
    return True


def cancel_queued_render(owner, key, queue, record_canceled):
    """Cancel a single render still waiting in the render queue. A render that already left the queue
    is never stopped (it finishes normally). None: this action has no queued render.
    Repeatable: a row canceled earlier but not yet recorded in history is recorded now."""
    task = task_for(owner, key)
    row = queue.task_state(owner, key)
    if row is None:
        return None
    if row["phase"] == "queued":
        # Atomic against the dispatcher (same queue lock): only a still-queued row changes.
        row = {"phase": "canceled"} if queue.cancel_queued(task, owner) else queue.task_state(owner, key)
    if row is None or row["phase"] != "canceled":
        return {"requested": False, "confirmed": False, "reason": "Render already started; it will finish"}
    record_canceled(task)
    return {"requested": True, "confirmed": False, "reason": "Queued render canceled before any GPU work"}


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
