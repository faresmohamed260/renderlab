"""Durable local correlation; no second cloud writer, no automatic replay."""
import base64,hashlib,json,os,re,sys,uuid,subprocess
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from form_validate import validate
from managed_batch import child_key,owner_key
OWNER="renderlab-playground-personal"
ROOT=Path(os.environ.get("RENDERLAB_ACTIONS_DIR",r"B:\homelab\renderlab-inference\playground-actions"))
RUN=re.compile(r"^\d{8}-\d{9}-[0-9a-f]{4}$")
JOB=re.compile(r"^[0-9a-fA-F-]{36}$")
TERMINAL={"succeeded","failed","canceled"}
def now():return datetime.now(timezone.utc).isoformat()
def digest(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()
def key_for(owner,key):return digest([owner,key])
def valid_id(key):
    if not isinstance(key,str) or str(uuid.UUID(key))!=key:raise ValueError("Invalid action ID")
    return key
def path_for(key):return ROOT/valid_id(key)
def save(path,data):
    tmp=path/("."+uuid.uuid4().hex+".tmp")
    try:
        with tmp.open("x",encoding="utf-8") as f:json.dump(data,f,separators=(",",":"));f.flush();os.fsync(f.fileno())
        os.replace(tmp,path/"action.json")
    finally:tmp.unlink(missing_ok=True)
def load(key):
    try:return json.loads((path_for(key)/"action.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        if path_for(key).is_dir():return {"actionId":key,"phase":"uncertain","createdAt":now()}
        return None
def native():
    import modal
    return modal.Function.from_name("renderlab-history","history_action",environment_name="main")
def submit(key,payload,spawn=None):
    key=valid_id(key)
    # Revalidate with actual model-owned mapping; persist hash, never media.
    try:request=validate(payload,dispatch=True)
    except ValueError:
        folder=path_for(key);ROOT.mkdir(parents=True,exist_ok=True)
        try:folder.mkdir()
        except FileExistsError:raise ValueError("Action ID already reserved; inspect status")
        record={"actionId":key,"phase":"failed","createdAt":now(),"digest":digest(payload),"rejected":True}
        save(folder,record);return public(record)
    fingerprint=digest(request)
    folder=path_for(key);ROOT.mkdir(parents=True,exist_ok=True)
    try:folder.mkdir()
    except FileExistsError:
        old=load(key)
        if old.get("digest") and old["digest"]!=fingerprint:raise ValueError("Action ID already used with different inputs")
        return public(old)
    record={"actionId":key,"phase":"dispatching","digest":fingerprint,"createdAt":now(),"modelId":request["model_id"],"variant":request["variant"]}
    if request.get("batch_count",1)>1:record["batchCount"]=request["batch_count"]
    save(folder,record)
    try:
        call=(spawn or native().spawn)({"action":"batch_run" if record.get("batchCount") else "run","owner":OWNER,"key":key,**request})
        record.update(callId=call.object_id,phase="preparing_or_waiting")
    except Exception:
        record["phase"]="uncertain"
    save(folder,record)
    return public(record)
def public(r):
    return {"actionId":r["actionId"],"runId":None,"jobId":None,"phase":r["phase"],"createdAt":r["createdAt"],"updatedAt":now(),"cancelAvailable":False,"progress":None,"error":"Input validation rejected before dispatch." if r.get("rejected") else None,"outputs":[]}
def read_json(vol,path):
    try:
        b=b"".join(vol.read_file(path))
        if len(b)>2*1024*1024:raise ValueError("Metadata too large")
        return json.loads(b)
    except FileNotFoundError:return None
def owned_entry(key,volume,known=None,created=None):
    target=key_for(OWNER,key_for(OWNER,key))
    if known:
        if not RUN.fullmatch(known):raise ValueError("Invalid run identity")
        e=read_json(volume,"runs/"+known+"/meta.json")
        if e and e.get("owner")==OWNER and e.get("actionHash")==target and e.get("id")==known:return e
        if e:raise ValueError("Run identity mismatch")
        return None
    paths=sorted((str(item.path).lstrip("/") for item in volume.iterdir("runs",recursive=True)
                  if re.fullmatch(r"runs/\d{8}-\d{9}-[0-9a-f]{4}/meta.json",str(item.path).lstrip("/"))),reverse=True)
    # Bound cold scans. Missing metadata never authorizes replay.
    if created:
        cutoff=(datetime.fromisoformat(created)-timedelta(minutes=5)).strftime("%Y%m%d-%H%M%S000")
        paths=[path for path in paths if path.split("/")[1]>=cutoff]
    for path in paths[:32]:
        e=read_json(volume,path)
        if e and e.get("owner")==OWNER and e.get("actionHash")==target:
            if not RUN.fullmatch(e.get("id","")) or path!="runs/"+e["id"]+"/meta.json":raise ValueError("Run identity mismatch")
            return e
    return None
def same_outputs(a,b):
    if not isinstance(a,list) or not isinstance(b,list):return False
    keys=("file","type","name","node","size_bytes","sha256")
    return [{k:o.get(k) for k in keys} for o in a]==[{k:o.get(k) for k in keys} for o in b]
def project(key,record,history,claims):
    view=public(record)
    e=owned_entry(key,history,record.get("runId"),record.get("createdAt"))
    claim=read_json(claims,"submission-keys/"+hashlib.sha256(key_for(OWNER,key).encode()).hexdigest()+".json")
    if not e:return view,None
    view["runId"]=e["id"];status=e["status"];job=claim.get("job_id") if claim and claim.get("phase")=="accepted" else None
    if job and (not JOB.fullmatch(job) or (e.get("job") and e["job"]!=job)):raise ValueError("Accepted job mismatch")
    if e.get("job") and not job:raise ValueError("Missing accepted job")
    view["jobId"]=job
    view["workflowId"]=e["app"];view["executionSeconds"]=e.get("seconds")
    view["phase"]={"archive_pending":"archiving","lost":"recoverable","expired":"recoverable","deleting":"uncertain"}.get(status,status)
    if status in TERMINAL:
        if claim and claim.get("phase")=="reserved":
            view["phase"]="uncertain";return view,None
        # A successful managed result is not final for the UI until the archive ack is committed.
        if job:
            ack=read_json(history,"acks/"+job+".json")
            if not ack or ack.get("run_id")!=e["id"] or ack.get("job_id")!=job or ack.get("status")!=status or ack.get("claim")!=hashlib.sha256(key_for(OWNER,key).encode()).hexdigest() or ack.get("epoch")!=claim.get("scratch_epoch") or not same_outputs(ack.get("outputs"),e.get("outputs")):
                view["phase"]="archiving"
        if view["phase"]=="succeeded":
            view["outputs"]=[{"file":o["file"],"name":o["name"],"type":o["type"],"sizeBytes":o["size_bytes"],"sha256":o["sha256"]} for o in e["outputs"] if o.get("sha256") and o.get("size_bytes")]
            if not view["outputs"]:view["phase"]="recoverable"
        return view,None
    if not job:return view,None
    receipt=read_json(claims,"receipts/"+job+".json")
    if receipt:
        if receipt.get("id")!=job or receipt.get("status") not in TERMINAL:raise ValueError("Terminal receipt mismatch")
        view["phase"]="archiving" if status not in ("lost","expired") else "recoverable"
        return view,None
    if status in ("starting","queued","running"):
        view["cancelAvailable"]=True
        return view,{"jobId":job,"workflowId":e["app"]}
    return view,None

def batch_status(key,record,history,claims,call_done=False):
    view=public(record)
    parent=read_json(history,"batches/"+owner_key(OWNER,key)+".json")
    count=record["batchCount"]
    view.update(batchCount=count,children=[],completedCount=0,deleteAvailable=False,cancelRequested=False)
    if not parent:
        if call_done:view["phase"]="uncertain"
        return view,None
    if parent.get("owner")!=OWNER or parent.get("key")!=key or parent.get("id")!=owner_key(OWNER,key) or len(parent.get("children",[]))!=count:
        raise ValueError("Batch identity mismatch")
    if parent["status"]=="deleted":
        view["phase"]="deleted"
        return view,None
    marker=read_json(history,"batch-cancel/"+parent["id"]+".json")
    if marker and marker!={"owner":OWNER,"key":key}:raise ValueError("Cancellation identity mismatch")
    view["cancelRequested"]=bool(marker)
    active=None
    def read_child(pair):
        index,child=pair
        ck=child_key(OWNER,key,index)
        if child["index"]!=index or child["key"]!=ck:raise ValueError("Batch child mismatch")
        phase=child["status"]
        item={"index":index,"seed":child["seed"],"runId":child.get("runId"),"jobId":child.get("jobId"),"phase":phase,"outputs":[]}
        active_child=None
        if phase not in ("planned","skipped","deleted"):
            cr={"actionId":ck,"phase":phase,"createdAt":record["createdAt"],"runId":child.get("runId")}
            cv,live=project(ck,cr,history,claims)
            if cv["runId"] and cv["phase"]=="uncertain":
                meta=owned_entry(ck,history,cv["runId"])
                if meta and meta.get("deleted"):
                    cv["phase"]="deleted";cv["outputs"]=[]
            if live:active_child={**live,"childIndex":index}
            item.update(runId=cv["runId"],jobId=cv["jobId"],phase=cv["phase"],executionSeconds=cv.get("executionSeconds"))
            if item["phase"]=="succeeded":
                item["outputs"]=[{**o,"file":"out-b"+str(index+1)+"-"+o["file"],"archiveFile":o["file"],"runId":cv["runId"]} for o in cv["outputs"]]
            if item["phase"] in ("dispatching","starting","archiving","queued","running","lost","archive_pending","expired","uncertain") and call_done:
                item["phase"]="recoverable"
        if phase=="planned" and call_done:item["phase"]="skipped"
        return item,active_child
    # A batch has at most four children. Read their independent committed
    # projections concurrently, in child order; no state caching or writes.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for item,live in pool.map(read_child,enumerate(parent["children"])):
            if live:
                if active is not None:raise ValueError("Multiple active batch children")
                active=live
            view["outputs"].extend(item["outputs"])
            view["children"].append(item)
    states=[c["phase"] for c in view["children"]]
    settled={"succeeded","failed","canceled","skipped","deleted"}
    view["completedCount"]=sum(s in settled for s in states)
    if active and not call_done:
        view["phase"]="running";view["cancelAvailable"]=True
        view["jobId"]=active["jobId"];view["activeChildIndex"]=active["childIndex"]
    elif parent["status"]=="deleting":
        view["phase"]="deleting";view["deleteAvailable"]=True
    elif all(s in settled for s in states) and parent["status"]!="running":
        view["phase"]="succeeded" if all(s=="succeeded" for s in states) else "partial" if "succeeded" in states else "canceled" if "canceled" in states or parent["status"]=="canceled" else "failed"
        view["deleteAvailable"]=all(c["phase"] in ("skipped","deleted") or (c["runId"] and c["phase"] in TERMINAL) for c in view["children"])
    elif call_done or parent["status"]=="recoverable":
        view["phase"]="recoverable"
    else:view["phase"]="preparing_or_waiting"
    view["executionSeconds"]=sum(c.get("executionSeconds") or 0 for c in view["children"]) or None
    if parent["status"]=="running" and not call_done:view["cancelAvailable"]=not view["cancelRequested"]
    return view,active if not call_done else None

def status(key):
    record=load(key)
    if not record:raise ValueError("Unknown action")
    if record.get("rejected"):return public(record),None
    import modal
    history=modal.Volume.from_name("renderlab-history-state",environment_name="main")
    claims=modal.Volume.from_name("renderlab-inference-state",environment_name="main")
    if record.get("batchCount"):
        done=False
        if record.get("callId"):
            try:modal.FunctionCall.from_id(record["callId"]).get(timeout=0);done=True
            except (TimeoutError,modal.exception.TimeoutError):pass
            except Exception:done=True
        elif record.get("phase")=="uncertain":done=True
        return batch_status(key,record,history,claims,done)
    # Ask for the completed call result before scanning the volume. A timeout means still pending.
    completed=False;call_failed=False;result=None
    hint=path_for(key)/"run-id"
    if not record.get("runId") and hint.is_file():record={**record,"runId":hint.read_text().strip()}
    if record.get("callId") and not record.get("runId"):
        try:
            result=modal.FunctionCall.from_id(record["callId"]).get(timeout=0)
            completed=True
            if isinstance(result,dict) and RUN.fullmatch(result.get("id","")):
                record={**record,"runId":result["id"]}
        except (TimeoutError,modal.exception.TimeoutError):pass
        except Exception:call_failed=True
    hint=path_for(key)/"run-id"
    if not record.get("runId") and hint.is_file():record={**record,"runId":hint.read_text().strip()}
    view,active=project(key,record,history,claims)
    if view["runId"] and not hint.exists():
        tmp=hint.with_name("run-id."+uuid.uuid4().hex+".tmp")
        try:
            tmp.write_text(view["runId"],encoding="utf-8")
            os.replace(tmp,hint)
        finally:tmp.unlink(missing_ok=True)
    if not active and view["phase"] in ("starting","archiving","preparing_or_waiting") and record.get("callId") and not (completed or call_failed):
        try:
            result=modal.FunctionCall.from_id(record["callId"]).get(timeout=0);completed=True
            if isinstance(result,dict) and RUN.fullmatch(result.get("id","")):
                record={**record,"runId":result["id"]}
        except (TimeoutError,modal.exception.TimeoutError):pass
        except Exception:call_failed=True
        # The call may have completed between the first volume read and get().
        # Refresh committed metadata/ack before projecting recovery eligibility.
        if completed or call_failed:
            view,active=project(key,record,history,claims)
    if not view["runId"] and (completed or call_failed):view["phase"]="uncertain"
    elif not active and view["phase"] in ("starting","archiving","preparing_or_waiting") and (call_failed or (completed and isinstance(result,dict) and result.get("status") in ("archive_pending","lost","expired"))):view["phase"]="recoverable"
    # A successful call whose archive is not yet visible remains archiving;
    # do not manufacture a failed archive or invite recovery on a stale read.
    return view,active
def recover(key):
    view,_=status(key)
    record=load(key)
    is_batch=bool(record.get("batchCount"))
    if view["phase"]!="recoverable" or (not is_batch and (not view["runId"] or not view["jobId"])):raise ValueError("No recoverable accepted run")
    folder=path_for(key);lock=folder/"recovery-dispatched"
    try:lock.mkdir()
    except FileExistsError:return view
    record=load(key)
    try:
        call=native().spawn({"action":"batch_recover" if is_batch else "recover","owner":OWNER,"key":key})
        record["callId"]=call.object_id;record["phase"]="preparing_or_waiting"
    except Exception:record["phase"]="uncertain"
    save(folder,record)
    return public(record)
def media(key,file):
    record=load(key)
    if not record:raise ValueError("Unknown action")
    if record.get("batchCount"):
        # Resolve exactly the requested child from the committed parent; do not
        # repeatedly scan and re-project unrelated children for each download.
        match=re.fullmatch(r"out-b([1-4])-(out-[a-z0-9_-]+\.[a-z0-9]{1,5})",file)
        if not match:raise ValueError("Invalid batch output")
        index=int(match[1])-1
        import modal
        history=modal.Volume.from_name("renderlab-history-state",environment_name="main")
        claims=modal.Volume.from_name("renderlab-inference-state",environment_name="main")
        parent=read_json(history,"batches/"+owner_key(OWNER,key)+".json")
        if not parent or parent.get("owner")!=OWNER or parent.get("key")!=key or parent.get("id")!=owner_key(OWNER,key) or len(parent.get("children",[]))!=record["batchCount"] or parent["status"] in ("running","deleting","deleted") or index>=len(parent["children"]):
            raise ValueError("Batch archive unavailable")
        child=parent["children"][index];ck=child_key(OWNER,key,index)
        if child["index"]!=index or child["key"]!=ck or child["status"]!="succeeded" or not child["runId"]:
            raise ValueError("Verified child unavailable")
        v,_=project(ck,{"actionId":ck,"phase":child["status"],"createdAt":record["createdAt"],"runId":child["runId"]},history,claims)
        hit=next((o for o in v["outputs"] if o["file"]==match[2]),None)
        if v["phase"]!="succeeded" or not hit:raise ValueError("Verified output unavailable")
        file=match[2]
    else:
        v,_=status(key)
        hit=next((o for o in v["outputs"] if o["file"]==file),None)
        if v["phase"]!="succeeded" or not hit:raise ValueError("Verified output unavailable")
    if hit["sizeBytes"]>24*1024*1024:raise ValueError("Output exceeds playground preview limit")
    r=native().remote({"action":"file","owner":OWNER,"id":hit.get("runId",v["runId"]),"file":hit.get("archiveFile",file)})
    b=base64.b64decode(r["data_base64"],validate=True)
    if len(b)!=hit["sizeBytes"] or hashlib.sha256(b).hexdigest()!=hit["sha256"]:raise ValueError("Archive checksum mismatch")
    if r["content_type"] not in ("image/png","image/jpeg","image/webp"):raise ValueError("Unsupported output preview")
    return {"data_base64":r["data_base64"],"content_type":r["content_type"]}
def relay(key,op):
    view,active=status(key)
    if op=="cancel" and view.get("batchCount"):
        import modal
        result=modal.Function.from_name("renderlab-history","batch_cancel",environment_name="main").remote(OWNER,key)
        if not result.get("requested") or not active:return result
        # Best-effort interrupt of the accepted child, in addition to durable stop.
        try:
            script=Path(__file__).with_name("live-relay.mts")
            subprocess.run(["node","--experimental-strip-types",str(script)],input=json.dumps({**active,"op":"cancel"}),capture_output=True,encoding="utf-8",timeout=20,check=True)
        except Exception:pass
        return result
    if not active:return {"requested":False,"confirmed":False,"reason":"No owned active job"} if op=="cancel" else {"progress":None,"preview":None,"queue":None}
    if op=="cancel":
        try:(path_for(key)/("cancel-dispatched-"+str(active["childIndex"]) if "childIndex" in active else "cancel-dispatched")).mkdir()
        except FileExistsError:return {"requested":False,"confirmed":False,"reason":"Cancellation was already attempted; inspect status"}
    script=Path(__file__).with_name("live-relay.mts")
    try:
        r=subprocess.run(["node","--experimental-strip-types",str(script)],input=json.dumps({**active,"op":op}),capture_output=True,encoding="utf-8",timeout=20,check=True)
        result=json.loads(r.stdout)
        if "childIndex" in active:result["childIndex"]=active["childIndex"]
        return result
    except Exception:
        if op=="cancel":return {"requested":False,"confirmed":False,"reason":"Cancellation response uncertain; inspect status"}
        return {"progress":None,"preview":None,"queue":None}

def delete_batch_action(key):
    view,_=status(key)
    if view.get("batchCount") and view["phase"]=="deleted":return {"deleted":True,"id":key}
    if not view.get("batchCount") or not view.get("deleteAvailable"):raise ValueError("Batch children not verified for deletion")
    result=native().remote({"action":"batch_delete","owner":OWNER,"key":key})
    if not result or result.get("status")!="deleted":raise ValueError("Batch deletion not confirmed")
    return {"deleted":True,"id":key}

if __name__=="__main__":
    try:
        p=json.load(sys.stdin);op=p["op"];key=p["actionId"]
        if op=="submit":result=submit(key,p["payload"])
        elif op=="status":result=status(key)[0]
        elif op in ("live","cancel"):result=relay(key,op)
        elif op=="recover":result=recover(key)
        elif op=="file":result=media(key,p["file"])
        elif op=="delete-batch":result=delete_batch_action(key)
        else:raise ValueError("Unknown action")
        print(json.dumps(result))
    except ValueError as e:print(json.dumps({"error":str(e)[:180]}))
    except Exception:print(json.dumps({"error":"Native bridge unavailable; preserve action identity"}))
