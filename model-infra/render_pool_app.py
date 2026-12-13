"""GPU render pools (Modal app `renderlab-render`). Single-path design: docs/architecture/SINGLE-PATH-RENDER-DESIGN.md.

One class, parameterized by pool (model). ONE render per container (owner decision 2026-12-12): one ComfyUI,
one input at a time; Modal holds further inputs of the pool in its own queue and starts up to the pool's
`max_gpus` containers. The writer's submit function sets the GPU type, keep-warm time and limit per pool:

    Render = modal.Cls.from_name("renderlab-render", "Render", environment_name="main")
    call = history_app._pool_worker(Render, pool).direct_batch.spawn(tasks, limit=...)

Workers hold no shared state: models read-only, scratch local to the container, inputs and outputs
in private R2 with the dedicated render key (owner decision O2). No database, no other Modal
functions (restrict_modal_access), never retried by Modal (retries=0): a re-run after a crash is refused
by the create-only started.json claim. A ComfyUI that stops retires its container (stop_fetching_inputs).

Cancel (R7 / O1, owner 2026-12-13; docs/architecture/RENDER-CANCELLATION-STUDY.md): a user cancel is the task's
abort marker with CANCEL_BODY. The worker checks it before the request, before ComfyUI starts the image and every
CANCEL_CHECK_SECONDS while it renders; then it stops that one ComfyUI job natively (targeted job cancel), so the
rest of a batch carries on and the warm container is reused. If ComfyUI does not confirm the stop, the ComfyUI
process is killed (GPU work ends at once), the container is retired, and a fresh ComfyUI serves the rest of the
call. The module-level interrupt hook (comfy_module_interrupt.py) lets models that are not built on ComfyUI's own
layers (Kandinsky ImageSR) stop mid-image too.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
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
         # R7 / O1: ComfyUI loads every .py in custom_nodes at start; this one only registers the interrupt hook.
         .add_local_file(root / "comfy_module_interrupt.py", f"{COMFY}/custom_nodes/renderlab_module_interrupt.py")
         # Scripts that import this module (qualification, writer) need it inside the container too.
         .add_local_file(root / "render_pool_app.py", "/root/render_pool_app.py"))
render_secret = modal.Secret.from_name("renderlab-r2-render", environment_name="main", required_keys=[
    "R2_ACCOUNT_ID", "R2_BUCKET_NAME", "R2_RENDER_ACCESS_KEY_ID", "R2_RENDER_SECRET_ACCESS_KEY"])
BASE_PORT = 8188
RENDER_TIMEOUT = 1800  # Modal hard limit for one call (a batch renders up to 4 images in turn)
RENDER_LIMIT = 60  # default per-image limit; each pool sets its own (render_pools.render_limit_seconds)
RESTORE_STATE = "/__modal/restore-state.json"  # written by Modal's worker for snapshot/restore tasks (SDK config)
DIRECT_WAIT = 300  # direct path: how long a started GPU waits for its request (prompt + record)
# R7 / O1. How often a rendering worker looks for a cancel: at most 3,600 R2 reads per GPU-hour (R2 free tier:
# 10 M reads a month); the user waits this long + ComfyUI's own stop for the GPU work to end.
CANCEL_CHECK_SECONDS = 1.0
# How long ComfyUI gets to confirm a stop before its process is killed. Basis: the live render-limit interrupt
# (G2b, 2026-12-12) took ComfyUI from /interrupt to a recorded job in 2 s (n=1); 5x that. Every stop logs its
# own seconds (render_stopped), so P7 re-derives this from measurements.
STOP_CONFIRM_SECONDS = 10


class StepPreviews:
    """Streams one render's step previews (ComfyUI websocket) to private R2: the latest frame as
    renders/<task>/preview.jpg, then renders/<task>/progress.json {step, total}. Best effort: a preview
    problem never affects the render. Uploads at most every `interval` seconds (latest frame wins)."""

    def __init__(self, port, task, put, interval=0.4):
        import threading
        import uuid
        self.port, self.task, self.put, self.interval = port, task, put, interval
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
@modal.concurrent(max_inputs=1)  # one render per container (owner decision 2026-12-12; M13 removed)
class Render:
    pool: str = modal.parameter()
    # Modal audit M2/R2 (2026-12-12): the per-image time limit is NOT a parameter. Every parameter value is its own
    # container pool with its own memory snapshots (Modal docs, /guide/scale), so a limit change forced a fresh
    # boot (G1/G3: 47-57 s). It does not change what the container boots, so it travels with each call instead.

    @modal.enter(snap=True)
    def start_comfy(self):
        """Captured in the snapshot: ComfyUI servers only. No secrets, no identity, nothing per container."""
        from render_worker import POOL_ID
        if not POOL_ID.fullmatch(self.pool):
            raise ValueError("Invalid pool")
        # R3: which task ran this hook. A container restored from the snapshot keeps this value in memory, while
        # Modal rewrites MODAL_TASK_ID for the new container (SDK 1.7.0 task_lifecycle_manager.memory_restore).
        self.snap_task = os.environ.get("MODAL_TASK_ID")
        t0 = time.monotonic()
        self.scratch = Path("/tmp/renderlab-render")
        shutil.rmtree(self.scratch, ignore_errors=True)
        self._dirs()
        self._launch_comfy()
        t1 = time.monotonic()
        warmed = self._warm_models()
        print(json.dumps({"render_boot_seconds": round(t1 - t0, 2), "warmup_seconds": round(time.monotonic() - t1, 2),
                          "warmed": warmed, "pool": self.pool}), flush=True)

    def _launch_comfy(self):
        """Start this container's ComfyUI and wait until it answers (at boot, and after a stop fallback)."""
        self.proc = subprocess.Popen(
            [sys.executable, COMFY + "/main.py", "--listen", "127.0.0.1", "--port", str(BASE_PORT),
             "--input-directory", str(self.scratch / "input"), "--output-directory", str(self.scratch / "output"),
             "--user-directory", str(self.scratch / "user"), "--disable-auto-launch",
             # Step previews for the user (blur to sharp): ComfyUI's built-in latent-to-RGB preview,
             # no extra model. FIBO 2.0 uses the Flux2 latent format, which has RGB factors.
             "--preview-method", "latent2rgb"], cwd=COMFY)
        _wait_http(f"http://127.0.0.1:{BASE_PORT}/system_stats", self.proc, 300)

    def _warm_models(self):
        """P4 fix 2: load the pool's model on the GPU before the snapshot (render_warmup.py)."""
        from render_warmup import warmup_graph
        graph = warmup_graph(self.pool)
        if graph is None:
            return False
        try:
            req = Request(f"http://127.0.0.1:{BASE_PORT}/prompt", data=json.dumps({"prompt": graph}).encode(),
                          headers={"Content-Type": "application/json"})
            with urlopen(req, timeout=30) as r:
                prompt_id = json.load(r)["prompt_id"]
            deadline = time.monotonic() + 300
            state = {}
            while time.monotonic() < deadline:
                with urlopen(f"http://127.0.0.1:{BASE_PORT}/history/{prompt_id}", timeout=15) as r:
                    state = (json.load(r).get(prompt_id) or {}).get("status", {})
                if state.get("completed") or state.get("status_str") == "error":
                    break
                time.sleep(0.25)
            return bool(state.get("completed"))
        except Exception as exc:
            print("render warm-up skipped: " + type(exc).__name__, flush=True)
            return False
        finally:
            out = self.scratch / "output"
            shutil.rmtree(out, ignore_errors=True)
            out.mkdir(parents=True, exist_ok=True)

    def _dirs(self):
        for sub in ("input", "output", "user"):
            (self.scratch / sub).mkdir(parents=True, exist_ok=True)

    @modal.enter(snap=False)
    def attach(self):
        """After every boot or restore: per-container secrets and identity, never taken from a snapshot."""
        import uuid
        from r2_signing import Signer
        t0 = time.monotonic()
        self._dirs()
        _wait_http(f"http://127.0.0.1:{BASE_PORT}/system_stats", self.proc, 60)
        e = os.environ
        self.r2 = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_RENDER_ACCESS_KEY_ID"],
                         e["R2_RENDER_SECRET_ACCESS_KEY"])
        # O3 relies on a distinct worker per container. Restored containers share one snapshot, so the
        # identity is made fresh here (os.urandom after restore), not only from the environment.
        self.worker = e.get("MODAL_TASK_ID", "local") + "." + uuid.uuid4().hex[:12]
        from render_worker import boot_kind
        self.boot = boot_kind(e, getattr(self, "snap_task", None), Path(RESTORE_STATE).exists())
        self.retired = False  # stop_fetching_inputs already sent (once per container)
        self.comfy_down = False  # this container's ComfyUI can no longer render
        self.needs_restart = False  # D3: the fallback killed ComfyUI; start it again only for a rendering image
        self.vram_ready = self._vram_free()  # baseline for the GPU memory check after a stopped render
        print(json.dumps({"render_attach_seconds": round(time.monotonic() - t0, 2), "pool": self.pool,
                          "boot": self.boot}), flush=True)
        print(f"Render pool {self.pool}: ready", flush=True)

    @modal.exit()
    def shutdown(self):
        proc = getattr(self, "proc", None)
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        shutil.rmtree(getattr(self, "scratch", "/nonexistent"), ignore_errors=True)

    def _get(self, key):
        from render_worker import StorageError
        try:
            status, body, _ = self.r2.request("GET", key, timeout=60)
        except OSError as exc:
            raise StorageError(f"Storage read failed ({type(exc).__name__})") from exc
        if status not in (200, 404):
            raise StorageError(f"Storage read failed ({status})")
        return status, body

    def _put_new(self, key, data, ctype):
        """Create-only write: True if this call created the object, False if it already existed."""
        from render_worker import StorageError
        try:
            status, _, _ = self.r2.request("PUT", key, data, ctype, timeout=120, create_only=True)
        except OSError as exc:
            raise StorageError(f"Storage write failed ({type(exc).__name__})") from exc
        if status not in (200, 412):
            raise StorageError(f"Storage write failed ({status})")
        return status == 200

    def _put(self, key, data, ctype):
        from render_worker import StorageError
        try:
            status, _, _ = self.r2.request("PUT", key, data, ctype, timeout=120)
        except OSError as exc:
            raise StorageError(f"Storage write failed ({type(exc).__name__})") from exc
        if status != 200:
            raise StorageError(f"Storage write failed ({status})")

    def _comfy_ok(self, task):
        """Owner decision 2 (2026-12-12): before each image and after any render exception. When ComfyUI has
        provably stopped (render_worker.comfy_state), retire this container: Modal sends it no more inputs
        (stop_fetching_inputs; Modal's own ComfyUI example did the same) and it exits after this call. Images
        still in this call fail renderer_stopped; nothing is re-run."""
        from render_worker import comfy_state, log_event
        if self.comfy_down:
            return False
        port_error = None
        try:
            with urlopen(f"http://127.0.0.1:{BASE_PORT}/system_stats", timeout=5):
                pass
        except URLError as exc:
            port_error = exc.reason
        except Exception as exc:  # e.g. a slow answer: not proof that it stopped
            port_error = exc
        state = comfy_state(self.proc.poll(), port_error)
        if state == "ok":
            return True
        self.comfy_down = True
        log_event("renderer_stopped", task, state=state, worker=self.worker, pool=self.pool)
        self._retire(task)
        return False

    def _retire(self, task):
        """Modal sends this container no more inputs (stop_fetching_inputs, once); it exits after this call."""
        from render_worker import log_event
        if self.retired:
            return
        self.retired = True
        try:
            import modal.experimental
            modal.experimental.stop_fetching_inputs()
        except Exception as exc:  # not inside a Modal container (tests) or SDK refused: log it, still fail
            log_event("retire_failed", task, error=type(exc).__name__, worker=self.worker)

    def _vram_free(self):
        """ComfyUI's own free GPU memory figure (/system_stats), or None. Logged around stopped renders (R7)."""
        try:
            with urlopen(f"http://127.0.0.1:{BASE_PORT}/system_stats", timeout=5) as r:
                return int(json.load(r)["devices"][0]["vram_free"])
        except Exception:
            return None

    def _canceled(self, task):
        """True when the user canceled this task (its abort marker carries CANCEL_BODY). A system stop marker
        does not stop a render that has started (it only ever guards the start)."""
        from render_worker import staged_key, abort_reason
        if self.r2.request("HEAD", staged_key(task, "abort"), timeout=30)[0] != 200:
            return False
        return abort_reason(self._get(staged_key(task, "abort"))[1]) == "canceled"

    def _canceled_result(self, task, stage):
        from render_worker import log_event
        log_event("render_canceled", task, stage=stage, worker=self.worker, pool=self.pool)
        return {"version": 1, "task": task, "pool": self.pool, "status": "canceled", "worker": self.worker}

    def _stop_render(self, task, prompt_id, why):
        """Stop this task's ComfyUI job: ComfyUI's native targeted cancel (atomic: it can never stop another
        job), then wait for ComfyUI to confirm. Returns "completed" (it finished first: the image is kept),
        "stopped" (ComfyUI stopped it; the warm container is reused) or "killed" (no confirmation within
        STOP_CONFIRM_SECONDS: the ComfyUI process was killed, so the GPU work ended; the container is retired
        and a fresh ComfyUI serves the rest of this call)."""
        from render_worker import log_event, comfy_interrupted
        t0 = time.monotonic()
        try:
            urlopen(Request(f"http://127.0.0.1:{BASE_PORT}/api/jobs/{prompt_id}/cancel", data=b"",
                            method="POST"), timeout=10).close()
        except Exception as exc:
            log_event("comfy_cancel_failed", task, error=type(exc).__name__, worker=self.worker)
        how = "killed"

        def history():
            try:
                with urlopen(f"http://127.0.0.1:{BASE_PORT}/history/{prompt_id}", timeout=5) as r:
                    return json.load(r).get(prompt_id)
            except Exception:
                return None

        def queued():  # in ComfyUI's running or pending list (/queue items: [number, prompt_id, ...]); None: unknown
            try:
                with urlopen(f"http://127.0.0.1:{BASE_PORT}/queue", timeout=5) as r:
                    q = json.load(r)
                return any(item[1] == prompt_id for item in q.get("queue_running", []) + q.get("queue_pending", []))
            except Exception:
                return None
        while time.monotonic() - t0 < STOP_CONFIRM_SECONDS:
            entry = history()
            if entry is None and queued() is False:
                # A job still pending inside ComfyUI is removed by the cancel and gets no history entry. Read the
                # history once more: a job that just completed is in history by the time it leaves the queue.
                entry = history()
                if entry is None:
                    how = "stopped"
                    break
            state = (entry or {}).get("status", {})
            if state.get("completed"):
                how = "completed"
                break
            if state.get("status_str") == "error":
                how = "stopped" if comfy_interrupted(entry) else "stopped_error"
                break
            time.sleep(0.25)
        if how == "killed":
            self._kill_comfy(task)
        log_event("render_stopped", task, why=why, how=how, seconds=round(time.monotonic() - t0, 2),
                  vram_free=self._vram_free(), vram_ready=getattr(self, "vram_ready", None),
                  worker=self.worker, pool=self.pool)
        return "stopped" if how == "stopped_error" else how

    def _kill_comfy(self, task):
        """Fallback when ComfyUI cannot be interrupted: end its process (the GPU work and its memory go with
        it) and retire this container (never reused). D3 (owner 2026-12-13): ComfyUI is started again only when
        a later image of this call actually renders (_restart_if_needed); a canceled or last image costs no
        restart."""
        from render_worker import log_event
        self._retire(task)
        try:
            self.proc.kill()
            self.proc.wait(timeout=30)
        except Exception as exc:
            log_event("comfy_kill_failed", task, error=type(exc).__name__, worker=self.worker)
        self.needs_restart = True

    def _restart_if_needed(self, task):
        """D3: before an image renders after the fallback killed ComfyUI. A failed restart fails this and the
        remaining images renderer_stopped; nothing is re-run."""
        from render_worker import log_event
        if not getattr(self, "needs_restart", False) or self.comfy_down:
            return
        self.needs_restart = False
        t0 = time.monotonic()
        try:
            self._launch_comfy()
            log_event("comfy_restarted", task, seconds=round(time.monotonic() - t0, 2), worker=self.worker)
        except Exception as exc:
            self.comfy_down = True
            log_event("comfy_restart_failed", task, error=type(exc).__name__, worker=self.worker)

    def _render_or_fail(self, task, limit=RENDER_LIMIT):
        """A render exception becomes a classified failed result (FMEA F20): storage problems are
        storage_unavailable; a ComfyUI that stopped is renderer_stopped (container retired); anything else
        render_error. Never reported as a stopped GPU."""
        from render_worker import StorageError, log_event
        self._restart_if_needed(task)
        if not self._comfy_ok(task):
            return self._failed(task, "renderer_stopped")
        try:
            return self._render(task, limit)
        except Exception as exc:
            code = ("storage_unavailable" if isinstance(exc, StorageError) else
                    "render_error" if self._comfy_ok(task) else "renderer_stopped")
            log_event("render_exception", task, code=code, error=type(exc).__name__, worker=self.worker)
            return self._failed(task, code)

    def _accept(self, tasks):
        """FMEA F14/F15: durable proof that a GPU container is up and has this task (Modal's call status
        cannot tell a queued input from a running one: probe 2026-12-12). Written before anything else, so
        no accepted.json means no GPU ever had the task. Returns the tasks whose marker could not be written."""
        from render_worker import render_key, log_event
        failed = []
        # R3: how this container started (fresh / snapshot created / restored), for the writer's gpu_accepted log.
        body = json.dumps({"worker": self.worker, "accepted": time.time(), "boot": getattr(self, "boot", None)}).encode()
        for task in tasks:
            try:
                self._put(render_key(task, "accepted.json"), body, "application/json")
            except Exception as exc:
                failed.append(task)
                log_event("accept_write_failed", task, error=type(exc).__name__, worker=self.worker)
        return failed

    def _direct_one(self, task, t0, unaccepted, limit=RENDER_LIMIT):
        """One image of a direct call; never raises (every failure becomes a classified result)."""
        from render_worker import log_event
        if task in unaccepted:
            return self._failed(task, "storage_unavailable")
        try:
            published = self._published(task, t0)
        except Exception as exc:  # R2 unreachable while waiting for the request
            log_event("publish_wait_failed", task, error=type(exc).__name__, worker=self.worker)
            return self._failed(task, "storage_unavailable")
        if published == "canceled":
            return self._canceled_result(task, "before_start")
        if published:
            return self._render_or_fail(task, limit)
        return {"version": 1, "task": task, "pool": self.pool, "status": "not_started", "worker": self.worker}

    def _published(self, task, t0):
        """Wait for the writer to publish this task's request (after the run is durably recorded). False on a
        system abort marker or after DIRECT_WAIT, "canceled" on a user cancel: then nothing is rendered. The abort marker is the ONE stop signal
        (unpublished request, start limit, closed task); it is checked before the request, so a GPU that
        accepts after a start limit fired never renders."""
        from render_worker import staged_key, abort_reason
        while time.monotonic() - t0 < DIRECT_WAIT:
            if self.r2.request("HEAD", staged_key(task, "abort"), timeout=30)[0] == 200:
                # R7: a user cancel is reported as canceled; any other stop as not started
                return "canceled" if abort_reason(self._get(staged_key(task, "abort"))[1]) == "canceled" else False
            if self.r2.request("HEAD", staged_key(task), timeout=30)[0] == 200:
                print(json.dumps({"render_direct_wait_seconds": round(time.monotonic() - t0, 2), "pool": self.pool}),
                      flush=True)
                return True
            time.sleep(0.25)
        return False

    @modal.method()
    def direct_batch(self, tasks: list, limit: int = RENDER_LIMIT) -> list:
        """The one render entry point (single path). Started by the submit function while the prompt is
        written, so the GPU boots meanwhile; renders each image only once its request is published (after the
        run is durably recorded), never on an abort marker, and stops unused after DIRECT_WAIT. A batch renders
        on ONE GPU, one image after another; each image's manifest is written to R2 as soon as it is done (the
        submit function delivers it from there), with step previews while it renders."""
        from render_worker import check_task, check_limit
        check_limit(limit)
        if not isinstance(tasks, list) or not 1 <= len(tasks) <= 4 or len(set(tasks)) != len(tasks):
            raise ValueError("Invalid batch")
        for task in tasks:
            check_task(task)
        t0 = time.monotonic()
        unaccepted = self._accept(tasks)
        # one image failing must not stop the rest of the batch; each image's end is reported on its own (D2)
        return [self._report_end(self._direct_one(task, t0, unaccepted, limit)) for task in tasks]

    def _report_end(self, result):
        """D2 (owner 2026-12-13): an image that ends WITHOUT an image (canceled, failed, not started) says so in R2
        at once (render/<task>/ended.json), so the writer settles it while the rest of the batch still renders,
        instead of when the whole call returns. A finished image is already reported by its manifest. Best
        effort: without the note the call's own result settles it at the end, as before."""
        from render_worker import render_key, log_event
        if isinstance(result, dict) and result.get("status") != "succeeded" and isinstance(result.get("task"), str):
            try:
                self._put(render_key(result["task"], "ended.json"), json.dumps(result).encode(), "application/json")
            except Exception as exc:
                log_event("end_note_skipped", result["task"], error=type(exc).__name__, worker=self.worker)
        return result

    def _failed(self, task, code, status="failed", node=None):
        """A failed image: leave its reason in R2 for the recorder (a code and a node type only, never
        prompt text or paths), then return the failed result. Best effort: no note means "GPU stopped"."""
        from render_worker import render_key, failure_note
        note = failure_note(code, node)
        try:
            self._put(render_key(task, "failure.json"), json.dumps(note).encode(), "application/json")
        except Exception as exc:
            print("failure note skipped: " + type(exc).__name__, flush=True)
        return {"version": 1, "task": task, "pool": self.pool, "status": status, "worker": self.worker, **note}

    def _render(self, task: str, limit: int = RENDER_LIMIT) -> dict:
        from render_worker import (check_task, parse_bundle, check_input, isolate_outputs, start_decision, output_files, output_name,
                                   manifest, staged_key, render_key, comfy_failure, prompt_node_error, BundleError,
                                   MAX_OUTPUT_BYTES)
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
        work = self.scratch
        port = BASE_PORT
        try:
            for sub in ("input", "output"):
                shutil.rmtree(work / sub, ignore_errors=True)
                (work / sub).mkdir()
            for item in inputs:
                s, data = self._get(staged_key(task, item["name"]))
                if s != 200:
                    raise BundleError("Staged input missing")
                (work / "input" / item["name"]).write_bytes(check_input(item, data))
            # O3 + FMEA F21: claim the task before any GPU work with a create-only write (R2 If-None-Match,
            # atomic: verified live 2026-12-12, 16 racing writers -> exactly one 200). Whoever loses never
            # renders: a deployed Modal app re-runs a crashed input even with retries=0 (probe 2026-12-12).
            started = time.time()
            claim = json.dumps({"worker": self.worker, "started": started}).encode()
            if not self._put_new(render_key(task, "started.json"), claim, "application/json"):
                _, body = self._get(render_key(task, "started.json"))
                if start_decision(200, body, self.worker) == "restarted":
                    # Another attempt already started this task (its GPU stopped and Modal re-ran it).
                    return self._failed(task, "gpu_stopped", status="interrupted")
            if self._canceled(task):  # R7: canceled after the request arrived, before ComfyUI started it
                return self._canceled_result(task, "before_render")
            previews = StepPreviews(port, task, self._put)
            previews.start()
            req = Request(f"http://127.0.0.1:{port}/prompt",
                          data=json.dumps({"prompt": graph, "client_id": previews.client}).encode(),
                          headers={"Content-Type": "application/json"})
            try:
                with urlopen(req, timeout=30) as r:
                    prompt_id = json.load(r)["prompt_id"]
            except HTTPError as exc:  # ComfyUI refused the graph: name the node it refused
                if exc.code == 400:
                    return self._failed(task, "render_error", node=prompt_node_error(exc.read(65536)))
                raise
            deadline = time.monotonic() + limit
            next_cancel_check = time.monotonic() + CANCEL_CHECK_SECONDS
            entry = None
            stopped = None  # why ComfyUI was told to stop this job: "canceled" or "timed_out"
            while True:
                with urlopen(f"http://127.0.0.1:{port}/history/{prompt_id}", timeout=15) as r:
                    entry = json.load(r).get(prompt_id)
                state = (entry or {}).get("status", {})
                if state.get("completed") or state.get("status_str") == "error":
                    break
                now = time.monotonic()
                if now >= deadline:  # over this pool's limit
                    stopped = "timed_out"
                elif now >= next_cancel_check:
                    next_cancel_check = now + CANCEL_CHECK_SECONDS
                    try:
                        if self._canceled(task):
                            stopped = "canceled"
                    except Exception as exc:  # cannot read the marker now: keep rendering, look again
                        print(json.dumps({"event": "cancel_check_failed", "task": task,
                                          "error": type(exc).__name__}), flush=True)
                if stopped:
                    how = self._stop_render(task, prompt_id, stopped)
                    if how != "completed":
                        return (self._canceled_result(task, "rendering") if stopped == "canceled"
                                else self._failed(task, "timed_out"))
                    # it finished before the stop landed: the image is kept (never thrown away for a late stop)
                    with urlopen(f"http://127.0.0.1:{port}/history/{prompt_id}", timeout=15) as r:
                        entry = json.load(r).get(prompt_id)
                    break
                time.sleep(0.25)
            # Last preview upload done before the manifest: once the manifest exists the image may be
            # recorded and its render objects cleaned up, so nothing may be written after it.
            previews.stop()
            if not entry.get("status", {}).get("completed"):
                code, node = comfy_failure(entry)
                return self._failed(task, code, node=node)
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
                return self._failed(task, "no_output")
            result = manifest(task, self.pool, outputs, started=started, completed=time.time(), worker=self.worker)
            self._put(render_key(task, "manifest.json"), json.dumps(result).encode(), "application/json")
            return result
        finally:
            if "previews" in locals():
                previews.stop()
            for sub in ("input", "output"):
                shutil.rmtree(work / sub, ignore_errors=True)
                (work / sub).mkdir(exist_ok=True)
