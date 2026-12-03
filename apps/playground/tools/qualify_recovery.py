"""Opt-in isolated CPU/R2 interruption; actual adapter, synthetic committed GPU evidence.
No production volumes, inference credentials, GPU calls, or deployed service mutation.
"""
import base64,hashlib,json,os,sys,tempfile,uuid,subprocess
from pathlib import Path
from unittest.mock import patch
import modal
app=modal.App("renderlab-p6-isolated-recovery")
# Local-only construction avoids remote dependency declaration/import mismatch.
if modal.is_local():
    ROOT=Path(__file__).resolve().parents[3]
    sys.path.insert(0,str(ROOT/"model-infra"))
    import history_app as ha
    import action_bridge as a
    image=ha.image.add_local_file(Path(__file__).with_name("qualify_recovery_fault.mts"),"/registry/qualify_recovery_fault.mts").add_local_file(ROOT/"model-infra"/"history_app.py","/root/history-source.py")
    secret=ha.secrets[0]
else:
    image=modal.Image.from_registry("node:22.12.0-bookworm-slim",add_python="3.12")
    secret=modal.Secret.from_name("renderlab-r2",environment_name="main",required_keys=["R2_ACCOUNT_ID","R2_ACCESS_KEY_ID","R2_SECRET_ACCESS_KEY","R2_BUCKET_NAME"])
@app.function(image=image,secrets=[secret],cpu=1,memory=1024,timeout=180,serialized=True)
def isolated(op,p):
    import json,os,hashlib,base64,tempfile,subprocess
    from pathlib import Path
    from unittest.mock import patch
    from recovery_evidence import materialize_manifest
    import ast,re,uuid
    source=ast.parse(Path("/root/history-source.py").read_text())
    fn=next(n for n in source.body if isinstance(n,ast.FunctionDef) and n.name=="acknowledge_archive")
    ns={"Path":Path,"re":re,"uuid":uuid,"json":json,"os":os,"read_claim":lambda owner,key:(p["claimHash"],p["claim"])}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),"<isolated-ack>","exec"),ns)
    acknowledge_archive=ns["acknowledge_archive"]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);runs=root/"runs";runs.mkdir()
        if op=="fault":
            q={**p,"directory":str(runs)}
            r=subprocess.run(["node","--experimental-strip-types","qualify_recovery_fault.mts"],cwd="/registry",input=json.dumps(q),text=True,capture_output=True)
            lines=r.stdout.splitlines()
            if lines:print(lines[0],flush=True)
            r.check_returncode()
            answer=json.loads(lines[-1]);return {**answer,"id":answer["entry"]["id"],"status":answer["entry"]["status"]}
        e=p["entry"];folder=runs/e["id"];folder.mkdir()
        (folder/"meta.json").write_text(json.dumps(e))
        claim=p["claim"];receipt=p["receipt"];manifest=p["manifest"]
        env={**os.environ,"RENDERLAB_GPU_URL":"https://127.0.0.1:1","RENDERLAB_PREP_URL":"https://127.0.0.1:1","RENDERLAB_INFERENCE_TOKEN":"isolated","MODAL_KEY":"isolated","MODAL_SECRET":"isolated","RENDERLAB_HISTORY_DIR":str(runs)}
        def child(req):
            proc=subprocess.Popen(["node","--experimental-strip-types","server/history-service.ts"],cwd="/registry",env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="utf-8",bufsize=1)
            try:
                proc.stdin.write(json.dumps(req)+"\n");proc.stdin.flush()
                for line in proc.stdout:
                    m=json.loads(line)
                    if m.get("checkpoint"):
                        proc.stdin.write("committed\n");proc.stdin.flush()
                    elif "result" in m:
                        assert proc.wait()==0
                        return m["result"]
                    else:raise RuntimeError("Isolated history action failed")
                raise RuntimeError("No result")
            finally:
                if proc.poll() is None:proc.kill()
                proc.wait()
        owner=e["owner"];key=p["key"]
        if op=="recover":
            evidence=materialize_manifest(manifest,receipt,claim,lambda _: [base64.b64decode(p.get("output",p["image"]))],root)
            req={"action":"recover","owner":owner,"key":key,"job_id":e["job"],"committed_job":evidence}
            result=child(req)
            assert result["id"]==e["id"] and result["job"]==e["job"] and result["status"]=="succeeded"
            assert acknowledge_archive(req,result,directory=root/"acks",commit=lambda:None)
            new=json.loads((folder/"meta.json").read_text());ack=json.loads((root/"acks"/(e["job"]+".json")).read_text())
            for f in new["inputs"]+new["outputs"]:
                data=child({"action":"file","owner":owner,"id":e["id"],"file":f["file"]})
                expected=p.get("output",p["image"]) if f["file"].startswith("out-") else p["image"]
                assert base64.b64decode(data["data_base64"])==base64.b64decode(expected)
            return {"entry":new,"ack":ack,"id":new["id"],"status":"succeeded","mediaVerified":True}
        if op=="delete":
            (root/"acks").mkdir();(root/"acks"/(e["job"]+".json")).write_text(json.dumps(p["ack"]))
            assert child({"action":"delete","owner":owner,"id":e["id"]}) is True
            assert child({"action":"get","owner":owner,"id":e["id"]}) is None
            return True
        raise ValueError("Invalid isolated operation")

