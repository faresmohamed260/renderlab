"""CPU-only job receipt/API regressions; no cloud or credentials."""
import copy
import json
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from async_jobs import JobStore, ModalTransport, Pending, JobConflict, JobMissing
from auth_api import create_app
from managed_batch import digest
from test_auth_api import A,B,REF,Provider,ORIGIN

LOOP="http://127.0.0.1:8769"
OWNER=f"supabase:{REF}:{A}"
RID="20261207-123456789-abcd"
REQ={"key":"stable-key","request":{"appId":"create-image","values":{"instruction":"Private prompt"},"files":{}}}
def native(status="succeeded",request=None,result=None):
    return {"route":{"requestHash":digest(request or REQ["request"])},
            "status":status,"result":result if result is not None else ({"id":RID} if status=="succeeded" else None)}

class Transport:
    def __init__(self):
        self.calls=[]; self.polls=[]; self.results={}; self.error=False
    def spawn(self,p):
        self.calls.append(copy.deepcopy(p))
        if self.error:raise RuntimeError("private provider detail")
        return "fc-private-"+str(len(self.calls))
    def poll(self,receipt):
        self.polls.append(receipt)
        r=self.results.get(receipt,Pending())
        if isinstance(r,Exception):raise r
        return r

class JobTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"receipts.db"
        self.transport=Transport()
        self.now=1000
        self.revoked=set()
        self.make_store()
    def make_store(self):
        self.store=JobStore(self.path,self.transport,clock=lambda:self.now)
        self.client=self.client_for((A,B),self.store)
    def client_for(self,users,store=None):
        return TestClient(create_app(Provider(),lambda i:i.user_id not in self.revoked,
                            lambda _:self.fail("unexpected synchronous native call"),
                            allowed_origins=[LOOP],qualification_users=users,job_store=store),base_url=LOOP)
    def post(self,body=REQ,token="a",client=None):
        return (client or self.client).post("/v1/jobs",json=body,headers={"Authorization":"Bearer "+token})
    def status(self,jid,token="a"):
        return self.client.get("/v1/jobs/"+jid,headers={"Authorization":"Bearer "+token})
    def recover(self,jid,key="recovery-1",token="a"):
        return self.client.post("/v1/jobs/"+jid+"/recover",json={"key":key},headers={"Authorization":"Bearer "+token})
    def submit(self):
        r=self.post()
        self.assertEqual(r.status_code,202,r.text)
        self.assertEqual(r.json()["status"],"running")
        self.assertEqual(r.headers["location"],"/v1/jobs/"+r.json()["id"])
        return r.json()["id"]

    def test_one_statement_status_matches_two_reads(self):
        jid=self.submit()
        self.recover(jid)  # a second attempt: "latest" must be the newest one
        with self.store.read_transaction() as db:
            job,attempt=self.store._job_latest(db,OWNER,jid)
            self.assertEqual(job,dict(self.store._job(db,OWNER,jid)))
            self.assertEqual(attempt,dict(self.store._latest(db,jid)))
            with self.assertRaises(JobMissing):
                self.store._job_latest(db,"supabase:aaaaaaaaaaaaaaaaaaaa:00000000-0000-0000-0000-000000000000",jid)
            with self.assertRaises(JobMissing):
                self.store._job_latest(db,OWNER,"not-a-job")

    def test_submit_no_wait_and_restart(self):
        jid=self.submit()
        self.assertEqual(self.transport.calls,[{"owner":OWNER,"action":"app_run",**REQ}])
        self.assertFalse(self.transport.polls)
        self.assertNotIn("fc-private",self.status(jid).text)
        self.assertEqual(self.status(jid).json()["status"],"running")
        self.make_store()
        self.assertEqual(self.post().json()["id"],jid)
        self.assertEqual(len(self.transport.calls),1)
        self.transport.results["fc-private-1"]=native()
        r=self.status(jid)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["runIds"],[RID])
        self.assertEqual(r.json()["status"],"succeeded")
        self.make_store()
        self.assertEqual(self.status(jid).json(),r.json())
        self.assertEqual(self.post().json(),r.json())
        self.assertEqual(len(self.transport.calls),1)
        self.assertEqual(self.recover(jid).json(),r.json())
        self.assertEqual(len(self.transport.calls),1)

    def test_F4_writer_unreachable_fails_at_once_and_never_resubmits(self):
        """FMEA F4: no connection to the writer was ever made, so nothing was sent: a definite, named failure."""
        import httpx
        spawn=self.transport.spawn
        self.transport.spawn=lambda p:(self.transport.calls.append(p),(_ for _ in ()).throw(httpx.ConnectError("refused")))[1]
        r=self.post()
        jid=r.json()["id"]
        s=self.status(jid).json()
        self.assertEqual(s["status"],"failed")
        self.assertEqual(s["error"]["code"],"server_unavailable")
        self.transport.spawn=spawn
        self.assertEqual(self.post().json()["id"],jid)  # same key: the same failed job, never sent again
        self.assertEqual(len(self.transport.calls),1)

    def test_F4_unknown_delivery_stays_uncertain(self):
        """A read timeout may have delivered the request: never called a failure, never resubmitted."""
        import httpx
        self.transport.spawn=lambda p:(_ for _ in ()).throw(httpx.ReadTimeout("slow"))
        jid=self.post().json()["id"]
        self.assertNotEqual(self.status(jid).json().get("error",{}).get("code"),"server_unavailable")

    def test_F6_writer_briefly_unreachable_while_polling_keeps_running(self):
        import httpx
        jid=self.submit()
        self.transport.results["fc-private-1"]=httpx.ConnectError("writer restarting")
        self.now+=30
        self.assertEqual(self.status(jid).json()["status"],"running")
        self.transport.results["fc-private-1"]=native()
        self.now+=30
        self.assertEqual(self.status(jid).json()["status"],"succeeded")
        self.assertEqual(len(self.transport.calls),1)

    def test_failed_job_returns_a_plain_error_in_place_of_the_result(self):
        """Owner 2026-12-11: like any API call, a failure is an error code and a fixed message."""
        cases=[({"code":"gpu_stopped","message":"The GPU stopped unexpectedly. Try again."},
                {"code":"gpu_stopped","message":"The GPU stopped unexpectedly. Try again."}),
               ({"code":"render_error","class_type":"KSampler","message":"x"},
                {"code":"render_error","message":"The render failed at step KSampler. Try again or change the settings."}),
               ({"code":"render_error","class_type":"<b>/root/x</b>"},
                {"code":"render_error","message":"The render failed. Try again or change the settings."}),
               ({"message":"Traceback: /root/private prompt"},
                {"code":"failed","message":"The render failed. Try again."})]
        for i,(stored,shown) in enumerate(cases):
            with self.subTest(stored=stored):
                key="fail-%d"%i
                r=self.post({**REQ,"key":key})
                receipt="fc-private-%d"%len(self.transport.calls)
                self.transport.results[receipt]=native("failed",result={"id":RID,"error":stored})
                body=self.status(r.json()["id"]).json()
                self.assertEqual(body["status"],"failed")
                self.assertEqual(body["error"],shown)
                self.assertNotIn("private",json.dumps(body))
        self.assertTrue(all(c["action"]=="app_run" for c in self.transport.calls))  # nothing retried

    def test_owner_isolation_revocation_and_conflicts(self):
        jid=self.submit()
        self.assertEqual(self.status(jid,"b").status_code,404)
        self.assertEqual(self.recover(jid,token="b").status_code,404)
        other=self.post(token="b").json()["id"]
        self.assertNotEqual(jid,other)
        self.assertEqual(self.status(other).status_code,404)
        changed=copy.deepcopy(REQ)
        changed["request"]["values"]["instruction"]="changed"
        self.assertEqual(self.post(changed).status_code,409)
        self.assertEqual(len(self.transport.calls),2)
        self.revoked.add(A)
        self.assertEqual(self.status(jid).status_code,401)
        self.assertEqual(self.recover(jid).status_code,401)
        self.assertEqual(self.post().status_code,401)

    def test_default_and_qualified_only(self):
        self.assertEqual(self.post(client=self.client_for(())).status_code,404)
        self.assertEqual(self.post(token="b",client=self.client_for((A,),self.store)).status_code,404)
        self.assertEqual(self.client.post("/v1/jobs",json=REQ).status_code,401)
        with self.assertRaises(ValueError):
            create_app(Provider(),lambda _:True,lambda _:None,job_store=self.store)
        with self.assertRaises(ValueError):
            create_app(Provider(),lambda _:True,lambda _:None,qualification_users=(A,),job_store=self.store,allowed_origins=[ORIGIN])
        for body in ({**REQ,"owner":OWNER},{**REQ,"request":{**REQ["request"],"prepared":{}}},
                     {**REQ,"key":""}):
            self.assertEqual(self.post(body).status_code,400)
        for body in ({"action":"app_run",**REQ},{"action":"app_recover","key":"stable-key"}):
            self.assertEqual(self.client.post("/v1/actions",json=body,headers={"Authorization":"Bearer a"}).status_code,400)
        self.assertFalse(self.transport.calls)

    def test_spawn_unknown_never_resubmits_and_recovery_is_idempotent(self):
        self.transport.error=True
        r=self.post()
        self.assertEqual(r.status_code,202)
        self.assertEqual(r.json()["status"],"running")  # the user never sees an internal recovery state
        jid=r.json()["id"]
        self.make_store()
        self.assertEqual(self.post().json()["id"],jid)
        self.assertEqual(len(self.transport.calls),1)
        self.transport.error=False
        # The server checks the unknown start itself on the next status read: an inspection, never app_run.
        self.assertEqual(self.status(jid).json()["status"],"running")
        self.assertEqual(self.transport.calls[-1],{"action":"app_recover","owner":OWNER,"key":REQ["key"]})
        self.assertEqual(self.recover(jid,"another").status_code,409)  # its check is still running
        self.assertEqual(len(self.transport.calls),2)
        self.transport.results["fc-private-2"]=native()
        self.assertEqual(self.status(jid).json()["status"],"succeeded")
        self.assertEqual(self.post().json()["status"],"succeeded")

    def test_crash_before_receipt_and_restart(self):
        class Crash(BaseException):pass
        with patch.object(self.transport,"spawn",side_effect=Crash):
            with self.assertRaises(Crash):self.store.submit({"action":"app_run","owner":OWNER,**REQ})
        self.make_store()
        r=self.post()
        self.assertEqual(r.json()["status"],"queued")
        jid=r.json()["id"]
        self.assertFalse(self.transport.calls)
        self.assertEqual(self.status(jid).json()["status"],"queued")  # too early to judge
        self.assertFalse(self.transport.calls)
        self.now+=61
        self.assertEqual(self.status(jid).json()["status"],"running")
        self.assertEqual([c["action"] for c in self.transport.calls],["app_recover"])
        self.transport.results["fc-private-1"]=None  # the check cannot confirm anything yet
        self.assertEqual(self.status(jid).json()["status"],"running")
        self.assertEqual(len(self.transport.calls),1)  # at most one check every 15 s
        for _ in range(5):  # keeps checking for a minute, then reports a plain failure
            self.now+=16
            self.transport.results["fc-private-%d"%len(self.transport.calls)]=None
            r=self.status(jid).json()
        self.assertEqual(r["status"],"failed")
        self.assertEqual(r["error"],{"code":"not_started","message":"Could not start. Try again."})
        calls=len(self.transport.calls)
        self.now+=3600
        self.assertEqual(self.status(jid).json()["status"],"failed")
        self.assertEqual(len(self.transport.calls),calls)  # no more checks after giving up
        self.assertTrue(all(c["action"]=="app_recover" for c in self.transport.calls))  # never app_run again

    def test_F3_api_killed_mid_submit_nobody_polls_sweep_settles(self):
        """API process dies after committing `dispatching`, before the writer call; the browser is gone too.
        The background sweep (same path as a status read) checks the original and settles it: no stuck job,
        never app_run again."""
        class Crash(BaseException):pass
        with patch.object(self.transport,"spawn",side_effect=Crash):
            with self.assertRaises(Crash):self.store.submit({"action":"app_run","owner":OWNER,**REQ})
        self.make_store()  # restarted API
        self.assertEqual(self.store.sweep(),{"checked":0,"errors":0})  # under 60 s: the submit may still be live
        self.now+=61
        self.assertEqual(self.store.sweep()["checked"],1)
        self.assertEqual([c["action"] for c in self.transport.calls],["app_recover"])
        for _ in range(6):  # nothing found for a minute: a plain failure, nothing re-run
            self.now+=16
            self.transport.results["fc-private-%d"%len(self.transport.calls)]=None
            self.store.sweep()
        item=self.store.list_jobs(OWNER)["items"][0]
        self.assertEqual((item["status"],item["error"]["code"]),("failed","not_started"))
        self.assertTrue(all(c["action"]=="app_recover" for c in self.transport.calls))
        calls=len(self.transport.calls)
        self.now+=4000  # past the backstop: no more work for this job
        self.assertEqual(self.store.sweep(),{"checked":0,"errors":0})
        self.assertEqual(len(self.transport.calls),calls)

    def test_lost_reply_sweep_follows_the_original_to_success(self):
        """The writer started the render but its reply was lost (read timeout = unknown delivery). Nobody polls.
        The sweep's check finds the original running, then succeeded: one app_run in total."""
        self.transport.error=True
        jid=self.post().json()["id"]
        self.transport.error=False
        self.now+=1
        self.store.sweep()
        self.assertEqual([c["action"] for c in self.transport.calls],["app_run","app_recover"])
        self.transport.results["fc-private-2"]=native("running")
        self.now+=16; self.store.sweep()
        self.transport.results["fc-private-3"]=native()
        self.now+=16; self.store.sweep()
        self.assertEqual(self.store.status(OWNER,jid,poll=False)["status"],"succeeded")
        self.assertEqual(sum(c["action"]=="app_run" for c in self.transport.calls),1)
        self.assertEqual(self.store.sweep()["checked"],0)  # final: dropped from the sweep

    def test_sweep_survives_one_bad_job(self):
        a=self.submit()
        self.post({"key":"k2","request":REQ["request"]})
        with patch.object(self.store,"status",side_effect=[RuntimeError("db"),{"status":"running"}]):
            self.assertEqual(self.store.sweep(),{"checked":1,"errors":1})

    def test_concurrent_duplicate_during_spawn(self):
        ready,release=threading.Event(),threading.Event()
        original=self.transport.spawn
        def slow(p):
            ready.set()
            if not release.wait(6):raise RuntimeError("test timeout")
            return original(p)
        with patch.object(self.transport,"spawn",side_effect=slow):
            with ThreadPoolExecutor(max_workers=1) as pool:
                f=pool.submit(self.post)
                try:
                    self.assertTrue(ready.wait(3))
                    other=JobStore(self.path,self.transport,clock=lambda:self.now)
                    r=self.post(client=self.client_for((A,B),other))
                    self.assertEqual(r.json()["status"],"queued")
                finally:release.set()
                self.assertEqual(f.result(timeout=6).json()["id"],r.json()["id"])
        self.assertEqual(len(self.transport.calls),1)

    def test_expired_bad_and_nonterminal_result(self):
        jid=self.submit()
        self.transport.results["fc-private-1"]=RuntimeError("private expired detail")
        r=self.status(jid)
        self.assertEqual(r.json()["status"],"running")  # the server is checking it (auto-recover)
        self.assertNotIn("private",r.text)
        self.assertNotIn("nativeStatus",r.json())
        self.transport.results["fc-private-2"]=native("archive_pending")
        self.assertEqual(self.status(jid).json()["status"],"running")
        self.now+=16
        self.status(jid)
        self.transport.results["fc-private-3"]=native(request={"wrong":True})
        self.assertEqual(self.status(jid).json()["status"],"running")
        self.now+=16
        self.status(jid)
        self.transport.results["fc-private-4"]=native()
        self.assertEqual(self.status(jid).json()["status"],"succeeded")
        self.assertEqual([p["action"] for p in self.transport.calls],["app_run"]+["app_recover"]*3)

    def test_batch_summary_and_no_private_payload_in_db(self):
        jid=self.submit()
        self.transport.results["fc-private-1"]=native(result={"children":[{"runId":RID},{"runId":"20261207-123456790-abcd"}],
                                                              "private":"Private prompt"})
        self.assertEqual(len(self.status(jid).json()["runIds"]),2)
        db=sqlite3.connect(self.path)
        dump=" ".join(db.iterdump())
        db.close()
        self.assertNotIn("Private prompt",dump)
        self.assertNotIn("Bearer ",dump)

    def test_long_pending_becomes_uncertain_without_replay(self):
        jid=self.submit()
        self.now+=600+1
        self.assertEqual(self.status(jid).json()["status"],"running")
        self.assertEqual(self.post().json()["id"],jid)
        self.assertEqual([c["action"] for c in self.transport.calls],["app_run","app_recover"])

    def test_modal_adapter_only_exact_poll_timeout_is_pending(self):
        import modal
        adapter=ModalTransport(lambda:None)
        with patch("modal.FunctionCall.from_id") as fn:
            for cls,expected in [(TimeoutError,Pending),(modal.exception.TimeoutError,Pending),
                                 (modal.exception.OutputExpiredError,modal.exception.OutputExpiredError),
                                 (modal.exception.FunctionTimeoutError,modal.exception.FunctionTimeoutError)]:
                fn.return_value.get.side_effect=cls()
                with self.assertRaises(expected):adapter.poll("fc-test")
                fn.return_value.get.assert_called_with(timeout=0)
