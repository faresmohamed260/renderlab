"""FMEA layer B: isolated live fault checks on the Oracle API server (docs/architecture/RENDER-FMEA.md).

Runs with the job writer's own code and settings (real R2, real Postgres, real httpx/psycopg), never starts a
GPU or a Gemini call, and touches only test objects: R2 keys under v1/fmea-test/<run>/ and render_tasks rows
owned by "fmea-test" (closed at the end; the owner deletes them afterwards). Prints one JSON report.

  sudo -u renderlab bash -c 'set -a; . /etc/renderlab/writer.env; set +a; \
      /opt/renderlab/venv/bin/python fault_check.py static'
  ... fault_check.py seed      # before restarting renderlab-writer (F5)
  ... fault_check.py verify    # after the restart
"""
import json
import sys
import threading
import time
import uuid
from pathlib import Path

sys.path.insert(0, "/opt/renderlab/writer/py")
STATE = Path("/tmp/renderlab-fmea-seed.json")
OWNER = "fmea-test"


def _signer():
    import history_app
    return history_app._r2()


def check(name, ok, **detail):
    return {"check": name, "ok": bool(ok), **detail}


def static():
    import history_app
    from queue_db import render_queue
    from render_worker import render_key, staged_key, classify, StorageError
    results = []
    r2, run = _signer(), uuid.uuid4().hex
    prefix = f"v1/fmea-test/{run}/"

    # F21: atomic claim on real R2 (the worker's _put_new uses exactly this request).
    key, wins, barrier = prefix + "started.json", [], threading.Barrier(16)

    def claim(i):
        barrier.wait()
        status = r2.request("PUT", key, json.dumps({"worker": i}).encode(), "application/json",
                            timeout=60, create_only=True)[0]
        wins.append(status)
    threads = [threading.Thread(target=claim, args=(i,)) for i in range(16)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    results.append(check("F21 claim race on R2: exactly one winner", wins.count(200) == 1 and wins.count(412) == 15,
                         statuses={s: wins.count(s) for s in set(wins)}))

    # F13: waiter notes are create-only on real R2; the first observed cause is kept.
    task = uuid.uuid4().hex
    try:
        history_app._note_failure(r2, task, "timed_out")
        history_app._note_failure(r2, task, "not_published")
        body = r2.request("GET", render_key(task, "failure.json"), timeout=60)[1]
        results.append(check("F13 first failure note wins on R2", json.loads(body)["error"] == "timed_out"))
    finally:
        r2.request("DELETE", render_key(task, "failure.json"), timeout=60)

    # F26: R2 listing works against the real bucket (paged ListObjectsV2) and finds our test object.
    listed = r2.list_keys(prefix)
    results.append(check("F26 R2 listing", [k for k, _ in listed] == [key], count=len(listed)))
    r2.request("DELETE", key, timeout=60)
    results.append(check("cleanup: test prefix empty", r2.list_keys(prefix) == []))

    # F26: orphan reconciler, report-only pass on the real bucket and queue (deletes only settled tasks).
    report = history_app.render_orphans(signer=r2)
    results.append(check("F26 orphan reconciler runs", "tasks" in report, report=report))

    # Postgres dialect of the new queue methods (sqlite covers them offline): one test row, closed after.
    q = render_queue()
    t1 = uuid.uuid4().hex
    admitted = q.admit_direct(task_id=t1, job_id="fmea-" + t1, owner=OWNER, action_key="fmea-" + t1, pool="fibo-2",
                              input_ref=t1, owner_boot="fmea-boot-a")
    stages = [q.set_stage(t1, "gpu_accepted"), q.set_stage(t1, "claimed"), q.set_stage(t1, "rendering")]
    q.set_error(t1, json.dumps({"error": "timed_out"}))
    orphans = [r["id"] for r in q.orphaned_direct("fmea-boot-b")]
    mine = [r["id"] for r in q.orphaned_direct("fmea-boot-a")]
    released = q.release_direct(t1)
    closed, again = q.close_unstarted(t1), q.close_unstarted(t1)
    results.append(check("Postgres: admit/stage/orphan/release/close", admitted == "direct" and stages == [True, False, True]
                         and t1 in orphans and t1 not in mine and released and closed and not again and
                         q.task_phase(t1) == "settled", admitted=admitted, stages=stages, task=t1))

    # F4/F6: real httpx error from a writer socket that is not there.
    from oracle_host import WriterClient
    from async_jobs import unreachable, transport_failure
    try:
        WriterClient(socket="/tmp/renderlab-fmea-no-writer.sock").call("history_action", [{}])
        exc = None
    except Exception as e:  # noqa: BLE001
        exc = e
    results.append(check("F4 writer unreachable is classified as not sent", exc is not None and unreachable(exc)
                         and transport_failure(exc), error=type(exc).__name__))

    # F2: real psycopg error when the database cannot be reached -> named 503.
    import psycopg
    from auth_api import unavailable
    try:
        psycopg.connect("host=127.0.0.1 port=1 dbname=x user=x connect_timeout=3").close()
        exc = None
    except Exception as e:  # noqa: BLE001
        exc = e
    reply = unavailable(exc, "generic")
    results.append(check("F2 database unreachable is named", reply.status_code == 503 and
                         json.loads(reply.body).get("code") == "database_unavailable", error=type(exc).__name__))

    # F12: R2 host unreachable -> storage error, not a generic one.
    from r2_signing import Signer
    bad = Signer("0" * 32, "renderlab-test", "x", "y", host="r2.invalid")
    try:
        bad.request("PUT", "v1/x", b"x", "application/json", timeout=5)
        exc = None
    except OSError as e:
        exc = StorageError(f"Staging write failed ({type(e).__name__})")
    results.append(check("F12 storage unreachable is named", exc is not None and
                         classify(exc, "saving")["error"] == "storage_unavailable"))
    return results


def seed():
    """F5: a direct task owned by a writer process that no longer exists, request never published."""
    from queue_db import render_queue
    q, task = render_queue(), uuid.uuid4().hex
    assert q.admit_direct(task_id=task, job_id="fmea-" + task, owner=OWNER, action_key="fmea-" + task,
                          pool="fibo-2", input_ref=task, owner_boot="fmea-dead-boot") == "direct"
    STATE.write_text(json.dumps({"task": task, "seeded": time.time()}))
    return [check("F5 seeded orphan task", True, task=task)]


def verify():
    from queue_db import render_queue
    from render_worker import staged_key
    seeded = json.loads(STATE.read_text())
    task, q, r2 = seeded["task"], render_queue(), _signer()
    phase = q.task_phase(task)
    aborted = r2.request("HEAD", staged_key(task, "abort"), timeout=30)[0] == 200
    r2.request("DELETE", staged_key(task, "abort"), timeout=60)
    q.close_unstarted(task)  # no-op when recovery already closed it
    STATE.unlink()
    return [check("F5 restart closed the dead writer's unpublished task and aborted its GPU wait",
                  phase == "settled" and aborted, phase=phase, aborted=aborted,
                  seconds_since_seed=round(time.time() - seeded["seeded"], 1))]


CLEAN_STATE = Path("/tmp/renderlab-fmea-clean.json")


def _task_objects(r2, task, extra_output=False):
    from render_worker import render_key, staged_key
    out = render_key(task, "outputs/0.png")
    objects = {staged_key(task): b'{"inputs":[]}', render_key(task, "started.json"): b"{}",
               render_key(task, "accepted.json"): b"{}", out: b"png",
               render_key(task, "manifest.json"): json.dumps({"outputs": [{"key": out}]}).encode()}
    if extra_output:  # uploaded by a GPU that crashed before its manifest: no manifest names it
        objects[render_key(task, "outputs/1.png")] = b"png"
    for key, body in objects.items():
        assert r2.request("PUT", key, body, "application/octet-stream", timeout=60)[0] == 200
    return sorted(objects)


def _present(r2, keys):
    return [k for k in keys if r2.request("HEAD", k, timeout=30)[0] == 200]


def clean_seed():
    """F26 live: the reconciler on the real bucket and queue deletes a settled task's objects (including an
    output no manifest names) and never an active task's or an unowned one's. The active task is an open
    render_tasks row dated past the stuck limit, which the P2 alert reports: the same row checks alert delivery."""
    import history_app
    from queue_db import render_queue
    q, r2 = render_queue(), _signer()
    settled, active, unowned = (uuid.uuid4().hex for _ in range(3))
    for task in (settled, active):
        q.admit_direct(task_id=task, job_id="fmea-" + task, owner=OWNER, action_key="fmea-" + task, pool="fibo-2",
                       input_ref=task, owner_boot="fmea-clean")
    q.close_unstarted(settled)  # settled (outcome interrupted)
    with q.transaction() as db:  # active: open (dispatching) and older than the stuck alert limit (15 min)
        db.execute("UPDATE render_tasks SET created=created-1200 WHERE id=? AND owner=?", (active, OWNER))
    keys = {"settled": _task_objects(r2, settled, extra_output=True), "active": _task_objects(r2, active),
            "unowned": _task_objects(r2, unowned)}
    report = history_app.render_orphans(signer=r2, queue=q)
    left = {name: _present(r2, k) for name, k in keys.items()}
    CLEAN_STATE.write_text(json.dumps({"tasks": {"settled": settled, "active": active, "unowned": unowned},
                                       "keys": keys, "seeded": time.time()}))
    return [check("F26 reconciler deleted every object of the settled task (incl. unmanifested output)",
                  left["settled"] == [], left=left["settled"]),
            check("F26 reconciler kept every object of the active (open) task",
                  left["active"] == keys["active"], kept=len(left["active"])),
            check("F26 reconciler kept objects with no task row (only counted)",
                  left["unowned"] == keys["unowned"], kept=len(left["unowned"])),
            check("F26 report", report.get("failed") == 0, report=report),
            check("alert seed: open test task present", q.task_phase(active) == "dispatching", task=active)]


def clean_finish():
    """Remove this check's own test data: the active/unowned test objects and both test rows."""
    from queue_db import render_queue
    q, r2, state = render_queue(), _signer(), json.loads(CLEAN_STATE.read_text())
    for name in ("active", "unowned", "settled"):
        for key in state["keys"][name]:
            r2.request("DELETE", key, timeout=60)
    remaining = [k for name in state["keys"] for k in _present(r2, state["keys"][name])]
    # The writer's queue role has no DELETE on render_tasks (least privilege): the test rows are removed with
    # the admin connection afterwards (owner = 'fmea-test').
    with q.transaction() as db:  # the active row must stop holding a slot / raising the alert meanwhile
        db.execute("UPDATE render_tasks SET phase='settled', outcome='interrupted', finished=? "
                   "WHERE owner=? AND id=? AND phase='dispatching'", (time.time(), OWNER, state["tasks"]["active"]))
    CLEAN_STATE.unlink()
    return [check("cleanup: test objects removed, active test row closed", remaining == [] and
                  q.task_phase(state["tasks"]["active"]) == "settled", remaining=remaining,
                  rows_for_admin_delete=[state["tasks"]["settled"], state["tasks"]["active"]])]


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "static"
    out = {"static": static, "seed": seed, "verify": verify, "clean_seed": clean_seed,
           "clean_finish": clean_finish}[mode]()
    print(json.dumps({"mode": mode, "passed": sum(r["ok"] for r in out), "total": len(out), "results": out}))
    sys.exit(0 if all(r["ok"] for r in out) else 1)
