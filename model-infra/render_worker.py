"""P4 parallel renders, M2: GPU render worker logic (pure; no Modal import, offline-testable).

A worker executes one staged ComfyUI graph and archives its outputs to private R2. It knows nothing
about apps, owners or history: the preparation step stages a final graph plus input files
(claim-check), the dispatcher starts the call, the recorder verifies the manifest.

R2 layout (task IDs are random 32-hex, never user-chosen):
  v1/staged/<task>/request.json          staged by preparation
  v1/staged/<task>/input-<n>.<ext>       staged inputs, hashed in request.json
  v1/renders/<task>/out-<n>.<ext>        outputs written by the worker
  v1/renders/<task>/manifest.json        written LAST: its presence means every output is stored
"""
import hashlib
import json
import re
import time
from pathlib import Path

TASK_ID = re.compile(r"[0-9a-f]{32}")
POOL_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
INPUT_NAME = re.compile(r"input-[0-9]{1,2}\.(png|jpg|jpeg|webp)")
EXT_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
MAX_GRAPH_BYTES = 2 * 1024 * 1024
MAX_NODES = 2000
MAX_INPUTS = 32
MAX_INPUT_BYTES = 32 * 1024 * 1024
MAX_OUTPUTS = 16
MAX_OUTPUT_BYTES = 64 * 1024 * 1024


class BundleError(ValueError):
    pass


def staged_key(task, name="request.json"):
    return f"v1/staged/{task}/{name}"


def render_key(task, name):
    return f"v1/renders/{task}/{name}"


def check_task(task):
    if not isinstance(task, str) or not TASK_ID.fullmatch(task):
        raise BundleError("Invalid task ID")
    return task


LIMIT_RANGE = (30, 1800)  # same bounds as render_pools.render_limit_seconds; 1800 = the Modal call limit


def check_limit(limit):
    """Per-call image time limit (Modal audit R2): an int within the pool table's own bounds."""
    if type(limit) is not int or not LIMIT_RANGE[0] <= limit <= LIMIT_RANGE[1]:
        raise BundleError("Invalid render limit")
    return limit


def boot_kind(environ, snap_task, restore_state_exists):
    """Modal audit R3: how this GPU container started, from Modal's own mechanics (SDK 1.7.0), not timing:
    - MODAL_ENABLE_SNAP_RESTORE is "1" only for snapshot and restore tasks (_container_entrypoint.run_function);
      without it Modal neither took nor restored a snapshot: "fresh".
    - A restore rewrites MODAL_TASK_ID from /__modal/restore-state.json (task_lifecycle_manager.memory_restore),
      while snap_task (set in the snap=True hook) keeps the task that made the snapshot: a different value
      means "restored"; the same value means this container ran the hook itself and made the snapshot.
    - "unknown" when the evidence is missing or contradictory (never guessed)."""
    if environ.get("MODAL_ENABLE_SNAP_RESTORE") != "1":
        return "fresh"
    now = environ.get("MODAL_TASK_ID")
    if not restore_state_exists or not now or not snap_task:
        return "unknown"
    return "snapshot_created" if snap_task == now else "restored"


def parse_bundle(task, raw):
    """Validate a staged request. Returns (graph, inputs)."""
    check_task(task)
    if not isinstance(raw, (bytes, bytearray)) or len(raw) > MAX_GRAPH_BYTES:
        raise BundleError("Staged request too large")
    try:
        bundle = json.loads(raw)
    except ValueError:
        raise BundleError("Staged request is not JSON") from None
    if not isinstance(bundle, dict) or set(bundle) != {"version", "task", "graph", "inputs"} or bundle["version"] != 1:
        raise BundleError("Unsupported staged request")
    if bundle["task"] != task:
        raise BundleError("Staged request belongs to another task")
    graph, inputs = bundle["graph"], bundle["inputs"]
    if not isinstance(graph, dict) or not 1 <= len(graph) <= MAX_NODES:
        raise BundleError("Invalid graph")
    for node_id, node in graph.items():
        if not isinstance(node_id, str) or not isinstance(node, dict) or not isinstance(node.get("class_type"), str) \
                or not isinstance(node.get("inputs", {}), dict):
            raise BundleError("Invalid graph node")
    if not isinstance(inputs, list) or len(inputs) > MAX_INPUTS:
        raise BundleError("Invalid inputs")
    seen = set()
    for item in inputs:
        if not isinstance(item, dict) or set(item) != {"name", "sha256", "size"}:
            raise BundleError("Invalid input entry")
        name, digest, size = item["name"], item["sha256"], item["size"]
        if not isinstance(name, str) or not INPUT_NAME.fullmatch(name) or name in seen:
            raise BundleError("Invalid input name")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise BundleError("Invalid input hash")
        if not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= MAX_INPUT_BYTES:
            raise BundleError("Invalid input size")
        seen.add(name)
    return graph, inputs


