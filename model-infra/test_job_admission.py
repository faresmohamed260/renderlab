"""Offline shared receipt admission and reconnect listing qualification."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from fastapi.testclient import TestClient
from async_jobs import JobStore, AdmissionPolicy, AdmissionLimited, JobConflict
from auth_api import create_app
from test_async_jobs import Transport, REQ, native, OWNER, A, B, REF, LOOP

from test_auth_api import Provider

OTHER=f"supabase:{REF}:{B}"

class AdmissionTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path=Path(d.name)/"receipts.sqlite"
        self.transport=Transport()
        self.now=10000
        self.policy=AdmissionPolicy(owner_active=1,global_active=2,owner_hourly=3)
        self.store=self.new_store()
        self.revoked=set()
        self.client=TestClient(create_app(Provider(),lambda i:i.user_id not in self.revoked,
                              lambda _:self.fail("Unexpected native synchronous call"),
                              allowed_origins=[LOOP],qualification_users=(A,B),job_store=self.store),
                              base_url=LOOP)
    def new_store(self):
        return JobStore(self.path,self.transport,clock=lambda:self.now,admission=self.policy)
    def payload(self,key="key-1",owner=OWNER):
        return {"action":"app_run","owner":owner,"key":key,"request":REQ["request"]}
    def submit(self,key="key-1",owner=OWNER):
        return self.store.submit(self.payload(key,owner))
    def settle(self,job,owner=OWNER,status="succeeded"):
        number=len(self.transport.calls)
        self.transport.results["fc-private-"+str(number)]=native(status)
        return self.store.status(owner,job["id"])
    def test_owner_limit_duplicate_and_changed_payload(self):
        first=self.submit()
        self.assertEqual(self.submit(),first)
        with self.assertRaises(JobConflict):
            self.store.submit({**self.payload(),"request":{"different":True}})
        with self.assertRaises(AdmissionLimited):self.submit("key-2")
        self.assertEqual(len(self.transport.calls),1)
        self.settle(first)
        self.assertEqual(self.submit("key-2")["status"],"submitted")
    def test_global_limit_and_owner_isolation(self):
        self.submit()
        self.submit(owner=OTHER)
        with self.assertRaises(AdmissionLimited):self.submit(owner="third-owner")
        self.assertEqual(len(self.transport.calls),2)
    def test_unknown_does_not_release_slot(self):
        self.transport.error=True
        first=self.submit()
        self.assertEqual(first["status"],"needs_recovery")
        self.now+=7200
        with self.assertRaises(AdmissionLimited):self.submit("new-key")
        self.assertEqual(self.submit(),first)
        self.transport.error=False
        r=self.store.recover(OWNER,first["id"],"recovery-1")
        self.assertEqual(r["status"],"submitted")
        self.settle(r,status="failed")
        self.assertEqual(self.submit("new-key")["status"],"submitted")
    def test_hourly_cap_and_expiry(self):
        for k in ("one","two","three"):
            self.settle(self.submit(k))
        with self.assertRaises(AdmissionLimited):self.submit("four")
        self.now+=3601
        self.assertEqual(self.submit("four")["status"],"submitted")
    def test_shared_concurrent_admission(self):
        second=self.new_store()
        barrier=Barrier(2)
        def run(store,key):
            barrier.wait(timeout=3)
            try:return store.submit(self.payload(key))["status"]
            except AdmissionLimited:return "limited"
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(run,self.store,"one")
            b=pool.submit(run,second,"two")
            self.assertCountEqual([a.result(timeout=5),b.result(timeout=5)],["submitted","limited"])
        self.assertEqual(len(self.transport.calls),1)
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
    def test_http_limit_and_same_key_reconnect(self):
        h={"Authorization":"Bearer a"}
        r=self.client.post("/v1/jobs",json=REQ,headers=h)
        self.assertEqual(r.status_code,202,r.text)
        self.assertEqual(self.client.post("/v1/jobs",json={**REQ,"key":"other"},headers=h).status_code,429)
        self.assertEqual(self.client.post("/v1/jobs",json=REQ,headers=h).json(),r.json())
        page=self.client.get("/v1/jobs",headers=h)
        self.assertEqual(page.status_code,200)
        self.assertEqual(page.json(),{"items":[r.json()],"nextCursor":None})
        self.assertEqual(len(self.transport.calls),1)
    def test_partial_remains_unresolved(self):
        j=self.submit()
        self.settle(j,status="partial")
        with self.assertRaises(AdmissionLimited):self.submit("new")
    def test_verified_partial_releases_capacity(self):
        job=self.submit()
        route={**native()["route"],"batchCount":2}
        child={"index":0,"status":"succeeded","creative":route,"runId":"20261207-123456789-abcd",
               "jobId":"11111111-1111-4111-8111-111111111111"}
        skipped={"index":1,"status":"skipped","creative":route,"runId":None,"jobId":None}
        self.transport.results["fc-private-1"]={"route":route,"status":"partial",
            "result":{"status":"partial","creative":route,"children":[child,skipped]}}
        self.assertEqual(self.store.status(OWNER,job["id"])["status"],"partial")
        self.assertEqual(self.submit("new")["status"],"submitted")

    def test_partial_with_unsettled_child_not_released(self):
        job=self.submit()
        route={**native()["route"],"batchCount":2}
        self.transport.results["fc-private-1"]={"route":route,"status":"partial",
            "result":{"status":"partial","creative":route,"children":[
             {"index":0,"status":"succeeded","creative":route,"runId":"20261207-123456789-abcd",
              "jobId":"11111111-1111-4111-8111-111111111111"},
             {"index":1,"status":"running","creative":route}]}}
        self.assertEqual(self.store.status(OWNER,job["id"])["status"],"needs_recovery")
        with self.assertRaises(AdmissionLimited):self.submit("new")

    def test_invalid_limits_rejected(self):
        for kw in ({"owner_active":0},{"global_active":True},{"owner_hourly":1001},
                   {"owner_active":2,"global_active":1}):
            with self.assertRaises(ValueError):AdmissionPolicy(**kw)

if __name__=="__main__":unittest.main()
