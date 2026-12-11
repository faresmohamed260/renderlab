"""P4 live check: cancel a QA render while it is still queued (opt-in, journaled, never re-sends).

Before: the operator sets the render pool's GPU count to 0 so the task stays queued (QA is the only
account on the render queue); after: restores it. Uses batch_cancel, the same call the API makes.

  python qualify_render_cancel.py --i-understand-this-uses-gpu --journal <new file> [--started]

--started: the pool is NOT paused; cancel is asked after the render left the queue and must be refused,
then the render finishes normally.
"""
import argparse
import base64
import json
import sys
import time
import uuid
from pathlib import Path

import modal

from render_stage import task_for

ROOT = Path(__file__).resolve().parent.parent
OWNER = "supabase:rashyleshocuvpgcooxy:548102c5-fd40-4d8a-9dd2-03bb4fc9b9f6"  # QA test account, API form


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--i-understand-this-uses-gpu", action="store_true", required=True)
    p.add_argument("--journal", required=True)
    p.add_argument("--started", action="store_true")
    args = p.parse_args()
    journal = Path(args.journal)
    if journal.exists():
        raise SystemExit("journal exists: never re-run a journaled check")
    key = "p4-cancel-" + uuid.uuid4().hex
    report = {"owner": OWNER, "key": key, "task": task_for(OWNER, key), "started_mode": args.started,
              "t": time.time()}
    save = lambda: journal.write_text(json.dumps(report, indent=1), encoding="utf-8")
    save()
    h = modal.Function.from_name("renderlab-history", "history_action", environment_name="main")
    waiter = modal.Function.from_name("renderlab-history", "render_wait", environment_name="main")
    cancel = modal.Function.from_name("renderlab-history", "batch_cancel", environment_name="main")
    catalog = h.remote({"action": "app_catalog", "owner": OWNER})
    src = ROOT / "workflow-registry/models/birefnet/tests/fixtures/source.png"
    request = {"appId": "remove-background", "values": {}, "catalogRevision": catalog["catalogRevision"],
               "files": {"image": [{"name": "source.png", "type": "image/png",
                                    "data": base64.b64encode(src.read_bytes()).decode()}]}}
    try:
        call = waiter.spawn({"action": "app_run", "owner": OWNER, "key": key, "request": request})
        report["callId"] = call.object_id
        save()
        t0 = time.monotonic()
        view = None
        for _ in range(60):  # until the run is recorded (writer saved it)
            time.sleep(2)
            view = h.remote({"action": "app_get", "owner": OWNER, "key": key})
            if view and view.get("result"):
                break
        report["recorded_after"] = round(time.monotonic() - t0, 1)
        time.sleep(25 if args.started else 3)  # started mode: let the dispatcher take it
        t1 = time.monotonic()
        report["cancel"] = cancel.remote(OWNER, key, view["route"]["requestHash"])
        report["cancel_seconds"] = round(time.monotonic() - t1, 2)
        save()
        final = call.get(timeout=900)
        report["waiter_status"] = final["status"]
        report["error"] = (final.get("result") or {}).get("error")
        report["repeat_cancel"] = cancel.remote(OWNER, key, view["route"]["requestHash"])
        report["app_get"] = h.remote({"action": "app_get", "owner": OWNER, "key": key})["status"]
        deleted = h.remote({"action": "app_delete", "owner": OWNER, "key": key,
                            "requestHash": view["route"]["requestHash"]})
        report["deleted"] = deleted["status"] == "deleted"
        want = "succeeded" if args.started else "canceled"
        report["ok"] = (report["waiter_status"] == want and report["app_get"] == want and report["deleted"]
                        and report["cancel"]["requested"] is (not args.started))
    except Exception as exc:
        report["failure"] = f"{type(exc).__name__}: {exc}"
        report["ok"] = False
    finally:
        save()
    print(json.dumps(report, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
