"""One isolated synthetic creative action; interrupt only its verified GPU worker.
No replacement generation, archive deletion, or shared-volume mutation.
The journal must be new for dispatch; --inspect only recovers the original key.
"""
import argparse
import json
import subprocess
import sys
import time
import uuid
import os
import hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import modal
from managed_batch import owner_key, digest
from creative_routing import resolve

def read(v,p):
    try:return json.loads(b"".join(v.read_file(p)))
    except FileNotFoundError:return None

def containers():
    rows=json.loads(subprocess.check_output([sys.executable,"-m","modal","container","list","--json"],encoding="utf-8"))
    return [(c.get("App Name",c.get("app_name")),c.get("Container ID",c.get("container_id"))) for c in rows]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal",type=Path)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--execute",action="store_true")
    group.add_argument("--inspect",action="store_true")
    args=parser.parse_args()
    p=args.journal
    h=modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    g=modal.Volume.from_name("renderlab-inference-state",environment_name="main")

    def record(event,**kwargs):
        with p.open("a",encoding="utf-8") as f:
            f.write(json.dumps({"event":event,**kwargs})+"\n");f.flush();os.fsync(f.fileno())
        print(event,flush=True)
    if args.execute:
        assert not p.exists()
        assert not containers(), "Require idle services"
        assert read(g,"scratch-epoch.json") is None,"Require unused scratch"
        owner="qualification-creative-interruption-"+uuid.uuid4().hex
        key=uuid.uuid4().hex
        req={"appId":"create-image","variant":"lite","values":{"vgl_json":json.dumps({"short_description":"A synthetic yellow sphere on white."}),"width":1024,"height":1024,"seed":81,"steps":8},"files":{}}
        resolve(req)
        payload={"action":"app_run","owner":owner,"key":key,"request":req}
        with p.open("x",encoding="utf-8") as f:
            f.write(json.dumps({"event":"dispatch_intent","owner":owner,"key":key,"requestHash":digest(req)})+"\n");f.flush();os.fsync(f.fileno())
        c=h.spawn(payload)
        record("submitted",callId=c.object_id)
        claim_name=hashlib.sha256(owner_key(owner,key).encode()).hexdigest()
        claim_path="submission-keys/"+claim_name+".json"
        deadline=time.monotonic()+300
        while time.monotonic()<deadline:
            claim=read(g,claim_path)
            if claim and claim.get("phase")=="accepted":break
            time.sleep(.5)
        else:raise RuntimeError("No accepted claim; inspect original")
        job=claim["job_id"];epoch=claim["scratch_epoch"]
        record("accepted",jobId=job,epoch=epoch,claimName=claim_name)
        def require(ok, reason):
            if not ok:
                record("stop_guard_rejected",reason=reason)
                raise RuntimeError(reason)
        active=containers()
        targets=[cid for name,cid in active if name=="renderlab-inference"]
        require(len(targets)==1 and all(name in ("renderlab-inference","renderlab-history") for name,_ in active),"Cannot isolate worker")
        require(read(g,"receipts/"+job+".json") is None,"Job already terminal")
        for item in g.listdir("submission-keys"):
            name=item.path.rstrip("/").split("/")[-1]
            if name==claim_name+".json" or not name.endswith(".json"):continue
            other=read(g,"submission-keys/"+name)
            require(not other or other.get("scratch_epoch")!=epoch or other.get("phase")=="refused","Unrelated claim in epoch")
        require([cid for name,cid in containers() if name=="renderlab-inference"]==targets,"Target changed")
        require(read(g,"receipts/"+job+".json") is None,"Job already terminal")
        record("stop_intent",container=targets[0])
        subprocess.run([sys.executable,"-m","modal","container","stop","--yes",targets[0]],check=True)
        record("stop_acknowledged")
        # No waiting indefinitely on the original provider call. Inspect separately.
        return
    rows=[json.loads(line) for line in p.read_text().splitlines()]
    plan=rows[0];owner,key=plan["owner"],plan["key"]
    assert owner.startswith("qualification-creative-interruption-")
    assert sum(r["event"]=="dispatch_intent" for r in rows)==1
    assert any(r["event"]=="stop_acknowledged" for r in rows)
    a=next(r for r in rows if r["event"]=="accepted")
    job=a["jobId"]
    def action(name,**kw):return h.remote({"action":name,"owner":owner,**kw})
    v=action("app_get",key=key)
    assert v and v["route"]["requestHash"]==plan["requestHash"]
    r=v["result"]
    assert r and r["job"]==job
    rid=r["id"]
    record("before_recovery",status=v["status"],runId=rid,jobId=job)
    result=action("app_recover",key=key)
    assert result["route"]==v["route"] and result["result"]["id"]==rid and result["result"]["job"]==job
    status=result["status"]
    receipt=read(g,"receipts/"+job+".json")
    # Never manufacture failure or claim that uncommitted pixels survived.
    if status=="failed":
        assert receipt and receipt["status"]=="failed" and receipt.get("error",{}).get("code")=="worker_interrupted" and not receipt["outputs"]
        assert not result["result"]["outputs"]
    elif status=="succeeded":
        import base64
        for m in result["result"]["outputs"]:
            data=base64.b64decode(action("file",id=rid,file=m["file"])["data_base64"],validate=True)
            assert len(data)==m["size_bytes"] and hashlib.sha256(data).hexdigest()==m["sha256"]
    else:
        assert status in ("lost","expired","uncertain","recoverable","archive_pending","running"),status
    assert h.remote({"action":"app_get","owner":"unrelated-"+uuid.uuid4().hex,"key":key}) is None
    assert h.remote({"action":"get","owner":"unrelated-"+uuid.uuid4().hex,"id":rid}) is None
    assert read(g,"submission-keys/"+a["claimName"]+".json")["job_id"]==job
    assert [r["id"] for r in action("list")]==[rid]
    record("verified",status=status,jobId=job,runId=rid,receiptStatus=receipt.get("status") if receipt else None,receiptError=(receipt.get("error") or {}).get("code") if receipt else None)
    print("Original key and job preserved; synthetic evidence retained",flush=True)

if __name__=="__main__":main()
