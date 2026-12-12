"""P2 (owner 2026-12-11): email the owner when something on the Oracle servers needs attention.

Runs every 2 minutes on both servers (renderlab-alerts.timer). Each server checks its own services and the
other server's health address; renderlab-api also checks the job and render tables (read-only). One email per
change: new problems, problems that cleared, a reminder every 12 h while something stays broken, and each
failed GPU render once. Emails carry counts and names only: no prompts, owners, ids of people or secrets.
Sent through Resend with a send-only key in /etc/renderlab/alert.env. Without a key it only logs.

  python3 alerts.py            check, update state, email if needed
  python3 alerts.py --dry-run  check and print, change nothing, send nothing
"""
import json
import os
import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

STATE = Path(os.environ.get("STATE_DIRECTORY", "/var/lib/renderlab-alerts")) / "state.json"
REMIND_S = 12 * 3600
STUCK_S = 15 * 60
ROLES = {
    "api": {"daemons": ["renderlab-api", "renderlab-writer", "caddy", "renderlab-keepbusy"],
            "oneshots": ["renderlab-account", "renderlab-backup"],
            "timers": ["renderlab-account.timer", "renderlab-backup.timer"],
            "health": [("API (local)", "http://127.0.0.1:8000/health", 200),
                       ("prompt server", "https://10.0.0.208:8080/health", None)]},
    "prompt": {"daemons": ["renderlab-prep", "caddy", "renderlab-keepbusy"],
               "oneshots": ["renderlab-armretry"],
               "timers": [],
               "health": [("API (public)", "https://79-72-92-247.sslip.io/health", 200)]},
}
LABELS = {"renderlab-api": "API", "renderlab-writer": "job writer", "renderlab-prep": "prompt writer",
          "renderlab-account": "daily account pass", "renderlab-backup": "hourly history backup",
          "renderlab-keepbusy": "keep-busy", "renderlab-armretry": "Arm server retry", "caddy": "web front (Caddy)"}


def unit_problems(spec, run=subprocess.run):
    out = {}
    for unit in spec["daemons"] + spec["timers"]:
        state = run(["systemctl", "is-active", unit], capture_output=True, text=True).stdout.strip()
        if state != "active":
            out[f"unit:{unit}"] = f"{LABELS.get(unit.split('.')[0], unit)} is {state or 'unknown'}"
    for unit in spec["oneshots"]:
        if run(["systemctl", "is-failed", "--quiet", unit]).returncode == 0:
            out[f"unit:{unit}"] = f"{LABELS.get(unit, unit)}: last run failed"
    return out


# FMEA X3: free disk the writer can need at once. Each recording copies at most MAX_TOTAL_BYTES (256 MiB,
# render_record.py) into a temp folder, and the writer runs at most RENDERLAB_WRITER_THREADS (48,
# oracle_host.py) calls at once: below 48 x 256 MiB = 12 GiB free, a burst of recordings could fill the disk.
DISK_NEED = int(os.environ.get("RENDERLAB_WRITER_THREADS", "48")) * 256 * 1024 * 1024


def disk_problems(paths=("/", "/tmp"), statvfs=None, need=DISK_NEED):
    statvfs = statvfs or os.statvfs
    out = {}
    for path in paths:
        try:
            st = statvfs(path)
        except OSError:
            continue
        free = st.f_bavail * st.f_frsize
        if free < need:
            out[f"disk:{path}"] = f"Low disk space on {path}: {free // 2**30} GiB free (needs {need // 2**30} GiB)"
    return out


def health_problems(spec, opener=urllib.request.urlopen):
    out = {}
    insecure = ssl.create_default_context()
    insecure.check_hostname, insecure.verify_mode = False, ssl.CERT_NONE  # liveness only; nothing sent
    for name, url, want in spec["health"]:
        try:
            ctx = insecure if url.startswith("https://10.") else None
            code = opener(url, timeout=10, context=ctx).status
        except urllib.error.HTTPError as e:
            code = e.code
        except Exception as e:
            out[f"health:{name}"] = f"{name} not reachable ({type(e).__name__})"
            continue
        if (want is not None and code != want) or code >= 500:
            out[f"health:{name}"] = f"{name} answered {code}"
    return out


ACCESS_LOG = Path("/var/log/caddy/access.log")
WINDOW_S, MIN_REQ, ERR_SHARE, SLOW_P95_S = 600, 20, 0.05, 2.0


def traffic_problems(lines, now):
    """API errors/slowness over the last 10 min from Caddy's JSON access log (health checks excluded)."""
    durations, errors = [], 0
    for line in lines:
        try:
            d = json.loads(line)
            if d.get("ts", 0) < now - WINDOW_S or d.get("request", {}).get("uri", "").startswith("/health"):
                continue
            durations.append(float(d.get("duration", 0)))
            errors += int(d.get("status", 0)) >= 500
        except (ValueError, TypeError, AttributeError):
            continue
    out, n = {}, len(durations)
    if n >= MIN_REQ and errors >= 5 and errors / n >= ERR_SHARE:
        out["api:errors"] = f"API errors: {errors} of {n} requests failed in the last {WINDOW_S // 60} min"
    if n >= MIN_REQ:
        p95 = sorted(durations)[max(0, int(round(0.95 * n)) - 1)]
        if p95 > SLOW_P95_S:
            out["api:slow"] = f"API slow: 95% of requests under {p95:.1f} s (target < 0.5 s) in the last {WINDOW_S // 60} min"
    return out


