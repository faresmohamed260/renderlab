"""P3 live GPU qualification harness (owner-approved 2026-12-12, cap $1.00). Runs ON the Oracle API host.

Submits through the real job layer exactly as the production API wires it (PostgresJobStore + RoutingTransport +
the local job writer socket), as an isolated test owner that no person signs in as, then follows the job with the
same status reads the browser makes. No production code is changed or switched. One JSON line per command.

  sudo systemd-run --quiet --wait --pipe -p User=renderlab -p EnvironmentFile=/etc/renderlab/api.env \
      -p WorkingDirectory=/opt/renderlab/api /opt/renderlab/venv/bin/python gpu_qual.py run --name g1-cold-1
  ... gpu_qual.py tasks            # render_tasks rows of the test owner
  ... gpu_qual.py delete_all       # delete every test job through the normal delete path
"""
import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, "/opt/renderlab/api")
TEST_OWNER = "supabase:{ref}:00000000-0000-4000-8000-000000000a11"
TERMINAL = {"succeeded", "failed", "canceled", "partial", "deleted"}


def store():
    from db_ca import normalize_ca_pem
    from oracle_api import production_env, validate_production_config
    os.environ.update(production_env(dict(os.environ)))
    pem = normalize_ca_pem(validate_production_config(os.environ))
    ca = Path("/tmp") / f"gpuqual-ca-{os.getpid()}.pem"
    ca.write_text(pem, encoding="ascii")
    from async_jobs import RoutingTransport
    from oracle_host import WriterClient
    from postgres_jobs import PostgresJobStore
    client = WriterClient()
    transport = RoutingTransport(lambda: client.function("history_action"), lambda: client.function("render_wait"))
    transport.local_poll = client.poll
    jobs = PostgresJobStore(dsn=os.environ["RENDERLAB_AUTH_JOB_DSN"], project_ref=os.environ["RENDERLAB_SUPABASE_REF"],
                            expected_host=os.environ["RENDERLAB_AUTH_JOB_DB_HOST"], ca_file=str(ca),
                            transport=transport, require_management_schema=True)
    return jobs, client, TEST_OWNER.format(ref=os.environ["RENDERLAB_SUPABASE_REF"])


def revision(client, owner):
    cat = client.function("history_inspect").remote({"action": "app_catalog", "owner": owner})
    return cat.get("catalogRevision") or cat.get("revision")


def task_ids(owner, key, count):
    from managed_batch import child_key
    from render_stage import task_for
    return [task_for(owner, key)] if count == 1 else [task_for(owner, child_key(owner, key, i)) for i in range(count)]


def watch(tasks):
    """First time (Oracle clock) each task's accepted.json / started.json / manifest.json is visible on R2:
    GPU acceptance delay = accepted - render_tasks.created, both on this host's clock (read-only key)."""
    import threading
    from r2_signing import Signer
    from render_worker import render_key
    e = os.environ
    r2 = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_READ_ACCESS_KEY_ID"], e["R2_READ_SECRET_ACCESS_KEY"])
    seen = {t: {} for t in tasks}

    def loop():
        end = time.time() + 900
        while time.time() < end and not all(len(v) == 3 for v in seen.values()):
            for t in tasks:
                for name in ("accepted.json", "started.json", "manifest.json"):
                    if name not in seen[t]:
                        try:
                            if r2.request("HEAD", render_key(t, name), timeout=10)[0] == 200:
                                seen[t][name] = round(time.time(), 2)
                                if name == "started.json":
                                    print("STARTED " + t, flush=True)  # G3: the caller stops the container now
                        except Exception:
                            pass
            time.sleep(0.25)
    threading.Thread(target=loop, daemon=True).start()
    return seen


def run(a):
    jobs, client, owner = store()
    key = f"gpuqual-{a.name}-{uuid.uuid4().hex[:8]}"
    values = {"seed": a.seed, "steps": a.steps, "width": a.size, "height": a.size}
    if a.instruction:
        values["instruction"] = a.instruction
    else:
        values["vgl_json"] = {"short_description": "a red ceramic cube on a wooden table, soft daylight"}
    request = {"appId": "create-image", "values": values, "files": {}, "catalogRevision": revision(client, owner),
               "variant": a.variant, **({"batchCount": a.count} if a.count > 1 else {})}
    tasks = task_ids(owner, key, a.count)
    seen = watch(tasks)
    t0 = time.time()
    view = jobs.submit({"action": "app_run", "owner": owner, "key": key, "request": request})
    jid, events, last = view["id"], [], None
    while True:
        view = jobs.status(owner, jid)
        state = (view["status"], (view.get("error") or {}).get("code"))
        if state != last:
            events.append({"t": round(time.time() - t0, 2), "status": state[0], "code": state[1]})
            last = state
        if view["status"] in TERMINAL or time.time() - t0 > a.timeout:
            break
        time.sleep(0.5)
    print(json.dumps({"name": a.name, "key": key, "job": jid, "tasks": tasks, "submitted": t0,
                      "elapsed": round(time.time() - t0, 2), "final": view["status"],
                      "error": view.get("error"), "runIds": len(view.get("runIds") or []), "events": events,
                      "r2_first_seen": seen}))


