"""Offline unrestricted job submission, idempotency and owner receipt listing."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from fastapi.testclient import TestClient
from async_jobs import JobStore, JobConflict
from auth_api import create_app
from test_async_jobs import Transport, REQ, native, OWNER, A, B, REF, LOOP

from test_auth_api import Provider

OTHER=f"supabase:{REF}:{B}"

class SubmissionTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path=Path(d.name)/"receipts.sqlite"
        self.transport=Transport()
        self.now=10000
        self.store=self.new_store()
        self.revoked=set()
        self.client=TestClient(create_app(Provider(),lambda i:i.user_id not in self.revoked,
                              lambda _:self.fail("Unexpected native synchronous call"),
                              allowed_origins=[LOOP],qualification_users=(A,B),job_store=self.store),
                              base_url=LOOP)
    def new_store(self):
        return JobStore(self.path,self.transport,clock=lambda:self.now)
    def payload(self,key="key-1",owner=OWNER):
        return {"action":"app_run","owner":owner,"key":key,"request":REQ["request"]}
    def submit(self,key="key-1",owner=OWNER):
        return self.store.submit(self.payload(key,owner))
    def settle(self,job,owner=OWNER,status="succeeded"):
        number=len(self.transport.calls)
        self.transport.results["fc-private-"+str(number)]=native(status)
        return self.store.status(owner,job["id"])
    def test_multiple_pending_and_idempotency(self):
        first=self.submit()
        self.assertEqual(self.submit(),first)
        with self.assertRaises(JobConflict):
            self.store.submit({**self.payload(),"request":{"different":True}})
        second=self.submit("key-2")
        self.assertNotEqual(first["id"],second["id"])
        self.assertEqual(len(self.transport.calls),2)

    def test_more_than_former_global_limit(self):
        jobs=[self.submit("one",owner=f"synthetic-owner-{i}") for i in range(6)]
        self.assertEqual(len({j["id"] for j in jobs}),6)
        self.assertEqual(len(self.transport.calls),6)
        self.assertEqual(len(self.store.list_jobs("synthetic-owner-0")["items"]),1)

    def test_uncertain_job_never_replayed_and_does_not_block_other_jobs(self):
        self.transport.error=True
        first=self.submit()
        self.assertEqual(first["status"],"running")  # internal uncertainty is never a user-facing state
        self.assertEqual(self.submit(),first)
        self.transport.error=False
        self.assertEqual(self.submit("new-key")["status"],"running")
        self.assertEqual(len(self.transport.calls),2)

    def test_more_than_former_hourly_limit(self):
        for i in range(15):
            self.settle(self.submit(f"job-{i}"))
        self.assertEqual(len(self.store.list_jobs(OWNER)["items"]),15)
        self.assertEqual(len(self.transport.calls),15)

    def test_shared_concurrent_submissions(self):
        second=self.new_store()
        barrier=Barrier(2)
        def run(store,key):
            barrier.wait(timeout=3)
            return store.submit(self.payload(key))
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(run,self.store,"one")
            b=pool.submit(run,second,"two")
            jobs=[a.result(timeout=5),b.result(timeout=5)]
        self.assertEqual([j["status"] for j in jobs],["running","running"])
        self.assertNotEqual(jobs[0]["id"],jobs[1]["id"])
        self.assertEqual(len(self.transport.calls),2)

    def test_owner_listing_and_cursor_stable_at_equal_time(self):
        own=[]
        for key in ("one","two","three"):
            j=self.submit(key); own.append(j["id"]);self.settle(j)
        foreign=self.submit("foreign",OTHER)
        before=len(self.transport.polls)
        p=self.store.list_jobs(OWNER,limit=2)
        self.assertEqual([r["id"] for r in p["items"]],sorted(own,reverse=True)[:2])
        q=self.store.list_jobs(OWNER,limit=2,before=p["nextCursor"])
        self.assertEqual([r["id"] for r in q["items"]],sorted(own,reverse=True)[2:])
        self.assertIsNone(q["nextCursor"])
        self.assertNotIn("fc-private",str(p))
        self.assertNotIn("Private prompt",str(p))
        self.assertEqual(len(self.transport.polls),before)
        a=self.client.get("/v1/jobs?before="+foreign["id"],headers={"Authorization":"Bearer a"})
        self.assertEqual(a.status_code,404)
        for query in ("limit=0","limit=51","limit=1&limit=2","owner=foreign"):
            self.assertEqual(self.client.get("/v1/jobs?"+query,headers={"Authorization":"Bearer a"}).status_code,400)
        self.assertEqual(self.client.get("/v1/jobs").status_code,401)
        self.revoked.add(A)
        self.assertEqual(self.client.get("/v1/jobs",headers={"Authorization":"Bearer a"}).status_code,401)
    def test_http_multiple_pending_and_same_key_reconnect(self):
        h={"Authorization":"Bearer a"}
        r=self.client.post("/v1/jobs",json=REQ,headers=h)
        self.assertEqual(r.status_code,202,r.text)
        second=self.client.post("/v1/jobs",json={**REQ,"key":"other"},headers=h)
        self.assertEqual(second.status_code,202)
        self.assertNotEqual(second.json()["id"],r.json()["id"])
        self.assertEqual(self.client.post("/v1/jobs",json=REQ,headers=h).json(),r.json())
        page=self.client.get("/v1/jobs",headers=h)
        self.assertEqual(page.status_code,200)
        self.assertCountEqual(page.json()["items"],[r.json(),second.json()])
        self.assertIsNone(page.json()["nextCursor"])
        self.assertEqual(len(self.transport.calls),2)
    def test_partial_remains_unresolved(self):
        j=self.submit()
        self.settle(j,status="partial")
        self.assertEqual(self.store.status(OWNER,j["id"])["status"],"running")  # server checks it
        self.assertEqual(self.submit("new")["status"],"running")
    def test_verified_partial_is_terminal(self):
        job=self.submit()
        route={**native()["route"],"batchCount":2}
        child={"index":0,"status":"succeeded","creative":route,"runId":"20261207-123456789-abcd",
               "jobId":"11111111-1111-4111-8111-111111111111"}
        skipped={"index":1,"status":"skipped","creative":route,"runId":None,"jobId":None}
        self.transport.results["fc-private-1"]={"route":route,"status":"partial",
            "result":{"status":"partial","creative":route,"children":[child,skipped]}}
        self.assertEqual(self.store.status(OWNER,job["id"])["status"],"partial")
        self.assertEqual(self.submit("new")["status"],"running")

    def test_partial_with_unsettled_child_remains_unresolved(self):
        job=self.submit()
        route={**native()["route"],"batchCount":2}
        self.transport.results["fc-private-1"]={"route":route,"status":"partial",
            "result":{"status":"partial","creative":route,"children":[
             {"index":0,"status":"succeeded","creative":route,"runId":"20261207-123456789-abcd",
              "jobId":"11111111-1111-4111-8111-111111111111"},
             {"index":1,"status":"running","creative":route}]}}
        self.assertEqual(self.store.status(OWNER,job["id"])["status"],"running")  # server checks it
        self.assertEqual(self.submit("new")["status"],"running")

if __name__=="__main__":unittest.main()
