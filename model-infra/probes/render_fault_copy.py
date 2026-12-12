"""P3 GPU qualification G4/G7 (owner-approved 2026-12-12): the REAL render class on a real A10G with GPU + memory
snapshots, in an ephemeral app named renderlab-fmea-gpu, with one fault injected from outside the code:

  g4  F15: the R2 secret lacks the render keys -> @enter(snap=False) `attach` raises after every boot/restore
      (the container never accepts a task: Modal crash-loops it while the call stays pending)
  g7  F20: the R2 secret points at a storage account that does not exist -> the acceptance marker cannot be
      written, so the worker must report storage_unavailable without rendering or waiting

Nothing in render_pool_app.py changes: modal.App and modal.Secret.from_name are swapped only in this process.
The deployed renderlab-render app is untouched. Secrets are dummy values (no credentials).

  MODAL_IMAGE_BUILDER_VERSION=2025.06 python probes/render_fault_copy.py g4 TASK MAX_SECONDS
Spawns Render(pool="fibo-2").direct_batch([TASK]), prints {"call_id"} at once (the Oracle harness follows it
with the production _deliver), then waits for the call to end (result, error or cancel) up to MAX_SECONDS and
prints the outcome. The app stops when this script exits; check `modal app list` / `modal container list`."""
import json
import sys
import time
from pathlib import Path

import modal

case, task, max_seconds = sys.argv[1], sys.argv[2], float(sys.argv[3])
DUMMY = {"g4": {"R2_ACCOUNT_ID": "0" * 32, "R2_BUCKET_NAME": "renderlab-fault-probe"},
         "g7": {"R2_ACCOUNT_ID": "0" * 32, "R2_BUCKET_NAME": "renderlab-fault-probe",
                "R2_RENDER_ACCESS_KEY_ID": "fault-probe", "R2_RENDER_SECRET_ACCESS_KEY": "fault-probe"}}[case]
_App, _from_name = modal.App, modal.Secret.from_name
modal.App = lambda name, *a, **k: _App("renderlab-fmea-gpu", *a, **k)
modal.Secret.from_name = lambda name, *a, **k: modal.Secret.from_dict(DUMMY)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import render_pool_app  # noqa: E402  (registers the real Render class on the renamed app)

modal.App, modal.Secret.from_name = _App, _from_name
t0 = time.time()
with modal.enable_output(), render_pool_app.app.run():
    call = render_pool_app.Render(pool="fibo-2").direct_batch.spawn([task])
    print(json.dumps({"call_id": call.object_id, "app_id": render_pool_app.app.app_id, "t": t0}), flush=True)
    outcome = None
    while time.time() - t0 < max_seconds:
        try:
            outcome = {"result": call.get(timeout=5)}
            break
        except TimeoutError as exc:
            if type(exc) is not TimeoutError:
                outcome = {"error": type(exc).__name__, "detail": str(exc)[:200]}
                break
        except Exception as exc:
            outcome = {"error": type(exc).__name__, "detail": str(exc)[:200]}
            break
    if outcome is None:
        call.cancel()
        outcome = {"error": "probe_cap", "detail": "cancelled by the probe at its own cap"}
    print(json.dumps({"case": case, "seconds": round(time.time() - t0, 1), **outcome}), flush=True)