def tasks_cmd(a):
    """Writer env (queue DSN): render_tasks rows of the test owner, optionally only since a time."""
    from queue_db import render_queue
    owner = TEST_OWNER.format(ref=os.environ.get("RENDERLAB_SUPABASE_REF") or "rashyleshocuvpgcooxy")
    with render_queue().transaction() as db:
        rows = [dict(r) for r in db.execute("SELECT * FROM render_tasks WHERE owner=? AND created>=? ORDER BY created",
                                            (owner, a.since)).fetchall()]
    print(json.dumps({"owner_tasks": rows}))


def delete_all(_):
    jobs, _, owner = store()
    out = []
    for item in jobs.list_jobs(owner, limit=50)["items"]:
        try:
            v = jobs.delete(owner, item["id"], "gpuqual-delete-" + item["id"])
            for _ in range(120):
                v = jobs.status(owner, item["id"])
                if v["status"] in ("deleted", "failed"):
                    break
                time.sleep(1)
            out.append({"job": item["id"], "status": v["status"], "error": v.get("error")})
        except Exception as exc:  # reported, never hidden
            out.append({"job": item["id"], "error": type(exc).__name__, "detail": str(exc)[:160]})
    print(json.dumps({"deleted": out}))


def deliver_cmd(a):
    """Writer env: follow a fault-copy call (probes/render_fault_copy.py) with the production _deliver, exactly
    as the direct path does (start limit included), then remove the test markers it leaves on R2."""
    sys.path.insert(0, "/opt/renderlab/writer/py")
    import history_app
    from queue_db import render_queue
    from render_worker import render_key, staged_key
    signer, t0 = history_app._r2(), time.time()
    result, cause = history_app._deliver(signer, render_queue(), a.task, a.call, a.timeout,
                                         start_limit=a.limit or None)
    seconds = round(time.time() - t0, 1)
    left = {}
    for k in (staged_key(a.task, "abort"), staged_key(a.task), render_key(a.task, "accepted.json"),
              render_key(a.task, "failure.json")):
        if signer.request("HEAD", k, timeout=30)[0] == 200:
            left[k] = signer.request("DELETE", k, timeout=30)[0]
    print(json.dumps({"task": a.task, "seconds": seconds, "result": result, "cause": cause,
                      "test_objects_deleted": left}))


def purge_task(signer, task):
    """Delete every R2 object of a test task (staged request/abort + render outputs/markers). Returns the keys."""
    from render_worker import render_key, staged_key
    gone = []
    for prefix in (staged_key(task, "x")[:-1], render_key(task, "x")[:-1]):
        for k, _ in signer.list_keys(prefix):
            signer.request("DELETE", k, timeout=30)
            gone.append(k)
    return gone


def nodeerr_cmd(a):
    """Writer env, G2a (F17): the production render pool (renderlab-render, pool settings from the database)
    gets a request whose ComfyUI graph has one invalid node input. Expected: ComfyUI rejects it at /prompt,
    the worker reports render_error naming the node, nothing renders. No history, no job: GPU behaviour only."""
    sys.path.insert(0, "/opt/renderlab/writer/py")
    import modal
    import history_app
    from queue_db import render_queue
    from render_worker import staged_key
    task, signer, queue = uuid.uuid4().hex, history_app._r2(), render_queue()
    Render = modal.Cls.from_name("renderlab-render", "Render", environment_name="main")
    t0 = time.time()
    call = history_app._pool_worker(Render, queue.pool("fibo-2")).direct_batch.spawn([task]).object_id
    graph = {"1": {"class_type": "KSampler", "inputs": {"seed": 1, "steps": -5, "cfg": 1.0,
                                                         "sampler_name": "euler", "scheduler": "normal",
                                                         "denoise": 1.0}}}
    body = json.dumps({"version": 1, "task": task, "graph": graph, "inputs": []}, separators=(",", ":")).encode()
    assert signer.request("PUT", staged_key(task), body, "application/json", timeout=60)[0] == 200
    result, cause = history_app._deliver(signer, queue, task, call, 600)
    seconds = round(time.time() - t0, 1)
    print(json.dumps({"task": task, "call": call, "seconds": seconds, "result": result, "cause": cause,
                      "deleted": purge_task(signer, task)}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--name", required=True)
    r.add_argument("--count", type=int, default=1)
    r.add_argument("--instruction", default="")
    r.add_argument("--variant", default="lite")
    r.add_argument("--steps", type=int, default=4)
    r.add_argument("--size", type=int, default=1024)
    r.add_argument("--seed", type=int, default=7)
    r.add_argument("--timeout", type=int, default=900)
    t = sub.add_parser("tasks")
    t.add_argument("--since", type=float, default=0)
    sub.add_parser("delete_all")
    sub.add_parser("nodeerr")
    d = sub.add_parser("deliver")
    d.add_argument("--call", required=True)
    d.add_argument("--task", required=True)
    d.add_argument("--limit", type=float, default=0)
    d.add_argument("--timeout", type=float, default=600)
    a = p.parse_args()
    {"run": run, "tasks": tasks_cmd, "delete_all": delete_all, "deliver": deliver_cmd, "nodeerr": nodeerr_cmd}[a.cmd](a)
