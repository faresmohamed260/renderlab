"""Spend guard for owner-approved live GPU qualification runs (P3 item 5, 2026-12-12).

Why run 2 went $0.006 over its $0.40 cap (Modal `billing report --for today --resolution h --show-resources`,
hour 14:00 UTC, renderlab-render):
  A10G $0.2794 + memory $0.0723 + CPU $0.0534 = $0.4051. Each line divided by its list price gives the same
  ~1018 container-seconds (A10G $0.000275/s; 32 GiB x $0.00000222; 4 cores x $0.0000131), so the all-in rate is
  $0.000398/s ($1.43/h). The assumed $1.49/h was NOT too low. The overrun was container TIME, not price:
  GPUs stayed up between tests (keep-warm 300 s, CPU prep between runs) and the G6 fallback started 2 containers.
  Billing also lags: Modal reports full hours only, so the running hour is invisible until it ends.

So this guard never trusts the bill for the current hour. Each test is admitted only if its WORST case fits:
  worst = containers x (start limit + render limit + stop margin) x rate
with every container stopped and counted after the test (any container not planned is charged too). Spend =
billed full hours since the baseline, or the ledger's own charges for hours not yet billed, whichever is larger.

  python tools/gpu_budget.py open --cap 0.40          # baseline = today's billed total; ledger file created
  python tools/gpu_budget.py admit --name K1 --containers 1 --start 60 --render 115   # exit 2 = refused
  python tools/gpu_budget.py settle --name K1 --containers-seen 1 --seconds 74         # after stop + 0 left
  python tools/gpu_budget.py status
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

LEDGER = Path(os.environ.get("RENDERLAB_GPU_BUDGET_LEDGER", Path.home() / ".renderlab-gpu-budget.json"))
# Modal list prices (modal.com/pricing, read 2026-12-12) x renderlab-render resources (render_pool_app.py:
# gpu="A10G", cpu=4, memory=32768). Confirmed against the run-2 bill (see module docstring).
RATE_PER_S = 0.000275 + 4 * 0.0000131 + 32 * 0.00000222
# Container stop measured in run 2: `modal container stop` -> gone in 20.8 s (watchdog test W: 112.9 -> 133.7 s).
# Doubled because a stop is a request, not a guarantee.
STOP_MARGIN_S = 2 * 20.8
APP = "renderlab-render"


def worst_case(containers, start_s, render_s):
    return containers * (start_s + render_s + STOP_MARGIN_S) * RATE_PER_S


def spent(ledger, billed_now=None):
    """Spend so far: the bill (full hours only) vs our own charges; whichever is larger (billing lag)."""
    charged = sum(t.get("charged", t["worst"]) for t in ledger["tests"])
    billed = (billed_now - ledger["baseline"]) if billed_now is not None else 0.0
    return max(charged, billed)


def admit(ledger, name, containers, start_s, render_s, billed_now=None, live=0):
    """Returns (ok, reason). Refuses when a container is still up (unbounded cost) or the worst case does not fit."""
    if live:
        return False, f"{live} {APP} container(s) still running: stop and settle them first"
    if any(t["name"] == name and "charged" not in t for t in ledger["tests"]):
        return False, f"{name} already admitted and not settled"
    worst = worst_case(containers, start_s, render_s)
    used = spent(ledger, billed_now)
    if used + worst > ledger["cap"]:
        return False, f"refused: spent ${used:.4f} + worst ${worst:.4f} > cap ${ledger['cap']:.2f}"
    ledger["tests"].append({"name": name, "containers": containers, "worst": round(worst, 5), "at": time.time()})
    return True, f"admitted: spent ${used:.4f} + worst ${worst:.4f} <= cap ${ledger['cap']:.2f}"


def settle(ledger, name, containers_seen, seconds):
    """After the test's containers are stopped and 0 remain. Charges what was seen, never less than planned."""
    test = next((t for t in ledger["tests"] if t["name"] == name and "charged" not in t), None)
    if test is None:
        raise SystemExit(f"{name} is not an open admitted test")
    actual = containers_seen * (seconds + STOP_MARGIN_S) * RATE_PER_S
    test.update(containers_seen=containers_seen, seconds=seconds, charged=round(max(actual, test["worst"]), 5))
    if containers_seen > test["containers"]:
        test["unexpected_containers"] = containers_seen - test["containers"]
    return test


# ---- Modal (CLI; the owner's local Modal login) -------------------------------------------------------
def _modal(*args):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    return subprocess.run(["modal", *args], capture_output=True, text=True, env=env, timeout=120, check=True).stdout


def billed_today():
    rows = json.loads(_modal("billing", "report", "--for", "today", "--json"))
    return round(sum(float(r.get("cost", 0)) for r in rows), 4)


def live_containers():
    rows = json.loads(_modal("container", "list", "--json") or "[]")
    return sum(1 for r in rows if APP in json.dumps(r))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("open"); o.add_argument("--cap", type=float, required=True)
    a = sub.add_parser("admit"); a.add_argument("--name", required=True); a.add_argument("--containers", type=int, required=True)
    a.add_argument("--start", type=float, required=True, help="pool start limit, s"); a.add_argument("--render", type=float, required=True, help="pool render limit, s")
    s = sub.add_parser("settle"); s.add_argument("--name", required=True); s.add_argument("--containers-seen", type=int, required=True)
    s.add_argument("--seconds", type=float, required=True, help="first container start -> confirmed gone")
    sub.add_parser("status")
    args = p.parse_args(argv)
    if args.cmd == "open":
        ledger = {"cap": args.cap, "baseline": billed_today(), "opened": time.time(), "tests": []}
        LEDGER.write_text(json.dumps(ledger, indent=1))
        print(f"budget open: cap ${args.cap:.2f}, baseline billed today ${ledger['baseline']:.4f}, rate ${RATE_PER_S:.6f}/s")
        return 0
    ledger = json.loads(LEDGER.read_text())
    if args.cmd == "admit":
        ok, why = admit(ledger, args.name, args.containers, args.start, args.render, billed_today(), live_containers())
        LEDGER.write_text(json.dumps(ledger, indent=1))
        print(why)
        return 0 if ok else 2
    if args.cmd == "settle":
        if live_containers():
            print("containers still running: stop them before settling"); return 2
        test = settle(ledger, args.name, args.containers_seen, args.seconds)
        LEDGER.write_text(json.dumps(ledger, indent=1))
        print(json.dumps(test))
        return 0
    used = spent(ledger, billed_today())
    print(f"spent ${used:.4f} of ${ledger['cap']:.2f} ({len(ledger['tests'])} tests)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
