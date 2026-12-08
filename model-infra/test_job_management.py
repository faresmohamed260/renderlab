"""Offline management tests; no native provider calls or real archive deletion."""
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

    def open(self,enabled=True,deletion_enabled=None):
        self.store=JobStore(self.path,self.transport,clock=lambda:self.now)
        self.client=TestClient(create_app(Provider(),lambda i:i.user_id not in self.revoked,
             lambda _:self.fail("Unexpected synchronous native call"),
             allowed_origins=[LOOP],qualification_users=(A,B),job_store=self.store,
             management=enabled,cancel_batch=self.cancel_batch,deletion_enabled=deletion_enabled),base_url=LOOP)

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
        self.assertEqual(self.client.get(self.url,headers=self.h).json()["status"],"submitted")
        self.assertEqual(len(self.transport.calls),1)

    def test_native_refusal_never_reports_canceled(self):
        self.start()
        self.cancel_batch.return_value={"requested":False,"confirmed":False}
        self.assertEqual(self.cancel().status_code,409)
        self.cancel_batch.return_value={"requested":True,"confirmed":True}
        self.assertEqual(self.cancel().status_code,503)
        self.assertEqual(self.client.get(self.url,headers=self.h).json()["status"],"submitted")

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
        self.transport.results["fc-private-2"]=native("deleted",result={"id":RID,"deleted":True,"inputs":[],"outputs":[]})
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
        self.assertEqual(r.json()["status"],"needs_recovery")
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

    def test_reject_caller_native_targets(self):
        self.start()
        for route,body in (("/cancel",{"owner":OWNER}),("/delete",{"key":"d","id":RID})):
            self.assertEqual(self.client.post(self.url+route,json=body,headers=self.h).status_code,400)
        self.assertEqual(self.client.post("/v1/actions",json={"action":"app_delete","key":REQ["key"]},headers=self.h).status_code,400)
        self.cancel_batch.assert_not_called()

if __name__=="__main__":unittest.main()
