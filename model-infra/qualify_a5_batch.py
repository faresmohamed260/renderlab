"""Opt-in A5 app-based batch, durable cancel and recovery qualification. Synthetic owner only.

No automatic replay. Journal records exact parent keys before spawning.
Controlled GPU stop requires an explicit flag, exact worker identity and sole synthetic outstanding claim. It is not a physical host outage.
"""
import argparse,base64,hashlib,json,os,subprocess,sys,time,uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import modal
from managed_batch import owner_key,child_key,digest
from creative_routing import resolve
ROOT=Path(__file__).resolve().parent.parent
OWNER="qualification-a5-batch-"+uuid.uuid4().hex
TERMINAL={"succeeded","partial","failed","canceled","recoverable"}
sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--execute",action="store_true");ap.add_argument("--case",choices=["full-generate","full-edit","cancel","interrupt"],required=True);ap.add_argument("--journal",required=True);ap.add_argument("--stop-synthetic-worker",action="store_true");args=ap.parse_args()
    if not args.execute:print("Dry run only");return
    journal=Path(args.journal)
    if journal.exists():raise RuntimeError("Existing journal; inspect original action, never replay")
    kind=args.case
    if kind=="interrupt" and not args.stop_synthetic_worker:raise ValueError("Explicit controlled synthetic worker-stop flag required")
    key=str(uuid.uuid4());row={"case":kind,"owner":OWNER,"key":key,"phase":"planned"}
    def save():journal.write_text(json.dumps(row,indent=2),encoding="utf-8")
    save()
    h=modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    vol=modal.Volume.from_name("renderlab-history-state",environment_name="main")
    claims=modal.Volume.from_name("renderlab-inference-state",environment_name="main")
    def read(v,path):
        try:return json.loads(b"".join(v.read_file(path)))
        except FileNotFoundError:return None
    def action(action,**kw):return h.remote({"action":action,"owner":OWNER,"key":key,**kw})
    def parent():return read(vol,"batches/"+owner_key(OWNER,key)+".json")
    def stop_worker(claim,claim_name):
        # Stop only a committed current scratch worker whose sole unresolved
        # accepted claim belongs to this synthetic action. No app-wide stop.
        marker=read(claims,"scratch-epoch.json")
        if not marker or marker.get("epoch")!=claim.get("scratch_epoch") or marker.get("reclaiming") or marker.get("quarantining"):raise RuntimeError("Cannot establish current scratch worker")
        worker=marker.get("worker")
        if not isinstance(worker,str) or not worker.startswith("ta-"):raise RuntimeError("Missing exact worker ID")
        paths=[str(x.path).lstrip("/") for x in claims.iterdir("submission-keys") if str(x.path).endswith(".json")]
        def outstanding(path):
            c=read(claims,path)
            if not c or c.get("scratch_epoch")!=marker["epoch"]:return False
            if c.get("phase")=="reserved":return True
            if c.get("phase")!="accepted":return False
            return not read(claims,"receipts/"+c["job_id"]+".json")
        with ThreadPoolExecutor(max_workers=12) as pool:
            pending=[path for path,open_claim in zip(paths,pool.map(outstanding,paths)) if open_claim]
        if pending!=[claim_name]:raise RuntimeError("Other or no unresolved claims; refuse worker stop")
        containers=json.loads(subprocess.check_output([sys.executable,"-m","modal","container","list","--env","main","--json"],text=True,encoding="utf-8"))
        if not any(c["Container ID"]==worker and c["App Name"]=="renderlab-inference" for c in containers):raise RuntimeError("Exact inference worker not active")
        # A completed job is not a valid interruption target.
        if read(claims,"receipts/"+claim["job_id"]+".json") or read(claims,"scratch-epoch.json")!=marker:raise RuntimeError("Synthetic job settled or worker changed")
        row["workerBefore"]=worker;row["epochBefore"]=marker["epoch"];row["soleOutstandingClaim"]=claim_name;row["stopRequested"]=True;save()
        subprocess.run([sys.executable,"-m","modal","container","stop","--yes",worker],check=True,timeout=45)
        row["workerStopAcknowledged"]=True;save()
        print("CONTROLLED WORKER STOP",worker,flush=True)
    mode="edit" if kind=="full-edit" else "generate"
    variant="full" if kind.startswith("full") else "lite"
    count=2 if kind.startswith("full") else 4
    inputs={"mode":mode,"instruction":"A geometric blue cube on a clean white studio background.","seed":42,"steps":4 if kind.startswith("full") else 8}
    originals=[]
    if mode=="edit":
        ref=(ROOT/"apps/playground/tools/p6-ref-0.png").read_bytes()
        mask=(ROOT/"apps/playground/tools/p6-mask.png").read_bytes()
        enc=lambda b:base64.b64encode(b).decode()
        inputs.update(images=[enc(ref)],mask=enc(mask))
        originals=[{"id":"images-1","kind":"image","name":"synthetic-reference.png","type":"image/png","data_base64":enc(ref)},{"id":"mask-1","kind":"image","name":"synthetic-mask.png","type":"image/png","data_base64":enc(mask)}]
    else:inputs.update(width=1536 if kind in ("cancel","interrupt") else 512,height=1024 if kind in ("cancel","interrupt") else 512)
    values={k:v for k,v in inputs.items() if k not in ("mode","images","mask")}
    files={}
    if mode=="edit":
        files={"images":[{"name":originals[0]["name"],"type":"image/png","data":originals[0]["data_base64"]}],
               "mask":[{"name":originals[1]["name"],"type":"image/png","data":originals[1]["data_base64"]}]}
    request={"appId":"edit-image" if mode=="edit" else "create-image","variant":variant,"batchCount":count,"values":values,"files":files}
    # Long-running cases use the real natural-prompt preparation; normal
    # batches exercise the same shared preparation and archive path.
    planned=resolve(request)
    originals=planned["modelRequest"]["originals"]
    req={"action":"app_run","owner":OWNER,"key":key,"request":request}
    row.update(phase="dispatching",parentId=owner_key(OWNER,key),variant=variant,count=count,requestHash=digest(request));save()
    call=h.spawn(req);row["callId"]=call.object_id;save();print("SUBMIT",kind,key,flush=True)
    previous=None;cancel_sent=False;deadline=time.monotonic()+1200
    while time.monotonic()<deadline:
        p=parent()
        if p:
            snapshot=[p["status"],[c["status"] for c in p["children"]]]
            if snapshot!=previous:
                row["parent"]=p;save();print("STATE",snapshot,flush=True);previous=snapshot
            if kind in ("cancel","interrupt") and not cancel_sent and p["status"]=="running":
                ck=child_key(OWNER,key,0)
                gateway=sha(json.dumps([OWNER,ck],separators=(",",":")).encode())
                claim_name="submission-keys/"+sha(gateway.encode())+".json"
                claim=read(claims,claim_name)
                if claim and claim.get("phase")=="accepted" and not read(claims,"receipts/"+claim["job_id"]+".json"):
                    row["acceptedJob"]=claim["job_id"];save()
                    if kind=="interrupt":
                        print("ACCEPTED_SYNTHETIC_JOB",claim["job_id"],flush=True)
                        stop_worker(claim,claim_name)
                        cancel_sent=True
                    else:
                        cancel=modal.Function.from_name("renderlab-history","batch_cancel",environment_name="main")
                        result=cancel.remote(OWNER,key);assert result["requested"],result
                        row["cancel"]=result;save()
                        relay=ROOT/"apps/playground/tools/live-relay.mts"
                        response=subprocess.run(["node","--experimental-strip-types",str(relay)],input=json.dumps({"jobId":claim["job_id"],"workflowId":"fibo-generate","op":"cancel"}),capture_output=True,text=True,timeout=25)
                        if response.returncode==0:
                            row["gpuCancel"]=json.loads(response.stdout);save()
                        print("CANCEL COMMITTED",row.get("gpuCancel"),flush=True)
                        cancel_sent=True
            if p["status"] in TERMINAL:break
        try:call.get(timeout=0)
        except (TimeoutError,modal.exception.TimeoutError):pass
        except Exception:
            row["callFailed"]=True;save();break
        time.sleep(2)
    else:raise TimeoutError("Original batch did not settle; do not replay")
    if kind=="interrupt":
        assert row.get("workerStopAcknowledged") and row.get("acceptedJob")
        try:p=call.get(timeout=120)["result"]
        except Exception:p=parent()
        row["beforeRecovery"]=p;save()
        # Explicit recovery, using the existing child key only.
        view=action("app_recover");p=view["result"];assert p["creative"]==view["route"];row["parent"]=p;row["phase"]=p["status"];save()
        first=p["children"][0];assert first["jobId"]==row["acceptedJob"]
        # An interrupted render without a committed receipt must remain
        # guarded, rather than be re-rendered or declared archived.
        if p["status"]=="recoverable" and first["status"] in ("lost","uncertain"):
            assert first["creative"]==p["creative"]
            assert all(c["status"]=="skipped" and not c["runId"] and not c["jobId"] for c in p["children"][1:])
            assert not read(claims,"receipts/"+first["jobId"]+".json")
            assert not read(vol,"acks/"+first["jobId"]+".json")
            archive=action("batch_archive_inspect")
            assert not archive["shared"] and all(not c["objects"] for c in archive["children"])
            try:action("batch_delete")
            except ValueError:pass
            else:raise AssertionError("Unverified lost action was deletable")
            row.update(verified=True,retained=True,guardedDeletionRejected=True,archive=archive);save()
            print("FAIL-CLOSED INTERRUPTION VERIFIED; retained evidence",flush=True)
            return
        assert p["status"] in ("failed","partial","canceled"),p
        assert first["status"] in ("failed","succeeded","canceled")
        assert all(c["status"]=="skipped" and not c["runId"] for c in p["children"][1:]),p
        receipt=read(claims,"receipts/"+first["jobId"]+".json")
        ack=read(vol,"acks/"+first["jobId"]+".json")
        assert receipt and ack and receipt["id"]==ack["job_id"]==first["jobId"] and ack["run_id"]==first["runId"] and ack["status"]==first["status"]
        row["receipt"]=receipt;row["archiveAck"]=ack
        marker=read(claims,"scratch-epoch.json")
        row["workerAfter"]=marker.get("worker") if marker else None
        assert row["workerAfter"]!=row["workerBefore"],"Original GPU worker still recorded"
        assert first["creative"]==p["creative"] and action("get",id=first["runId"])["creative"]==p["creative"]
        assert p["creative"]["requestHash"]==row["requestHash"]
        if first["status"]=="succeeded":
            m=action("get",id=first["runId"])
            for f in m["outputs"]:
                b=base64.b64decode(action("file",id=m["id"],file=f["file"])["data_base64"])
                assert len(b)==f["size_bytes"] and sha(b)==f["sha256"]
            row["recoveredArchiveVerified"]=True
        row["verified"]=True;save();print("RECOVERY VERIFIED",first["status"],receipt.get("error"),flush=True)
        assert action("batch_delete")["status"]=="deleted"
        after=action("batch_archive_inspect");assert not after["shared"] and all(not c["objects"] for c in after["children"])
        assert action("app_get")["status"]=="deleted"
        row["deleted"]=True;row["archiveAfter"]=after;save();print("DELETED interrupt",flush=True);return
    view=call.get(timeout=120);p=view["result"];assert p["creative"]==view["route"];row["parent"]=p;row["phase"]=p["status"];save()
    assert action("app_get")["route"]==p["creative"]
    assert p["creative"]["requestHash"]==row["requestHash"] and p["creative"]["workflowId"]==planned["workflowId"]
    assert h.remote({"action":"app_get","owner":OWNER+"-other","key":key}) is None
    assert all(c["creative"]==p["creative"] for c in p["children"])
    if kind.startswith("full"):
        assert p["status"]=="succeeded",p
        assert p["preparationCalls"]==1 and [c["seed"] for c in p["children"]]==[42,43]
        for c in p["children"]:
            m=action("get",id=c["runId"])
            assert m["creative"]==p["creative"]
            assert m["status"]=="succeeded" and m["values"]["seed"]==c["seed"] and len(m["inputs"])==len(originals)
            assert m.get("sharedBatch")==p["id"]
            for f in m["inputs"]+m["outputs"]:
                b=base64.b64decode(action("file",id=c["runId"],file=f["file"])["data_base64"])
                assert sha(b)==f["sha256"] and len(b)==f["size_bytes"]
                if f in m["inputs"]:
                    expected=next(x for x in originals if x["id"]==f["id"]);assert b==base64.b64decode(expected["data_base64"])
        # Exercise the temporary client's existing projection on committed
        # synthetic metadata, without altering the client's owner or journals.
        sys.path.insert(0,str(ROOT/"apps/playground/tools"))
        import history_bridge as bridge
        bridge.a.OWNER=OWNER
        correlations={owner_key(OWNER,owner_key(OWNER,c["key"])):(c["key"],key,c["index"]) for c in p["children"]}
        for child in p["children"]:
            e=read(vol,"runs/"+child["runId"]+"/meta.json")
            projection=bridge.project(e,vol,claims,correlations,detail=True)
            assert projection["appId"]==p["creative"]["appId"] and projection["modelId"]==p["creative"]["modelId"]
            assert projection["batchId"]==key and projection["batchIndex"]==child["index"]
            assert projection["workflow"]==p["creative"]["workflowId"] and "requestHash" not in projection
        row["historyProjectionVerified"]=True;save()
        assert len({c["runId"] for c in p["children"]})==count
        assert len({c["jobId"] for c in p["children"]})==count
        assert action("app_run",request=request)["result"]==p
        try:h.remote({"action":"run","owner":OWNER,"key":p["children"][0]["key"],**{k:v for k,v in planned["modelRequest"].items() if k not in ("batch_count","mode_id")}})
        except ValueError:row["childCollisionRejected"]=True
        else:raise AssertionError("Legacy child key accepted")
        row["duplicateVerified"]=True;save()
    else:
        assert cancel_sent and p["status"] in ("canceled","partial"),p
        assert p["children"][0]["status"] in ("succeeded","canceled") and all(c["status"]=="skipped" and not c["runId"] for c in p["children"][1:]),p
    report=action("batch_archive_inspect");row["archive"]=report;save()
    assert len(report["shared"])==len(originals)
    assert all(all(f["file"].startswith("out-") for f in c["objects"]) for c in report["children"])
    if kind=="full-edit":
        try:action("delete",id=p["children"][0]["runId"])
        except Exception:row["directDeleteBlocked"]=True
        else:raise AssertionError("Direct child deletion not blocked")
    row["verified"]=True;save();print("VERIFIED",kind,report,flush=True)
    assert action("batch_delete")["status"]=="deleted"
    after=action("batch_archive_inspect");assert not after["shared"] and all(not c["objects"] for c in after["children"])
    assert action("app_get")["status"]=="deleted"
    row["deleted"]=True;row["archiveAfter"]=after;save();print("DELETED",kind,flush=True)
if __name__=="__main__":main()