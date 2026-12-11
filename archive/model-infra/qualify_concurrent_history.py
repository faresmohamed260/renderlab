"""Opt-in simultaneous trusted history requests, then cold media read/delete."""
import argparse
import base64
import hashlib
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path
import modal

def containers():
    return json.loads(subprocess.check_output([sys.executable,"-m","modal","container","list","--json"],encoding="utf-8"))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--execute",action="store_true")
    if not p.parse_args().execute:
        print("Dry run: concurrent BiRefNet, FIBO, duplicate BiRefNet; cold retrieval and deletion")
        return
    if containers():
        raise RuntimeError("Require idle Modal containers")
    from inspect_scratch import inspect
    if inspect()["status"]!="no_batch":
        raise RuntimeError("Require clean scratch")
    f=modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    owner="qualification-concurrent-"+uuid.uuid4().hex
    src=(Path(__file__).resolve().parent.parent/"workflow-registry/models/birefnet/tests/fixtures/source.png").read_bytes()
    data=base64.b64encode(src).decode()
    b={"action":"run","owner":owner,"key":"background","model_id":"birefnet",
       "inputs":{"workflow_id":"birefnet-remove-background","uploads":[{"input_id":"image","file_path":"source.png","content_type":"image/png","data_base64":data}]},
       "originals":[{"id":"source","kind":"image","name":"source.png","type":"image/png","data_base64":data}]}
    g={"action":"run","owner":owner+"-other","key":"generate","model_id":"fibo-2",
       "inputs":{"mode":"generate","vgl_json":{"short_description":"A red cube on a white background."},"width":512,"height":512,"seed":42,"steps":4},"originals":[]}
    calls=[f.spawn(r) for r in (b,g,b)]
    print("Simultaneously outstanding native calls:",[c.object_id for c in calls],flush=True)
    results=[c.get(timeout=480) for c in calls]
    a,z,dup=results
    print("Completed:",[(r["id"],r["job"],r["status"]) for r in results],flush=True)
    assert all(r["status"]=="succeeded" for r in results)
    assert a["id"]==dup["id"] and a["job"]==dup["job"] and a["job"]!=z["job"]
    assert f.remote({"action":"get","owner":g["owner"],"id":a["id"]}) is None
    print("PASS: two unique jobs, duplicate coalesced, separate owners",flush=True)
    deadline=time.monotonic()+420
    while containers():
        if time.monotonic()>=deadline:
            raise RuntimeError("Idle shutdown deadline exceeded; preserve test archives")
        time.sleep(8)
    assert inspect()["status"]=="no_batch"
    print("PASS: zero containers and reclaimed scratch",flush=True)
    def gpu_off():
        assert not any(c.get("App Name",c.get("app_name"))=="renderlab-inference" for c in containers())
    for req,result in ((b,a),(g,z)):
        for item in result["outputs"]:
            out=base64.b64decode(f.remote({"action":"file","owner":req["owner"],"id":result["id"],"file":item["file"]})["data_base64"])
            assert len(out)==item["size_bytes"] and hashlib.sha256(out).hexdigest()==item["sha256"]
            gpu_off()
        if req is b:
            inp=result["inputs"][0]["file"]
            assert base64.b64decode(f.remote({"action":"file","owner":owner,"id":a["id"],"file":inp})["data_base64"])==src
            gpu_off()
        assert f.remote({"action":"delete","owner":req["owner"],"id":result["id"]}) is True
        assert f.remote({"action":"get","owner":req["owner"],"id":result["id"]}) is None
        assert f.remote({"action":"file","owner":req["owner"],"id":result["id"],"file":result["outputs"][0]["file"]}) is None
        gpu_off()
    print("PASS: cold archive read/delete, checksum and owner isolation; inference remained off",flush=True)

if __name__=="__main__":
    main()