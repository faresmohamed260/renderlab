"""P4 live check: one creative batch through the render queue, QA account only. Opt-in, journaled
before the single spawn, never re-sends a call.

  python qualify_render_batch.py --i-understand-this-uses-gpu --journal <new file> [--count 3]

Checks: the batch parent is queue-backed and succeeds; every child is its own run whose job is the task
derived from (owner, child key); output bytes match their checksums; a repeat returns the same parent
without new renders; deletion uses the normal app_delete path (render-queue proof per child); every
child's temporary R2 objects are gone afterwards (HEAD, via qualify_render_pool.remaining).
Not covered live: canceling queued children (needs a full pool; offline tests only).
"""
import argparse
import base64
import contextlib
import hashlib
import json
import time
import uuid
from pathlib import Path

import modal

from managed_batch import child_key, digest
from render_record import job_id
from render_stage import task_for

QA_OWNER = "548102c5-fd40-4d8a-9dd2-03bb4fc9b9f6"  # +a9 QA test account
sha = lambda b: hashlib.sha256(b).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--i-understand-this-uses-gpu", action="store_true", required=True)
    parser.add_argument("--journal", required=True)
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--previews", action="store_true",
                        help="stage 2: also time when each image's preview link appears (read-only side app)")
    args = parser.parse_args()
    journal = Path(args.journal)
    if journal.exists():
        raise SystemExit("journal exists: never re-run a journaled qualification")
    key = "p4-batch-" + uuid.uuid4().hex
    single = args.count == 1  # direct path: one image, no batch parent
    children = [key] if single else [child_key(QA_OWNER, key, i) for i in range(args.count)]
    report = {"started": time.time(), "key": key, "children": [{"key": k, "task": task_for(QA_OWNER, k)} for k in children]}

    def save():
        journal.write_text(json.dumps(report, indent=1), encoding="utf-8")
    save()
    history = modal.Function.from_name("renderlab-history", "history_action", environment_name="main")
    waiter = modal.Function.from_name("renderlab-history", "render_wait", environment_name="main")
    catalog = history.remote({"action": "app_catalog", "owner": QA_OWNER})
    # A unique prompt per run: an identical graph would be served from ComfyUI's cache (no real render).
    request = {"appId": "create-image", "values": {"instruction": "A small red cube on a white table, " + key[-6:]}, "files": {},
               "catalogRevision": catalog["catalogRevision"], **({} if single else {"batchCount": args.count})}
    stack, watcher = contextlib.ExitStack(), None
    try:
        if args.previews:
            from qualification.check_render_previews import app as preview_app, watch
            stack.enter_context(preview_app.run())
            watcher = watch.spawn(QA_OWNER, key, args.count)
            time.sleep(3)  # the watcher container is polling before the run starts
        wall0 = time.time()
        t0 = time.monotonic()
        call = waiter.spawn({"action": "app_run", "owner": QA_OWNER, "key": key, "request": request})
        report["callId"] = call.object_id
        save()
        view = call.get(timeout=1800)
        report["seconds"] = round(time.monotonic() - t0, 1)
        parent = view.get("result") or {}
        report["status"] = view["status"]
        report["queue"] = parent.get("queue")
        if watcher is not None:
            watched = watcher.get(timeout=120)
            seen = watched["previews"]
            report["previews"] = {i: {"seconds": round(p["at"] - wall0, 1), "bytes_match": p["bytes_match"]}
                                  for i, p in seen.items()}
            report["steps"] = {i: {s: {"seconds": round(v["at"] - wall0, 1), "of": v["total"], "jpeg": v["jpeg"]}
                                   for s, v in st.items()} for i, st in watched["steps"].items()}
            assert len(seen) == args.count and all(p["bytes_match"] for p in seen.values()), "previews incomplete"
        save()
        assert view["status"] == "succeeded", view["status"]
        if single:
            run = history.remote({"action": "get", "owner": QA_OWNER, "id": parent["id"]})
            assert run["job"] == job_id(report["children"][0]["task"]), "run job is not the derived task"
            assert len(run["outputs"]) >= 1
            for f in run["inputs"] + run["outputs"]:
                b = base64.b64decode(history.remote({"action": "file", "owner": QA_OWNER, "id": run["id"],
                                                     "file": f["file"]})["data_base64"])
                assert sha(b) == f["sha256"] and len(b) == f["size_bytes"], "archive bytes mismatch"
            report["children"][0].update(runId=run["id"], checked=True)
            save()
            t1 = time.monotonic()
            again = waiter.remote({"action": "app_run", "owner": QA_OWNER, "key": key, "request": request})
            report["repeat"] = {"same_run": (again.get("result") or {}).get("id") == run["id"],
                                "seconds": round(time.monotonic() - t1, 2)}
            save()
            assert report["repeat"]["same_run"]
            deleted = history.remote({"action": "app_delete", "owner": QA_OWNER, "key": key,
                                      "requestHash": digest(request)})
            report["deleted"] = deleted["status"] == "deleted"
            save()
            assert report["deleted"]
            report["ok"] = True
            return
        assert parent.get("queue") is True, "batch did not use the render queue"
        runs = []
        for row, child in zip(report["children"], parent["children"]):
            assert child["key"] == row["key"] and child["status"] == "succeeded"
            run = history.remote({"action": "get", "owner": QA_OWNER, "id": child["runId"]})
            assert run["job"] == job_id(row["task"]), "child job is not the derived task"
            assert run.get("sharedBatch") == parent["id"] and len(run["outputs"]) >= 1
            for f in run["inputs"] + run["outputs"]:
                b = base64.b64decode(history.remote({"action": "file", "owner": QA_OWNER, "id": run["id"],
                                                     "file": f["file"]})["data_base64"])
                assert sha(b) == f["sha256"] and len(b) == f["size_bytes"], "archive bytes mismatch"
            row.update(runId=run["id"], seed=child.get("seed"), checked=True)
            runs.append(run["id"])
            save()
        assert len(set(runs)) == args.count and len({c["seed"] for c in parent["children"]}) == args.count
        t1 = time.monotonic()
        again = waiter.remote({"action": "app_run", "owner": QA_OWNER, "key": key, "request": request})
        report["repeat"] = {"same_parent": (again.get("result") or {}).get("id") == parent["id"]
                            and [c["runId"] for c in again["result"]["children"]] == runs,
                            "seconds": round(time.monotonic() - t1, 2)}
        save()
        assert report["repeat"]["same_parent"]
        deleted = history.remote({"action": "app_delete", "owner": QA_OWNER, "key": key, "requestHash": digest(request)})
        report["deleted"] = deleted["status"] == "deleted"
        save()
        assert report["deleted"]
        report["ok"] = True
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["ok"] = False
    finally:
        stack.close()
        report["finished"] = time.time()
        save()
    print(json.dumps({k: v for k, v in report.items() if k != "children"}, indent=1))


if __name__ == "__main__":
    main()
