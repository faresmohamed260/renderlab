"""Modal audit round 2 probe (CPU only, no GPU; owner authorized 2026-12-12, hard cap $0.05).

Answers three questions with the installed SDK against a DEPLOYED app (deployed apps behave differently from
ephemeral ones for crashes and snapshots):
  E1  R1: does exceeding `startup_timeout` restart the container (and keep restarting)? What does the caller see?
  E2  R4: do `get_current_stats()` counts belong to ONE parameterized pool (bound exactly as production binds)?
  E3  M13: on a 2-input container, does cancelling one input stop the other? Sync vs async method.

Cost bound (list prices, modal.com/pricing 2026-12-12: CPU $0.0000131/core/s, memory $0.00000222/GiB/s):
every container is 0.125 core + 0.125 GiB = $0.00000191/s. At most 7 containers can exist at once
(E1 1, E2 2, E3 2 x (1 + 1 rescheduled)); the driver stops the app after MAX_WALL seconds, so the worst case is
7 x 900 s = 6,300 container-s = $0.012 (24% of the cap). Actual container-seconds are recorded per container.

Run: modal deploy modal_round2_probe.py ; python modal_round2_probe.py ; then the printed cleanup.
"""
import asyncio
import json
import os
import sys
import time

import modal

APP = "renderlab-audit-probe"
DICT = "renderlab-audit-probe"
MAX_WALL = 900
app = modal.App(APP)
image = modal.Image.debian_slim()
state = modal.Dict.from_name(DICT, create_if_missing=True)
SMALL = dict(image=image, cpu=0.125, memory=128, retries=0, scaledown_window=2)


def _task():
    return os.environ.get("MODAL_TASK_ID", "?")


def _log(key, **fields):
    """Append an event to a list in the Dict (one writer per key per container, so no lost updates matter)."""
    state[f"{key}|{_task()}|{time.time():.3f}"] = fields


# ---- E1: startup_timeout exceeded ----
@app.cls(timeout=60, startup_timeout=10, max_containers=1, **SMALL)
class SlowStart:
    @modal.enter()
    def boot(self):
        _log("e1_boot")
        time.sleep(60)  # never finishes inside startup_timeout=10
        _log("e1_boot_done")

    @modal.method()
    def ping(self):
        return "ran"


# ---- E2: per-pool stats ----
@app.cls(timeout=120, max_containers=1, **SMALL)
@modal.concurrent(max_inputs=1)
class Pool:
    name: str = modal.parameter()

    @modal.method()
    def hold(self, seconds: int):
        _log("e2_start", pool=self.name)
        time.sleep(seconds)
        return self.name


# ---- E3: cancel one of two inputs on one container ----
@app.cls(timeout=120, max_containers=1, **SMALL)
@modal.concurrent(max_inputs=2)
class SharedSync:
    @modal.enter()
    def up(self):
        _log("e3s_container_up")

    @modal.method()
    def work(self, tag: str, seconds: int):
        _log("e3s_start", tag=tag)
        try:
            for i in range(seconds):
                time.sleep(1)
            _log("e3s_end", tag=tag)
            return tag
        except BaseException as exc:
            _log("e3s_raised", tag=tag, exc=type(exc).__name__)
            raise

    @modal.exit()
    def down(self):
        _log("e3s_container_exit")


@app.cls(timeout=120, max_containers=1, **SMALL)
@modal.concurrent(max_inputs=2)
class SharedAsync:
    @modal.enter()
    def up(self):
        _log("e3a_container_up")

    @modal.method()
    async def work(self, tag: str, seconds: int):
        _log("e3a_start", tag=tag)
        try:
            for i in range(seconds):
                await asyncio.sleep(1)
            _log("e3a_end", tag=tag)
            return tag
        except BaseException as exc:
            _log("e3a_raised", tag=tag, exc=type(exc).__name__)
            raise

    @modal.exit()
    def down(self):
        _log("e3a_container_exit")


# ---- driver ----
def _events(prefix=None):
    out = []
    for k, v in state.items():
        kind, task, t = k.split("|")
        if prefix is None or kind.startswith(prefix):
            out.append({"t": float(t), "kind": kind, "task": task, **(v or {})})
    return sorted(out, key=lambda e: e["t"])


def _get(call, timeout=0):
    try:
        return "value " + repr(call.get(timeout=timeout))
    except BaseException as exc:
        return "raised " + type(exc).__module__ + "." + type(exc).__name__


def _graph(call):
    try:
        return [n.status.name for n in call.get_call_graph()]
    except Exception as exc:
        return "error " + type(exc).__name__


