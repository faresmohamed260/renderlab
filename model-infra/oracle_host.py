"""The job writer (history_app.py) on the Oracle host. history_app.py keeps its function-registry shape and
uses these local stand-ins:

  @app.function               -> LocalApp / LocalFunction: .remote() runs in this process, .spawn() on a thread,
                                 call results kept on disk so a poll after a restart still finds them
  history files               -> LocalVolume: files under /history (systemd bind mount); commit = fsync of the disk
  modal.Cron / modal.Period   -> one scheduler thread (when RENDERLAB_SCHEDULES=on)

On Modal: only the GPU render pools (renderlab-render). The API reaches this writer over a Unix socket
(WriterClient below), never TCP.
"""
import base64
import json
import os
import re
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CALLS = Path(os.environ.get("RENDERLAB_CALLS_DIR", "/var/lib/renderlab/calls"))
SOCKET = os.environ.get("RENDERLAB_WRITER_SOCKET", "/run/renderlab-writer/writer.sock")
CALL_ID = re.compile(r"local-[0-9a-f]{32}")
# What the API may call (same four functions it calls on Modal today).
API_FUNCTIONS = frozenset({"history_action", "render_wait", "batch_cancel", "history_inspect"})
# Schedules from history_app.py, written out here so a new one is noticed (start-up check below).
SCHEDULES = {"library_reconcile_daily": ("daily", 3, 10), "media_derive_sweep": ("daily", 3, 40),
             "render_reconcile": ("every", 60, None), "render_orphans_daily": ("daily", 4, 10),
             "render_gpu_watch_every": ("every", 60, None)}
KNOWN_ERRORS = {"ValueError": ValueError, "KeyError": KeyError, "PermissionError": PermissionError,
                "TypeError": TypeError, "FileNotFoundError": FileNotFoundError, "TimeoutError": TimeoutError}
from render_worker import RequestRejected  # noqa: E402  (FMEA F0: a definite rejection keeps its type)
KNOWN_ERRORS["RequestRejected"] = RequestRejected
from render_record import NoHistoryRun  # noqa: E402
KNOWN_ERRORS["NoHistoryRun"] = NoHistoryRun
from render_worker import GpuPaused  # noqa: E402
KNOWN_ERRORS["GpuPaused"] = GpuPaused


# ---- values over the socket: JSON, bytes tagged ----
def encode(value):
    if isinstance(value, bytes):
        return {"__bytes__": base64.b64encode(value).decode()}
    if isinstance(value, dict):
        if "__bytes__" in value:
            raise ValueError("Reserved key")
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def decode(value):
    if isinstance(value, dict):
        if set(value) == {"__bytes__"}:
            return base64.b64decode(value["__bytes__"])
        return {k: decode(v) for k, v in value.items()}
    if isinstance(value, list):
        return [decode(v) for v in value]
    return value


def error_reply(exc):
    name = type(exc).__name__
    return {"error": name if name in KNOWN_ERRORS else "RuntimeError", "message": str(exc)[:500]}


def raise_reply(reply):
    if "error" in reply:
        raise KNOWN_ERRORS.get(reply["error"], RuntimeError)(reply.get("message", "Writer call failed"))
    return decode(reply["ok"])