def read_tail(path, max_bytes=2_000_000):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - max_bytes))
            return f.read().decode("utf-8", "replace").splitlines()[1:]
    except OSError:
        return None


def _connect(prefix_dsn, host, ca_pem, app):
    sys.path.insert(0, "/opt/renderlab/api")
    import tempfile
    import psycopg
    from psycopg.conninfo import conninfo_to_dict
    from db_ca import normalize_ca_pem
    from library_index import connection_config
    with tempfile.NamedTemporaryFile("w", encoding="ascii", suffix=".pem", delete=False) as f:
        f.write(normalize_ca_pem(ca_pem))
    ca = f.name
    dsn = os.environ[prefix_dsn]
    role = conninfo_to_dict(dsn)["user"].split(".")[0]
    return psycopg.connect(**connection_config(dsn, "rashyleshocuvpgcooxy", host, ca, role, app), autocommit=True)


def job_problems(now):
    """(conditions, events): stuck/uncertain jobs and renders; failed renders as one-off events."""
    conditions, events = {}, {}
    cut = now - STUCK_S
    try:
        with _connect("RENDERLAB_AUTH_JOB_DSN", os.environ["RENDERLAB_AUTH_JOB_DB_HOST"],
                      os.environ["RENDERLAB_AUTH_JOB_DB_CA_PEM"], "renderlab-alerts") as db:
            uncertain, stuck = db.execute("""SELECT count(*) FILTER (WHERE a.phase='uncertain'),
                    count(*) FILTER (WHERE a.phase IN ('dispatching','submitted') AND a.created < %s)
                FROM renderlab_jobs.attempts a
                WHERE a.seq=(SELECT MAX(b.seq) FROM renderlab_jobs.attempts b WHERE b.job_id=a.job_id)""",
                                          (cut,)).fetchone()
            if uncertain:
                conditions["jobs:uncertain"] = f"{uncertain} job(s) need recovery (uncertain; never auto-replayed)"
            if stuck:
                conditions["jobs:stuck"] = f"{stuck} job(s) unfinished for over {STUCK_S // 60} min"
    except Exception as e:
        conditions["db:jobs"] = f"job database check failed ({type(e).__name__})"
    try:
        from psycopg.conninfo import conninfo_to_dict
        q_host = conninfo_to_dict(os.environ["RENDERLAB_QUEUE_DSN"]).get("host", "")
        with _connect("RENDERLAB_QUEUE_DSN", q_host, os.environ["RENDERLAB_QUEUE_DB_CA_PEM"],
                      "renderlab-alerts") as db:
            for tid, pool, outcome in db.execute("""SELECT id, pool, outcome FROM renderlab_jobs.render_tasks
                    WHERE phase='settled' AND outcome IN ('failed','lost','interrupted') AND finished > %s""",
                                                 (now - 86400,)).fetchall():
                events[f"render:{tid}"] = f"GPU render {outcome} (pool {pool})"
            r_unc, r_stuck = db.execute("""SELECT count(*) FILTER (WHERE phase='uncertain'),
                    count(*) FILTER (WHERE phase IN ('queued','dispatching','submitted','rendered') AND created < %s)
                FROM renderlab_jobs.render_tasks""", (cut,)).fetchone()
            if r_unc:
                conditions["renders:uncertain"] = f"{r_unc} GPU render(s) uncertain (need recovery)"
            if r_stuck:
                conditions["renders:stuck"] = f"{r_stuck} GPU render(s) waiting or running for over {STUCK_S // 60} min"
            # FMEA X6 crash-loop breaker: one condition per broken pool, from its 2nd failed start in a row until
            # a GPU of that pool starts again (render_queue.BREAKER_FAILURES; not re-sent at every 10 min trial).
            for pool, fails, until in db.execute("""SELECT id, start_failures, paused_until
                    FROM renderlab_jobs.render_pools WHERE start_failures >= 2""").fetchall():
                when = (f"paused until {time.strftime('%H:%M UTC', time.gmtime(until))}" if until and until > now
                        else "next render is the trial start")
                conditions[f"gpu:breaker:{pool}"] = (f"GPU pool {pool}: {fails} failed starts in a row; new renders "
                                                     f"fail at once as 'GPU unavailable' ({when})")
    except Exception as e:
        conditions["db:renders"] = f"render queue check failed ({type(e).__name__})"
    return conditions, events


GPU_WATCH = Path(os.environ.get("RENDERLAB_GPU_WATCH_FILE", "/var/lib/renderlab/gpu-watch.json"))
GPU_WATCH_STALE_S = 5 * 60  # the watchdog runs every 60 s; five missed runs = it is not running


