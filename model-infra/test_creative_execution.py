"""A4 lifecycle tests with durable local files and fake native execution."""
import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from creative_execution import AppActions,verified_terminal,verified_cancel_route
from creative_apps import APP_ROOT,REGISTRY
from managed_batch import BatchStore,run_batch,recover_batch,owner_key,child_key

class AppExecutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.commits=[];self.sent=[]
        self.actions=AppActions(self.root,lambda:self.commits.append(True),REGISTRY,APP_ROOT,terminal_verified=lambda *_:True)
        self.request={"action":"app_run","owner":"alice","key":"action-1","request":{"appId":"create-image","values":{"instruction":"A cube"},"files":{}}}
    def save_run(self,p,status="succeeded",number=1):
        rid=f"20261204-010203{number:03d}-abcd"
        directory=self.root/"runs"/rid;directory.mkdir(parents=True,exist_ok=True)
        value={"id":rid,"owner":p["owner"],"actionHash":owner_key(p["owner"],owner_key(p["owner"],p["key"])),
               "status":status,"job":f"00000000-0000-0000-0000-{number:012d}","app":p.get("creative",{}).get("workflowId","fibo-generate")}
        if "creative" in p:value["creative"]=copy.deepcopy(p["creative"])
        (directory/"meta.json").write_text(json.dumps(value),encoding="utf-8")
        return value
    def invoke(self,p):
        self.sent.append(copy.deepcopy(p))
        self.assertTrue(self.commits);self.assertIsNotNone(self.actions.record(p["owner"],p["key"]))
        return self.save_run(p,number=len(self.sent))
    def test_inspection_is_read_only_and_no_native(self):
        def never(p):self.fail("inspection invoked native")
        c=self.actions.handle({"action":"app_catalog","owner":"alice"},never)
        self.assertEqual(len([a for a in c["apps"] if "template" not in a]),4)
        r=self.actions.handle({"action":"app_validate","owner":"alice","request":self.request["request"]},never)
        self.assertEqual(r["workflowId"],"fibo-generate")
        self.assertNotIn("modelRequest",r)
        self.assertEqual(self.commits,[])
        self.assertFalse((self.root/"app-actions").exists())
        with self.assertRaises(ValueError):self.actions.handle({"action":"app_catalog","owner":""},never)
    def test_single_reserves_before_native_and_persists_only_identity(self):
        r=self.actions.handle(self.request,self.invoke)
        self.assertEqual(r["status"],"succeeded")
        route=r["route"];p=self.sent[0]
        self.assertEqual(route["workflowId"],"fibo-generate");self.assertEqual(route["variant"],"lite")
        self.assertEqual(p["creative"],route);self.assertEqual(r["result"]["creative"],route)
        self.assertEqual(p["inputs"]["instruction"],"A cube")
        record=self.actions.record("alice","action-1")
        self.assertNotIn("A cube",json.dumps(record));self.assertNotIn("inputs",record)
        self.assertNotIn("owner",r["result"])
        self.assertEqual(self.actions.handle({"action":"app_get","owner":"alice","key":"action-1"},self.invoke),r)
    def test_duplicate_and_catalog_changes_never_replay(self):
        first=self.actions.handle(self.request,self.invoke)
        with patch("creative_execution.resolve",side_effect=AssertionError("must not re-resolve")):
            self.assertEqual(self.actions.handle(self.request,self.invoke),first)
            changed=copy.deepcopy(self.request);changed["request"]["values"]["instruction"]="Different"
            with self.assertRaises(ValueError):self.actions.handle(changed,self.invoke)
        self.assertEqual(len(self.sent),1)
        self.assertIsNone(self.actions.handle({"action":"app_get","owner":"bob","key":"action-1"},self.invoke))
        self.assertEqual(self.actions.handle({**self.request,"owner":"bob"},self.invoke)["status"],"succeeded")
        self.assertEqual(len(self.sent),2)
    def test_crash_before_native_and_retry_fail_closed(self):
        def interrupted(p):raise RuntimeError("interrupted before run")
        with self.assertRaises(RuntimeError):self.actions.handle(self.request,interrupted)
        def never(p):self.fail("replayed uncertain action")
        self.assertEqual(self.actions.handle(self.request,never)["status"],"reserved")
        self.assertEqual(self.actions.handle({"action":"app_recover","owner":"alice","key":"action-1"},never)["status"],"reserved")
        with self.assertRaises(ValueError):self.actions.assert_legacy_available("alice","action-1")
        self.actions.assert_legacy_available("bob","action-1")
    def test_commit_failure_prevents_native(self):
        actions=AppActions(self.root,lambda:(_ for _ in ()).throw(RuntimeError("commit failed")),REGISTRY,APP_ROOT)
        with self.assertRaises(RuntimeError):actions.handle(self.request,lambda p:self.fail("native invoked"))
    def test_existing_legacy_key_and_claim_block_app(self):
        self.save_run({"owner":"alice","key":"action-1"})
        with self.assertRaises(ValueError):self.actions.handle(self.request,self.invoke)
        req={**self.request,"key":"claim-only"}
        actions=AppActions(self.root,lambda:None,REGISTRY,APP_ROOT,lambda o,k:k=="claim-only")
        with self.assertRaises(ValueError):actions.handle(req,self.invoke)
        self.assertEqual(self.sent,[])
    def test_app_only_envelope_and_invalid_route_fail_before_commit(self):
        for extra in ("creative","prepared","inputs","model_id","batch_parent"):
            with self.assertRaises(ValueError):self.actions.handle({**self.request,extra:{}},self.invoke)
        for payload in ({"appId":"unknown","values":{},"files":{}},{"appId":"create-image","values":{"instruction":"cube"},"files":{},"catalogRevision":"stale"}):
            with self.assertRaises(ValueError):self.actions.handle({**self.request,"request":payload},self.invoke)
        self.assertEqual(self.commits,[])
    def test_recover_original_only_and_identity_preserved(self):
        def lost(p):
            self.sent.append(p);return self.save_run(p,"archive_pending")
        r=self.actions.handle(self.request,lost)
        self.assertEqual(r["status"],"archive_pending")
        def recover(p):
            self.assertEqual(p,{"action":"recover","owner":"alice","key":"action-1"})
            return self.save_run(self.sent[0])
        recovered=self.actions.handle({"action":"app_recover","owner":"alice","key":"action-1"},recover)
        self.assertEqual(recovered["status"],"succeeded")
        self.assertEqual(recovered["route"],r["route"])
        self.assertEqual(recovered["result"]["job"],r["result"]["job"])
    def test_batch_identity_and_legacy_child_collision(self):
        req=copy.deepcopy(self.request);req["request"]["batchCount"]=3
        store=BatchStore(self.root/"batches",lambda:self.commits.append(True))
        def child(p):
            self.sent.append(copy.deepcopy(p))
            self.assertEqual(self.actions.record("alice","action-1")["route"],p["creative"])
            return self.save_run(p,number=len(self.sent))
        def prepare(p):
            return {"model_id":"fibo-2","workflow_id":"fibo-generate","values":{"seed":42,"vgl":"same"}}
        def invoke(p):return run_batch(p,REGISTRY,store,child,prepare)
        view=self.actions.handle(req,invoke)
        self.assertEqual(view["status"],"succeeded")
        self.assertEqual(view["result"]["creative"],view["route"])
        self.assertEqual([c["creative"] for c in view["result"]["children"]],[view["route"]]*3)
        self.assertEqual(len(self.sent),3)
        for child in view["result"]["children"]:
            with self.assertRaises(ValueError):self.actions.assert_legacy_available("alice",child["key"])
        self.assertEqual(self.actions.handle(req,lambda _:self.fail("replayed batch")),view)
    def test_batch_preparation_mismatch_never_invokes_child(self):
        req=copy.deepcopy(self.request);req["request"]["batchCount"]=2
        store=BatchStore(self.root/"batches",lambda:None)
        def invoke(p):
            return run_batch(p,REGISTRY,store,lambda _:self.fail("wrong graph admitted"),
                             lambda _:{"model_id":"fibo-2","workflow_id":"fibo-edit-1","values":{"seed":42}})
        r=self.actions.handle(req,invoke)
        self.assertEqual(r["status"],"failed")
        self.assertTrue(all(c["status"]=="skipped" for c in r["result"]["children"]))
    def test_batch_recovery_rejects_child_identity_mismatch(self):
        req=copy.deepcopy(self.request);req["request"]["batchCount"]=2
        store=BatchStore(self.root/"batches",lambda:None)
        def invoke(p):
            return run_batch(p,REGISTRY,store,lambda q:self.save_run(q,"archive_pending"))
        self.assertEqual(self.actions.handle(req,invoke)["status"],"recoverable")
        calls=[]
        def recover(p):
            return recover_batch(p["owner"],p["key"],store,lambda q:(calls.append(q),{"id":"20261204-010203001-abcd","job":"00000000-0000-0000-0000-000000000001","status":"succeeded"})[1])
        r=self.actions.handle({"action":"app_recover","owner":"alice","key":"action-1"},recover)
        self.assertEqual(r["status"],"recoverable")
        self.assertEqual(calls,[{"action":"recover","owner":"alice","key":child_key("alice","action-1",0)}])
    def test_terminal_proof_requires_claim_ack_and_exact_manifest(self):
        job="00000000-0000-0000-0000-000000000001"
        o={"file":"out-01.png","type":"image","name":"image.png","node":"8","size_bytes":1,"sha256":"a"*64}
        entry={"job":job,"id":"20261204-010203001-abcd","status":"succeeded","outputs":[o]}
        claim={"phase":"accepted","job_id":job,"scratch_epoch":"epoch"}
        ack={"job_id":job,"claim":"claim","epoch":"epoch","run_id":entry["id"],"status":"succeeded","outputs":[{**o,"url":"/private"}]}
        self.assertTrue(verified_terminal(entry,"claim",claim,ack))
        for change in ({"claim":"wrong"},{"epoch":"wrong"},{"status":"failed"},{"outputs":[{**o,"sha256":"b"*64}]},{"outputs":[]},{"run_id":"wrong"}):
            self.assertFalse(verified_terminal(entry,"claim",claim,{**ack,**change}))
        self.assertFalse(verified_terminal(entry,"claim",{**claim,"phase":"reserved"},ack))
    def test_unacknowledged_terminal_not_reported_as_archived(self):
        actions=AppActions(self.root,lambda:self.commits.append(True),REGISTRY,APP_ROOT)
        r=actions.handle(self.request,self.invoke)
        self.assertEqual(r["status"],"archive_pending")
        self.assertEqual(r["result"]["outputs"],[])
        calls=[]
        def recover(p):
            calls.append(p)
            actions.terminal_verified=lambda *_:True
        v=actions.handle({"action":"app_recover","owner":"alice","key":"action-1"},recover)
        self.assertEqual(v["status"],"succeeded")
        self.assertEqual(calls,[{"action":"recover","owner":"alice","key":"action-1"}])
    def test_deleted_tombstone_keeps_identity_and_reservation(self):
        r=self.actions.handle(self.request,self.invoke)
        path=self.root/"runs"/r["result"]["id"]/"meta.json"
        data=json.loads(path.read_text());data.update(deleted=True,inputs=[],outputs=[],values={})
        path.write_text(json.dumps(data),encoding="utf-8")
        self.assertEqual(self.actions.handle(self.request,lambda _:self.fail("replayed deleted action"))["status"],"deleted")
        data["creative"]["appId"]="other";path.write_text(json.dumps(data),encoding="utf-8")
        with self.assertRaises(ValueError):self.actions.handle(self.request,self.invoke)
    def test_app_delete_exact_action_and_tombstone(self):
        r=self.actions.handle(self.request,self.invoke)
        path=self.root/"runs"/r["result"]["id"]/"meta.json"
        req={"action":"app_delete","owner":"alice","key":"action-1","requestHash":r["route"]["requestHash"]}
        calls=[]
        def remove(payload):
            calls.append(payload)
            self.assertEqual(payload,{"action":"delete","owner":"alice","id":r["result"]["id"]})
            data=json.loads(path.read_text());data.update(deleted=True,inputs=[],outputs=[],values={})
            path.write_text(json.dumps(data),encoding="utf-8")
            return True
        # Another owner never reaches alice's run: bob's key was never saved, so he gets his own tombstone.
        self.assertEqual(self.actions.handle({**req,"owner":"bob"},remove)["status"],"deleted")
        with self.assertRaises(ValueError):self.actions.handle({**req,"requestHash":"a"*64},remove)
        with self.assertRaises(ValueError):self.actions.handle({**req,"id":r["result"]["id"]},remove)
        self.assertFalse(calls)
        self.assertEqual(self.actions.handle(req,remove)["status"],"deleted")
        self.assertEqual(self.actions.handle(req,remove)["status"],"deleted")
        self.assertEqual(self.actions.handle(self.request,remove)["status"],"deleted")
        self.assertEqual(len(calls),1)

    def test_never_saved_action_delete_leaves_a_tombstone_that_blocks_a_late_submit(self):
        """FMEA F0b: the API gave up on a submit the writer never saved; the submit may still be in flight."""
        from managed_batch import digest
        h=digest(self.request["request"])
        req={"action":"app_delete","owner":"alice","key":"action-1","requestHash":h}
        v=self.actions.handle(req,lambda _:self.fail("nothing to delete"))
        self.assertEqual(v["status"],"deleted")
        self.assertEqual(v["result"],{"deleted":True,"inputs":[],"outputs":[],"reservation":True,"creative":v["route"]})
        self.assertEqual(self.actions.handle(req,lambda _:self.fail("again"))["status"],"deleted")  # idempotent
        # The late submit (same key, same request) finds the tombstone and never runs.
        self.assertEqual(self.actions.handle(self.request,lambda _:self.fail("late submit ran"))["status"],"deleted")
        reserve={**self.request,"action":"app_reserve"}
        r=self.actions.handle(reserve,lambda _:self.fail("late reserve ran"))
        self.assertEqual((r["status"],r["new"]),("deleted",False))
        # A different request under the same key is refused, as for any used key.
        other={**self.request,"request":{**self.request["request"],"values":{**self.request["request"]["values"],"seed":99}}}
        with self.assertRaises(ValueError):self.actions.handle(other,lambda _:self.fail("ran"))

    def test_D1_canceled_before_any_gpu_reports_canceled_and_can_be_deleted(self):
        reserve={**self.request,"action":"app_reserve"}
        self.assertTrue(self.actions.handle(reserve,lambda _:self.fail("reserve ran"))["new"])
        rec=self.actions.cancel_reserved("alice","action-1")
        self.assertTrue(rec["canceled"])
        v=self.actions.handle({"action":"app_get","owner":"alice","key":"action-1"},lambda _:None)
        self.assertEqual((v["status"],v["result"]),("canceled",{"status":"canceled"}))
        self.assertEqual(self.actions.cancel_reserved("alice","action-1"),rec)  # idempotent
        # The same click again never runs: the key is used.
        self.assertEqual(self.actions.handle(self.request,lambda _:self.fail("late submit ran"))["status"],"canceled")
        req={"action":"app_delete","owner":"alice","key":"action-1","requestHash":v["route"]["requestHash"]}
        d=self.actions.handle(req,lambda _:self.fail("nothing stored to delete"))
        self.assertEqual(d["status"],"deleted")

    def test_delete_of_a_key_held_by_a_legacy_run_is_not_tombstoned(self):
        self.actions.claim_exists=lambda owner,key:True  # e.g. a gateway claim for this key
        req={"action":"app_delete","owner":"alice","key":"action-1","requestHash":"a"*64}
        self.assertIsNone(self.actions.handle(req,lambda _:self.fail("ran")))
        self.assertIsNone(self.actions.record("alice","action-1"))

    def test_unstarted_evidence_rules(self):
        from creative_execution import unstarted_evidence
        old={"job":None,"created":"2026-12-10T10:00:00Z"};t=1796896800+900  # created + 15 min
        self.assertTrue(unstarted_evidence(old,None,None,t))
        self.assertFalse(unstarted_evidence(old,None,None,t-1))            # too recent: may be in flight
        self.assertFalse(unstarted_evidence({**old,"job":"j"},None,None,t))  # has a job: never
        self.assertTrue(unstarted_evidence(old,{"phase":"refused"},None,0))  # gateway refused: proven at once
        self.assertFalse(unstarted_evidence(old,{"phase":"accepted","job_id":"j"},None,t))
        self.assertFalse(unstarted_evidence(old,{"phase":"reserved"},None,t))  # gateway unsure
        self.assertFalse(unstarted_evidence(old,None,"submitted",t))        # render queue still owns it
        self.assertFalse(unstarted_evidence(old,None,"settled",t))          # a task row: a GPU call may have run
        self.assertFalse(unstarted_evidence({"job":None,"created":"bad"},None,None,t))

    def test_app_delete_job_less_lost_run_only_with_proof(self):
        r=self.actions.handle(self.request,self.invoke)
        path=self.root/"runs"/r["result"]["id"]/"meta.json"
        entry=json.loads(path.read_text());entry.update(status="lost",job=None);path.write_text(json.dumps(entry))
        req={"action":"app_delete","owner":"alice","key":"action-1","requestHash":r["route"]["requestHash"]}
        settled=[]
        def settle(owner,key):
            settled.append((owner,key))
            e=json.loads(path.read_text());e["status"]="failed";path.write_text(json.dumps(e))
        self.actions.settle_unstarted=settle
        self.actions.terminal_verified=lambda *_:False
        self.actions.unstarted=lambda *_:False
        with self.assertRaises(ValueError):self.actions.handle(req,lambda _:self.fail("deleted without proof"))
        self.assertEqual(settled,[])
        self.actions.unstarted=lambda owner,key,run:run.get("job") is None
        def remove(payload):
            data=json.loads(path.read_text());data.update(deleted=True,inputs=[],outputs=[],values={})
            path.write_text(json.dumps(data),encoding="utf-8");return True
        self.assertEqual(self.actions.handle(req,remove)["status"],"deleted")
        self.assertEqual(settled,[("alice","action-1")])

    def test_app_delete_requires_verified_terminal_and_real_tombstone(self):
        r=self.actions.handle(self.request,self.invoke)
        req={"action":"app_delete","owner":"alice","key":"action-1","requestHash":r["route"]["requestHash"]}
        self.actions.terminal_verified=lambda *_:False
        with self.assertRaises(ValueError):self.actions.handle(req,lambda _:self.fail("Unverified deletion"))
        self.actions.terminal_verified=lambda *_:True
        with self.assertRaises(ValueError):self.actions.handle(req,lambda _:True)
        self.assertEqual(self.actions.handle({"action":"app_get","owner":"alice","key":"action-1"},self.invoke)["status"],"succeeded")

    def test_app_delete_deleting_resume_requires_original_ack(self):
        r=self.actions.handle(self.request,self.invoke)
        path=self.root/"runs"/r["result"]["id"]/"meta.json"
        entry=json.loads(path.read_text());entry["status"]="deleting";path.write_text(json.dumps(entry))
        req={"action":"app_delete","owner":"alice","key":"action-1","requestHash":r["route"]["requestHash"]}
        self.actions.terminal_verified=lambda *_:False
        with self.assertRaises(ValueError):self.actions.handle(req,lambda _:self.fail("Missing original ack"))
        self.actions.terminal_verified=lambda owner,key,entry:entry["status"]=="succeeded"
        def remove(payload):
            entry.update(deleted=True,inputs=[],outputs=[],values={})
            path.write_text(json.dumps(entry))
            return True
        self.assertEqual(self.actions.handle(req,remove)["status"],"deleted")

    def test_app_delete_batch_uses_parent_key(self):
        req=copy.deepcopy(self.request);req["request"]["batchCount"]=2
        store=BatchStore(self.root/"batches",lambda:None)
        # Use distinct synthetic run IDs from the two child calls.
        children=[]
        def child(p):
            children.append(p)
            return self.save_run(p,number=len(children))
        r=self.actions.handle(req,lambda p:run_batch(p,REGISTRY,store,child))
        self.assertEqual(r["status"],"succeeded")
        def remove(p):
            self.assertEqual(p,{"action":"batch_delete","owner":"alice","key":"action-1"})
            parent=store.get("alice","action-1")
            parent["status"]="deleted"
            for c in parent["children"]:c["status"]="deleted"
            store.save(parent)
            return parent
        self.assertEqual(self.actions.handle({"action":"app_delete","owner":"alice","key":"action-1","requestHash":r["route"]["requestHash"]},remove)["status"],"deleted")

    def test_cancel_route_requires_exact_owner_key_and_fingerprint(self):
        fingerprint="a"*64
        route={"batchCount":2,"requestHash":fingerprint}
        record={"owner":"alice","key":"action-1","route":route}
        self.assertEqual(verified_cancel_route(record,"alice","action-1",fingerprint),route)
        for owner,key,proof in (("bob","action-1",fingerprint),("alice","other",fingerprint),("alice","action-1","b"*64)):
            with self.assertRaises(ValueError):verified_cancel_route(record,owner,key,proof)
        for count in (True,0,5,"2"):
            with self.assertRaises(ValueError):
                verified_cancel_route({**record,"route":{**route,"batchCount":count}},"alice","action-1",fingerprint)
        self.assertEqual(verified_cancel_route({**record,"route":{**route,"batchCount":1}},"alice","action-1",fingerprint)["batchCount"],1)

if __name__=="__main__":unittest.main()