def _stats(method):
    try:
        s = method.get_current_stats()
        return {k: int(getattr(s, k)) for k in ("backlog", "num_total_runners", "num_running_inputs",
                                                   "input_headroom")}
    except Exception as exc:
        return {"error": type(exc).__name__}


def _pool(name):
    """Bound exactly like production _pool_worker: with_options + with_concurrency, then the parameter."""
    P = modal.Cls.from_name(APP, "Pool")
    return P.with_options(scaledown_window=2).with_concurrency(max_inputs=1)(name=name)


def e1(t_start):
    out = {"samples": []}
    S = modal.Cls.from_name(APP, "SlowStart")()
    call = S.ping.spawn()
    t0 = time.time()
    while time.time() - t0 < 150:
        time.sleep(10)
        boots = _events("e1_boot")
        out["samples"].append({"s": round(time.time() - t0), "boots": sum(e["kind"] == "e1_boot" for e in boots),
                               "boots_done": sum(e["kind"] == "e1_boot_done" for e in boots),
                               "containers": len({e["task"] for e in boots}), "get": _get(call),
                               "graph": _graph(call), "stats": _stats(S.ping)})
        if not out["samples"][-1]["get"].endswith("builtins.TimeoutError"):
            break
    before = sum(e["kind"] == "e1_boot" for e in _events("e1_boot"))
    call.cancel()
    time.sleep(45)
    after = _events("e1_boot")
    out["after_cancel"] = {"boots_before": before, "boots_45s_after": sum(e["kind"] == "e1_boot" for e in after),
                           "get": _get(call), "graph": _graph(call), "stats": _stats(S.ping)}
    out["boot_times"] = [round(e["t"] - t0, 1) for e in after if e["kind"] == "e1_boot"]
    return out


def e2():
    a, b = _pool("a"), _pool("b")
    calls = [a.hold.spawn(30), a.hold.spawn(30)]
    out = {"samples": []}
    t0 = time.time()
    while time.time() - t0 < 75:
        time.sleep(4)
        # fresh lookups each time, as the writer does on every read
        out["samples"].append({"s": round(time.time() - t0), "a": _stats(_pool("a").hold),
                               "b": _stats(_pool("b").hold),
                               "a_started": sum(e.get("pool") == "a" for e in _events("e2_start"))})
        if all(not _get(c).endswith("TimeoutError") for c in calls):
            break
    out["results"] = [_get(c, 60) for c in calls]
    out["b_after"] = _stats(_pool("b").hold)
    return out


def e3(cls_name, prefix):
    W = modal.Cls.from_name(APP, cls_name)()
    x, y = W.work.spawn("x", 40), W.work.spawn("y", 40)
    t0 = time.time()
    while time.time() - t0 < 120:
        starts = {e["tag"] for e in _events(prefix + "_start")}
        if {"x", "y"} <= starts:
            break
        time.sleep(1)
    started = _events(prefix + "_start")
    time.sleep(3)
    x.cancel()  # terminate_containers=False, as production does on 2-slot pools
    t_cancel = time.time()
    res = {"x": _get(x, 90), "y": _get(y, 120)}
    time.sleep(5)
    ev = _events(prefix)
    return {"both_started_same_container": len({e["task"] for e in started if e["kind"] == prefix + "_start"}) == 1,
            "results": res,
            "events": [{"s": round(e["t"] - t_cancel, 1), "kind": e["kind"], "tag": e.get("tag"),
                        "exc": e.get("exc"), "container": e["task"][-6:]} for e in ev]}


def main():
    t_start = time.time()
    for k in list(state.keys()):
        state.pop(k)
    out = {"sdk": modal.__version__}
    try:
        out["e2_pool_stats"] = e2()
        out["e3_sync"] = e3("SharedSync", "e3s")
        out["e3_async"] = e3("SharedAsync", "e3a")
        if time.time() - t_start < MAX_WALL - 260:
            out["e1_startup_timeout"] = e1(t_start)
        else:
            out["e1_startup_timeout"] = "skipped: wall-clock budget"
    finally:
        # container-seconds actually used, from each container's first and last recorded event
        spans = {}
        for e in _events():
            lo, hi = spans.get(e["task"], (e["t"], e["t"]))
            spans[e["task"]] = (min(lo, e["t"]), max(hi, e["t"]))
        out["containers_seen"] = len(spans)
        out["container_seconds_recorded"] = round(sum(hi - lo for lo, hi in spans.values()), 1)
        out["wall_seconds"] = round(time.time() - t_start, 1)
        print(json.dumps(out, separators=(",", ":")))
        print(f"cleanup: modal app stop {APP} ; modal dict delete {DICT}", file=sys.stderr)


if __name__ == "__main__":
    main()
