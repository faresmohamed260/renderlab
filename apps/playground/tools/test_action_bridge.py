"""Local safety tests. No network, credentials, GPU, or live Modal calls."""
import copy,json,tempfile,unittest,uuid,hashlib
from pathlib import Path
from unittest.mock import patch
import action_bridge as a
class Volume:
    def __init__(self,files):self.files=files
    def read_file(self,path):
        if path not in self.files:raise FileNotFoundError(path)
        return [json.dumps(self.files[path]).encode()]
    def iterdir(self,*args,**kwargs):
        return [type("Item",(),{"path":p}) for p in self.files]
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.patch=patch.object(a,"ROOT",Path(self.tmp.name));self.patch.start();self.addCleanup(self.patch.stop)
        self.key=str(uuid.uuid4());self.run="20261203-151259105-f47a";self.job=str(uuid.uuid4())
        self.claim=hashlib.sha256(a.key_for(a.OWNER,self.key).encode()).hexdigest()
        self.record={"actionId":self.key,"phase":"preparing_or_waiting","createdAt":a.now(),"runId":self.run}
        self.meta={"id":self.run,"owner":a.OWNER,"actionHash":a.key_for(a.OWNER,a.key_for(a.OWNER,self.key)),"status":"running","app":"fibo-generate","job":self.job,"outputs":[]}
        self.h=Volume({"runs/"+self.run+"/meta.json":self.meta})
        self.c=Volume({"submission-keys/"+self.claim+".json":{"phase":"accepted","job_id":self.job,"scratch_epoch":"x"}})
    def test_one_spawn_and_changed_inputs(self):
        calls=[]
        def spawn(req):calls.append(req);return type("Call",(),{"object_id":"test-call"})()
        p={"modelId":"fibo-2","modeId":"generate","variant":"lite","values":{"instruction":"cube"},"files":{}}
        a.submit(self.key,p,spawn);a.submit(self.key,p,spawn)
        self.assertEqual(len(calls),1)
        with self.assertRaises(ValueError):a.submit(self.key,{**p,"values":{"instruction":"ball"}},spawn)
    def test_lost_spawn_never_replays(self):
        def fail(_):raise RuntimeError("lost response")
        p={"modelId":"fibo-2","modeId":"generate","variant":"lite","values":{"instruction":"cube"},"files":{}}
        self.assertEqual(a.submit(self.key,p,fail)["phase"],"uncertain")
        self.assertEqual(a.submit(self.key,p,lambda _:self.fail("replayed"))["phase"],"uncertain")
    def test_owner_and_claim(self):
        v,active=a.project(self.key,self.record,self.h,self.c);self.assertEqual(active["jobId"],self.job)
        self.meta["owner"]="different"
        with self.assertRaises(ValueError):a.project(self.key,self.record,self.h,self.c)
        self.meta["owner"]=a.OWNER;self.meta["job"]=str(uuid.uuid4())
        with self.assertRaises(ValueError):a.project(self.key,self.record,self.h,self.c)
    def test_archive_ack_gate(self):
        self.meta["status"]="succeeded";self.meta["outputs"]=[{"file":"out-1.png","name":"result.png","type":"image","size_bytes":7,"sha256":"a"*64}]
        self.assertEqual(a.project(self.key,self.record,self.h,self.c)[0]["phase"],"archiving")
        self.h.files["acks/"+self.job+".json"]={"run_id":self.run,"job_id":self.job,"status":"succeeded","claim":self.claim,"epoch":"x","outputs":self.meta["outputs"]}
        v,active=a.project(self.key,self.record,self.h,self.c);self.assertEqual(v["phase"],"succeeded");self.assertIsNone(active);self.assertFalse(v["cancelAvailable"])
    def test_receipt_disables_cancel(self):
        self.c.files["receipts/"+self.job+".json"]={"id":self.job,"status":"succeeded"}
        v,active=a.project(self.key,self.record,self.h,self.c);self.assertEqual(v["phase"],"archiving");self.assertIsNone(active)
    def test_rejected_before_dispatch(self):
        p={"modelId":"fibo-2","modeId":"generate","variant":"lite","values":{},"files":{}}
        self.assertEqual(a.submit(self.key,p,lambda _:self.fail("dispatched"))["phase"],"failed")
        self.assertEqual(a.status(self.key)[0]["phase"],"failed")
    def test_reserved_failure_not_replayable(self):
        self.meta["job"]=None;self.meta["status"]="failed";self.c.files["submission-keys/"+self.claim+".json"]={"phase":"reserved"}
        self.assertEqual(a.project(self.key,self.record,self.h,self.c)[0]["phase"],"uncertain")
    def test_recovery_only_same_action(self):
        a.path_for(self.key).mkdir()
        a.save(a.path_for(self.key),self.record)
        sent=[]
        class Native:
            def spawn(_,request):
                sent.append(request);return type("Call",(),{"object_id":"recovery-call"})()
        view={"phase":"recoverable","runId":self.run,"jobId":self.job}
        with patch.object(a,"status",return_value=(view,None)),patch.object(a,"native",return_value=Native()):
            a.recover(self.key);a.recover(self.key)
        self.assertEqual(sent,[{"action":"recover","owner":a.OWNER,"key":self.key}])
    def test_archive_ack_url_is_projection_only(self):
        x={"file":"out-1.png","name":"x.png","type":"image","node":"6","size_bytes":2,"sha256":"a"*64}
        self.assertTrue(a.same_outputs([{**x,"url":"/api/history/test"}],[x]))
        self.assertFalse(a.same_outputs([{**x,"sha256":"b"*64}],[x]))
    def test_archive_commit_race(self):
        import modal
        a.path_for(self.key).mkdir()
        a.save(a.path_for(self.key),{**self.record,"callId":"test"})
        self.c.files["receipts/"+self.job+".json"]={"id":self.job,"status":"succeeded"}
        def finish(timeout):
            self.meta["status"]="succeeded"
            self.meta["outputs"]=[{"file":"out-1.png","name":"result.png","type":"image","size_bytes":7,"sha256":"a"*64}]
            self.h.files["acks/"+self.job+".json"]={"run_id":self.run,"job_id":self.job,"status":"succeeded","claim":self.claim,"epoch":"x","outputs":self.meta["outputs"]}
            return {"id":self.run,"status":"succeeded"}
        with patch.object(modal.Volume,"from_name",side_effect=[self.h,self.c]),patch.object(modal.FunctionCall,"from_id") as call:
            call.return_value.get.side_effect=finish
            self.assertEqual(a.status(self.key)[0]["phase"],"succeeded")
    def test_success_handle_waits_for_archive_visibility(self):
        import modal
        a.path_for(self.key).mkdir()
        a.save(a.path_for(self.key),{**self.record,"callId":"test"})
        self.c.files["receipts/"+self.job+".json"]={"id":self.job,"status":"succeeded"}
        with patch.object(modal.Volume,"from_name",side_effect=[self.h,self.c]),patch.object(modal.FunctionCall,"from_id") as call:
            call.return_value.get.return_value={"id":self.run,"status":"succeeded"}
            self.assertEqual(a.status(self.key)[0]["phase"],"archiving")
    def test_completed_pending_archive_can_recover(self):
        import modal
        a.path_for(self.key).mkdir()
        a.save(a.path_for(self.key),{**self.record,"callId":"test"})
        self.meta["status"]="archive_pending"
        self.c.files["receipts/"+self.job+".json"]={"id":self.job,"status":"succeeded"}
        with patch.object(modal.Volume,"from_name",side_effect=[self.h,self.c]),patch.object(modal.FunctionCall,"from_id") as call:
            call.return_value.get.return_value={"id":self.run,"status":"archive_pending"}
            self.assertEqual(a.status(self.key)[0]["phase"],"recoverable")
    def test_batch_spawn_once_and_owner_projection(self):
        sent=[]
        p={"modelId":"fibo-2","modeId":"generate","variant":"lite","values":{"instruction":"cube"},"files":{},"batchCount":2}
        spawn=lambda payload:(sent.append(payload),type("Call",(),{"object_id":"batch-call"})())[1]
        a.submit(self.key,p,spawn);a.submit(self.key,p,spawn)
        self.assertEqual(len(sent),1);self.assertEqual(sent[0]["action"],"batch_run")
        record=a.load(self.key);self.assertEqual(record["batchCount"],2)
        children=[{"index":i,"key":a.child_key(a.OWNER,self.key,i),"seed":42+i,"status":"planned","runId":None,"jobId":None} for i in range(2)]
        parent={"id":a.owner_key(a.OWNER,self.key),"key":self.key,"owner":a.OWNER,"status":"running","children":children}
        h=Volume({"batches/"+parent["id"]+".json":parent});c=Volume({})
        v,_=a.batch_status(self.key,record,h,c,False)
        self.assertEqual(v["completedCount"],0);self.assertEqual(v["phase"],"preparing_or_waiting")
        v,_=a.batch_status(self.key,record,h,c,True)
        self.assertEqual(v["phase"],"recoverable");self.assertTrue(all(x["phase"]=="skipped" for x in v["children"]))
        parent["owner"]="other"
        with self.assertRaises(ValueError):a.batch_status(self.key,record,h,c)
    def test_batch_partial_output_requires_child_ack(self):
        record={**self.record,"batchCount":2};ck=a.child_key(a.OWNER,self.key,0)
        claim=hashlib.sha256(a.key_for(a.OWNER,ck).encode()).hexdigest()
        self.meta["actionHash"]=a.key_for(a.OWNER,a.key_for(a.OWNER,ck))
        self.meta.update(status="succeeded",outputs=[{"file":"out-1.png","name":"result.png","type":"image","node":"1","size_bytes":7,"sha256":"a"*64}])
        self.c.files["submission-keys/"+claim+".json"]={"phase":"accepted","job_id":self.job,"scratch_epoch":"x"}
        parent={"id":a.owner_key(a.OWNER,self.key),"key":self.key,"owner":a.OWNER,"status":"partial","children":[{"index":0,"key":ck,"seed":42,"status":"succeeded","runId":self.run,"jobId":self.job},{"index":1,"key":a.child_key(a.OWNER,self.key,1),"seed":43,"status":"skipped","runId":None,"jobId":None}]}
        self.h.files["batches/"+parent["id"]+".json"]=parent
        v,_=a.batch_status(self.key,record,self.h,self.c,True)
        self.assertEqual(v["phase"],"recoverable");self.assertFalse(v["outputs"]);self.assertFalse(v["deleteAvailable"])
        self.h.files["acks/"+self.job+".json"]={"run_id":self.run,"job_id":self.job,"status":"succeeded","claim":claim,"epoch":"x","outputs":self.meta["outputs"]}
        v,_=a.batch_status(self.key,record,self.h,self.c,True)
        self.assertEqual(v["phase"],"partial");self.assertEqual(v["completedCount"],2);self.assertTrue(v["deleteAvailable"])
        self.assertEqual(v["outputs"][0]["file"],"out-b1-out-1.png")
        self.assertEqual(v["outputs"][0]["runId"],self.run)
        self.meta.update(deleted=True,status="deleting",inputs=[],outputs=[])
        v,_=a.batch_status(self.key,record,self.h,self.c,True)
        self.assertFalse(v["outputs"]);self.assertEqual(v["children"][0]["phase"],"deleted")
    def test_batch_file_requires_exact_owned_child_and_checksum(self):
        import modal,base64
        raw=b"synthetic-output";ck=a.child_key(a.OWNER,self.key,0)
        claim=hashlib.sha256(a.key_for(a.OWNER,ck).encode()).hexdigest()
        out={"file":"out-1.png","name":"result.png","type":"image","node":"1","size_bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        self.meta.update(actionHash=a.key_for(a.OWNER,a.key_for(a.OWNER,ck)),status="succeeded",outputs=[out])
        self.c.files["submission-keys/"+claim+".json"]={"phase":"accepted","job_id":self.job,"scratch_epoch":"x"}
        self.h.files["acks/"+self.job+".json"]={"run_id":self.run,"job_id":self.job,"status":"succeeded","claim":claim,"epoch":"x","outputs":[out]}
        parent={"id":a.owner_key(a.OWNER,self.key),"key":self.key,"owner":a.OWNER,"status":"partial","children":[{"index":0,"key":ck,"seed":42,"status":"succeeded","runId":self.run,"jobId":self.job},{"index":1,"key":a.child_key(a.OWNER,self.key,1),"seed":43,"status":"skipped","runId":None,"jobId":None}]}
        self.h.files["batches/"+parent["id"]+".json"]=parent
        a.path_for(self.key).mkdir();a.save(a.path_for(self.key),{**self.record,"batchCount":2})
        def volume(name,**kw):return self.h if name=="renderlab-history-state" else self.c
        with patch.object(modal.Volume,"from_name",side_effect=volume),patch.object(a,"native") as native:
            native.return_value.remote.return_value={"data_base64":base64.b64encode(raw).decode(),"content_type":"image/png"}
            self.assertEqual(a.media(self.key,"out-b1-out-1.png")["content_type"],"image/png")
            native.return_value.remote.assert_called_once_with({"action":"file","owner":a.OWNER,"id":self.run,"file":"out-1.png"})
            for name in ("out-b2-out-1.png","out-b3-out-1.png","out-b1-out-2.png","out-b1-../out-1.png"):
                with self.assertRaises(ValueError):a.media(self.key,name)
            self.h.files.pop("acks/"+self.job+".json")
            with self.assertRaises(ValueError):a.media(self.key,"out-b1-out-1.png")
            self.assertEqual(native.return_value.remote.call_count,1)
if __name__=="__main__":unittest.main()
