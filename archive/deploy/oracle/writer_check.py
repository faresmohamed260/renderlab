"""P7 5c check, run as user renderlab on renderlab-api (writer.env loaded for the Modal token):
compare the isolated Oracle job writer with the live Modal writer on read actions (QA account only), then
run ONE stubbed app_run through the Oracle writer. The GPU is stubbed: the writer is isolated (no render
queue) and its legacy GPU address is *.invalid, so the run must end before any GPU is contacted.
Prints statuses, counts and timings only.

  sudo -u renderlab bash -c 'set -a; . /etc/renderlab/writer.env; set +a; \
      /opt/renderlab/venv/bin/python writer_check.py source.png'
"""
import base64
import sys
import time
import uuid

sys.path.insert(0, "/opt/renderlab/writer/py")
import modal  # noqa: E402
from oracle_host import WriterClient  # noqa: E402

QA = "supabase:rashyleshocuvpgcooxy:548102c5-fd40-4d8a-9dd2-03bb4fc9b9f6"
oracle = WriterClient()
live = {n: modal.Function.from_name("renderlab-history", n, environment_name="main")
        for n in ("history_action", "history_inspect")}


def timed(fn, *a):
    t = time.perf_counter()
    out = fn(*a)
    return out, round((time.perf_counter() - t) * 1000)


print("writer stats:", oracle.http.get("/stats").json())
cat_o, ms_o = timed(oracle.function("history_inspect").remote, {"action": "app_catalog", "owner": QA})
cat_m, ms_m = timed(live["history_inspect"].remote, {"action": "app_catalog", "owner": QA})
print(f"catalog revision same: {cat_o['catalogRevision'] == cat_m['catalogRevision']}  apps {len(cat_o.get('apps', []))}"
      f"  oracle {ms_o} ms, modal {ms_m} ms")

lst_o, ms_o = timed(oracle.function("history_action").remote, {"action": "list", "owner": QA})
lst_m, ms_m = timed(live["history_action"].remote, {"action": "list", "owner": QA})
ids = lambda r: [x.get("id") for x in (r if isinstance(r, list) else r.get("runs", r.get("items", [])))]
print(f"QA run list: oracle {len(ids(lst_o))}, modal {len(ids(lst_m))}, same: {ids(lst_o) == ids(lst_m)}"
      f"  oracle {ms_o} ms, modal {ms_m} ms")
if ids(lst_o):
    rid = ids(lst_o)[0]
    get_o, ms_o = timed(oracle.function("history_action").remote, {"action": "get", "owner": QA, "id": rid})
    get_m, ms_m = timed(live["history_action"].remote, {"action": "get", "owner": QA, "id": rid})
    print(f"newest run get same: {get_o == get_m}  oracle {ms_o} ms, modal {ms_m} ms")

if len(sys.argv) > 1:
    image = {"name": "source.png", "type": "image/png", "data": base64.b64encode(open(sys.argv[1], "rb").read()).decode()}
    key = "p7-5c-stub-" + uuid.uuid4().hex
    job = {"action": "app_run", "owner": QA, "key": key,
           "request": {"appId": "remove-background", "values": {}, "files": {"image": [image]},
                       "catalogRevision": cat_o["catalogRevision"]}}
    t0 = time.perf_counter()
    call = oracle.function("history_action").spawn(job)
    print("stub run key:", key, "call:", call.object_id)
    while True:
        try:
            result = call.get()
            break
        except TimeoutError:
            time.sleep(1)
        except Exception as exc:  # noqa: BLE001
            result = {"raised": type(exc).__name__, "message": str(exc)[:200]}
            break
    status = result.get("status") if isinstance(result, dict) else type(result).__name__
    print(f"stub run ended in {time.perf_counter() - t0:.1f} s: status={status}"
          f" error={result.get('error') or result.get('message') if isinstance(result, dict) else ''}")
    view = oracle.function("history_action").remote({"action": "app_get", "owner": QA, "key": key})
    print("app_get after:", view.get("status") if isinstance(view, dict) else view)
    again = oracle.function("history_action").remote(job)  # same key: must not run again
    print("same key again:", again.get("status") if isinstance(again, dict) else again)
