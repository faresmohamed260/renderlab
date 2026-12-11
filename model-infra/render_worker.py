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
import threading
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


class Slots:
    """Fixed set of local ComfyUI processes; one render per slot at a time."""

    def __init__(self, count):
        if not isinstance(count, int) or not 1 <= count <= 8:
            raise ValueError("Invalid slot count")
        self._free = list(range(count))
        self._lock = threading.Condition()

    def acquire(self, timeout=60):
        deadline = time.monotonic() + timeout
        with self._lock:
            while not self._free:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError("No free render slot")
                self._lock.wait(left)
            return self._free.pop(0)

    def release(self, slot):
        with self._lock:
            self._free.append(slot)
            self._lock.notify()


# Why an image failed, as the GPU worker reports it (renders/<task>/failure.json). Codes only: the user
# sees a fixed message per code (history service), plus ComfyUI's node type for a node error.
FAILURE_CODES = ("gpu_stopped", "render_error", "timed_out", "no_output",
                 "storage_unavailable",  # the GPU could not write its result to storage (FMEA F20)
                 "not_published")  # the request never reached the GPU (FMEA F13): never "GPU stopped"


class StorageError(RuntimeError):
    """An R2 read/write failed (status or network). Classified as storage_unavailable, not as a GPU failure."""


def log_event(event, task=None, **fields):
    """Structured log line (FMEA X1): the render task ID is the trace ID across API, writer and GPU logs."""
    record = {"event": event, "task": task, "t": round(time.time(), 3), **fields}
    print(json.dumps(record, separators=(",", ":"), default=str), flush=True)
NODE_TYPE = re.compile(r"[A-Za-z0-9_ .:+-]{1,64}")


def failure_note(code, node=None):
    if code not in FAILURE_CODES:
        raise ValueError("Unknown failure code")
    note = {"error": code}
    if isinstance(node, str) and NODE_TYPE.fullmatch(node):
        note["node_type"] = node
    return note


def read_failure(body):
    """The worker's failure note, validated; None when absent or invalid."""
    try:
        note = json.loads(body) if body is not None else None
        if isinstance(note, dict) and note.get("error") in FAILURE_CODES:
            return failure_note(note["error"], note.get("node_type"))
    except (ValueError, TypeError):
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
