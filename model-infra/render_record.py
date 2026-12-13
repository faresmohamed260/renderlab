"""P4 parallel renders, M3: the recorder (short steps; no GPU, no waiting).

After a GPU pool finished a render, the recorder turns its R2 manifest into a durable history run,
reusing the existing, reviewed history writer path (Node `recover` with trusted committed outputs):

  1. read v1/renders/<task>/manifest.json, check its identity and limits;
  2. stream every output from R2 into a private temp folder, checking size and SHA-256;
  3. hand the verified files to the history writer, which archives them under v1/history/<run>/,
     verifies the copy, marks the run succeeded and emits the library row (thumbnails follow);
  4. write the archive acknowledgment (`/history/acks/<job>.json`) only after the run is terminal.

A failed or interrupted render is settled without any GPU contact. Every step is safe to repeat:
a terminal run is returned unchanged, files are re-verified, the acknowledgment is rewritten with the
same content. Nothing here ever starts a render. Design: docs/architecture/P4-PARALLEL-RENDERS.md
"""
import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from render_worker import (EXT_TYPES, INPUT_NAME, MAX_OUTPUT_BYTES, MAX_OUTPUTS, abort_reason, check_task, read_failure,
                           render_key, staged_key)

OUTCOMES = {"succeeded", "failed", "interrupted", "canceled"}  # canceled: the user stopped it (R7 / O1) before an image existed
# "lost": the render call itself failed (worker gone) or its start was uncertain. A complete manifest
# in R2 (written last by the worker) proves success; anything less settles as interrupted. Never re-run.
LOST = "lost"
OUT_KEY = re.compile(r"v1/renders/([0-9a-f]{32})/out-[0-9]{2}\.(png|jpg|jpeg|webp)")
NODE = re.compile(r"[A-Za-z0-9_:.-]{1,64}")
NAME = re.compile(r"[A-Za-z0-9_.-]{1,128}")
SHA = re.compile(r"[0-9a-f]{64}")
JOB = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
MAX_MANIFEST_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024


class NoHistoryRun(Exception):
    """FMEA (dispatcher retry loop, 2026-12-12): history has no run for this task's action, and every history
    entry was readable (an unreadable one makes the writer raise instead). Definite for this moment only: the
    queue decides when it is final (render_queue.collect)."""


class RecordError(ValueError):
    """Evidence is missing or inconsistent: keep the run as it is, never guess or re-render."""


def job_id(task):
    """History job ID for a render task: the same 128-bit ID in UUID form (reversible, no table)."""
    return str(uuid.UUID(hex=check_task(task)))


def task_of(job):
    if not isinstance(job, str) or not JOB.fullmatch(job):
        raise RecordError("Invalid job ID")
    return uuid.UUID(job).hex


def _iso(value):
    if type(value) not in (int, float) or not 0 < value < 4102444800:
        raise RecordError("Invalid manifest time")
    return datetime.fromtimestamp(value, timezone.utc).isoformat().replace("+00:00", "Z")