class RequestValidationFaults(unittest.TestCase):
    """FMEA F0: an invalid request is rejected with a specific code, nothing is created or checked, and a
    job whose request was never saved can be deleted."""
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.transport=Transport(); self.now=1000
        self.store=JobStore(Path(tmp.name)/"r.db",self.transport,clock=lambda:self.now)

    def validated_client(self,validate):
        return TestClient(create_app(Provider(),lambda i:True,lambda _:self.fail("unexpected native call"),
                                     allowed_origins=[LOOP],qualification_users=(A,),job_store=self.store,
                                     validate_request=validate),base_url=LOOP)

    def test_api_rejects_invalid_request_before_any_job_exists(self):
        from render_worker import RequestRejected
        seen=[]
        def validate(r):
            seen.append(r)
            raise RequestRejected("Width × height must not exceed 1,572,864 pixels.")
        r=self.validated_client(validate).post("/v1/jobs",json=REQ,headers={"Authorization":"Bearer a"})
        self.assertEqual(r.status_code,400)
        self.assertEqual(r.json(),{"error":"invalid_request","code":"invalid_request",
                                   "message":"These settings aren't allowed. Check them and try again.",
                                   "detail":"Width × height must not exceed 1,572,864 pixels."})
        self.assertEqual(seen,[REQ["request"]])
        self.assertEqual(self.transport.calls,[])  # nothing dispatched
        self.assertEqual(self.store.list_jobs(OWNER)["items"],[])  # no job row

    def test_api_never_echoes_request_text_in_detail(self):
        from render_worker import RequestRejected
        def validate(r):raise RequestRejected('Bad value "<script>"\nsecret')
        r=self.validated_client(validate).post("/v1/jobs",json=REQ,headers={"Authorization":"Bearer a"})
        self.assertEqual(r.status_code,400); self.assertNotIn("detail",r.json())

    def test_api_validator_server_error_creates_nothing(self):
        def validate(r):raise FileNotFoundError("/registry/models")  # broken deploy, not the user's fault
        r=self.validated_client(validate).post("/v1/jobs",json=REQ,headers={"Authorization":"Bearer a"})
        self.assertEqual(r.status_code,503)
        self.assertEqual(self.transport.calls,[]); self.assertEqual(self.store.list_jobs(OWNER)["items"],[])

    def test_valid_request_passes_through(self):
        r=self.validated_client(lambda r:None).post("/v1/jobs",json=REQ,headers={"Authorization":"Bearer a"})
        self.assertEqual(r.status_code,202); self.assertEqual(len(self.transport.calls),1)

    def test_writer_rejection_settles_at_once_and_deletes(self):
        from render_worker import RequestRejected
        jid=self.store.submit({"action":"app_run","owner":OWNER,**REQ})["id"]
        self.transport.results["fc-private-1"]=RequestRejected("Steps: out of range")
        v=self.store.status(OWNER,jid)
        self.assertEqual((v["status"],v["error"]["code"]),("failed","invalid_request"))
        self.assertEqual([c["action"] for c in self.transport.calls],["app_run"])  # no check, no re-run
        self.store.delete(OWNER,jid,"del-1")
        self.assertEqual(self.transport.calls[-1]["action"],"app_delete")
        route={"requestHash":digest(REQ["request"]),"batchCount":1}  # the writer's tombstone for a never-saved key
        self.transport.results["fc-private-2"]={"route":route,"status":"deleted",
            "result":{"deleted":True,"inputs":[],"outputs":[],"reservation":True,"creative":route}}
        self.assertEqual(self.store.status(OWNER,jid)["status"],"deleted")

    def test_not_started_job_can_be_deleted(self):
        jid=self.store.submit({"action":"app_run","owner":OWNER,**REQ})["id"]
        self.transport.results["fc-private-1"]=RuntimeError("Call lost in a writer restart; not re-run")
        self.store.status(OWNER,jid)  # uncertain -> the server checks the original
        for _ in range(6):
            self.now+=16
            self.transport.results["fc-private-%d"%len(self.transport.calls)]=None
            v=self.store.status(OWNER,jid)
        self.assertEqual((v["status"],v["error"]["code"]),("failed","not_started"))
        self.store.delete(OWNER,jid,"del-1")
        # The writer saves a tombstone for a never-saved action and returns it (creative_execution app_delete).
        route={"requestHash":digest(REQ["request"]),"batchCount":1}
        self.transport.results["fc-private-%d"%len(self.transport.calls)]={"route":route,"status":"deleted",
            "result":{"deleted":True,"inputs":[],"outputs":[],"reservation":True,"creative":route}}
        self.assertEqual(self.store.status(OWNER,jid)["status"],"deleted")
        self.assertNotIn("app_run",[c["action"] for c in self.transport.calls[1:]])

    def test_not_started_delete_without_writer_tombstone_is_not_deleted(self):
        """F0b: a missing writer reply to the delete is never taken as 'deleted' (a late submit could land)."""
        jid=self.store.submit({"action":"app_run","owner":OWNER,**REQ})["id"]
        self.transport.results["fc-private-1"]=RuntimeError("Call lost in a writer restart; not re-run")
        self.store.status(OWNER,jid)
        for _ in range(6):
            self.now+=16
            self.transport.results["fc-private-%d"%len(self.transport.calls)]=None
            self.store.status(OWNER,jid)
        self.store.delete(OWNER,jid,"del-1")
        self.transport.results["fc-private-%d"%len(self.transport.calls)]=None
        self.assertNotEqual(self.store.status(OWNER,jid)["status"],"deleted")

    def test_delete_still_refused_while_the_server_is_checking(self):
        jid=self.store.submit({"action":"app_run","owner":OWNER,**REQ})["id"]
        self.transport.results["fc-private-1"]=RuntimeError("unknown")
        self.store.status(OWNER,jid)
        with self.assertRaises(JobConflict):self.store.delete(OWNER,jid,"del-1")

    def test_writer_record_with_runs_is_never_tombstoned_locally(self):
        jid=self.store.submit({"action":"app_run","owner":OWNER,**REQ})["id"]
        self.transport.results["fc-private-1"]=native("failed",result={"id":RID,"error":{"code":"timed_out"}})
        v=self.store.status(OWNER,jid); self.assertEqual(v["status"],"failed")
        self.store.delete(OWNER,jid,"del-1")
        self.transport.results["fc-private-2"]=None  # a missing record for a saved run is NOT success
        self.assertNotEqual(self.store.status(OWNER,jid)["status"],"deleted")


