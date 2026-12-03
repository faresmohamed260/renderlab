"""Operator qualification of the deployed native history service, one synthetic render."""
import base64
import hashlib
import subprocess
import sys
import time
import json
import uuid
from pathlib import Path
import modal

OWNER = "synthetic-history-qualification"
COLD = "--cold" in sys.argv
f = modal.Function.from_name("renderlab-history", "history_action", environment_name="main")
key = uuid.uuid4().hex
source = (Path(__file__).resolve().parent.parent / "workflow-registry/models/fibo-2/tests/fixtures/source.png").read_bytes()
request = {"action":"run","owner":OWNER,"key":key,"model_id":"fibo-2",
    "inputs":{"mode":"edit","vgl_json":{"edit_instruction":"Change the red rectangle to green."},"seed":42,"steps":4},
    "originals":[{"id":"source","kind":"image","name":"source.png","type":"image/png",
        "data_base64":base64.b64encode(source).decode()}],
    "bindings":[{"field":"images","index":0,"original_id":"source"}]}
print("Starting one synthetic render",flush=True)
call = f.spawn(request)
print("Native call:",call.object_id,flush=True)
result = call.get()
assert result["status"] == "succeeded",result["status"]
run = result["id"]
print("PASS: verified archive:",run,"job:",result["job"],flush=True)
assert f.remote({"action":"get","owner":OWNER,"id":run})["job"]==result["job"]
assert f.remote({"action":"get","owner":"unrelated-synthetic-owner","id":run}) is None
assert f.remote(request)["id"]==run
print("PASS: persistent metadata, owner isolation, duplicate action",flush=True)
recovered=f.remote({"action":"recover","owner":OWNER,"key":key})
assert recovered["job"]==result["job"]
print("PASS: existing action recovery",flush=True)
if COLD:
    # No other containers were running at the start of this qualification.
    # Use control-plane metadata only; never poll the inference HTTP endpoint.
    def containers():
        return json.loads(subprocess.check_output(
            [sys.executable,"-m","modal","container","list","--json"],
            encoding="utf-8"))
    deadline=time.monotonic()+420
    while containers():
        if time.monotonic()>=deadline:
            raise RuntimeError("Worker did not scale to zero; preserve archive")
        time.sleep(8)
    volume=modal.Volume.from_name("renderlab-inference-state",environment_name="main")
    try:
        list(volume.read_file("scratch-epoch.json"))
    except FileNotFoundError:
        pass
    else:
        raise RuntimeError("Scratch epoch remains; preserve archive")
    assert not any(e.path.rstrip("/").split("/")[-1]=="scratch-v1" for e in volume.listdir("/"))
    print("PASS: all Modal containers stopped and scratch batch absent",flush=True)
out=result["outputs"][0]["file"]
assert base64.b64decode(f.remote({"action":"file","owner":OWNER,"id":run,"file":"input-source.png"})["data_base64"])==source
output=base64.b64decode(f.remote({"action":"file","owner":OWNER,"id":run,"file":out})["data_base64"])
assert output.startswith(b"\x89PNG\r\n\x1a\n")
assert hashlib.sha256(output).hexdigest()==result["outputs"][0]["sha256"]
assert len(output)==result["outputs"][0]["size_bytes"]
print("PASS: original input and output retrieval from R2",flush=True)
assert f.remote({"action":"delete","owner":OWNER,"id":run}) is True
assert f.remote({"action":"get","owner":OWNER,"id":run}) is None
assert f.remote({"action":"file","owner":OWNER,"id":run,"file":out}) is None
print("PASS: history deletion",flush=True)
if COLD:
    # Native history invocations may start CPU history, but must not start inference.
    active=containers()
    if active:
        print("Active container metadata (after reads and delete):",json.dumps(active),flush=True)
        assert all("renderlab-history" in json.dumps(c) or "history_action" in json.dumps(c) for c in active), "Unexpected active container"
    print("PASS: archive read/delete completed without an active inference container",flush=True)
print("QUALIFIED",flush=True)
