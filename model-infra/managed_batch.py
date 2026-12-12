"""Model-agnostic batch orchestration inside the existing single trusted history writer.

A committed parent reserves child identities before dispatch. Each child uses the
existing managed run/recover/delete path. No automatic replay, no new worker.
"""
import copy
import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

TERMINAL = {"succeeded", "failed", "canceled", "skipped", "deleted"}
RUN = re.compile(r"\d{8}-\d{9}-[0-9a-f]{4}")
JOB = re.compile(r"[0-9a-fA-F-]{36}")
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def owner_key(owner, key):
    if not isinstance(owner, str) or not owner.strip() or len(owner)>200 or not isinstance(key,str) or not 1<=len(key)<=200:
        raise ValueError("Trusted owner and stable batch key required")
    return digest([owner, key])


def child_key(owner, key, index):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "renderlab-batch:"+owner_key(owner,key)+":"+str(index)))


def capability(registry, model_id, mode_id):
    if not isinstance(model_id,str) or not ID.fullmatch(model_id) or not isinstance(mode_id,str):
        raise ValueError("Invalid model or mode")
    path=Path(registry)/"models"/model_id/"form.json"
    try:
        form=json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError("Batch unsupported for this model") from None
    mode=next((m for m in form["modes"] if m["id"]==mode_id),None)
    if not mode or not mode.get("batch"):
        raise ValueError("Batch unsupported for this mode")
    config=mode["batch"]
    maximum=config.get("maxCount")
    if type(maximum)!=int or not 2<=maximum<=4:
        raise ValueError("Invalid batch capability")
    seed_id=config.get("seedField")
    seed=None
    if seed_id is not None:
        seed=next((f for f in mode["fields"] if f["id"]==seed_id and f["type"]=="seed"),None)
        if not seed or any(type(seed.get(k))!=int for k in ("min","max","default")) or seed.get("step",1)!=1 or seed["max"]-seed["min"]+1<maximum:
            raise ValueError("Invalid batch seed declaration")
    shared=config.get("sharedPreparation")
    if shared is not None and (not seed or not isinstance(shared,dict) or set(shared)!={"seedValue"} or not isinstance(shared["seedValue"],str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}",shared["seedValue"])):raise ValueError("Invalid shared preparation contract")
    return mode,maximum,seed


def plan(request, registry):
    owner,key=request.get("owner"),request.get("key")
    parent=owner_key(owner,key)
    if request.get("prepared") is not None:
        raise ValueError("Batch requires registered model inputs, not caller prepared graphs")
    mode,maximum,seed=capability(registry,request.get("model_id"),request.get("mode_id"))
    count=request.get("batch_count")
    if type(count)!=int or not 2<=count<=maximum:
        raise ValueError("Batch count outside registered bounds")
    inputs=request.get("inputs")
    if not isinstance(inputs,dict):
        raise ValueError("Batch inputs required")
    # Processor-backed models use mode; raw registered models use workflow_id.
    if (inputs.get("mode")!=mode["id"] if "mode" in inputs else inputs.get("workflow_id") not in mode["workflowIds"]):
        raise ValueError("Batch mode/input mismatch")
    source=inputs if "mode" in inputs else inputs.get("values",{})
    if not isinstance(source,dict):raise ValueError("Invalid scalar inputs")
    base=None
    if seed:
        base=source.get(seed["id"],seed["default"])
        if type(base)!=int or not seed["min"]<=base<=seed["max"]:
            raise ValueError("Invalid base seed")
    allowed=("model_id","mode_id","variant","batch_count","inputs","originals","bindings")
    fingerprint=digest({k:request.get(k) for k in allowed}|({"creative":request["creative"]} if "creative" in request else {}))
    children=[]
    for i in range(count):
        value=seed["min"]+(base-seed["min"]+i)%(seed["max"]-seed["min"]+1) if seed else None
        children.append({**({"creative":copy.deepcopy(request["creative"])} if "creative" in request else {}),"index":i,"key":child_key(owner,key,i),"seed":value,"status":"planned","runId":None,"jobId":None})
    return {**({"creative":copy.deepcopy(request["creative"])} if "creative" in request else {}),"version":1,"id":parent,"owner":owner,"key":key,"fingerprint":fingerprint,
        "modelId":request["model_id"],"modeId":mode["id"],"variant":request.get("variant"),
        "createdAt":datetime.now(timezone.utc).isoformat(),"status":"running","children":children,"sharedOriginals":True,"preparationCalls":0},seed


def aggregate(children):
    states=[c["status"] for c in children]
    if any(s in ("dispatching","planned") for s in states):return "running"
    if any(s in ("uncertain","lost","expired","archive_pending","recoverable") for s in states):return "recoverable"
    if all(s=="succeeded" for s in states):return "succeeded"
    if all(s=="deleted" for s in states):return "deleted"
    if any(s=="succeeded" for s in states):return "partial"
    if any(s=="canceled" for s in states):return "canceled"
    return "failed"


class BatchStore:
    def __init__(self, directory, commit):
        self.directory=Path(directory)
        self.commit=commit
    def get(self, owner, key):
        path=self.directory/(owner_key(owner,key)+".json")
        try:
            value=json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        if value["owner"]!=owner or value["key"]!=key or value["id"]!=owner_key(owner,key):
            raise ValueError("Batch identity mismatch")
        return value
    def get_by_id(self, owner, parent_id):
        path=self.directory/(parent_id+".json")
        try:
            value=json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        if value.get("owner")!=owner or value.get("id")!=parent_id or owner_key(owner,value.get("key"))!=parent_id:
            raise ValueError("Batch identity mismatch")
        return value
    def save(self, value):
        self.directory.mkdir(parents=True,exist_ok=True)
        path=self.directory/(owner_key(value["owner"],value["key"])+".json")
        tmp=path.with_suffix("."+uuid.uuid4().hex+".tmp")
        try:
            with tmp.open("x",encoding="utf-8") as f:
                json.dump(value,f,separators=(",",":"));f.flush();os.fsync(f.fileno())
            tmp.replace(path)
            self.commit()
        finally:
            tmp.unlink(missing_ok=True)


def settle(child, result):
    if not isinstance(result,dict) or not RUN.fullmatch(result.get("id","")):
        child["status"]="uncertain"
        return
    if child.get("creative")!=result.get("creative"):raise ValueError("Child creative route mismatch")
    if child["runId"] and child["runId"]!=result["id"]:
        raise ValueError("Child run identity mismatch")
    if child["jobId"] and result.get("job")!=child["jobId"]:
        raise ValueError("Child job identity mismatch")
    child["runId"]=result["id"]
    child["jobId"]=result.get("job")
    child["status"]=result.get("status","uncertain")
    if child["status"] not in TERMINAL|{"lost","expired","archive_pending"}:
        child["status"]="uncertain"


def child_payload(request, parent, child, seed, prepared, shared):
    """One child's native payload: the request with this child's seed (and the shared preparation)."""
    payload=copy.deepcopy({k:request[k] for k in ("model_id","variant","inputs","originals","bindings","creative") if k in request})
    if seed:
        target=payload["inputs"] if "mode" in payload["inputs"] else payload["inputs"]["values"]
        target[seed["id"]]=child["seed"]
    if prepared is not None:
        payload["prepared"]=copy.deepcopy(prepared)
        payload["prepared"]["values"][shared["seedValue"]]=child["seed"]
    payload.update(owner=parent["owner"],key=child["key"],batch_parent=parent["id"])
    return payload


def _shared_prepare(request, parent, store, mode, prepare, canceled):
    """Shared preparation once for the whole batch (None when the mode has none). Raises on failure."""
    shared=mode["batch"].get("sharedPreparation")
    if not (prepare and shared and not canceled(parent["owner"],parent["key"])):
        return None, shared
    # Persist intent, not raw private media. A preparation interruption is never replayed.
    parent["preparationCalls"]=1;store.save(parent)
    prepared=prepare({k:request[k] for k in ("model_id","inputs","originals","bindings","variant","creative") if k in request})
    if request.get("creative") and (prepared.get("workflow_id")!=request["creative"]["workflowId"] or prepared.get("model_id")!=request["creative"]["modelId"]):raise ValueError("Creative preparation mismatch")
    if prepared.get("workflow_id") not in mode["workflowIds"] or shared["seedValue"] not in prepared.get("values",{}):raise ValueError("Shared preparation mismatch")
    return prepared, shared


def queue_batch(request, registry, store, stage_child, prepare=None, canceled=lambda *_:False):
    """P4: a batch on the render queue. Every child is staged and queued now; the GPU pool renders them
    in parallel and the recorder settles each child into this parent (settle_child). Same parent record,
    keys, seeds, shared preparation and fingerprint as run_batch; a parent is never replayed.
    stage_child(payload) stages + queues one child (raises on failure). Children are independent: one
    failure does not stop the others (the parent becomes partial/failed/recoverable when they settle)."""
    parent,seed=plan(request,registry)
    old=store.get(parent["owner"],parent["key"])
    if old:
        if old["fingerprint"]!=parent["fingerprint"]:raise ValueError("Batch key already used with different inputs")
        return old
    parent["queue"]=True
    store.save(parent)
    mode,_,_=capability(registry,parent["modelId"],parent["modeId"])
    try:
        prepared,shared=_shared_prepare(request,parent,store,mode,prepare,canceled)
    except Exception as exc:
        # FMEA F11b (GPU qualification 2026-12-12): named in the log, never silent; the caller sees "failed".
        print(json.dumps({"event":"batch_prepare_failed","parent":parent["id"],"error":type(exc).__name__}),flush=True)
        for child in parent["children"]:child["status"]="skipped"
        parent["status"]="failed";store.save(parent);return parent
    if canceled(parent["owner"],parent["key"]):
        for child in parent["children"]:child["status"]="skipped"
        parent["cancelRequested"]=True;parent["status"]="canceled";store.save(parent);return parent
    for child in parent["children"]:child["status"]="dispatching"
    store.save(parent)  # fail closed: every child is "dispatching" before any is staged
    for child in parent["children"]:
        try:
            stage_child(child_payload(request,parent,child,seed,prepared,shared))
        except Exception:
            # Possibly recorded or queued: never re-staged here; app_recover settles it from history.
            child["status"]="uncertain"
            for later in parent["children"][child["index"]+1:]:later["status"]="skipped"
            parent["status"]=aggregate(parent["children"])
            store.save(parent)
            return parent
    return parent


def settle_child(store, owner, parent_id, key, result):
    """P4 recorder: record one queue child's final run into its parent. None when the run is not a child
    of a queue batch. Only a child still in flight changes; a settled child is never rewritten."""
    if not isinstance(parent_id,str) or not re.fullmatch(r"[0-9a-f]{64}",parent_id):return None
    parent=store.get_by_id(owner,parent_id)
    if not parent or not parent.get("queue"):return None
    child=next((c for c in parent["children"] if c["key"]==key),None)
    if child is None:raise ValueError("Run is not a child of this batch")
    if child["status"] not in ("dispatching","uncertain"):return parent
    settle(child,result)
    parent["status"]=aggregate(parent["children"])
    store.save(parent)
    return parent


def run_batch(request, registry, store, invoke, prepare=None, canceled=lambda *_:False):
    parent,seed=plan(request,registry)
    old=store.get(parent["owner"],parent["key"])
    if old:
        if old["fingerprint"]!=parent["fingerprint"]:raise ValueError("Batch key already used with different inputs")
        return old  # even a crash-interrupted parent is never replayed
    store.save(parent)
    mode,_,_=capability(registry,parent["modelId"],parent["modeId"])
    shared=mode["batch"].get("sharedPreparation")
    prepared=None
    if prepare and shared and not canceled(parent["owner"],parent["key"]):
        # Persist intent, not raw private media. A preparation interruption is never replayed.
        parent["preparationCalls"]=1;store.save(parent)
        try:
            prepared=prepare({k:request[k] for k in ("model_id","inputs","originals","bindings","variant","creative") if k in request})
            if request.get("creative") and (prepared.get("workflow_id")!=request["creative"]["workflowId"] or prepared.get("model_id")!=request["creative"]["modelId"]):raise ValueError("Creative preparation mismatch")
            if prepared.get("workflow_id") not in mode["workflowIds"] or shared["seedValue"] not in prepared.get("values",{}):raise ValueError("Shared preparation mismatch")
        except Exception:
            for child in parent["children"]:child["status"]="skipped"
            parent["status"]="failed";store.save(parent);return parent
    for child in parent["children"]:
        if canceled(parent["owner"],parent["key"]):
            for later in parent["children"][child["index"]:]:later["status"]="skipped"
            parent["cancelRequested"]=True;parent["status"]="partial" if child["index"] else "canceled"
            store.save(parent);return parent
        child["status"]="dispatching"
        store.save(parent)  # fail closed before any child admission
        if canceled(parent["owner"],parent["key"]):
            for later in parent["children"][child["index"]:]:later["status"]="skipped"
            parent["cancelRequested"]=True;parent["status"]="partial" if child["index"] else "canceled"
            store.save(parent);return parent
        payload=child_payload(request,parent,child,seed,prepared,shared)
        payload.update(action="run")
        try:
            settle(child,invoke(payload))
        except Exception:
            child["status"]="uncertain"
        if child["status"]!="succeeded":
            for later in parent["children"][child["index"]+1:]:later["status"]="skipped"
            parent["status"]=aggregate(parent["children"])
            store.save(parent)
            return parent
        parent["status"]=aggregate(parent["children"])
        store.save(parent)
    return parent


def recover_batch(owner,key,store,invoke):
    parent=store.get(owner,key)
    if not parent:raise ValueError("Unknown batch")
    if parent["status"] in ("deleting","deleted"):raise ValueError("Batch deletion already started")
    for child in parent["children"]:
        if child["status"]=="planned":child["status"]="skipped"
        elif child["status"] not in TERMINAL:
            try:
                result=invoke({"action":"recover","owner":owner,"key":child["key"]})
                if parent.get("queue") and child["status"]=="dispatching" and not (
                        isinstance(result,dict) and result.get("status") in TERMINAL|{"lost","expired","archive_pending"}):
                    continue  # P4: still queued or rendering; the recorder settles it
                settle(child,result)
            except Exception:child["status"]="uncertain"
        parent["status"]=aggregate(parent["children"])
        store.save(parent)
    return parent


def delete_batch(owner,key,store,invoke,verify,remove_shared=lambda *_:None):
    parent=store.get(owner,key)
    if not parent:raise ValueError("Unknown batch")
    if parent["status"]=="deleted":return parent
    # Preflight ALL children before deleting any. Interrupted deletes retain
    # the parent and retry only exact child IDs/tombstones.
    for child in parent["children"]:
        if child["status"] in ("skipped","deleted"):continue
        if child["status"] not in TERMINAL or not child["runId"] or not verify(owner,child):
            raise ValueError("Resolve and verify all batch children before deletion")
    parent["status"]="deleting";store.save(parent)
    for child in parent["children"]:
        if child["status"] in ("skipped","deleted"):continue
        if verify(owner,child)=="deleted" or invoke({"action":"delete","owner":owner,"id":child["runId"],"batch_parent":parent["id"]}) is True:
            child["status"]="deleted";store.save(parent)
        else:raise ValueError("Batch child deletion unconfirmed")
    if parent.get("sharedOriginals"):remove_shared(parent["id"],owner)
    parent["status"]="deleted";store.save(parent)
    return parent