def materialize(task, manifest_bytes, read_object, destination):
    """Verified committed-job evidence for the history writer, from a pool's R2 manifest.

    read_object(key) -> bytes, or None when the object is missing."""
    check_task(task)
    if not isinstance(manifest_bytes, (bytes, bytearray)) or len(manifest_bytes) > MAX_MANIFEST_BYTES:
        raise RecordError("Manifest missing or too large")
    try:
        m = json.loads(manifest_bytes)
    except ValueError:
        raise RecordError("Manifest is not JSON") from None
    if not isinstance(m, dict) or m.get("version") != 1 or m.get("task") != task or m.get("status") != "succeeded":
        raise RecordError("Manifest identity mismatch")
    rows = m.get("outputs")
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_OUTPUTS:
        raise RecordError("Manifest outputs invalid")
    started, completed = _iso(m.get("started")), _iso(m.get("completed"))
    if m["completed"] < m["started"]:
        raise RecordError("Manifest times invalid")
    seen, total, verified = set(), 0, []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {"key", "contentType", "size", "sha256", "node", "name"}:
            raise RecordError("Manifest output invalid")
        key, ctype, size, sha = row["key"], row["contentType"], row["size"], row["sha256"]
        match = OUT_KEY.fullmatch(key) if isinstance(key, str) else None
        if not match or match.group(1) != task or key in seen:
            raise RecordError("Output outside this task")
        seen.add(key)
        if ctype != EXT_TYPES[match.group(2)]:
            raise RecordError("Output type mismatch")
        if type(size) is not int or not 0 < size <= MAX_OUTPUT_BYTES or not isinstance(sha, str) or not SHA.fullmatch(sha):
            raise RecordError("Output checksum invalid")
        if not isinstance(row["node"], str) or not NODE.fullmatch(row["node"]) \
                or not isinstance(row["name"], str) or not NAME.fullmatch(row["name"]):
            raise RecordError("Output identity invalid")
        total += size
        if total > MAX_TOTAL_BYTES:
            raise RecordError("Outputs exceed limit")
        data = read_object(key)
        if data is None:
            raise RecordError("Output missing in R2")
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            raise RecordError("Output checksum mismatch")
        target = Path(destination) / str(index)
        with target.open("xb") as f:
            f.write(data)
        verified.append({"name": row["name"], "type": "image", "node_id": row["node"], "content_type": ctype,
                         "size_bytes": size, "sha256": sha, "local_file": str(target)})
    return {"id": job_id(task), "status": "succeeded", "started_at": started, "completed_at": completed,
            "outputs": verified}


def child_request(owner, key, task, outcome, committed=None, failure=None):
    """History-writer request. Built only here, by the trusted recorder: never from caller input."""
    if not isinstance(owner, str) or not owner.strip() or len(owner) > 200:
        raise RecordError("Trusted owner required")
    if not isinstance(key, str) or not 1 <= len(key) <= 200:
        raise RecordError("Stable action key required")
    if outcome not in OUTCOMES:
        raise RecordError("Unknown render outcome")
    job = job_id(task)
    request = {"action": "recover", "owner": owner, "key": key, "job_id": job}
    if outcome == "succeeded":
        if not isinstance(committed, dict) or committed.get("id") != job:
            raise RecordError("Committed evidence required")
        request["committed_job"] = committed
    elif outcome == "canceled":
        request["canceled_job"] = job  # the user stopped it before an image existed: settles as canceled
    else:
        # Settles as failed without contacting any GPU; the message comes from the worker's reason code
        # (default "Could not finish. Try again.").
        request["interrupted_job"] = job
        if failure is not None:
            request["failure"] = failure
    return request


def acknowledgment(task, owner, result):
    """Exact archive acknowledgment for a terminal run recorded from this task, else None."""
    if not isinstance(result, dict):
        return None
    job, status = result.get("job"), result.get("status")
    if job != job_id(task) or status not in ("succeeded", "failed", "canceled"):
        return None
    if result.get("owner") not in (None, owner):
        raise RecordError("Owner mismatch")
    outputs = result.get("outputs") or []
    if status == "succeeded" and (not outputs or any(
            type(o.get("size_bytes")) is not int or o["size_bytes"] <= 0 or not SHA.fullmatch(str(o.get("sha256", "")))
            for o in outputs)):
        raise RecordError("Archive checksum manifest missing")
    return {"job_id": job, "task": task, "source": "render-queue", "status": status, "run_id": result.get("id"),
            "outputs": outputs}


