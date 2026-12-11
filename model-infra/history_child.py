"""Run one action of the Node history writer (server/history-service.ts) over its checkpoint protocol.

The child prints {"checkpoint": true, "library": row?} before every durable state change and waits for
"committed"; the parent commits the history volume first (commit-before-submit / before-success).
Shared by the single-GPU path (history_app._history_action) and the P4 recorder (render_record).

P4 speed-up: loading the Node modules costs ~1.5-3 s per process. Actions that finish all their work
before replying (warm) reuse a warm worker per container; each action still builds a fresh History from
disk. Long GPU runs and job polling keep a one-shot process, so no background work outlives its action.
"""
import json
import subprocess
import threading

WARM = {"render_prepare", "render_stage", "get", "list", "file", "delete", "library_project"}
# recover is warm only when it settles from local, trusted evidence (no job polling).
WARM_RECOVER = ("committed_job", "canceled_job", "interrupted_job", "unstarted")
MAX_USES = 200      # recycle a worker after this many actions
MAX_IDLE = 6        # idle workers kept per configuration

_lock = threading.Lock()
_idle = {}          # (cwd, env) -> [Worker]


def warm(request):
    action = request.get("action") if isinstance(request, dict) else None
    if action in WARM:
        return True
    return action == "recover" and any(request.get(f) not in (None, False) for f in WARM_RECOVER)


class Worker:
    def __init__(self, env, cwd, serve):
        if serve:
            env = {**env, "RENDERLAB_HISTORY_SERVE": "1"}
        self.proc = subprocess.Popen(["node", "--experimental-strip-types", "server/history-service.ts"],
                                     cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                     encoding="utf-8", bufsize=1)
        self.uses = 0

    def alive(self):
        return self.proc.poll() is None

    def close(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait()
        for pipe in (self.proc.stdin, self.proc.stdout):
            try:
                pipe.close()
            except OSError:
                pass


def _take(key, env, cwd):
    with _lock:
        pool = _idle.get(key, [])
        while pool:
            worker = pool.pop()
            if worker.alive():
                return worker
            worker.close()
    return Worker(env, cwd, serve=True)


def _give(key, worker):
    if worker.uses >= MAX_USES or not worker.alive():
        worker.close()
        return
    with _lock:
        pool = _idle.setdefault(key, [])
        if len(pool) < MAX_IDLE:
            pool.append(worker)
            return
    worker.close()


def _exchange(proc, request, commit, before_commit, after_commit, one_shot):
    proc.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
    proc.stdin.flush()
    for line in proc.stdout:
        message = json.loads(line)
        if message.get("checkpoint"):
            row = message.get("library")
            row = row if isinstance(row, dict) and row.get("id") else None
            if before_commit:
                before_commit(row)
            commit()
            proc.stdin.write("committed\n")
            proc.stdin.flush()
            if after_commit:
                after_commit(row)
        elif "result" in message:
            if one_shot and proc.wait() != 0:
                raise RuntimeError("History child failed")
            return message["result"]
        else:
            raise ChildError(message.get("code"))
    raise RuntimeError("History child terminated before acknowledgment")


class ChildError(RuntimeError):
    """The history child failed. code: the failing step's own reason (e.g. the prompt server's), when it
    reported one (FMEA classification); never the error text."""

    def __init__(self, code=None):
        super().__init__("History action failed; inspect durable state before retry")
        self.code = code if isinstance(code, str) and len(code) <= 40 and code.replace("_", "").isalpha() else None


def run_history_child(request, env, commit, before_commit=None, after_commit=None, cwd="/registry"):
    if warm(request):
        key = (cwd, tuple(sorted(env.items())))
        worker = _take(key, env, cwd)
        try:
            result = _exchange(worker.proc, request, commit, before_commit, after_commit, one_shot=False)
        except BaseException:
            worker.close()  # never reuse a worker after any failure or interruption
            raise
        worker.uses += 1
        _give(key, worker)
        return result
    worker = Worker(env, cwd, serve=False)
    try:
        return _exchange(worker.proc, request, commit, before_commit, after_commit, one_shot=True)
    finally:
        worker.close()
