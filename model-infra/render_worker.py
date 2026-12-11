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


# ---- P3: fast dead-worker detection ---------------------------------------------------------------
HEARTBEAT_SECONDS = 10    # the worker writes renders/<task>/alive.json this often while it holds the task
DEAD_AFTER_SECONDS = 60   # no new heartbeat for this long (after the first one) = worker lost
STALL_SECONDS = 300       # a running render with no ComfyUI activity for this long = stuck (render limit 1800 s)


class Heartbeat:
    """Worker side: a background beat for every task of one call that is not finished yet.

    put(key, bytes, content_type) writes to R2. A task leaves the beat (done(task)) BEFORE its manifest is
    written: once the manifest exists the task may be recorded and its objects cleaned up, so nothing may be
    written for it afterwards (the lock makes done() wait for a beat that is mid-write)."""

    def __init__(self, tasks, put, worker, interval=HEARTBEAT_SECONDS, clock=time.time):
        self.pending, self.put, self.worker = list(tasks), put, worker
        self.interval, self.clock, self.n = interval, clock, 0
        self.lock, self.stopped = threading.Lock(), threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.beat()
        self.thread.start()
        return self

    def beat(self):
        with self.lock:
            self.n += 1
            for task in self.pending:
                try:
                    body = json.dumps({"worker": self.worker, "n": self.n, "t": self.clock()}).encode()
                    self.put(render_key(task, "alive.json"), body, "application/json")
                except Exception as exc:  # best effort; a missed beat is tolerated (DEAD_AFTER > 5 beats)
                    print("heartbeat skipped: " + type(exc).__name__, flush=True)

    def done(self, task):
        with self.lock:
            if task in self.pending:
                self.pending.remove(task)

    def stop(self):
        self.stopped.set()
        with self.lock:
            self.pending = []

    def _run(self):
        while not self.stopped.wait(self.interval):
            self.beat()


class Liveness:
    """Submit side: decides from the heartbeat whether the GPU worker is gone. Uses only OUR clock (when the
    beat content last changed), never the worker's, so clock skew does not matter. A call that never sent a
    beat (an older worker) is never judged here: the call result and the render time limit decide."""

    def __init__(self, clock, dead_after=DEAD_AFTER_SECONDS):
        self.clock, self.dead_after = clock, dead_after
        self.last, self.changed = None, None

    def observe(self, body):
        """body: the alive.json bytes, or None when absent."""
        if body is not None and body != self.last:
            self.last, self.changed = body, self.clock()

    def lost(self):
        return self.changed is not None and self.clock() - self.changed > self.dead_after


class Watchdog:
    """Worker side: a running render whose ComfyUI sends nothing (no step, node or preview) for STALL_SECONDS
    is stuck. touch() on every ComfyUI event; stalled() is checked in the render loop."""

    def __init__(self, clock=time.monotonic, stall=STALL_SECONDS):
        self.clock, self.stall, self.at = clock, stall, clock()

    def touch(self):
        self.at = self.clock()

    def stalled(self):
        return self.clock() - self.at > self.stall
