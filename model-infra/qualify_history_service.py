"""Operator qualification of the deployed native history service, one synthetic render."""
import base64
import json
import uuid
from pathlib import Path
import modal

OWNER = "synthetic-history-qualification"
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
out=result["outputs"][0]["file"]
assert base64.b64decode(f.remote({"action":"file","owner":OWNER,"id":run,"file":"input-source.png"})["data_base64"])==source
assert base64.b64decode(f.remote({"action":"file","owner":OWNER,"id":run,"file":out})["data_base64"]).startswith(b"\x89PNG\r\n\x1a\n")
print("PASS: original input and output retrieval from R2",flush=True)
assert f.remote({"action":"delete","owner":OWNER,"id":run}) is True
assert f.remote({"action":"get","owner":OWNER,"id":run}) is None
assert f.remote({"action":"file","owner":OWNER,"id":run,"file":out}) is None
print("PASS: history deletion",flush=True)
print("QUALIFIED",flush=True)