def isolate_outputs(graph, task):
    """Give every saving node this task's own file prefix.

    ComfyUI skips nodes whose inputs are unchanged since the last prompt and reports the OLD files,
    which the worker has already wiped. A per-task prefix makes every output node run and save
    fresh files; unchanged upstream work (e.g. loaded models) is still reused, which is correct."""
    check_task(task)
    count = 0
    for node in graph.values():
        if isinstance(node.get("inputs"), dict) and "filename_prefix" in node["inputs"]:
            node["inputs"]["filename_prefix"] = "r-" + task
            count += 1
    if not count:
        raise BundleError("Graph has no saving node")
    return graph


def check_input(item, data):
    if len(data) != item["size"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
        raise BundleError("Staged input does not match its hash")
    return data


def start_decision(status, body, worker):
    """Read of v1/renders/<task>/started.json before a render begins.

    Modal moves an input to a new container when its container is stopped mid-render, even with
    retries=0 (measured 2026-12-10). Owner rule O3: a render that already started is never started
    again automatically, so a start record from another worker means: report interrupted."""
    if status == 404:
        return "fresh"
    if status != 200:
        raise RuntimeError(f"Start record unavailable ({status})")
    try:
        record = json.loads(body)
    except ValueError:
        return "restarted"
    return "fresh" if isinstance(record, dict) and record.get("worker") == worker else "restarted"


def output_files(history_entry, output_dir):
    """(node_id, path) for each file ComfyUI reports, confined to output_dir, in a stable order.

    The node ID is kept because the history writer only archives outputs of the app's declared
    output nodes (never a preview), exactly as on the single-GPU path."""
    root = Path(output_dir).resolve()
    found = []
    for node_id in sorted((history_entry or {}).get("outputs", {}), key=str):
        for image in history_entry["outputs"][node_id].get("images", []):
            if image.get("type") != "output":
                continue
            path = (root / image.get("subfolder", "") / image["filename"]).resolve()
            if root not in path.parents:
                raise BundleError("Output outside the scratch directory")
            found.append((str(node_id), path))
    if len(found) > MAX_OUTPUTS:
        raise BundleError("Too many outputs")
    return found


def manifest(task, pool, outputs, *, started, completed, worker):
    """outputs: list of (key, content_type, bytes, node_id, comfy_filename).

    The recorder re-checks every hash against R2 before anything reaches history."""
    return {"version": 1, "task": check_task(task), "pool": pool, "status": "succeeded", "worker": worker,
            "started": started, "completed": completed,
            "outputs": [{"key": key, "contentType": ctype, "size": len(data),
                         "sha256": hashlib.sha256(data).hexdigest(), "node": node, "name": name}
                        for key, ctype, data, node, name in outputs]}


def output_name(index, path):
    ext = Path(path).suffix.lower().lstrip(".")
    if ext not in EXT_TYPES:
        raise BundleError("Unsupported output type")
    return f"out-{index:02d}.{ext}", EXT_TYPES[ext]


def comfy_state(exit_code, port_error):
    """Single-path design, owner decision 2: can this container's ComfyUI still render? Only definite evidence
    retires a container: its process has exited, or its port refuses connections (nothing listens). A slow or
    odd answer is NOT proof (a busy ComfyUI may answer late; the pool's render limit bounds a hung render)."""
    if exit_code is not None:
        return "exited"
    if isinstance(port_error, ConnectionRefusedError):
        return "closed"
    return "ok"


# Why a render failed (FMEA, docs/architecture/RENDER-FMEA.md). Codes only: the user sees a fixed message per
# code, plus ComfyUI's node type for a node error or the step name for an unexplained error on our side. Each
# code is set only where its cause is observed (a native signal), never guessed; "not_confirmed" says so.
# The same table is in workflow-registry/server/failures.ts (test_fault_injection checks they match).
FAILURE_MESSAGES = {
    # GPU and render (the GPU worker, ComfyUI or Modal reported it)
    "gpu_stopped": "The GPU stopped unexpectedly. Try again.",
    "renderer_stopped": "The image renderer stopped unexpectedly. Try again.",
    "gpu_unavailable": "No GPU could be started in time. Try again in a minute.",
    "gpu_paused": "This model's GPU keeps failing to start, so new renders are paused for up to 10 minutes. Nothing was rendered. Try again later.",
    "gpu_out_of_memory": "The GPU ran out of memory for these settings. Try a smaller size.",
    "render_error": "The render failed. Try again or change the settings.",
    "timed_out": "The render took too long and was stopped. Try again.",
    "no_output": "The render finished without an image. Try again.",
    "not_published": "Your request didn't reach the GPU. Try again.",
    # The request itself (the shared validator rejected it before anything was saved)
    "invalid_request": "These settings aren't allowed. Check them and try again.",
    # Our services (the failing connection or service answered with this)
    "storage_unavailable": "Storage isn't responding, so the image couldn't be saved. Try again.",
    "database_unavailable": "Our database isn't responding. Try again in a minute.",
    "server_unavailable": "The render server is not running. Try again in a minute.",
    "server_restarted": "The server restarted during your render. Try again.",
    # Prompt writing (the prompt server or Gemini answered with this)
    "prompt_busy": "The prompt writer is busy. Try again in a minute.",
    "prompt_unavailable": "The prompt writer isn't responding. Try again in a minute.",
    "prompt_rejected": "The prompt writer couldn't write a prompt for this request. Change it and try again.",
    "prompt_setup": "The prompt writer has a setup problem on our side. Try again later.",
    "prompt_timeout": "The prompt writer took too long. Try again.",
    "prompt_failed": "Writing the prompt failed. Try again.",
    # Known step, unknown cause (said as such)
    "internal_error": "Something went wrong on our side. Try again.",
    "not_confirmed": "We couldn't confirm this render. Try again.",
    # Earlier codes, still readable in stored runs
    "not_started": "Could not start. Try again.",
    "not_finished": "Could not finish. Try again.",
    "delete_not_confirmed": "We couldn't confirm the deletion. Try again.",
    "failed": "The render failed. Try again.",
}
FAILURE_CODES = tuple(FAILURE_MESSAGES)
# The step a failure happened at (internal_error says which step; the cause itself is unknown).
STAGES = {"starting": "starting your render", "prompt": "writing the prompt", "saving": "saving your request",
          "gpu": "starting the GPU", "rendering": "rendering", "recording": "saving the image"}


class GpuPaused(Exception):
    """FMEA X6: the model's GPU pool is paused after repeated failed starts (crash-loop breaker). Raised before
    anything is reserved: the job fails at once with gpu_paused, no GPU is started."""


class RequestRejected(ValueError):
    """FMEA F0: the shared validator (creative_routing.resolve) rejected the request before anything was
    reserved or started. Definite: nothing exists for this action, so it is never checked or re-run."""


SAFE_DETAIL = re.compile(r"[A-Za-z0-9 ×,.:'()/_+-]{1,160}")


def rejection_detail(exc):
    """The validator's own message (fixed strings and checked-in field labels) when it is plain text, else
    None. Never echoes request content."""
    text = str(exc).strip()
    return text if SAFE_DETAIL.fullmatch(text) else None


class StorageError(RuntimeError):
    """An R2 read/write failed (status or network). Classified as storage_unavailable, not as a GPU failure."""


class StepError(RuntimeError):
    """A failure whose cause was observed where it happened: carries its code (and stage) to the job."""

    def __init__(self, code, stage=None, detail=""):
        if code not in FAILURE_MESSAGES or (stage is not None and stage not in STAGES):
            raise ValueError("Unknown failure code or stage")
        super().__init__(detail or code)
        self.code, self.stage = code, stage


def classify(exc, stage):
    """Failure note for an exception raised at `stage`, from what the exception itself shows. Anything we
    cannot attribute stays internal_error at that stage (the step is known, the cause is not)."""
    code = getattr(exc, "code", None)
    if isinstance(exc, StepError) or (isinstance(code, str) and code in FAILURE_MESSAGES and code != "failed"):
        return failure_note(code, stage=getattr(exc, "stage", None) or stage)
    if isinstance(exc, StorageError):
        return failure_note("storage_unavailable")
    module = type(exc).__module__ or ""
    if module.startswith("psycopg") and type(exc).__name__ in ("OperationalError", "InterfaceError"):
        return failure_note("database_unavailable")
    return failure_note("internal_error", stage=stage)


def log_event(event, task=None, **fields):
    """Structured log line (FMEA X1): the render task ID is the trace ID across API, writer and GPU logs."""
    record = {"event": event, "task": task, "t": round(time.time(), 3), **fields}
    print(json.dumps(record, separators=(",", ":"), default=str), flush=True)
NODE_TYPE = re.compile(r"[A-Za-z0-9_ .:+-]{1,64}")


def failure_note(code, node=None, stage=None):
    if code not in FAILURE_CODES:
        raise ValueError("Unknown failure code")
    note = {"error": code}
    if isinstance(node, str) and NODE_TYPE.fullmatch(node):
        note["node_type"] = node
    if code == "internal_error" and stage in STAGES:
        note["stage"] = stage
    return note


def read_failure(body):
    """A failure note, validated; None when absent or invalid."""
    try:
        note = json.loads(body) if body is not None else None
        if isinstance(note, dict) and note.get("error") in FAILURE_CODES:
            return failure_note(note["error"], note.get("node_type"), note.get("stage"))
    except (ValueError, TypeError):
        pass
    return None


# R7 / O1 (owner 2026-12-13): a user cancel is the same abort marker every other stop uses (the ONE stop signal),
# with this body. A system stop (start limit, unpublished request, closed task) writes "{}". The recorder reads
# the body: a user cancel settles as canceled (never failed), unless the image was already finished.
CANCEL_BODY = b'{"reason":"canceled"}'


def abort_reason(body):
    """What an abort marker means: "canceled" (the user) or "stopped" (the system). Anything unreadable is a
    system stop: only the exact user body counts as a cancel."""
    try:
        return "canceled" if json.loads(body) == {"reason": "canceled"} else "stopped"
    except (ValueError, TypeError):
        return "stopped"


def comfy_interrupted(entry):
    """ComfyUI stopped this prompt because it was interrupted (execution.py: execution_interrupted), not an error."""
    try:
        return any(kind == "execution_interrupted" for kind, _ in (entry or {}).get("status", {}).get("messages", []))
    except (TypeError, ValueError):
        return False


def comfy_failure(entry):
    """ComfyUI's own report of a failed prompt (/history status messages, ComfyUI execution.py
    handle_execution_error at the pinned revision): (code, node type)."""
    try:
        for kind, data in (entry or {}).get("status", {}).get("messages", []):
            if kind == "execution_error" and isinstance(data, dict):
                if "OutOfMemory" in str(data.get("exception_type", "")):
                    return "gpu_out_of_memory", None
                return "render_error", data.get("node_type")
    except (TypeError, ValueError):
        pass
    return "render_error", None


def prompt_node_error(body):
    """POST /prompt refused the graph (HTTP 400 with node_errors): the first failing node's type."""
    try:
        errors = json.loads(body).get("node_errors") or {}
        for value in errors.values():
            node = value.get("class_type") if isinstance(value, dict) else None
            if isinstance(node, str) and NODE_TYPE.fullmatch(node):
                return node
    except (ValueError, TypeError, AttributeError):
        pass
    return None


def comfy_error_node(entry):
    """ComfyUI's own report of a failed prompt (/history status messages): the failing node's type."""
    try:
        for kind, data in (entry or {}).get("status", {}).get("messages", []):
            if kind == "execution_error" and isinstance(data, dict):
                return data.get("node_type")
    except (TypeError, ValueError):
        pass
    return None