# ---- local stand-ins ----
class LocalVolume:
    """The writer's state directory. Writes are plain files; commit makes them durable on disk.
    read_file / batch_upload mirror the modal.Volume calls history_app still makes (batch cancel markers,
    batch_cancel's record reads). Missing before 2026-12-12: every batch failed in its cancel check (GPU G1)."""

    def __init__(self, root="/history"):
        self.root = Path(root)

    def _path(self, rel):
        path = (self.root / rel).resolve()
        if self.root.resolve() not in path.parents:
            raise ValueError("Path outside the state directory")
        return path

    def read_file(self, rel):
        """Like modal.Volume.read_file: yields the bytes; FileNotFoundError when missing."""
        yield self._path(rel).read_bytes()

    def batch_upload(self):
        volume = self

        class Upload:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def put_file(self, data, rel):
                """Create-only (modal raises FileExistsError without force), atomic, durable."""
                path = volume._path(rel)
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(path.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
                with open(tmp, "wb") as f:
                    f.write(data.read())
                    f.flush()
                    os.fsync(f.fileno())
                try:
                    os.link(tmp, path)  # FileExistsError if it exists: never overwrites
                finally:
                    tmp.unlink(missing_ok=True)
                if hasattr(os, "sync"):
                    os.sync()  # the new directory entry is durable too (Linux host)
        return Upload()

    def commit(self):
        os.sync()

    def reload(self):
        pass  # one writer process: nothing to pull


class LocalCall:
    """Like modal.FunctionCall: object_id plus get(timeout); TimeoutError means still running."""

    def __init__(self, object_id, future=None, poll=None):
        self.object_id, self.future, self._poll = object_id, future, poll

    def get(self, timeout=None):
        if self.future is not None:
            from concurrent.futures import TimeoutError as FutureTimeout
            try:
                return self.future.result(timeout=timeout)
            except FutureTimeout:
                raise TimeoutError("pending") from None
        return (self._poll or CallStore.result)(self.object_id)


class CallStore:
    """spawn() results on disk (atomic write), so a poll still finds them after a restart.
    A call that was running when the process stopped is reported lost, never re-run."""
    running = {}
    unsaved = {}  # FMEA F28: finished calls whose journal write failed (e.g. disk full), answered from memory
    lock = threading.Lock()

    @classmethod
    def path(cls, call_id):
        if not CALL_ID.fullmatch(call_id):
            raise ValueError("Unknown call")
        return CALLS / (call_id + ".json")

    @classmethod
    def start(cls, call_id):
        CALLS.mkdir(parents=True, exist_ok=True)
        cls._write(call_id, {"running": True, "started": time.time()})

    @classmethod
    def finish(cls, call_id, reply):
        cls._write(call_id, {**reply, "finished": time.time()})

    @classmethod
    def _write(cls, call_id, data):
        tmp = cls.path(call_id).with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, cls.path(call_id))

    @classmethod
    def reply(cls, call_id):
        with cls.lock:
            if call_id in cls.unsaved:
                return cls.unsaved[call_id]
            if call_id in cls.running:
                return {"pending": True}
        try:
            data = json.loads(cls.path(call_id).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"error": "RuntimeError", "message": "Unknown call"}
        if data.get("running"):
            return {"error": "RuntimeError", "message": "Call lost in a writer restart; not re-run"}
        return data

    @classmethod
    def result(cls, call_id):
        reply = cls.reply(call_id)
        if reply.get("pending"):
            raise TimeoutError("pending")
        return raise_reply(reply)


class LocalFunction:
    pool = ThreadPoolExecutor(max_workers=int(os.environ.get("RENDERLAB_WRITER_THREADS", "48")),
                              thread_name_prefix="renderlab-call")

    def __init__(self, fn, name):
        self.fn, self.name = fn, name
        self.backlog = 0
        self._count = threading.Lock()

    def __call__(self, *args, **kwargs):
        return self.fn(*args, **kwargs)

    local = __call__

    def remote(self, *args, **kwargs):
        with self._count:
            self.backlog += 1
        try:
            return self.fn(*args, **kwargs)
        finally:
            with self._count:
                self.backlog -= 1

    def spawn(self, *args, **kwargs):
        call_id = "local-" + uuid.uuid4().hex
        CallStore.start(call_id)

        def run():
            try:
                reply = {"ok": encode(self.remote(*args, **kwargs))}
            except BaseException as exc:  # noqa: BLE001 - reported to the poller, like a Modal call failure
                print(f"{self.name} spawn failed: {type(exc).__name__}", flush=True)
                reply = error_reply(exc)
            try:
                CallStore.finish(call_id, reply)
            except Exception as exc:  # FMEA F28: never leave the call "pending" forever; history stays authoritative
                print(json.dumps({"event": "call_journal_failed", "call": call_id, "error": type(exc).__name__}),
                      flush=True)
                with CallStore.lock:
                    CallStore.unsaved[call_id] = reply
            finally:
                with CallStore.lock:
                    CallStore.running.pop(call_id, None)
            if "error" in reply:
                raise KNOWN_ERRORS.get(reply["error"], RuntimeError)(reply["message"])
            return decode(reply["ok"])
        with CallStore.lock:
            future = self.pool.submit(run)
            CallStore.running[call_id] = future
        return LocalCall(call_id, future)


class LocalApp:
    def __init__(self, name):
        self.name, self.functions = name, {}

    def function(self, **options):
        def wrap(fn):
            raw = fn  # unwrap @modal.concurrent (modal 1.7: PartialFunction._get_raw_f())
            if hasattr(fn, "_get_raw_f"):
                raw = fn._get_raw_f()
            elif hasattr(fn, "raw_f"):
                raw = fn.raw_f
            if not callable(raw):
                raise TypeError("Cannot run this function locally")
            local = LocalFunction(raw, raw.__name__)
            if options.get("schedule") is not None and raw.__name__ not in SCHEDULES:
                raise RuntimeError(f"Schedule for {raw.__name__} is not known to oracle_host.SCHEDULES")
            self.functions[raw.__name__] = local
            return local
        return wrap


