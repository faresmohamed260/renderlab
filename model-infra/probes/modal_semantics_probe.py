"""FMEA provider probe (Modal, CPU only, no GPU): how a deployed app's calls behave in the failure cases the
render path depends on. Deploy, run `python modal_semantics_probe.py`, then stop the app (it prints the
command). Results are recorded in docs/architecture/RENDER-FMEA.md section 2.

Cases: queued-vs-running visibility (call graph), cancel() of a running input, container crash with
retries=0, function timeout, @enter failure (container never starts)."""
import json
import os
import sys
import time

import modal

APP = "renderlab-fmea-probe"
app = modal.App(APP)
image = modal.Image.debian_slim()
state = modal.Dict.from_name("renderlab-fmea-probe", create_if_missing=True)
SMALL = dict(image=image, cpu=0.125, memory=128, retries=0)


@app.function(max_containers=1, timeout=60, **SMALL)
def slow(tag: str, seconds: float):
    state[tag + ":start"] = time.time()
    time.sleep(seconds)
    state[tag + ":end"] = time.time()
    return tag


@app.function(timeout=60, **SMALL)
def crash(tag: str):
    n = state.get(tag, 0) + 1
    state[tag] = n
    if n <= 2:
        os._exit(1)  # hard container crash, no Python exception
    return n


@app.function(timeout=10, **SMALL)
def overtime():
    time.sleep(40)


@app.cls(timeout=30, **SMALL)
class BadStart:
    @modal.enter()
    def boot(self):
        state["badstart"] = state.get("badstart", 0) + 1
        raise RuntimeError("probe boot failure")

    @modal.method()
    def run(self):
        return 1


def _graph(call):
    try:
        return [{"status": n.status.name, "task_id": bool(n.task_id)} for n in call.get_call_graph()]
    except Exception as exc:
        return "error " + type(exc).__name__


def _get(call, timeout=0):
    try:
        return "value " + repr(call.get(timeout=timeout))
    except BaseException as exc:
        return "raised " + type(exc).__module__ + "." + type(exc).__name__


def main():
    f = lambda name: modal.Function.from_name(APP, name)
    out = {}
    for k in list(state.keys()):
        state.pop(k)
    # 1. queued vs running: max_containers=1, two 20 s inputs
    a, b = f("slow").spawn("a", 20), f("slow").spawn("b", 20)
    for t in (3, 8, 14):
        time.sleep(t - (0 if t == 3 else (3 if t == 8 else 8)))
        out[f"graph_t{t}"] = {"a": _graph(a), "b": _graph(b), "a_started": "a:start" in state,
                              "b_started": "b:start" in state, "b_get": _get(b)}
    # 2. cancel a running input
    c = f("slow").spawn("c", 20)
    t0 = time.time()
    while "c:start" not in state and time.time() - t0 < 120:
        time.sleep(0.5)
    time.sleep(2)
    c.cancel()
    out["cancel_get_now"] = _get(c)
    time.sleep(25)
    out["cancel_input_kept_running"] = "c:end" in state
    out["cancel_get_later"] = _get(c)
    out["cancel_graph"] = _graph(c)
    # 3. container crash, retries=0 (deployed app)
    x = f("crash").spawn("x")
    out["crash_get"] = _get(x, 150)
    out["crash_attempts"] = state.get("x", 0)
    out["crash_graph"] = _graph(x)
    # 4. function timeout
    o = f("overtime").spawn()
    out["timeout_get"] = _get(o, 60)
    out["timeout_graph"] = _graph(o)
    # 5. @enter failure
    s = modal.Cls.from_name(APP, "BadStart")().run.spawn()
    samples = []
    for _ in range(9):
        time.sleep(10)
        samples.append({"boots": state.get("badstart", 0), "get": _get(s), "graph": _graph(s)})
        if not samples[-1]["get"].endswith("TimeoutError") or samples[-1]["get"].startswith("raised modal"):
            break
    out["badstart"] = samples
    if samples[-1]["get"] == "raised builtins.TimeoutError":
        s.cancel()
        out["badstart_after_cancel"] = _get(s)
        time.sleep(20)
        out["badstart_after_cancel_20s"] = {"get": _get(s), "graph": _graph(s), "boots": state.get("badstart", 0)}
    print(json.dumps(out, separators=(",", ":")))
    print("cleanup: modal app stop " + APP + " ; modal dict delete renderlab-fmea-probe", file=sys.stderr)


if __name__ == "__main__":
    main()
