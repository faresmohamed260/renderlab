"""Offline management tests; no native provider calls or real archive deletion."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from fastapi.testclient import TestClient
from async_jobs import JobStore
from auth_api import create_app
from test_async_jobs import Transport, REQ, native, RID, OWNER, A, B, LOOP
from test_auth_api import Provider

class ManagementTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path=Path(d.name)/"jobs.db"
        self.now=1000
        self.transport=Transport()
        self.cancel_batch=Mock(return_value={"requested":True,"confirmed":False})
        self.revoked=set()
        self.open()
        self.h={"Authorization":"Bearer a"}

    def open(self,enabled=True,deletion_enabled=None,deletion_job_ids=None):
        self.store=JobStore(self.path,self.transport,clock=lambda:self.now)
        self.client=TestClient(create_app(Provider(),lambda i:i.user_id not in self.revoked,
             lambda _:self.fail("Unexpected synchronous native call"),
             allowed_origins=[LOOP],qualification_users=(A,B),job_store=self.store,
             management=enabled,cancel_batch=self.cancel_batch,deletion_enabled=deletion_enabled,
             deletion_job_ids=deletion_job_ids),base_url=LOOP)

    def start(self,settled=False):
        r=self.client.post("/v1/jobs",json=REQ,headers=self.h)
        self.assertEqual(r.status_code,202,r.text)
        self.jid=r.json()["id"]
        self.url="/v1/jobs/"+self.jid
        if settled:
            self.transport.results["fc-private-1"]=native()
            self.assertEqual(self.client.get(self.url,headers=self.h).json()["status"],"succeeded")

    def delete(self,key="delete-1",headers=None):
        return self.client.post(self.url+"/delete",json={"key":key},headers=self.h if headers is None else headers)

    def cancel(self,headers=None):
        return self.client.post(self.url+"/cancel",json={},headers=self.h if headers is None else headers)

    def test_pending_delete_refused_and_batch_stop_not_confirmed(self):
        self.start()
        self.assertEqual(self.delete().status_code,409)
        r=self.cancel()
        self.assertEqual(r.status_code,202)
        self.assertEqual(r.json(),{"id":self.jid,"requested":True,"confirmed":False,"status":"stop_requested"})
        self.cancel_batch.assert_called_once_with(OWNER,REQ["key"],native()["route"]["requestHash"])
        self.assertEqual(self.client.get(self.url,headers=self.h).json()["status"],"running")
        self.assertEqual(len(self.transport.calls),1)

    def test_one_image_of_a_batch_can_be_canceled(self):
        """R7 / O1 (owner 2026-12-13): {"image": n} cancels one image; malformed envelopes never reach the writer."""
        self.start()
        r=self.client.post(self.url+"/cancel",json={"image":1},headers=self.h)
        self.assertEqual(r.status_code,202,r.text)
        self.cancel_batch.assert_called_once_with(OWNER,REQ["key"],native()["route"]["requestHash"],1)
        for bad in ({"image":"1"},{"image":1,"x":2},{"image":None},{"image":True},{"image":9}):
            code=self.client.post(self.url+"/cancel",json=bad,headers=self.h).status_code
            self.assertIn(code,(400,409),bad)
        self.assertEqual(self.cancel_batch.call_count,1)

    def test_D1_status_shows_cancel_requested_then_confirmed(self):
        self.start()
        self.assertNotIn("cancel",self.client.get(self.url,headers=self.h).json())
        self.assertEqual(self.client.post(self.url+"/cancel",json={"image":2},headers=self.h).status_code,202)
        self.assertEqual(self.client.post(self.url+"/cancel",json={"image":0},headers=self.h).status_code,202)
        v=self.client.get(self.url,headers=self.h).json()
        self.assertEqual((v["status"],v["cancel"]),("running",{"state":"requested","images":[0,2]}))
        self.cancel()  # the whole job
        self.assertEqual(self.client.get(self.url,headers=self.h).json()["cancel"],{"state":"requested","images":None})
        self.transport.results["fc-private-1"]=native("canceled",result={"status":"canceled"})
        v=self.client.get(self.url,headers=self.h).json()
        self.assertEqual((v["status"],v["cancel"]["state"]),("canceled","confirmed"))
        listed=self.client.get("/v1/jobs",headers=self.h).json()["items"][0]
        self.assertEqual(listed["cancel"]["state"],"confirmed")

    def test_D1_a_render_that_finished_first_says_so(self):
        self.start()
        self.cancel()
        self.transport.results["fc-private-1"]=native()
        v=self.client.get(self.url,headers=self.h).json()
        self.assertEqual((v["status"],v["cancel"]["state"]),("succeeded","finished_first"))

    def test_native_refusal_never_reports_canceled(self):
        self.start()
        self.cancel_batch.return_value={"requested":False,"confirmed":False}
        self.assertEqual(self.cancel().status_code,409)
        self.cancel_batch.return_value={"requested":True,"confirmed":True}
        self.assertEqual(self.cancel().status_code,503)
        self.assertEqual(self.client.get(self.url,headers=self.h).json()["status"],"running")

    def tombstone(self, rid=RID):
        value=native("deleted",result={"id":rid,"deleted":True,"inputs":[],"outputs":[]})
        value["route"]["batchCount"]=1
        value["result"]["creative"]=value["route"]
        return value

    def test_delete_rejects_incomplete_and_foreign_run_tombstones(self):
        self.start(settled=True)
        self.delete()
        for change in ("missing", "media", "other_run", "route"):
            value=self.tombstone()
            if change=="missing":value["result"]=None
            elif change=="media":value["result"]["outputs"]=[{"file":"out-1.png"}]
            elif change=="other_run":value["result"]["id"]="20261207-123456789-abce"
            elif change=="route":value["result"]["creative"]={}
            self.transport.results["fc-private-"+str(len(self.transport.calls))]=value
            result=self.client.get(self.url,headers=self.h).json()
            self.assertEqual(result["status"],"failed",change)  # a plain error; the user retries the delete
            self.assertEqual(result["error"]["code"],"delete_not_confirmed")
            self.now+=61
            self.assertEqual(self.delete("retry-"+change).status_code,202)
        self.transport.results["fc-private-"+str(len(self.transport.calls))]=self.tombstone()
        self.assertEqual(self.client.get(self.url,headers=self.h).json()["status"],"deleted")
        self.assertEqual(sum(c["action"]=="app_run" for c in self.transport.calls),1)

    def test_batch_delete_tombstone_requires_all_exact_children(self):
        self.start()
        route={**native()["route"],"batchCount":2}
        rid2="20261207-123456789-abce"
        children=[{"index":i,"creative":route,"status":"succeeded","runId":rid,
                   "jobId":"11111111-1111-4111-8111-111111111111"}
                  for i,rid in enumerate((RID,rid2))]
        result={"route":route,"status":"succeeded","result":{"status":"succeeded",
                  "creative":route,"children":children}}
        self.transport.results["fc-private-1"]=result
        self.assertEqual(self.client.get(self.url,headers=self.h).json()["status"],"succeeded")
        self.delete()
        tombstone=copy.deepcopy(result)
        tombstone["status"]=tombstone["result"]["status"]="deleted"
        for child in tombstone["result"]["children"]:child["status"]="deleted"
        bad=copy.deepcopy(tombstone)
        bad["result"]["children"][1]["status"]="succeeded"
        self.transport.results["fc-private-2"]=bad
        self.assertEqual(self.client.get(self.url,headers=self.h).json()["status"],"failed")
        self.now+=61
        self.delete("retry")
        bad=copy.deepcopy(tombstone)
        bad["result"]["children"][1].update(status="skipped",runId=None,jobId=None)
        self.transport.results["fc-private-3"]=bad
        self.assertEqual(self.client.get(self.url,headers=self.h).json()["status"],"failed")
        self.now+=61
        self.delete("retry-again")
        self.transport.results["fc-private-4"]=tombstone
        self.assertEqual(self.client.get(self.url,headers=self.h).json()["status"],"deleted")

    def test_delete_durable_and_no_replay_after_restart(self):
        self.start(settled=True)
        r=self.delete()
        self.assertEqual(r.status_code,202)
        self.assertEqual(r.json()["operation"],"delete")
        self.assertEqual(self.transport.calls[-1],{"action":"app_delete","owner":OWNER,
            "key":REQ["key"],"requestHash":native()["route"]["requestHash"]})
        self.open()
        self.assertEqual(self.delete().json(),r.json())
        self.assertEqual(self.delete("new-key").status_code,409)
        self.assertEqual(self.client.post(self.url+"/recover",json={"key":"r"},headers=self.h).status_code,409)
        self.transport.results["fc-private-2"]=self.tombstone()
        final=self.client.get(self.url,headers=self.h)
        self.assertEqual(final.status_code,200)
        self.assertEqual(final.json()["status"],"deleted")
        self.assertEqual(self.delete("new-key").json(),final.json())
        self.assertEqual(self.client.post("/v1/jobs",json=REQ,headers=self.h).json(),final.json())
        self.assertEqual(len(self.transport.calls),2)

    def test_uncertain_delete_not_success_and_explicit_retry(self):
        self.start(settled=True)
        self.delete()
        self.transport.results["fc-private-2"]=native() # not a tombstone
        r=self.client.get(self.url,headers=self.h)
        self.assertEqual(r.json()["status"],"failed")
        self.assertEqual(r.json()["error"]["message"],"We couldn't confirm the deletion. Try again.")
        self.assertEqual(self.delete("new-key").status_code,409)
        self.now+=61
        self.assertEqual(self.delete("new-key").status_code,202)
        self.assertEqual(self.transport.calls[-1]["action"],"app_delete")
        self.assertEqual(len([c for c in self.transport.calls if c["action"]=="app_run"]),1)

    def test_foreign_revoked_and_disabled_guards(self):
        self.start()
        other={"Authorization":"Bearer b"}
        for method in (self.delete,self.cancel):
            self.assertEqual(method(headers=other).status_code,404)
            self.assertEqual(method(headers={}).status_code,401)
        self.revoked.add(A)
        self.assertEqual(self.cancel().status_code,401)
        self.assertEqual(self.delete().status_code,401)
        self.revoked.clear()
        self.open(enabled=False)
        self.assertEqual(self.cancel().status_code,404)
        self.assertEqual(self.delete().status_code,404)
        self.cancel_batch.assert_not_called()
        self.assertEqual(len(self.transport.calls),1)

    def test_cancel_only_does_not_enable_deletion(self):
        self.start()
        self.open(deletion_enabled=False)
        self.assertEqual(self.cancel().status_code,202)
        self.assertEqual(self.delete().status_code,404)
        self.assertEqual(len(self.transport.calls),1)

    def test_scoped_deletion_rejects_other_owned_jobs_and_foreign_bearer(self):
        self.start(settled=True)
        self.open(deletion_job_ids=("a"*32,))
        self.assertEqual(self.delete().status_code,404)
        self.assertEqual(len(self.transport.calls),1)
        self.open(deletion_job_ids=(self.jid,))
        self.assertEqual(self.delete(headers={"Authorization":"Bearer b"}).status_code,404)
        self.assertEqual(len(self.transport.calls),1)
        self.assertEqual(self.delete().status_code,202)
        self.assertEqual(len(self.transport.calls),2)

    def test_reject_caller_native_targets(self):
        self.start()
        for route,body in (("/cancel",{"owner":OWNER}),("/delete",{"key":"d","id":RID})):
            self.assertEqual(self.client.post(self.url+route,json=body,headers=self.h).status_code,400)
        self.assertEqual(self.client.post("/v1/actions",json={"action":"app_delete","key":REQ["key"]},headers=self.h).status_code,400)
        self.cancel_batch.assert_not_called()

if __name__=="__main__":unittest.main()