if __name__=="__main__":unittest.main()


class QueuePlaceTests(unittest.TestCase):
    """PP4 (owner 2026-12-13): the old "renders ahead x 75 s" estimate is gone (renders run in parallel per pool;
    it overstated the wait). The confirmed count of earlier waiting requests comes from the render queue
    (job_progress / render_progress); the receipt store adds nothing of its own."""
    def test_no_invented_queue_estimate(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        store=JobStore(Path(tmp.name)/"r.db",Transport(),clock=lambda:1000)
        store.progress=lambda owner,key,created:{"stage":"received","stageSince":None,"batch":None}
        jid=store.submit({"owner":"o","key":"k","request":{"n":1}})["id"]
        progress=store.status("o",jid)["progress"]
        self.assertNotIn("queue",progress)
        self.assertFalse(hasattr(store,"queue_ahead"))

    def test_per_image_cancel_feedback(self):
        from async_jobs import image_cancel_states
        def batch():
            return {"batch":{"images":[{"index":0,"stage":"done","outcome":"succeeded"},
                                        {"index":1,"stage":"generating"},
                                        {"index":2,"stage":"done","outcome":"canceled"},
                                        {"index":3,"stage":"done","outcome":"failed"}]}}
        p=batch(); image_cancel_states(p,{"state":"requested","images":[1,2]})
        self.assertEqual([i.get("cancel") for i in p["batch"]["images"]],[None,"requested","confirmed",None])
        p=batch(); image_cancel_states(p,{"state":"requested","images":None})
        self.assertEqual([i.get("cancel") for i in p["batch"]["images"]],
                         ["finished_first","requested","confirmed","not_applied"])
        p=batch(); image_cancel_states(p,None)
        self.assertTrue(all("cancel" not in i for i in p["batch"]["images"]))
        image_cancel_states({"stage":"generating","batch":None},{"images":None})  # single image: no batch, no error
        image_cancel_states(None,{"images":None})
