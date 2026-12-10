"""P4 M4 live canary: app runs through the render queue (waiter -> writer stage -> queue -> dispatcher ->
GPU pool -> recorder), for the QA account only. Opt-in, journaled before each call, never re-sends a call.

  python qualify_render_queue.py --i-understand-this-uses-gpu --journal <new file>

Checks: parallel runs succeed; each run's job is the task derived from (owner, key); output bytes match
their checksums; a repeat returns the same run without a new render; deletion uses the normal app_delete
path (render-queue proof). It does NOT remove v1/staged/ and v1/renders/ objects: run
qualify_render_pool.cleanup with the journal's task IDs afterwards (2026-12-10 canary: done, checked by HEAD).
"""
import argparse
import base64
import hashlib
import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import modal

from managed_batch import digest
from render_record import job_id
from render_stage import task_for

ROOT = Path(__file__).resolve().parent.parent
QA_OWNER = "548102c5-fd40-4d8a-9dd2-03bb4fc9b9f6"  # +a9 QA test account
sha = lambda b: hashlib.sha256(b).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--i-understand-this-uses-gpu", action="store_true", required=True)
    parser.add_argument("--journal", required=True)
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    journal = Path(args.journal)
    if journal.exists():
        raise SystemExit("journal exists: never re-run a journaled qualification")
    report = {"started": time.time(), "runs": []}

    def save():
        journal.write_text(json.dumps(report, indent=1), encoding="utf-8")

    history = modal.Function.from_name("renderlab-history", "history_action", environment_name="main")
    waiter = modal.Function.from_name("renderlab-history", "render_wait", environment_name="main")
    catalog = history.remote({"action": "app_catalog", "owner": QA_OWNER})
    source = ROOT / "workflow-registry/models/birefnet/tests/fixtures/source.png"
    image = {"name": "source.png", "type": "image/png", "data": base64.b64encode(source.read_bytes()).decode()}
    request = {"appId": "remove-background", "values": {}, "files": {"image": [image]},
               "catalogRevision": catalog["catalogRevision"]}
    try:
        rows = []
        for i in range(args.runs):
            key = "p4-canary-" + uuid.uuid4().hex
            rows.append({"key": key, "task": task_for(QA_OWNER, key), "phase": "dispatching"})
        report["runs"] = rows
        save()
        t0 = time.monotonic()
        calls = []
        for row in rows:  # journal first, then exactly one spawn per key
            calls.append(waiter.spawn({"action": "app_run", "owner": QA_OWNER, "key": row["key"], "request": request}))
            row["callId"] = calls[-1].object_id
            row["phase"] = "spawned"
            save()

        def wait(call):
            view = call.get(timeout=1800)
            return view, time.monotonic() - t0
        with ThreadPoolExecutor(len(calls)) as pool:
            results = list(pool.map(wait, calls))
        for row, (view, seconds) in zip(rows, results):
            run = view.get("result") or {}
            row.update(phase=view["status"], seconds=round(seconds, 1), runId=run.get("id"), job=run.get("job"))
            save()
            assert view["status"] == "succeeded", view["status"]
            assert run["job"] == job_id(row["task"]), "run job is not the derived task"
            assert len(run["outputs"]) == 1 and run["creative"] == view["route"]
            for f in run["inputs"] + run["outputs"]:
                b = base64.b64decode(history.remote({"action": "file", "owner": QA_OWNER, "id": run["id"],
                                                     "file": f["file"]})["data_base64"])
                assert sha(b) == f["sha256"] and len(b) == f["size_bytes"], "archive bytes mismatch"
            assert history.remote({"action": "app_get", "owner": QA_OWNER, "key": row["key"]}) == view
        report["parallel_seconds"] = round(max(s for _, s in results), 1)
        save()

        # Repeat of a finished action: same run, no new task or render.
        t1 = time.monotonic()
        again = waiter.remote({"action": "app_run", "owner": QA_OWNER, "key": rows[0]["key"], "request": request})
        report["repeat"] = {"same_run": again["result"]["id"] == rows[0]["runId"], "seconds": round(time.monotonic() - t1, 2)}
        save()
        assert report["repeat"]["same_run"]

        # Deletion through the normal app path (needs the render-queue proof).
        for row in rows:
            view = history.remote({"action": "app_delete", "owner": QA_OWNER, "key": row["key"],
                                   "requestHash": digest(request)})
            row["deleted"] = view["status"] == "deleted"
            save()
            assert row["deleted"]
        report["ok"] = True
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["ok"] = False
    finally:
        report["finished"] = time.time()
        save()
    print(json.dumps({k: v for k, v in report.items() if k != "runs"}, indent=1))
    print(json.dumps([{k: r.get(k) for k in ("phase", "seconds", "deleted")} for r in report["runs"]]))


if __name__ == "__main__":
    main()