def run_schedules(app, stop):
    """One thread; each job runs on the call pool so a slow one never delays the others."""
    last = {}
    while not stop.wait(5):
        now = time.time()
        t = time.gmtime(now)
        for name, (kind, a, b) in SCHEDULES.items():
            fn = app.functions.get(name)
            if fn is None:
                continue
            if kind == "every":
                due = now - last.get(name, 0) >= a
            else:
                due = (t.tm_hour, t.tm_min) == (a, b) and now - last.get(name, 0) > 120
            if due:
                last[name] = now
                fn.spawn()


# ---- writer process ----
def make_writer_app():
    """ASGI app served on the Unix socket (the one job writer)."""
    import history_app
    from fastapi import FastAPI, Request
    from fastapi.concurrency import run_in_threadpool
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    functions = history_app.app.functions
    missing = API_FUNCTIONS - set(functions)
    if missing:
        raise RuntimeError("Writer functions missing: " + ", ".join(sorted(missing)))
    stop = threading.Event()
    if os.environ.get("RENDERLAB_SCHEDULES") == "on":
        threading.Thread(target=run_schedules, args=(history_app.app, stop), daemon=True).start()

        def reconcile():  # FMEA F5: take over what the previous writer process left in flight, at once
            try:
                history_app.reconcile_boot(reconcile=functions["render_reconcile"].spawn)
            except Exception as exc:  # noqa: BLE001 - the minute reconciler still records released work
                print(json.dumps({"event": "writer_boot_reconcile_failed", "error": type(exc).__name__}), flush=True)
        threading.Thread(target=reconcile, daemon=True).start()

    @app.post("/call")
    async def call(request: Request):
        body = await request.json()
        fn = body.get("fn") if isinstance(body, dict) else None
        if fn not in API_FUNCTIONS or not isinstance(body.get("args"), list):
            return {"error": "ValueError", "message": "Unknown writer call"}
        target, args = functions[fn], decode(body["args"])
        if body.get("spawn") is True:
            return {"id": target.spawn(*args).object_id}
        try:
            return {"ok": encode(await run_in_threadpool(target.remote, *args))}
        except Exception as exc:  # noqa: BLE001
            if not isinstance(exc, tuple(KNOWN_ERRORS.values())):
                traceback.print_exc()
            return error_reply(exc)

    @app.get("/result/{call_id}")
    def result(call_id: str):
        if not CALL_ID.fullmatch(call_id):
            return {"error": "ValueError", "message": "Unknown call"}
        return CallStore.reply(call_id)

    @app.get("/stats")
    def stats():
        return {"backlog": functions["history_action"].backlog}

    return app


# ---- API side ----
class WriterClient:
    """What the API uses instead of modal.Function.from_name("renderlab-history", ...)."""

    def __init__(self, socket=SOCKET, timeout=8 * 3600):
        import httpx
        self.http = httpx.Client(transport=httpx.HTTPTransport(uds=socket), base_url="http://writer",
                                 timeout=httpx.Timeout(timeout, connect=5))

    def function(self, name):
        return _RemoteFunction(self, name)

    def call(self, name, args, spawn=False):
        r = self.http.post("/call", json={"fn": name, "args": encode(list(args)), "spawn": spawn})
        r.raise_for_status()
        return r.json()

    def poll(self, call_id):
        r = self.http.get("/result/" + call_id)
        r.raise_for_status()
        reply = r.json()
        if reply.get("pending"):
            raise TimeoutError("pending")
        return raise_reply(reply)

    def backlog(self):
        r = self.http.get("/stats")
        r.raise_for_status()
        return r.json()["backlog"]


class _RemoteFunction:
    def __init__(self, client, name):
        self.client, self.name = client, name

    def remote(self, *args):
        return raise_reply(self.client.call(self.name, args))

    def spawn(self, *args):
        reply = self.client.call(self.name, args, spawn=True)
        if "id" not in reply:
            raise_reply(reply)
        return LocalCall(reply["id"], poll=self.client.poll)

    def get_current_stats(self):
        class Stats:
            backlog = self.client.backlog()
        return Stats
