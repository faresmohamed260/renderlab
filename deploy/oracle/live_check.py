"""P7 H7: after the switch, run as user renderlab on renderlab-api. Reads only, plus one library reconcile
(the library index is a projection of history; rebuilding it is safe and idempotent). Prints counts only.

  sudo -u renderlab /opt/renderlab/venv/bin/python live_check.py
"""
import sys
import time

sys.path.insert(0, "/opt/renderlab/writer/py")
from oracle_host import WriterClient  # noqa: E402

QA = "supabase:rashyleshocuvpgcooxy:548102c5-fd40-4d8a-9dd2-03bb4fc9b9f6"
w = WriterClient()
print("writer:", w.http.get("/stats").json())
t = time.perf_counter()
print("library reconcile:", w.function("history_action").remote({"action": "library_reconcile"}),
      f"({time.perf_counter() - t:.1f} s)")
cat = w.function("history_inspect").remote({"action": "app_catalog", "owner": QA})
print("catalog apps:", len(cat.get("apps", [])), "revision:", str(cat.get("catalogRevision"))[:12])
runs = w.function("history_action").remote({"action": "list", "owner": QA})
items = runs if isinstance(runs, list) else runs.get("runs", runs.get("items", []))
print("QA runs:", len(items))
