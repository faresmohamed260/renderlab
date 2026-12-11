"""B5 (owner 2026-12-11): keep each Oracle Always Free server out of Oracle's "idle" state.

Oracle reclaims an Always Free VM when, over 7 days, CPU 95th percentile < 20% AND network < 20%.
This keeps the CPU side above the line: for BURN_MINUTES at the start of every hour one lowest-priority
busy loop runs (real work always wins: Nice=19, CPUWeight=1). Minutes where real work already keeps
the CPU busy are skipped. Every minute the CPU use is logged, so --report shows the 7-day p95 we reach.

  python3 keep_busy.py            run (systemd: renderlab-keepbusy.service)
  python3 keep_busy.py --report   7-day CPU p95 from the log (JSON)
Standard library only (system python3).
"""
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

BURN_MINUTES = 15          # per hour = 25% of samples; Oracle's p95 only needs > 5% above 20%
TARGET = 20.0              # Oracle's idle line (CPU % p95 over 7 days)
REAL_WORK = 30.0           # skip a burn minute when the last minute was already this busy
KEEP_SECONDS = 8 * 86400
LOG = Path(os.environ.get("STATE_DIRECTORY", "/var/lib/renderlab-keepbusy")) / "cpu.log"


def read_stat(text=None):
    """(total, busy_without_steal, steal) jiffies from /proc/stat's first line."""
    line = (text or Path("/proc/stat").read_text()).splitlines()[0].split()
    user, nice, system, idle, iowait, irq, softirq, steal = (int(x) for x in line[1:9])
    total = user + nice + system + idle + iowait + irq + softirq + steal
    return total, user + nice + system + irq + softirq, steal


def usage(before, after):
    """CPU % in the interval: (excluding hypervisor steal, including steal)."""
    dt = after[0] - before[0]
    if dt <= 0:
        return 0.0, 0.0
    busy = after[1] - before[1]
    steal = after[2] - before[2]
    return round(100 * busy / dt, 1), round(100 * (busy + steal) / dt, 1)


def p95(values):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def should_burn(minute_of_hour, last_usage):
    return minute_of_hour < BURN_MINUTES and last_usage < REAL_WORK


def report(lines, now, window=7 * 86400):
    rows = []
    for line in lines:
        parts = line.split()
        if len(parts) == 3 and float(parts[0]) >= now - window:
            rows.append((float(parts[1]), float(parts[2])))
    if not rows:
        return {"samples": 0}
    excl, incl = p95([r[0] for r in rows]), p95([r[1] for r in rows])
    return {"samples": len(rows), "days": round(len(rows) / 1440, 1), "p95_cpu": excl, "p95_cpu_with_steal": incl,
            "line": TARGET, "safe": excl > TARGET}


def _append(now, excl, incl):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"{int(now)} {excl} {incl}\n")


def _prune(now):
    try:
        keep = [l for l in LOG.read_text().splitlines() if l.split() and float(l.split()[0]) >= now - KEEP_SECONDS]
        tmp = LOG.with_suffix(".tmp")
        tmp.write_text("".join(l + "\n" for l in keep))
        tmp.replace(LOG)
    except FileNotFoundError:
        pass


def run():
    before, last = read_stat(), 0.0
    burner = None
    while True:
        burned = should_burn(time.gmtime().tm_min, last)
        if burned:
            burner = subprocess.Popen([sys.executable, "-c", "import time\nend=time.time()+55\nwhile time.time()<end: pass"])
        time.sleep(60 - time.time() % 60)
        if burner is not None:
            burner.wait()
            burner = None
        after = read_stat()
        excl, incl = usage(before, after)
        before = after
        now = time.time()
        # a minute we burned says nothing about real work; only an un-burned busy minute skips the next one
        last = 0.0 if burned else excl
        _append(now, excl, incl)
        if time.gmtime(now).tm_hour == 3 and time.gmtime(now).tm_min == 0:
            _prune(now)


if __name__ == "__main__":
    if "--report" in sys.argv:
        print(json.dumps(report(LOG.read_text().splitlines() if LOG.exists() else [], time.time())))
    else:
        run()