def gpu_watch_problems(now, path=GPU_WATCH):
    """FMEA X6: GPU containers the writer's watchdog stopped (nothing was waiting for them) are one-off
    events; a missing/old report or a failing listing is a condition (the detector itself is down)."""
    conditions, events = {}, {}
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"gpu:watch": "GPU container watchdog has not reported yet"}, events
    except (OSError, ValueError) as e:
        return {"gpu:watch": f"GPU container watchdog report unreadable ({type(e).__name__})"}, events
    t = report.get("t")
    if not isinstance(t, (int, float)) or now - t > GPU_WATCH_STALE_S:
        conditions["gpu:watch"] = "GPU container watchdog is not running"
    if report.get("errors"):
        conditions["gpu:watch-errors"] = f"GPU container watchdog failed ({', '.join(sorted(set(report['errors'])))})"
    for s in report.get("stopped") or []:
        cid, why = s.get("container"), s.get("reason")
        if isinstance(cid, str):
            events[f"gpu-stop:{cid}"] = f"Stopped a GPU container nothing was waiting for ({why})"
    return conditions, events


def plan(state, conditions, events, now):
    """Decide the email (or None) and the next state. Pure: no I/O."""
    old = state.get("conditions", {})
    sent_events = set(state.get("events", []))
    new = {k: v for k, v in conditions.items() if k not in old}
    cleared = {k: v["text"] for k, v in old.items() if k not in conditions}
    fresh_events = {k: v for k, v in events.items() if k not in sent_events}
    remind = bool(conditions) and now - state.get("last_sent", 0) >= REMIND_S
    nxt = {"conditions": {k: {"text": v, "since": old.get(k, {}).get("since", now)} for k, v in conditions.items()},
           "events": sorted((sent_events & set(events)) | set(fresh_events)),
           "last_sent": state.get("last_sent", 0)}
    if not (new or cleared or fresh_events or remind):
        return None, nxt
    lines = []
    if new or fresh_events:
        lines += ["NEW:"] + [f"  🔴 {t}" for t in list(new.values()) + list(fresh_events.values())]
    still = [v for k, v in conditions.items() if k not in new]
    if still:
        lines += ["STILL BROKEN:"] + [f"  🟠 {t} (since {time.strftime('%d %b %H:%M UTC', time.gmtime(nxt['conditions'][k]['since']))})"
                                      for k, t in conditions.items() if k not in new]
    if cleared:
        lines += ["FIXED:"] + [f"  🟢 {t}" for t in cleared.values()]
    n = len(conditions)
    subject = f"RenderLab: {n} problem{'s' if n != 1 else ''}" if n else "RenderLab: all clear"
    if fresh_events and not n:
        stops = sum(1 for k in fresh_events if k.startswith("gpu-stop:"))
        errors = len(fresh_events) - stops
        parts = ([f"{errors} GPU render error{'s' if errors != 1 else ''}"] if errors else []) + \
                ([f"stopped {stops} idle GPU{'s' if stops != 1 else ''}"] if stops else [])
        subject = "RenderLab: " + ", ".join(parts)
    nxt["last_sent"] = now
    return {"subject": subject, "text": "\n".join(lines) + "\n\nDashboard: http://127.0.0.1:8790 (on your PC)\n"}, nxt


def send(mail, host):
    key = os.environ.get("RESEND_API_KEY")
    if not key:
        print("no RESEND_API_KEY; not sent:", mail["subject"])
        return False
    body = json.dumps({"from": os.environ["ALERT_FROM"], "to": [os.environ["ALERT_TO"]],
                       "subject": f"{mail['subject']} [{host}]", "text": mail["text"]}).encode()
    req = urllib.request.Request("https://api.resend.com/emails", data=body, method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "renderlab-alerts"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return 200 <= r.status < 300


def main(dry_run=False):
    role = os.environ.get("RENDERLAB_ALERT_ROLE", "api")
    spec, now = ROLES[role], time.time()
    conditions = {**unit_problems(spec), **health_problems(spec), **disk_problems()}
    events = {}
    if role == "api":
        c, events = job_problems(now)
        conditions.update(c)
        c, e = gpu_watch_problems(now)
        conditions.update(c)
        events.update(e)
        lines = read_tail(ACCESS_LOG)
        if lines is None:
            conditions["api:log"] = "API request log not readable (error/speed checks off)"
        else:
            conditions.update(traffic_problems(lines, now))
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    mail, nxt = plan(state, conditions, events, now)
    print(json.dumps({"role": role, "problems": list(conditions.values()), "events": len(events),
                      "email": mail["subject"] if mail else None}))
    if dry_run:
        return 0
    if mail:  # not sent (no key yet, or Resend failed): keep the old state so the next run tries again
        try:
            if not send(mail, role):
                return 0
        except Exception as e:
            print("send failed:", type(e).__name__)
            return 1
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(nxt))
    return 0


if __name__ == "__main__":
    sys.exit(main(dry_run="--dry-run" in sys.argv))
