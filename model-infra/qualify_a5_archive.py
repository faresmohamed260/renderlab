"""Opt-in archive interruption of one exact synthetic app call, never a replay."""
import argparse,base64,hashlib,io,json,random,time,uuid
from pathlib import Path
from PIL import Image
import modal
from managed_batch import owner_key,digest
from creative_routing import resolve
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--execute",action="store_true")
    ap.add_argument("--interrupt-synthetic-call",action="store_true")
    ap.add_argument("--journal",required=True)
    a=ap.parse_args()
    if not a.execute:return print("Dry run only; exact synthetic archive interruption")
    if not a.interrupt_synthetic_call:raise ValueError("Explicit synthetic interruption opt-in required")
    path=Path(a.journal)
    if path.exists():raise ValueError("Existing journal: never replay")
    owner="qualification-a5-archive-"+uuid.uuid4().hex
    key=str(uuid.uuid4())
    image=Image.frombytes("RGB",(640,640),random.Random(42).randbytes(640*640*3))
    buf=io.BytesIO();image.save(buf,"PNG");raw=buf.getvalue()
    request={"appId":"enhance-upscale","values":{"scale":"x4","creativity":4},"files":{"image":[{"name":"synthetic.png","type":"image/png","data":base64.b64encode(raw).decode()}]}}
    plan=resolve(request)
    row={"owner":owner,"key":key,"requestHash":digest(request),"phase":"planned"}
    def save():path.write_text(json.dumps(row,indent=2),encoding="utf-8")
    save()
    h=modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    hv=modal.Volume.from_name("renderlab-history-state",environment_name="main")
    gv=modal.Volume.from_name("renderlab-inference-state",environment_name="main")
    def read(v,p):
        try:return json.loads(b"".join(v.read_file(p)))
        except FileNotFoundError:return None
    def action(name,**kw):return h.remote({"action":name,"owner":owner,"key":key,**kw})
    claim_name=hashlib.sha256(owner_key(owner,key).encode()).hexdigest()
    row["phase"]="dispatching";save()
    call=h.spawn({"action":"app_run","owner":owner,"key":key,"request":request})
    row["callId"]=call.object_id;save();print("SUBMIT",key,flush=True)
    deadline=time.monotonic()+1200;interrupted=False;job=None
    while time.monotonic()<deadline:
        claim=read(gv,"submission-keys/"+claim_name+".json")
        if claim and claim.get("phase")=="accepted":
            job=claim["job_id"]
            if row.get("acceptedJob") is None:
                row["acceptedJob"]=job;save();print("ACCEPTED",job,flush=True)
            assert row["acceptedJob"]==job
            receipt=read(gv,"receipts/"+job+".json")
            if receipt and receipt.get("status")=="succeeded":
                evidence=read(gv,"recovery/"+job+".json")
                record=read(hv,"app-actions/"+owner_key(owner,key)+".json")
                ack=read(hv,"acks/"+job+".json")
                if ack:break
                assert evidence and evidence["job_id"]==job and evidence["epoch"]==claim["scratch_epoch"]
                assert record and record["owner"]==owner and record["key"]==key and record["route"]["requestHash"]==row["requestHash"]
                assert record["route"]["workflowId"]==plan["workflowId"]
                row.update(receipt=receipt,recoveryEvidence=evidence,interruptRequested=True);save()
                # Stop ONLY the exact synthetic native function call. The history
                # writer processes one input at a time; no app-wide stop.
                if read(hv,"acks/"+job+".json"):break
                call.cancel(terminate_containers=True)
                row["interruptAcknowledged"]=True;save();interrupted=True
                print("INTERRUPTED EXACT CALL",call.object_id,flush=True);break
        time.sleep(.25)
    else:raise TimeoutError("No recoverable output evidence; inspect original action")
    if not interrupted:
        result=call.get(timeout=180);row["phase"]=result["status"];save()
        raise RuntimeError("Archive completed before interruption; do not claim recovery")
    view=action("app_get");row["beforeRecovery"]={"status":view["status"],"route":view["route"],"runId":(view["result"] or {}).get("id")};save()
    assert view["status"] not in ("succeeded","deleted") and view["result"]
    assert view["result"]["job"]==job
    recovered=action("app_recover")
    run=recovered["result"];row.update(phase=recovered["status"],route=recovered["route"],runId=run["id"],jobId=run["job"]);save()
    assert recovered["status"]=="succeeded" and run["job"]==job and run["id"]==row["beforeRecovery"]["runId"]
    assert recovered["route"]==view["route"]==run["creative"]
    ack=read(hv,"acks/"+job+".json");assert ack and ack["job_id"]==job and ack["run_id"]==run["id"]
    assert len(run["inputs"])==1 and len(run["outputs"])==1
    for f in run["inputs"]+run["outputs"]:
        b=base64.b64decode(h.remote({"action":"file","owner":owner,"id":run["id"],"file":f["file"]})["data_base64"])
        assert len(b)==f["size_bytes"] and hashlib.sha256(b).hexdigest()==f["sha256"]
        if f in run["inputs"]:assert b==raw
        else:
            with Image.open(io.BytesIO(b)) as im:assert im.size==(2560,2560)
            assert f["sha256"]==row["recoveryEvidence"]["outputs"][0]["sha256"]
    row.update(archiveVerified=True,ack=ack);save()
    assert h.remote({"action":"delete","owner":owner,"id":run["id"]}) is True
    assert action("app_get")["status"]=="deleted"
    row["deleted"]=True;save();print("RECOVERED SAME ARCHIVE",job,run["id"],flush=True)
if __name__=="__main__":main()