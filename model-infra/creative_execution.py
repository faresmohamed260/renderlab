"""Trusted, single-writer A4 admission and recovery. No client-supplied native plan."""
from history_index import index_for
import json
import os
import uuid
from pathlib import Path
import re
from managed_batch import owner_key, child_key, digest, BatchStore, RUN
from creative_routing import resolve
from creative_apps import catalog

ROUTE_FIELDS=("contractVersion","catalogRevision","appId","implementationId","modelId","modeId","workflowId","variant","batchCount")

def check(ok,message):
    if not ok:raise ValueError(message)

def verified_cancel_route(record,owner,key,request_hash):
    """Resolve cancellation identity from the trusted native app reservation."""
    check(isinstance(record,dict),"Creative batch identity mismatch")
    route=record.get("route")
    check(isinstance(route,dict) and record.get("owner")==owner and record.get("key")==key
          and isinstance(request_hash,str) and re.fullmatch(r"[0-9a-f]{64}",request_hash)
          and route.get("requestHash")==request_hash
          and type(route.get("batchCount")) is int and 1<=route["batchCount"]<=4,
          "Creative batch identity mismatch")
    return route


def verified_terminal(entry,name,claim,ack):
    """Compare committed receipt/claim/ack identity and checksum manifest."""
    job=entry.get("job")
    if not isinstance(job,str) or not re.fullmatch(r"[0-9a-fA-F-]{36}",job):return False
    if not isinstance(claim,dict) or not isinstance(ack,dict):return False
    if claim.get("phase")!="accepted" or claim.get("job_id")!=job:return False
    if (ack.get("job_id")!=job or ack.get("claim")!=name or ack.get("epoch")!=claim.get("scratch_epoch")
            or ack.get("run_id")!=entry.get("id") or ack.get("status")!=entry.get("status")):return False
    fields=("file","type","name","node","size_bytes","sha256")
    def manifest(outputs):
        if not isinstance(outputs,list) or any(not isinstance(o,dict) for o in outputs):raise ValueError("Invalid manifest")
        return [{k:o.get(k) for k in fields} for o in outputs]
    try:
        outputs=manifest(entry.get("outputs"))
        return manifest(ack.get("outputs"))==outputs and (entry["status"]!="succeeded" or bool(outputs) and all(
            type(o["size_bytes"])==int and o["size_bytes"]>0 and isinstance(o["sha256"],str)
            and re.fullmatch(r"[0-9a-f]{64}",o["sha256"]) for o in outputs))
    except (ValueError,TypeError,KeyError):return False

def verified_render_ack(entry,task,ack):
    """P4: a render-queue run has no gateway claim. Its ack (written by the recorder after the run was
    committed) must name this run, its derived task, its status and the exact checksum manifest."""
    job=entry.get("job")
    if not isinstance(job,str) or not re.fullmatch(r"[0-9a-fA-F-]{36}",job):return False
    if not isinstance(ack,dict) or ack.get("source")!="render-queue" or ack.get("task")!=task:return False
    if ack.get("job_id")!=job or ack.get("run_id")!=entry.get("id") or ack.get("status")!=entry.get("status"):return False
    fields=("file","type","name","node","size_bytes","sha256")
    try:
        outputs=[{k:o.get(k) for k in fields} for o in entry.get("outputs")]
        acked=[{k:o.get(k) for k in fields} for o in ack.get("outputs")]
        return acked==outputs and (entry["status"]!="succeeded" or bool(outputs) and all(
            type(o["size_bytes"])==int and o["size_bytes"]>0 and isinstance(o["sha256"],str)
            and re.fullmatch(r"[0-9a-f]{64}",o["sha256"]) for o in outputs))
    except (AttributeError,TypeError,KeyError):return False

UNSTARTED_AFTER=900  # seconds: longer than any in-flight GPU submission (gateway 60 s, writer timeouts)


def unstarted_evidence(entry,claim,task_phase,now):
    """P4: True only when a job-less run provably never reached a GPU.
    claim: the GPU gateway's durable record for this action's key (None: never received);
    task_phase: the render-queue row's phase (None: no row). A run with a job never qualifies."""
    if not isinstance(entry,dict) or entry.get("job"):return False
    if task_phase not in (None,"canceled"):return False
    if claim is not None:
        return isinstance(claim,dict) and claim.get("phase")=="refused" and not claim.get("job_id")
    from datetime import datetime
    try:created=datetime.fromisoformat(str(entry.get("created")).replace("Z","+00:00")).timestamp()
    except ValueError:return False
    return now-created>=UNSTARTED_AFTER


