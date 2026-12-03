"""Opt-in P4 native submission and committed-state smoke test."""
import base64,json,time,uuid
from pathlib import Path
import sys
if "--execute" not in sys.argv:
    print("Dry run: explicitly pass --execute for one paid synthetic Modal job.")
    raise SystemExit(0)
import action_bridge as a
a.OWNER="qualification-playground-"+uuid.uuid4().hex
a.ROOT=a.ROOT/"qualification"
key=str(uuid.uuid4());print("Synthetic owner/action",a.OWNER,key,flush=True)
b=(a.Path(__file__).resolve().parents[3]/"workflow-registry/models/birefnet/tests/fixtures/source.png").read_bytes()
payload={"modelId":"birefnet","modeId":"birefnet-remove-background","variant":"full","values":{},"files":{"image":[{"name":"source.png","type":"image/png","data":base64.b64encode(b).decode()}]}}
v=a.submit(key,payload);print("Submission",v,flush=True)
assert a.submit(key,payload)["actionId"]==key
try:
    a.submit(key,{**payload,"files":{"image":[{**payload["files"]["image"][0],"name":"changed.png"}]}})
    raise AssertionError("Changed payload was accepted")
except ValueError:pass
print("PASS duplicate and payload conflict",flush=True)
for i in range(60):
    v,active=a.status(key)
    print("Status",v["phase"],v["runId"],v["jobId"],bool(active),flush=True)
    if v["phase"]=="succeeded":
        out=v["outputs"][0]
        a.media(key,out["file"])
        print("PASS verified archive retrieval",flush=True)
        assert a.native().remote({"action":"delete","owner":a.OWNER,"id":v["runId"]}) is True
        print("PASS synthetic cleanup",flush=True)
        break
    if v["phase"] in ("failed","canceled","uncertain","recoverable"):raise RuntimeError("Incomplete: "+v["phase"])
    time.sleep(3)
else:raise RuntimeError("Observation deadline exceeded; do not resubmit")