def cleanup(task, read_object, delete_object):
    """Remove a recorded task's staged and render objects (history keeps its own copies).

    Best effort and repeatable: names come from the stored request and manifest, missing objects are
    fine. The manifest goes last, so a half-finished cleanup still shows the render as finished."""
    names = []
    raw = read_object(staged_key(task))
    if raw is not None:
        try:
            inputs = json.loads(raw).get("inputs", [])
            names += [staged_key(task, i["name"]) for i in inputs
                      if isinstance(i, dict) and isinstance(i.get("name"), str) and INPUT_NAME.fullmatch(i["name"])]
        except (ValueError, AttributeError):
            pass
        names.append(staged_key(task))
    raw = read_object(render_key(task, "manifest.json"))
    if raw is not None:
        try:
            names += [o["key"] for o in json.loads(raw).get("outputs", [])
                      if isinstance(o, dict) and isinstance(o.get("key"), str)
                      and (m := OUT_KEY.fullmatch(o["key"])) and m.group(1) == task]
        except (ValueError, AttributeError):
            pass
    names.append(render_key(task, "started.json"))
    names.append(render_key(task, "accepted.json"))  # GPU acceptance marker (FMEA F14)
    names.append(render_key(task, "failure.json"))  # why it failed (usually absent)
    names.append(render_key(task, "ended.json"))  # D2: image ended without an image (usually absent)
    names.append(staged_key(task, "abort"))  # direct path: a stopped GPU wait (usually absent)
    names.append(staged_key(task, "stop"))  # queue path: start limit reached (usually absent)
    names += [render_key(task, "preview.jpg"), render_key(task, "progress.json")]  # step previews (may be absent)
    # Independent deletes in parallel; the manifest strictly last (see above).
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(delete_object, names))
    if raw is not None:
        delete_object(render_key(task, "manifest.json"))
        names.append(render_key(task, "manifest.json"))
    return len(names)


def record(owner, key, task, outcome, read_object, run_child, write_ack, scratch, recorded=None, delete_object=None,
           defer=None, cleanup_later=None, canceled=False):
    """The whole recorder step. Returns the history run (unchanged if it was already terminal).

    run_child(request) -> history result; write_ack(job, ack) persists durably; scratch: empty temp dir.
    recorded(job) -> True when this task's ack already exists: the run is final, its R2 objects may
    already be gone, so the stored run is returned as is (a retry after a lost queue update).
    delete_object(key): when given, the task's staged/render objects are removed after the ack.
    defer(fn): runs fn once the ack is durable (group commit); default: now.
    cleanup_later(task): when given, hands the R2 cleanup to another worker (after the ack is durable)
    instead of doing it here, so the history writer does not wait on R2 deletes.
    canceled: D1, the render queue (Supabase) holds the user's cancel for this task; it settles canceled unless
    the image was finished (the R2 marker body is the fallback evidence when the queue was not asked)."""
    if recorded is not None and recorded(job_id(task)):
        result = run_child({"action": "recover", "owner": owner, "key": key})
        if result is None:  # recorded earlier and since deleted by its owner
            raise NoHistoryRun("No history run for this action")
    else:
        committed, failure, reported = None, None, outcome
        if outcome == LOST:
            manifest = read_object(render_key(task, "manifest.json"))
            outcome = "succeeded" if manifest is not None else "interrupted"
        if outcome != "succeeded":
            # R7 / O1: a user cancel (the abort marker's body says so) settles as canceled, never failed. A finished
            # image always wins: the worker reports succeeded once its manifest is written, and LOST becomes
            # succeeded above when the manifest exists, so a late cancel never throws an image away.
            if canceled:
                outcome = "canceled"
            else:
                marker = read_object(staged_key(task, "abort"))
                if marker is not None and abort_reason(marker) == "canceled":
                    outcome = "canceled"
        if outcome == "succeeded":
            committed = materialize(task, read_object(render_key(task, "manifest.json")), read_object, scratch)
        elif outcome != "canceled":
            # The reason observed where it happened (GPU worker, submit function or reconciler). None at all means
            # nobody saw why: say exactly that, never guess "GPU stopped" (FMEA, owner standard 2026-12-12).
            failure = read_failure(read_object(render_key(task, "failure.json")))
            if failure is None and reported in (LOST, "interrupted"):
                failure = {"error": "not_confirmed"}
        result = run_child(child_request(owner, key, task, outcome, committed, failure))
        if result is None:
            raise NoHistoryRun("No history run for this action")
        ack = acknowledgment(task, owner, result)
        if ack:
            write_ack(ack["job_id"], ack)
    if (delete_object is not None or cleanup_later is not None) and acknowledgment(task, owner, result):
        def remove():
            try:
                if cleanup_later is not None:
                    cleanup_later(task)
                else:
                    cleanup(task, read_object, delete_object)
            except Exception as exc:  # leftovers cost storage only; the run is already final
                print("render cleanup deferred: " + type(exc).__name__)
        (defer or (lambda fn: fn()))(remove)
    return result
