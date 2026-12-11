"""Opt-in live integration qualification for BiRefNet, including switching and private R2."""
import argparse
import base64
import hashlib
import io
import json
from datetime import datetime
import uuid
from pathlib import Path
from PIL import Image
import modal

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--execute",action="store_true",help="Run three paid synthetic jobs")
    p.add_argument("--recovery-evidence",action="store_true",help="Verify live committed output evidence and the native recover action")
    p.add_argument("--timing-only",action="store_true",help="Run one fast synthetic BiRefNet job and verify native timing")
    args=p.parse_args()
    if not args.execute:
        print("Dry run: one BiRefNet timing job" if args.timing_only else "Dry run: BiRefNet -> FIBO -> BiRefNet, verify and delete synthetic history only")
        return
    owner="qualification-birefnet-"+uuid.uuid4().hex
    print("Synthetic owner:",owner,flush=True)
    f=modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    source=(Path(__file__).resolve().parent.parent/"workflow-registry/models/birefnet/tests/fixtures/source.png").read_bytes()
    encoded=base64.b64encode(source).decode()
    runs=[]
    sequence=("birefnet",) if args.timing_only else ("birefnet","fibo-2","birefnet")
    for i,model in enumerate(sequence,1):
        if model=="birefnet":
            inputs={"workflow_id":"birefnet-remove-background","uploads":[{"input_id":"image","file_path":"source.png","content_type":"image/png","data_base64":encoded}]}
            originals=[{"id":"source","kind":"image","name":"source.png","type":"image/png","data_base64":encoded}]
        else:
            inputs={"mode":"generate","vgl_json":{"short_description":"A red cube on a white background."},"width":512,"height":512,"seed":42,"steps":4}
            originals=[]
        request={"action":"run","owner":owner,"key":str(i),"model_id":model,"inputs":inputs,"originals":originals}
        run=f.remote(request)
        print("Run",i,model,run["id"],run["status"],"job",run["job"],"seconds",run.get("seconds"),"total",run.get("total"),flush=True)
        assert run["status"]=="succeeded",run["status"]
        assert run["job"] and len(run["outputs"])==1
        runs.append((request,run))
        if args.recovery_evidence:
            from history_app import committed_recovery
            import tempfile
            with tempfile.TemporaryDirectory() as directory:
                proof=committed_recovery(owner,str(i),directory)
                assert proof and proof["id"]==run["job"] and len(proof["outputs"])==len(run["outputs"])
                assert proof["outputs"][0]["sha256"]==run["outputs"][0]["sha256"]
                print("PASS: production committed output bytes match verified R2 archive",proof["outputs"][0]["sha256"],flush=True)
            assert f.remote({"action":"recover","owner":owner,"key":str(i)})["id"]==run["id"]
            print("PASS: native recovery resolves the original accepted job",flush=True)
        if args.timing_only:
            v=modal.Volume.from_name("renderlab-inference-state",environment_name="main")
            receipt=json.loads(b"".join(v.read_file("receipts/"+run["job"]+".json")))
            start=datetime.fromisoformat(receipt["started_at"])
            end=datetime.fromisoformat(receipt["completed_at"])
            measured=(end-start).total_seconds()
            assert 0<measured and isinstance(run["seconds"],(float,int)) and abs(run["seconds"]-measured)<=0.051
            print("Native receipt timing",start.isoformat(),end.isoformat(),"seconds",measured,"history",run["seconds"],flush=True)
        out=run["outputs"][0]
        data=base64.b64decode(f.remote({"action":"file","owner":owner,"id":run["id"],"file":out["file"]})["data_base64"])
        assert len(data)==out["size_bytes"] and hashlib.sha256(data).hexdigest()==out["sha256"]
        if model=="birefnet":
            with Image.open(io.BytesIO(source)) as a,Image.open(io.BytesIO(data)) as b:
                assert a.size==b.size and b.mode=="RGBA"
                lo,hi=b.getchannel("A").getextrema()
                assert lo<128<hi
                print("Verified PNG",b.size,b.mode,"alpha",(lo,hi),flush=True)
            assert len(run["inputs"])==1
            file=run["inputs"][0]["file"]
            original=base64.b64decode(f.remote({"action":"file","owner":owner,"id":run["id"],"file":file})["data_base64"])
            assert original==source
        assert f.remote({"action":"get","owner":owner+"-other","id":run["id"]}) is None
        assert f.remote(request)["id"]==run["id"]
        print("Verified R2 bytes, owner isolation and idempotency",flush=True)
    assert len({run["job"] for _,run in runs})==len(sequence)
    for request,run in runs:
        assert f.remote({"action":"delete","owner":owner,"id":run["id"]}) is True
        assert f.remote({"action":"get","owner":owner,"id":run["id"]}) is None
    print("PASS: all managed renders and verified archives; synthetic media deleted",flush=True)

if __name__=="__main__":
    main()
