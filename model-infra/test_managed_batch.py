import copy,json,tempfile,unittest
from pathlib import Path
from managed_batch import BatchStore,plan,run_batch,recover_batch,delete_batch,child_key
ROOT=Path(__file__).resolve().parent.parent/"workflow-registry"
class BatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.checkpoints=[]
        self.store=BatchStore(self.tmp.name,lambda:self.checkpoints.append(copy.deepcopy(list(Path(self.tmp.name).glob("*.json")))))
        self.req={"action":"batch_run","owner":"test","key":"batch-1","model_id":"fibo-2","mode_id":"generate","batch_count":4,"variant":"lite","inputs":{"mode":"generate","seed":2147483646,"instruction":"cube"},"originals":[]}
        self.sent=[]
    def result(self,i,status="succeeded"):
        return {"id":f"20261203-151259{i:03d}-f47a","job":f"00000000-0000-0000-0000-{i:012d}","status":status}
    def invoke(self,p):
        self.sent.append(copy.deepcopy(p))
        record=self.store.get("test","batch-1")
        self.assertEqual(record["children"][len(self.sent)-1]["status"],"dispatching")
        return self.result(len(self.sent))
    def test_plan_bounds_and_owner_scope(self):
        p,_=plan(self.req,ROOT)
        self.assertEqual([x["seed"] for x in p["children"]],[2147483646,2147483647,1,2])
        self.assertEqual(len({x["key"] for x in p["children"]}),4)
        self.assertNotEqual(child_key("other","batch-1",0),p["children"][0]["key"])
        for n in (1,5,True,2.5):
            with self.assertRaises(ValueError):plan({**self.req,"batch_count":n},ROOT)
        with self.assertRaises(ValueError):plan({**self.req,"model_id":"birefnet"},ROOT)
        with self.assertRaises(ValueError):plan({**self.req,"inputs":{"mode":"edit","seed":42}},ROOT)
    def test_run_order_and_duplicate_no_replay(self):
        p=run_batch(self.req,ROOT,self.store,self.invoke)
        self.assertEqual(p["status"],"succeeded");self.assertEqual(len(self.sent),4)
        self.assertEqual([x["inputs"]["seed"] for x in self.sent],[2147483646,2147483647,1,2])
        self.assertEqual(self.req["inputs"]["seed"],2147483646)
        self.assertEqual(run_batch(self.req,ROOT,self.store,self.invoke),p)
        with self.assertRaises(ValueError):run_batch({**self.req,"batch_count":3},ROOT,self.store,self.invoke)
        self.assertEqual(len(self.sent),4);self.assertIsNone(self.store.get("other","batch-1"))
    def test_interruption_stops_remaining_and_recover_original_only(self):
        def fail(p):
            self.sent.append(p)
            if len(self.sent)==2:raise RuntimeError("ambiguous")
            return self.result(1)
        p=run_batch(self.req,ROOT,self.store,fail)
        self.assertEqual(p["status"],"recoverable")
        self.assertEqual([c["status"] for c in p["children"]],["succeeded","uncertain","skipped","skipped"])
        calls=[]
        p=recover_batch("test","batch-1",self.store,lambda r:(calls.append(r),self.result(2))[1])
        self.assertEqual(calls,[{"action":"recover","owner":"test","key":child_key("test","batch-1",1)}])
        self.assertEqual(p["status"],"partial");self.assertEqual(len(self.sent),2)
    def test_canceled_child_stops_batch(self):
        p=run_batch(self.req,ROOT,self.store,lambda r:self.result(1,"canceled"))
        self.assertEqual(p["status"],"canceled")
        self.assertEqual([c["status"] for c in p["children"]],["canceled","skipped","skipped","skipped"])
    def test_delete_preflight_and_exact_children(self):
        p=run_batch(self.req,ROOT,self.store,self.invoke);calls=[]
        with self.assertRaises(ValueError):delete_batch("test","batch-1",self.store,lambda r:calls.append(r),lambda o,c:c["index"]!=2)
        self.assertEqual(calls,[])
        p=delete_batch("test","batch-1",self.store,lambda r:(calls.append(r),True)[1],lambda o,c:True)
        self.assertEqual(p["status"],"deleted");self.assertEqual(len(calls),4)
        self.assertTrue(all(r["action"]=="delete" and r["owner"]=="test" for r in calls))
        delete_batch("test","batch-1",self.store,lambda r:self.fail("repeat deletion"),lambda o,c:True)
    def test_commit_failure_never_dispatches(self):
        store=BatchStore(self.tmp.name,lambda:(_ for _ in ()).throw(RuntimeError("commit failed")))
        with self.assertRaises(RuntimeError):run_batch(self.req,ROOT,store,lambda r:self.fail("dispatched"))
    def test_crash_after_parent_reservation(self):
        p,_=plan(self.req,ROOT);p["children"][0]["status"]="dispatching";self.store.save(p)
        self.assertEqual(run_batch(self.req,ROOT,self.store,lambda r:self.fail("replayed")),p)
        calls=[]
        result=recover_batch("test","batch-1",self.store,lambda r:(calls.append(r),None)[1])
        self.assertEqual([c["status"] for c in result["children"]],["uncertain","skipped","skipped","skipped"])
        self.assertEqual(len(calls),1);self.assertEqual(calls[0]["action"],"recover")
    def test_seedless_other_model_opt_in(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);model=root/"models"/"another-model";model.mkdir(parents=True)
            (model/"form.json").write_text(json.dumps({"modes":[{"id":"render","workflowIds":["other-graph"],"fields":[],"batch":{"maxCount":3}}]}),encoding="utf-8")
            req={**self.req,"model_id":"another-model","mode_id":"render","inputs":{"workflow_id":"other-graph","values":{"text":"test"}},"batch_count":3}
            parent,seed=plan(req,root)
            self.assertIsNone(seed);self.assertEqual([x["seed"] for x in parent["children"]],[None,None,None])
            self.assertEqual(run_batch(req,root,self.store,self.invoke)["status"],"succeeded")
            self.assertTrue(all(r["inputs"]==req["inputs"] for r in self.sent))
    def test_delete_interrupted_after_exact_child_tombstone(self):
        run_batch(self.req,ROOT,self.store,self.invoke)
        deleted=set();calls=[]
        def remove(r):
            calls.append(r["id"])
            deleted.add(r["id"])
            if len(calls)==2:raise RuntimeError("response interrupted after tombstone")
            return True
        def verify(owner,child):
            return "deleted" if child["runId"] in deleted else True
        with self.assertRaises(RuntimeError):delete_batch("test","batch-1",self.store,remove,verify)
        self.assertEqual(self.store.get("test","batch-1")["status"],"deleting")
        p=delete_batch("test","batch-1",self.store,remove,verify)
        self.assertEqual(p["status"],"deleted")
        self.assertEqual(len(calls),4);self.assertEqual(len(set(calls)),4)
    def test_shared_preparation_once_distinct_graph_seeds(self):
        calls=[]
        def prepare(p):
            calls.append(p)
            return {"workflow_id":"fibo-generate","values":{"seed":42,"vgl":"same"},"uploads":[],"metadata":{"seed":42}}
        parent=run_batch(self.req,ROOT,self.store,self.invoke,prepare)
        self.assertEqual(parent["status"],"succeeded");self.assertEqual(parent["preparationCalls"],1)
        self.assertEqual(len(calls),1)
        self.assertEqual([p["prepared"]["values"]["seed"] for p in self.sent],[2147483646,2147483647,1,2])
        self.assertTrue(all(p["prepared"]["values"]["vgl"]=="same" and p["prepared"]["metadata"]["seed"]==42 for p in self.sent))
    def test_cancel_before_first_and_between_children(self):
        p=run_batch(self.req,ROOT,self.store,lambda r:self.fail("admitted"),canceled=lambda *_:True)
        self.assertEqual(p["status"],"canceled")
        self.assertTrue(all(c["status"]=="skipped" for c in p["children"]))
        request={**self.req,"key":"batch-2"}
        calls=[]
        p=run_batch(request,ROOT,self.store,lambda r:(calls.append(r),self.result(1))[1],canceled=lambda *_:len(calls)>0)
        self.assertEqual(p["status"],"partial");self.assertEqual(len(calls),1)
        self.assertEqual([c["status"] for c in p["children"]],["succeeded","skipped","skipped","skipped"])
    def test_shared_cleanup_after_all_children(self):
        parent=run_batch(self.req,ROOT,self.store,self.invoke)
        removed=[]
        def shared(pid,owner):
            self.assertEqual(pid,parent["id"]);self.assertEqual(owner,"test")
            self.assertTrue(all(c["status"]=="deleted" for c in self.store.get(owner,"batch-1")["children"]))
            removed.append(pid)
        p=delete_batch("test","batch-1",self.store,lambda r:True,lambda o,c:True,shared)
        self.assertEqual(p["status"],"deleted");self.assertEqual(removed,[parent["id"]])
if __name__=="__main__":unittest.main()