class Snapshot:
    def __init__(self,files):self.files=files
    def read_file(self,path):
        if path not in self.files:raise FileNotFoundError(path)
        return [json.dumps(self.files[path]).encode()]
    def iterdir(self,*args,**kw):return [type("Item",(),{"path":p}) for p in self.files]

def main():
    if "--execute" not in sys.argv:
        print("Dry run: isolated CPU and synthetic R2 fault/recovery; no GPU")
        return
    real="--real-evidence" in sys.argv
    if real:
        # Only the explicitly created synthetic BiRefNet qualification identity.
        p=json.loads(Path(os.environ["CHECKSUM_EVIDENCE"]).read_text())
        key,job,owner=p["key"],p["job"],p["owner"]
        assert owner=="qualification-checksum-"+key
        gateway=a.key_for(owner,key);ch=hashlib.sha256(gateway.encode()).hexdigest()
        assert p["claimHash"]==ch and p["gatewayKey"]==gateway
        claim,receipt,manifest=p["claim"],p["receipt"],p["manifest"]
        assert claim["phase"]=="accepted" and claim["job_id"]==receipt["id"]==manifest["job_id"]==job
        assert manifest["epoch"]==claim["scratch_epoch"] and len(manifest["outputs"])==1
        data=base64.b64decode(p["output"],validate=True)
        assert len(data)==manifest["outputs"][0]["size_bytes"] and hashlib.sha256(data).hexdigest()==manifest["outputs"][0]["sha256"]
        print("Real GPU receipt and exact output evidence",job,"source run",p["run"],flush=True)
    else:
        key=str(uuid.uuid4());job=str(uuid.uuid4());owner="qualification-p6-recovery-"+key
        gateway=a.key_for(owner,key);ch=hashlib.sha256(gateway.encode()).hexdigest()
        data=Path(__file__).with_name("p6-ref-0.png").read_bytes();encoded=base64.b64encode(data).decode()
        p={"key":key,"job":job,"owner":owner,"gatewayKey":gateway,"image":encoded,"claimHash":ch}
    print("Isolated test identity",key,job,flush=True)
    with app.run():
        call=isolated.spawn("fault",p);print("Fault call",call.object_id,flush=True);fault=call.get(timeout=150)
        e=fault["entry"];assert fault["partialWrite"] and e["status"]=="archive_pending" and not e["outputs"]
        print("PASS real R2 partial output hidden",e["id"],flush=True)
        if not real:
            epoch=uuid.uuid4().hex;claim={"phase":"accepted","job_id":job,"scratch_epoch":epoch}
            out={"job_id":job,"node_id":"6","name":"synthetic.png","type":"image","content_type":"image/png"}
            receipt={"id":job,"status":"succeeded","outputs":[out]}
            manifest={"version":1,"job_id":job,"epoch":epoch,"outputs":[{**out,"path":"synthetic.png","size_bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}]}
        p.update(entry=e,claim=claim,receipt=receipt,manifest=manifest)
        journal=Path(os.environ["P6_RECOVERY_JOURNAL"]);journal.write_text(json.dumps(p),encoding="utf-8")
        hp="runs/"+e["id"]+"/meta.json";h=Snapshot({hp:e});c=Snapshot({"submission-keys/"+ch+".json":claim,"receipts/"+job+".json":receipt})
        # Wrap only the native target and read-only volume fixtures. The production
        # action bridge executes the real journal/status/recover code unchanged.
        class Native:
            def spawn(self,req):
                assert req=={"action":"recover","owner":owner,"key":key}
                return isolated.spawn("recover",p)
        with tempfile.TemporaryDirectory() as td,patch.object(a,"ROOT",Path(td)),patch.object(a,"OWNER",owner),patch.object(a,"native",return_value=Native()),patch.object(modal.Volume,"from_name",side_effect=lambda name,**kw:h if name=="renderlab-history-state" else c):
            a.path_for(key).mkdir();a.save(a.path_for(key),{"actionId":key,"phase":"preparing_or_waiting","createdAt":a.now(),"runId":e["id"],"callId":call.object_id})
            assert a.status(key)[0]["phase"]=="recoverable"
            a.recover(key)
            recovered=modal.FunctionCall.from_id(a.load(key)["callId"]).get(timeout=150)
            assert recovered["mediaVerified"]
            h.files[hp]=recovered["entry"];h.files["acks/"+job+".json"]=recovered["ack"]
            view,_=a.status(key)
            assert view["phase"]=="succeeded" and view["jobId"]==job and view["runId"]==e["id"]
            print("PASS adapter same-job native recovery and exact R2 bytes",e["id"],job,flush=True)
        journal.write_text(json.dumps({**p,"entry":recovered["entry"],"ack":recovered["ack"]}),encoding="utf-8")
        assert isolated.remote("delete",{**p,"entry":recovered["entry"],"ack":recovered["ack"]})
        print("PASS isolated synthetic cleanup; zero GPU calls",flush=True)
if __name__=="__main__":main()
