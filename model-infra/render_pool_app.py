"""P4 parallel renders, M2: GPU render pools (Modal app `renderlab-render`). NOT wired to users yet.

One class, parameterized by pool (model) and slots (renders per GPU). The dispatcher picks the GPU
type, keep-warm time and concurrency per pool from the queue settings at call time:

    Render = modal.Cls.from_name("renderlab-render", "Render", environment_name="main")
    call = (Render.with_options(gpu=pool["gpu"], scaledown_window=pool["keep_warm_seconds"])
                  .with_concurrency(max_inputs=pool["renders_per_gpu"])
                  (pool=pool["id"], slots=pool["renders_per_gpu"]).render.spawn(task_id))

Workers hold no shared state: models read-only, scratch local to the container, inputs and outputs
in private R2 with the dedicated render key (owner decision O2). No database, no other Modal
functions (restrict_modal_access), never retried by Modal (retries=0): a lost container is a
failed call, and the queue marks the task interrupted. Design: docs/architecture/P4-PARALLEL-RENDERS.md
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

import modal

root = Path(__file__).resolve().parent
if modal.is_local():
    from modal_app import image as inference_image, models, COMFY
else:
    inference_image = modal.Image.debian_slim(python_version="3.12")
    models = modal.Volume.from_name("renderlab-models", environment_name="main")
    COMFY = "/opt/ComfyUI"

app = modal.App("renderlab-render")
# certifi already comes with the inference image (huggingface_hub); local files must be added last.
image = (inference_image
         .add_local_file(root / "render_worker.py", "/root/render_worker.py")
         .add_local_file(root / "r2_signing.py", "/root/r2_signing.py")
         .add_local_file(root / "render_warmup.py", "/root/render_warmup.py")
         # Scripts that import this module (qualification, dispatcher) need it inside the container too.
         .add_local_file(root / "render_pool_app.py", "/root/render_pool_app.py"))
render_secret = modal.Secret.from_name("renderlab-r2-render", environment_name="main", required_keys=[
    "R2_ACCOUNT_ID", "R2_BUCKET_NAME", "R2_RENDER_ACCESS_KEY_ID", "R2_RENDER_SECRET_ACCESS_KEY"])
BASE_PORT = 8188
RENDER_TIMEOUT = 1800
DIRECT_WAIT = 300  # direct path: how long a started GPU waits for its request (prompt + record)


class StepPreviews:
    """Streams one render's step previews (ComfyUI websocket) to private R2: the latest frame as
    renders/<task>/preview.jpg, then renders/<task>/progress.json {step, total}. Best effort: a preview
    problem never affects the render. Uploads at most every `interval` seconds (latest frame wins)."""

    def __init__(self, port, task, put, interval=0.4, watchdog=None):
        import threading
        import uuid
        self.port, self.task, self.put, self.interval, self.watchdog = port, task, put, interval, watchdog
        self.client = uuid.uuid4().hex
        self.lock, self.ready, self.stopped = threading.Lock(), threading.Event(), threading.Event()
        self.step, self.total, self.frame, self.changed = 0, 0, None, False
        self.uploaded = 0
        self.threads = [threading.Thread(target=self._listen, daemon=True),
                        threading.Thread(target=self._upload, daemon=True)]

    def start(self):
        for t in self.threads:
            t.start()
        return self.ready.wait(5)  # connected before the prompt is submitted, so no step is missed

    def stop(self):
        if self.stopped.is_set():
            return
        self.stopped.set()
        for t in self.threads:
            if t.is_alive():
                t.join(5)
        print(json.dumps({"render_step_previews": self.uploaded}), flush=True)

    def _listen(self):
        import asyncio
        try:
            asyncio.run(self._receive())
        except Exception as exc:
            print("step previews off: " + type(exc).__name__, flush=True)

    async def _receive(self):
        import asyncio
        import aiohttp
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(f"http://127.0.0.1:{self.port}/ws?clientId={self.client}") as ws:
                self.ready.set()
                while not self.stopped.is_set():
                    try:
                        msg = await ws.receive(timeout=0.5)
                    except asyncio.TimeoutError:
                        continue
                    if self.watchdog is not None and msg.type in (aiohttp.WSMsgType.TEXT, aiohttp.WSMsgType.BINARY):
                        self.watchdog.touch()  # P3: any ComfyUI event shows the render is moving
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        data = json.loads(msg.data)
                        if data.get("type") == "progress":
                            d = data.get("data") or {}
                            if type(d.get("value")) is int and type(d.get("max")) is int and 0 < d["value"] <= d["max"]:
                                with self.lock:
                                    self.step, self.total = d["value"], d["max"]
                    elif msg.type == aiohttp.WSMsgType.BINARY:
                        b = msg.data
                        # ComfyUI binary event 1 = preview image; format 1 = JPEG (latent2rgb previews).
                        if len(b) > 8 and int.from_bytes(b[:4], "big") == 1 and int.from_bytes(b[4:8], "big") == 1:
                            with self.lock:
                                self.frame, self.changed = bytes(b[8:]), True
                    elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                        break

    def _upload(self):
        from render_worker import render_key
        last = 0.0
        while not self.stopped.is_set():
            time.sleep(0.1)
            with self.lock:
                if not self.changed or self.frame is None or not self.total or time.monotonic() - last < self.interval:
                    continue
                frame, step, total, self.changed = self.frame, self.step, self.total, False
            try:
                self.put(render_key(self.task, "preview.jpg"), frame, "image/jpeg")
                self.put(render_key(self.task, "progress.json"),
                         json.dumps({"step": step, "total": total}).encode(), "application/json")
                self.uploaded += 1
            except Exception as exc:
                print("step preview upload skipped: " + type(exc).__name__, flush=True)
            last = time.monotonic()


def _wait_http(url, proc, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("ComfyUI exited during start")
        try:
            with urlopen(url, timeout=5) as r:
                if r.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.5)
    raise TimeoutError("ComfyUI did not start")


@app.cls(image=image, gpu="A10G", cpu=4, memory=32768, volumes={"/models": models.read_only()},
         secrets=[render_secret], min_containers=0, max_containers=4, scaledown_window=300,
         timeout=RENDER_TIMEOUT + 300, retries=0, restrict_modal_access=True,
         # Fast GPU start: Modal snapshots each container after ComfyUI has booted (start_comfy) and
         # restores later containers from it instead of booting again.
         enable_memory_snapshot=True, experimental_options={"enable_gpu_snapshot": True})
@modal.concurrent(max_inputs=1)
class Render:
    pool: str = modal.parameter()
    slots: int = modal.parameter(default=1)

    @modal.enter(snap=True)
    def start_comfy(self):
        """Captured in the snapshot: ComfyUI servers only. No secrets, no identity, nothing per container."""
        from render_worker import POOL_ID
        if not POOL_ID.fullmatch(self.pool):
            raise ValueError("Invalid pool")
        t0 = time.monotonic()
        self.scratch = Path("/tmp/renderlab-render")
        shutil.rmtree(self.scratch, ignore_errors=True)
        self._dirs()
        self.procs = []
        for slot in range(self.slots):
            d = self.scratch / str(slot)
            self.procs.append(subprocess.Popen(
                [sys.executable, COMFY + "/main.py", "--listen", "127.0.0.1", "--port", str(BASE_PORT + 2 * slot),
                 "--input-directory", str(d / "input"), "--output-directory", str(d / "output"),
                 "--user-directory", str(d / "user"), "--disable-auto-launch",
                 # Step previews for the user (blur to sharp): ComfyUI's built-in latent-to-RGB preview,
                 # no extra model. FIBO 2.0 uses the Flux2 latent format, which has RGB factors.
                 "--preview-method", "latent2rgb"], cwd=COMFY))
        for slot, proc in enumerate(self.procs):
            _wait_http(f"http://127.0.0.1:{BASE_PORT + 2 * slot}/system_stats", proc, 300)
        t1 = time.monotonic()
        warmed = self._warm_models()
        print(json.dumps({"render_boot_seconds": round(t1 - t0, 2), "warmup_seconds": round(time.monotonic() - t1, 2),
                          "warmed": warmed, "pool": self.pool}), flush=True)

    def _warm_models(self):
        """P4 fix 2: load the pool's model on the GPU before the snapshot (render_warmup.py)."""
        from render_warmup import warmup_graph
        graph = warmup_graph(self.pool)
        if graph is None:
            return False
        ok = True
        for slot in range(self.slots):
            port = BASE_PORT + 2 * slot
            try:
                req = Request(f"http://127.0.0.1:{port}/prompt", data=json.dumps({"prompt": graph}).encode(),
                              headers={"Content-Type": "application/json"})
                with urlopen(req, timeout=30) as r:
                    prompt_id = json.load(r)["prompt_id"]
                deadline = time.monotonic() + 300
                done = False
                while time.monotonic() < deadline and not done:
                    with urlopen(f"http://127.0.0.1:{port}/history/{prompt_id}", timeout=15) as r:
                        state = (json.load(r).get(prompt_id) or {}).get("status", {})
                    done = bool(state.get("completed") or state.get("status_str") == "error")
                    time.sleep(0.25)
                ok = ok and bool(state.get("completed"))
            except Exception as exc:
                print("render warm-up skipped: " + type(exc).__name__, flush=True)
                ok = False
            finally:
                out = self.scratch / str(slot) / "output"
                shutil.rmtree(out, ignore_errors=True)
                out.mkdir(parents=True, exist_ok=True)
        return ok

    def _dirs(self):
        for slot in range(self.slots):
            for sub in ("input", "output", "user"):
                (self.scratch / str(slot) / sub).mkdir(parents=True, exist_ok=True)

    @modal.enter(snap=False)
    def attach(self):
        """After every boot or restore: per-container secrets and identity, never taken from a snapshot."""
        import uuid
        from r2_signing import Signer
        from render_worker import Slots
        t0 = time.monotonic()
        self._dirs()
        for slot, proc in enumerate(self.procs):
            _wait_http(f"http://127.0.0.1:{BASE_PORT + 2 * slot}/system_stats", proc, 60)
        self.free = Slots(self.slots)
        e = os.environ
        self.r2 = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_RENDER_ACCESS_KEY_ID"],
                         e["R2_RENDER_SECRET_ACCESS_KEY"])
        # O3 relies on a distinct worker per container. Restored containers share one snapshot, so the
        # identity is made fresh here (os.urandom after restore), not only from the environment.
        self.worker = e.get("MODAL_TASK_ID", "local") + "." + uuid.uuid4().hex[:12]
        print(json.dumps({"render_attach_seconds": round(time.monotonic() - t0, 2), "pool": self.pool,
                          "slots": self.slots}), flush=True)
        print(f"Render pool {self.pool}: {self.slots} slot(s) ready", flush=True)

    @modal.exit()
    def shutdown(self):
        for proc in getattr(self, "procs", []):
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        shutil.rmtree(getattr(self, "scratch", "/nonexistent"), ignore_errors=True)

    def _get(self, key):
        status, body, _ = self.r2.request("GET", key, timeout=60)
        return status, body

    def _put(self, key, data, ctype):
        status, _, _ = self.r2.request("PUT", key, data, ctype, timeout=120)
        if status != 200:
            raise RuntimeError(f"Archive write failed ({status})")

    @modal.method()
    def warm(self) -> dict:
        """P4 fix 1: no-op called while the prompt is still being written, so the GPU is already up when
        the render arrives. Touches nothing (no R2, no task)."""
        return {"pool": self.pool, "ready": True}

    def _published(self, task, t0):
        """Wait for the writer to publish this task's request (after the run is durably recorded). False on an
        abort marker or after DIRECT_WAIT: then nothing is rendered."""
        from render_worker import staged_key
        while time.monotonic() - t0 < DIRECT_WAIT:
            if self.r2.request("HEAD", staged_key(task, "abort"), timeout=30)[0] == 200:
                return False
            if self.r2.request("HEAD", staged_key(task), timeout=30)[0] == 200:
                print(json.dumps({"render_direct_wait_seconds": round(time.monotonic() - t0, 2), "pool": self.pool}),
                      flush=True)
                return True
            time.sleep(0.25)
        return False

    @modal.method()
    def direct(self, task: str) -> dict:
        """Direct path: started before the prompt is written, so the GPU boots while it is written. Renders
        only once the request is published (the writer does that after the run is durably recorded); stops
        unused on an abort marker or after DIRECT_WAIT. Nothing is started for an unpublished request."""
        from render_worker import check_task, Heartbeat
        check_task(task)
        beat = Heartbeat([task], self._put, self.worker).start()  # P3: the submit side sees this GPU is alive
        try:
            if self._published(task, time.monotonic()):
                return self._render(task, beat)
            return {"version": 1, "task": task, "pool": self.pool, "status": "not_started", "worker": self.worker}
        finally:
            beat.stop()

    @modal.method()
    def direct_batch(self, tasks: list) -> list:
        """Owner direction 2026-12-11: a batch renders on ONE GPU, one image after another. Each image's
        manifest is written to R2 as soon as it is done (the submit function delivers it from there), with
        step previews while it renders. Same publish/abort rules as direct()."""
        from render_worker import check_task, Heartbeat
        if not isinstance(tasks, list) or not 1 <= len(tasks) <= 4 or len(set(tasks)) != len(tasks):
            raise ValueError("Invalid batch")
        for task in tasks:
            check_task(task)
        t0, results = time.monotonic(), []
        beat = Heartbeat(tasks, self._put, self.worker).start()  # P3: one beat per waiting/rendering image
        try:
            self._batch(tasks, t0, results, beat)
        finally:
            beat.stop()
        return results

    def _batch(self, tasks, t0, results, beat):
        for task in tasks:
            if self._published(task, t0):
                try:
                    results.append(self._render(task, beat))
                except Exception as exc:  # one image failing must not stop the rest of the batch
                    print("batch image failed: " + type(exc).__name__, flush=True)
                    results.append({"version": 1, "task": task, "pool": self.pool, "status": "failed",
                                    "worker": self.worker, "error": "render_error"})
            else:
                results.append({"version": 1, "task": task, "pool": self.pool, "status": "not_started",
                                "worker": self.worker})
            beat.done(task)

    @modal.method()
    def render(self, task: str) -> dict:
        return self._render(task)

    def _render(self, task: str, beat=None) -> dict:
        from render_worker import (Watchdog, check_task, parse_bundle, check_input, isolate_outputs, start_decision, output_files, output_name,
                                   manifest, staged_key, render_key, BundleError, MAX_OUTPUT_BYTES)
        check_task(task)
        # Idempotent: a stored manifest means this task already finished; never render it twice.
        status, body = self._get(render_key(task, "manifest.json"))
        if status == 200:
            return json.loads(body)
        status, raw = self._get(staged_key(task))
        if status != 200:
            raise BundleError("Staged request missing")
        graph, inputs = parse_bundle(task, raw)
        graph = isolate_outputs(graph, task)
        slot = self.free.acquire(timeout=RENDER_TIMEOUT)
        work = self.scratch / str(slot)
        port = BASE_PORT + 2 * slot
        try:
            for sub in ("input", "output"):
                shutil.rmtree(work / sub, ignore_errors=True)
                (work / sub).mkdir()
            for item in inputs:
                s, data = self._get(staged_key(task, item["name"]))
                if s != 200:
                    raise BundleError("Staged input missing")
                (work / "input" / item["name"]).write_bytes(check_input(item, data))
            # O3: record the start before any GPU work; a moved input must not render again.
            status, body = self._get(render_key(task, "started.json"))
            if start_decision(status, body, self.worker) == "restarted":
                return {"version": 1, "task": task, "pool": self.pool, "status": "interrupted",
                        "worker": self.worker, "error": "moved_after_interruption"}
            started = time.time()
            self._put(render_key(task, "started.json"),
                      json.dumps({"worker": self.worker, "started": started}).encode(), "application/json")
            watchdog = Watchdog()
            previews = StepPreviews(port, task, self._put, watchdog=watchdog)
            previews.start()
            req = Request(f"http://127.0.0.1:{port}/prompt",
                          data=json.dumps({"prompt": graph, "client_id": previews.client}).encode(),
                          headers={"Content-Type": "application/json"})
            with urlopen(req, timeout=30) as r:
                prompt_id = json.load(r)["prompt_id"]
            deadline = time.monotonic() + RENDER_TIMEOUT
            entry = None
            while time.monotonic() < deadline:
                with urlopen(f"http://127.0.0.1:{port}/history/{prompt_id}", timeout=15) as r:
                    entry = json.load(r).get(prompt_id)
                state = (entry or {}).get("status", {})
                if state.get("completed") or state.get("status_str") == "error":
                    break
                if watchdog.stalled():  # P3: stuck render: stop it now, not at the 30-minute limit
                    try:
                        urlopen(Request(f"http://127.0.0.1:{port}/interrupt", data=b"{}", method="POST",
                                        headers={"Content-Type": "application/json"}), timeout=15).close()
                    except Exception:
                        pass
                    print(json.dumps({"render_stalled": {"task": task, "pool": self.pool}}), flush=True)
                    return {"version": 1, "task": task, "pool": self.pool, "status": "failed", "worker": self.worker,
                            "error": "render_stalled"}
                time.sleep(0.25)
            else:
                raise TimeoutError("Render exceeded its time limit")
            # Last preview upload done before the manifest: once the manifest exists the image may be
            # recorded and its render objects cleaned up, so nothing may be written after it.
            previews.stop()
            if not entry.get("status", {}).get("completed"):
                return {"version": 1, "task": task, "pool": self.pool, "status": "failed", "worker": self.worker,
                        "error": "render_failed"}
            outputs = []
            for index, (node, path) in enumerate(output_files(entry, work / "output")):
                data = path.read_bytes()
                if len(data) > MAX_OUTPUT_BYTES:
                    raise BundleError("Output too large")
                name, ctype = output_name(index, path)
                key = render_key(task, name)
                self._put(key, data, ctype)
                outputs.append((key, ctype, data, node, path.name))
            if not outputs:
                return {"version": 1, "task": task, "pool": self.pool, "status": "failed", "worker": self.worker,
                        "error": "no_outputs"}
            result = manifest(task, self.pool, outputs, started=started, completed=time.time(), worker=self.worker)
            if beat is not None:
                beat.done(task)  # no heartbeat may be written once the manifest exists (cleanup follows)
            self._put(render_key(task, "manifest.json"), json.dumps(result).encode(), "application/json")
            return result
        finally:
            if beat is not None:
                beat.done(task)
            if "previews" in locals():
                previews.stop()
            for sub in ("input", "output"):
                shutil.rmtree(work / sub, ignore_errors=True)
                (work / sub).mkdir(exist_ok=True)
            self.free.release(slot)
