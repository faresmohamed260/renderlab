"""FMEA X6 provider probe (Modal, CPU only, no GPU, deployed app like production): what a cancel and a
container stop really do to containers. Deploy, run `python x6_probe.py`, then stop the app by its exact ID.
Results go to docs/architecture/evidence-fmea-x6-probe.json and RENDER-FMEA.md section 2.

Cases (each observes Modal's own container list, never assumes a cancel stopped anything):
  A  cancel() of a running input, default terminate_containers=False: does the container stay?
  B  cancel(terminate_containers=True) of a running input: is the container gone?
  C  graceful stop of a container running an input: does the input finish, then the container exit?
  D  graceful stop of an idle container (long scaledown window): does it exit?
  E  spawn + immediate cancel (before any container): does a container start anyway (G5)?
  F  @enter that always crashes, cancel(terminate_containers=True) after 30 s: do boots stop (G4)?
"""
import json
import subprocess
import sys
import time

import modal

APP = "renderlab-x6-probe"
app = modal.App(APP)
image = modal.Image.debian_slim()
state = modal.Dict.from_name("renderlab-x6-probe", create_if_missing=True)
SMALL = dict(image=image, cpu=0.125, memory=128, retries=0)


@app.function(timeout=120, scaledown_window=300, **SMALL)
def slow(tag: str, seconds: float):
    state[tag + ":start"] = time.time()
    time.sleep(seconds)
    state[tag + ":end"] = time.time()
    return tag


@app.cls(timeout=60, scaledown_window=300, **SMALL)
class Crashy:
    @modal.enter()
    def boot(self):
        state["F:boots"] = state.get("F:boots", 0) + 1
        raise RuntimeError("probe: @enter always fails")

    @modal.method()
    def run(self):
        return "never"


def containers():
    out = subprocess.run(["modal", "container", "list", "--json"], capture_output=True, text=True, check=True)
    return sorted(r["container_id"] for r in json.loads(out.stdout or "[]") if r["app_name"] == APP)


def stop(cid, graceful):
    subprocess.run(["modal", "container", "stop", "--yes", *(["--graceful"] if graceful else []), cid],
                   capture_output=True, text=True, check=True)


def watch(seconds, step=5):
    seen = []
    end = time.time() + seconds
    while time.time() < end:
        seen.append({"t": round(time.time() - T0, 1), "containers": containers()})
        time.sleep(step)
    return seen


def wait_for(pred, seconds, step=2):
    end = time.time() + seconds
    while time.time() < end:
        v = pred()
        if v:
            return v
        time.sleep(step)
    return None


def stop_all():
    for cid in containers():
        stop(cid, graceful=False)
    wait_for(lambda: not containers(), 60)


def main():
    global T0
    T0 = time.time()
    state.clear()
    out = {}
    if ONLY == "F":
        return crash_case(out)
    slow_fn = modal.Function.from_name(APP, "slow")

    for case, terminate in (("A", False), ("B", True)):
        stop_all()
        call = slow_fn.spawn(case, 60)
        wait_for(lambda: state.get(case + ":start"), 90)
        before = wait_for(containers, 60) or []
        call.cancel(terminate_containers=terminate)
        after = watch(30)
        out[case] = {"terminate_containers": terminate, "running_before": before, "after_cancel": after,
                     "input_finished": state.get(case + ":end") is not None}
        save(out)

    stop_all()
    call = slow_fn.spawn("C", 25)
    wait_for(lambda: state.get("C:start"), 90)
    cid = wait_for(lambda: (containers() or [None])[0], 60)  # the list lags the input start
    out["C_list_lag"] = "container listed after input start" if cid else "never listed"
    stop(cid, graceful=True)
    t_stop = time.time()
    gone = wait_for(lambda: cid not in containers(), 90)
    out["C"] = {"container": cid, "input_finished": state.get("C:end") is not None,
                "exited_after_s": round(time.time() - t_stop, 1) if gone else None,
                "result": _result(call)}
    save(out)

    stop_all()
    slow_fn.remote("D", 1)  # leaves an idle container (scaledown 300 s)
    cid = wait_for(lambda: (containers() or [None])[0], 30)
    stop(cid, graceful=True)
    t_stop = time.time()
    gone = wait_for(lambda: cid not in containers(), 90)
    out["D"] = {"container": cid, "exited_after_s": round(time.time() - t_stop, 1) if gone else None}
    save(out)

    stop_all()
    call = slow_fn.spawn("E", 30)
    call.cancel()
    out["E"] = {"after_cancel": watch(60), "input_started": state.get("E:start") is not None}
    save(out)

    crash_case(out)


def crash_case(out):
    stop_all()
    crashy = modal.Cls.from_name(APP, "Crashy")()
    call = crashy.run.spawn()
    time.sleep(30)
    boots_at_cancel = state.get("F:boots", 0)
    call.cancel(terminate_containers=True)
    after = watch(120, step=10)
    out["F"] = {"boots_at_cancel": boots_at_cancel, "boots_120s_later": state.get("F:boots", 0),
                "after_cancel": after}
    save(out)
    stop_all()
    print(json.dumps(out, indent=1))


def save(out):
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)


OUT = sys.argv[1] if len(sys.argv) > 1 else "x6_probe_result.json"
ONLY = sys.argv[2] if len(sys.argv) > 2 else None  # "F": only the crash-loop case


def _result(call):
    try:
        return call.get(timeout=30)
    except Exception as exc:
        return type(exc).__name__


if __name__ == "__main__":
    sys.exit(main())