class AppActions:
    def __init__(self, directory, commit, registry, app_root, claim_exists=lambda *_:False, terminal_verified=lambda *_:False, queue_run=None,
                 unstarted=None, settle_unstarted=None, queue_batch=None):
        self.root=Path(directory)
        self.commit=commit
        self.registry=Path(registry)
        self.app_root=Path(app_root)
        self.claim_exists=claim_exists
        self.terminal_verified=terminal_verified
        # P4 M4: queue_run(owner,key,payload,route,invoke)->bool hands a single run to the render queue.
        self.queue_run=queue_run
        # P4: unstarted(owner,key,run)->bool proves a job-less run never reached a GPU;
        # settle_unstarted(owner,key) records it as "Could not start" through the trusted path.
        self.unstarted=unstarted
        self.settle_unstarted=settle_unstarted
        # P4: queue_batch(owner,key,payload,route,invoke,staged)->bool hands a whole batch to the render queue;
        # staged: the waiter's shared preparation (or None: the writer prepares).
        self.queue_batch=queue_batch

    def _read(self,path):
        try:return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:return None

    def record(self,owner,key):
        value=self._read(self.root/"app-actions"/(owner_key(owner,key)+".json"))
        if value is not None:
            check(value["owner"]==owner and value["key"]==key,"App action identity mismatch")
        return value

    def _run(self,owner,key):
        # Existing history uses an owner-scoped gateway key and hashes it again.
        target=owner_key(owner,owner_key(owner,key))
        matches=[]
        # P4 fix 3: the identity index narrows the search; every candidate is still read and checked here.
        for name in index_for(self.root).run_candidates(owner,target):
            path=self.root/"runs"/name/"meta.json"
            entry=self._read(path)
            if entry and entry.get("owner")==owner and entry.get("actionHash")==target:
                check(entry.get("id")==path.parent.name,"Run identity mismatch")
                matches.append(entry)
        check(len(matches)<=1,"Ambiguous run identity")
        return matches[0] if matches else None

    def _batch(self,owner,key):
        return BatchStore(self.root/"batches",self.commit).get(owner,key)

    def _reserved_child(self,owner,key):
        # Also detect legacy batch child reservations before any app dispatch.
        idx=index_for(self.root)
        for path in idx.child_files(owner,key,("batches",),"children"):
            value=self._read(path)
            if value and value.get("owner")==owner and any(c.get("key")==key for c in value["children"]):return True
        for path in idx.child_files(owner,key,("app-actions",),"childKeys"):
            value=self._read(path)
            if value and value.get("owner")==owner and key in value.get("childKeys",[]):return True
        return False

    def assert_legacy_available(self,owner,key):
        check(not self.record(owner,key),"Key reserved for creative app action")
        # Do not let a direct native caller claim an app child before admission.
        for path in index_for(self.root).child_files(owner,key,("app-actions",),"childKeys"):
            value=self._read(path)
            check(not (value and value.get("owner")==owner and key in value.get("childKeys",[])),"Key reserved for creative app batch child")

    def _available(self,owner,key):
        check(not self.record(owner,key) and not self._run(owner,key) and not self._batch(owner,key)
              and not self._reserved_child(owner,key) and not self.claim_exists(owner,key),"Action key already reserved")

    def _free(self,owner,key):
        try:
            self._available(owner,key)
            return True
        except Exception:
            return False

    def _save(self,record):
        folder=self.root/"app-actions";folder.mkdir(parents=True,exist_ok=True)
        path=folder/(owner_key(record["owner"],record["key"])+".json")
        check(not path.exists(),"Action already reserved")
        tmp=path.with_suffix("."+uuid.uuid4().hex+".tmp")
        try:
            with tmp.open("x",encoding="utf-8") as f:
                json.dump(record,f,separators=(",",":"),allow_nan=False);f.flush();os.fsync(f.fileno())
            tmp.replace(path)
            self.commit()
        finally:tmp.unlink(missing_ok=True)

    def fail_reserved(self,owner,key,note):
        """FMEA: a reservation whose render never got a run (it failed before any GPU work, or its writer
        process restarted) is marked failed with the observed reason. Only while no run/batch exists."""
        record=self.record(owner,key)
        check(record is not None,"Unknown app action")
        route=record["route"]
        check((self._batch(owner,key) if route["batchCount"]>1 else self._run(owner,key)) is None,
              "Action already has a run")
        if record.get("failure"):return record
        check(isinstance(note,dict) and isinstance(note.get("error"),str),"Invalid failure note")
        updated={**record,"failure":{k:v for k,v in note.items() if k in ("error","stage","node_type")}}
        self._write_record(updated)
        return updated

    def _write_record(self,record):
        path=self.root/"app-actions"/(owner_key(record["owner"],record["key"])+".json")
        check(path.exists(),"Unknown app action")
        tmp=path.with_suffix("."+uuid.uuid4().hex+".tmp")
        try:
            with tmp.open("x",encoding="utf-8") as f:
                json.dump(record,f,separators=(",",":"),allow_nan=False);f.flush();os.fsync(f.fileno())
            tmp.replace(path)
            self.commit()
        finally:tmp.unlink(missing_ok=True)

    def _result(self,record):
        owner,key=record["owner"],record["key"]
        route=record["route"]
        result=self._batch(owner,key) if route["batchCount"]>1 else self._run(owner,key)
        if result is not None:
            check(result.get("creative")==route,"Stored creative route mismatch")
            status="deleted" if result.get("deleted") else result["status"]
            if route["batchCount"]==1 and status in ("succeeded","failed","canceled"):
                if (result.get("job") or status=="succeeded") and not self.terminal_verified(owner,key,result):
                    status="archive_pending"
                    result={**result,"status":status,"outputs":[]}
            # The native operator response does not need owner or action hash.
            result={k:v for k,v in result.items() if k not in ("owner","actionHash")}
        elif record.get("failure") and record.get("deleted"):
            status="deleted"
            result={"deleted":True,"inputs":[],"outputs":[],"reservation":True,"creative":route}
        elif record.get("failure"):
            failure=record["failure"]
            status="failed"
            result={"status":"failed","error":{"code":failure.get("error"),
                                               **({"stage":failure["stage"]} if failure.get("stage") else {})}}
        else:status="reserved"
        return {"route":route,"status":status,"result":result}

    def handle(self,request,invoke):
        check(isinstance(request,dict),"Invalid app action")
        action=request.get("action")
        if action in ("app_catalog","app_validate"):
            expected={"action","owner","request"} if action=="app_validate" else {"action","owner"}
            check(set(request)==expected,"Invalid app inspection envelope")
            owner_key(request["owner"],"inspection")
            if action=="app_catalog":return catalog(self.app_root,self.registry)
            resolved=resolve(request["request"],app_root=self.app_root,registry=self.registry)
            return {k:v for k,v in resolved.items() if k!="modelRequest"}
        # Direct path: the submit function reserves first (commit before any preparation), prepares and
        # starts the GPU itself, then asks the writer to record the run (render_direct_start).
        reserve_only=action=="app_reserve"
        if reserve_only:action="app_run"
        queued=action=="app_run_queued"  # P4 M4: only the render waiter asks for the queue
        staged=request.get("staged") if queued else None
        if queued:
            action="app_run"
            request={k:v for k,v in request.items() if k!="staged"}
            check(staged is None or (isinstance(staged,dict) and set(staged)=={"prepared","inputs"}
                                     and isinstance(staged["prepared"],dict) and isinstance(staged["inputs"],list)),
                  "Invalid staged render")
        expected={"action","owner","key","request"} if action=="app_run" else {"action","owner","key"}
        if action=="app_delete":expected=expected|{"requestHash"}
        check(action in ("app_run","app_get","app_recover","app_delete") and set(request)==expected,"Invalid app action envelope")
        owner,key=request["owner"],request["key"];owner_key(owner,key)
        old=self.record(owner,key)
        if action=="app_get":return self._result(old) if old else None
        if action=="app_delete":
            if not old:
                # FMEA F0b: the API gave up on a submit the writer never saved. A tombstone (an ordinary record,
                # failed + deleted) is saved under the key, so a submit still in flight cannot start later: its
                # reservation finds this record and returns it instead of running. Only for a key nothing else
                # holds (a legacy run/batch/claim keeps the old answer).
                if not self._free(owner,key):return None
                check(isinstance(request["requestHash"],str) and 1<=len(request["requestHash"])<=128,
                      "Invalid request fingerprint")
                route={"requestHash":request["requestHash"],"batchCount":1}
                self._save({"version":1,"owner":owner,"key":key,"route":route,"childKeys":[],
                            "failure":{"error":"not_started"},"deleted":True,"tombstone":True})
                return self._result(self.record(owner,key))
            check(old["route"]["requestHash"]==request["requestHash"],"App action fingerprint mismatch")
            view=self._result(old)
            def deletion_confirmed(v):
                result=v["result"]
                if v["status"]!="deleted" or not isinstance(result,dict):return False
                if result.get("reservation") is True:  # failed before any run: nothing was stored
                    return result.get("deleted") is True and result.get("inputs")==[] and result.get("outputs")==[]
                if old["route"]["batchCount"]>1:
                    children=result.get("children")
                    return (isinstance(children,list) and len(children)==old["route"]["batchCount"]
                            and all(c.get("status") in ("deleted","skipped") for c in children))
                return result.get("deleted") is True and result.get("inputs")==[] and result.get("outputs")==[]
            if view["status"]=="deleted":
                check(deletion_confirmed(view),"Invalid deletion tombstone")
                return view
            result=view["result"]
            check(result is not None,"Resolve outstanding action before deletion")
            if old.get("failure") and view["status"]=="failed" and "id" not in result:
                # A reservation that failed before any run: nothing stored to remove; mark it deleted.
                self._write_record({**old,"deleted":True})
                return self._result(self.record(owner,key))
            if old["route"]["batchCount"]>1:
                check(view["status"] in ("succeeded","failed","canceled","partial","deleting"),"Resolve outstanding batch before deletion")
                # Native batch deletion verifies every child before removing any.
                invoke({"action":"batch_delete","owner":owner,"key":key})
            else:
                proven=lambda r:bool(self.unstarted) and r.get("job") is None and self.unstarted(owner,key,r)
                if view["status"]=="lost" and self.settle_unstarted and proven(result):
                    # Job-less and provably never on a GPU: settle as "Could not start", then delete.
                    self.settle_unstarted(owner,key)
                    view=self._result(old)
                    result=view["result"]
                check(view["status"] in ("succeeded","failed","canceled","deleting"),"Resolve outstanding job before deletion")
                if view["status"]=="deleting" and result.get("job") is None:
                    check(proven(result),"Deletion recovery evidence unavailable")
                elif view["status"]=="deleting":
                    # Revalidate original committed terminal evidence on retry.
                    check(any(self.terminal_verified(owner,key,{**result,"status":status})
                              for status in ("succeeded","failed","canceled")),
                          "Deletion recovery evidence unavailable")
                check(invoke({"action":"delete","owner":owner,"id":result["id"]}) is True,
                      "Archive deletion unconfirmed")
            final=self._result(old)
            check(deletion_confirmed(final),"Archive deletion unconfirmed")
            return final
        if action=="app_recover":
            if not old:return None
            view=self._result(old)
            if view["result"] is not None and view["status"] not in ("succeeded","failed","canceled","deleted","deleting"):
                invoke({"action":"batch_recover" if old["route"]["batchCount"]>1 else "recover","owner":owner,"key":key})
            return self._result(old)
        # Compare the original exact canonical request before consulting current
        # catalog. Catalog changes cannot rewrite the identity of a committed action.
        fingerprint=digest(request["request"])
        if old:
            check(old["route"]["requestHash"]==fingerprint,"App action key already used with different inputs")
            return {**self._result(old),"new":False} if reserve_only else self._result(old)
        resolved=resolve(request["request"],app_root=self.app_root,registry=self.registry)
        route={k:resolved[k] for k in ROUTE_FIELDS}
        route["requestHash"]=fingerprint
        children=[child_key(owner,key,i) for i in range(route["batchCount"])] if route["batchCount"]>1 else []
        for reserved in [key,*children]:self._available(owner,reserved)
        record={"version":1,"owner":owner,"key":key,"route":route,"childKeys":children}
        # Commit before any actual preparation. No media or native payload persisted here.
        self._save(record)
        if reserve_only:return {**self._result(record),"new":True}
        native=resolved["modelRequest"]
        if queued and not children and self.queue_run and self.queue_run(owner,key,{**native,"creative":route},route,invoke,staged):
            return self._result(record)
        check(staged is None or not children or staged["inputs"]==[],"Invalid staged batch")
        if queued and children and self.queue_batch and self.queue_batch(owner,key,{**native,"creative":route},route,invoke,staged):
            return self._result(record)
        invoke({"action":"batch_run" if children else "run","owner":owner,"key":key,**native,"creative":route})
        return self._result(record)