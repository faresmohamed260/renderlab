"""Offline tests for the P4 recorder (render_record.py) and the shared history-child protocol."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from render_record import (RecordError, acknowledgment, child_request, job_id, materialize, record, task_of)
from render_worker import render_key

TASK = "0123456789abcdef0123456789abcdef"
OTHER = "f" * 32
PNG = b"\x89PNG fake output"


def manifest_for(task=TASK, outputs=None, **over):
    outputs = outputs if outputs is not None else [
        {"key": render_key(task, "out-00.png"), "contentType": "image/png", "size": len(PNG),
         "sha256": hashlib.sha256(PNG).hexdigest(), "node": "6", "name": "r-x_00001_.png"}]
    m = {"version": 1, "task": task, "pool": "birefnet", "status": "succeeded", "worker": "ta-1",
         "started": 1765000000.0, "completed": 1765000003.5, "outputs": outputs}
    m.update(over)
    return json.dumps(m).encode()


class Store(dict):
    def read(self, key):
        return self.get(key)


class MaterializeTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.store = Store({render_key(TASK, "out-00.png"): PNG})

    def tearDown(self):
        shutil.rmtree(self.dir)

    def test_verified_committed_job(self):
        c = materialize(TASK, manifest_for(), self.store.read, self.dir)
        self.assertEqual(c["id"], job_id(TASK))
        self.assertEqual(c["started_at"], "2025-12-06T05:46:40Z")
        out = c["outputs"][0]
        self.assertEqual((out["node_id"], out["type"], out["content_type"], out["size_bytes"]), ("6", "image", "image/png", len(PNG)))
        self.assertEqual(Path(out["local_file"]).read_bytes(), PNG)

    def test_job_id_round_trip(self):
        self.assertEqual(task_of(job_id(TASK)), TASK)
        self.assertRegex(job_id(TASK), r"^[0-9a-fA-F-]{36}$")  # format the deletion guard expects

    def test_rejects_bad_evidence(self):
        good = json.loads(manifest_for())["outputs"][0]
        cases = {
            "missing manifest": None,
            "not json": b"{",
            "other task": manifest_for(task=OTHER),
            "not succeeded": manifest_for(status="failed"),
            "no outputs": manifest_for(outputs=[]),
            "key of other task": manifest_for(outputs=[{**good, "key": render_key(OTHER, "out-00.png")}]),
            "path escape": manifest_for(outputs=[{**good, "key": f"v1/renders/{TASK}/../x.png"}]),
            "type mismatch": manifest_for(outputs=[{**good, "contentType": "image/jpeg"}]),
            "extra field": manifest_for(outputs=[{**good, "owner": "x"}]),
            "bad node": manifest_for(outputs=[{**good, "node": "../6"}]),
            "duplicate": manifest_for(outputs=[good, good]),
            "wrong size": manifest_for(outputs=[{**good, "size": len(PNG) + 1}]),
            "wrong hash": manifest_for(outputs=[{**good, "sha256": "0" * 64}]),
            "time order": manifest_for(completed=1.0),
        }
        for label, raw in cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as d, self.assertRaises(RecordError):
                materialize(TASK, raw, self.store.read, d)

    def test_missing_object(self):
        with self.assertRaises(RecordError):
            materialize(TASK, manifest_for(), Store().read, self.dir)


class RecordTests(unittest.TestCase):
    def run_record(self, outcome, result, store=None):
        calls, acks = [], []

        def child(request):
            calls.append(request)
            return result(request) if callable(result) else result
        with tempfile.TemporaryDirectory() as d:
            out = record("alice", "key-1", TASK, outcome, (store if store is not None else Store({
                render_key(TASK, "manifest.json"): manifest_for(), render_key(TASK, "out-00.png"): PNG})).read,
                child, lambda job, ack: acks.append((job, ack)), d)
        return out, calls, acks

    def succeeded(self, request):
        c = request["committed_job"]
        return {"id": "20261210-120000000-abcd", "job": c["id"], "status": "succeeded",
                "outputs": [{"file": "out-01.png", "size_bytes": o["size_bytes"], "sha256": o["sha256"]} for o in c["outputs"]]}

    def test_success_records_and_acknowledges(self):
        out, calls, acks = self.run_record("succeeded", self.succeeded)
        self.assertEqual(calls[0]["action"], "recover")
        self.assertEqual(calls[0]["job_id"], job_id(TASK))
        self.assertNotIn("interrupted_job", calls[0])
        self.assertEqual(acks[0][0], job_id(TASK))
        self.assertEqual(acks[0][1]["source"], "render-queue")
        self.assertEqual(acks[0][1]["task"], TASK)
        self.assertEqual(out["status"], "succeeded")

    def test_failed_and_interrupted_settle_without_gpu(self):
        for outcome in ("failed", "interrupted"):
            result = {"id": "20261210-120000000-abcd", "job": job_id(TASK), "status": "failed", "outputs": []}
            _, calls, acks = self.run_record(outcome, result)
            self.assertEqual(calls[0]["interrupted_job"], job_id(TASK))
            self.assertNotIn("committed_job", calls[0])
            self.assertEqual(acks[0][1]["status"], "failed")

    def test_lost_call_uses_r2_evidence(self):
        _, calls, _ = self.run_record("lost", self.succeeded)  # manifest present: the render finished
        self.assertIn("committed_job", calls[0])
        result = {"id": "r", "job": job_id(TASK), "status": "failed", "outputs": []}
        _, calls, _ = self.run_record("lost", result, store=Store())  # nothing in R2: interrupted
        self.assertEqual(calls[0]["interrupted_job"], job_id(TASK))

    def test_no_history_run_is_a_typed_error_not_a_generic_failure(self):
        """FMEA (dispatcher retry loop): history has no run for the action -> NoHistoryRun (the queue decides)."""
        from render_record import NoHistoryRun
        with self.assertRaises(NoHistoryRun):
            self.run_record("failed", None, store=Store())
        with self.assertRaises(NoHistoryRun):
            self.run_record("succeeded", None)

    def test_failure_reason_reaches_history(self):
        """Owner 2026-12-11: the worker's reason code becomes the user's error message (history service)."""
        result = {"id": "r", "job": job_id(TASK), "status": "failed", "outputs": []}
        note = Store({render_key(TASK, "failure.json"): json.dumps({"error": "render_error", "node_type": "KSampler"}).encode()})
        _, calls, _ = self.run_record("failed", result, store=note)
        self.assertEqual(calls[0]["failure"], {"error": "render_error", "node_type": "KSampler"})
        _, calls, _ = self.run_record("lost", result, store=Store())  # no note, no image: the GPU stopped
        self.assertEqual(calls[0]["failure"], {"error": "not_confirmed"})  # no evidence: never guess "GPU stopped"
        _, calls, _ = self.run_record("failed", result, store=Store())  # older worker: default message
        self.assertNotIn("failure", calls[0])
        bad = Store({render_key(TASK, "failure.json"): b'{"error": "rm -rf /", "node_type": "x"}'})
        _, calls, _ = self.run_record("failed", result, store=bad)  # never passes unknown text on
        self.assertNotIn("failure", calls[0])
        _, calls, _ = self.run_record("lost", self.succeeded, store=Store({
            render_key(TASK, "manifest.json"): manifest_for(), render_key(TASK, "out-00.png"): PNG,
            render_key(TASK, "failure.json"): b'{"error": "gpu_stopped"}'}))  # an image wins over a note
        self.assertIn("committed_job", calls[0])
        self.assertNotIn("failure", calls[0])

    def test_cleanup_after_ack_and_safe_retry(self):
        import json as _json
        from render_worker import staged_key
        store = Store({render_key(TASK, "manifest.json"): manifest_for(), render_key(TASK, "out-00.png"): PNG,
                       render_key(TASK, "started.json"): b"{}", staged_key(TASK, "input-0.png"): PNG,
                       staged_key(TASK): _json.dumps({"inputs": [{"name": "input-0.png"}]}).encode()})
        acks, calls = {}, []

        stored = {}

        def child(request):
            calls.append(request)
            if "committed_job" not in request:
                return stored["run"]  # existing final run, returned unchanged
            stored["run"] = self.succeeded(request)
            return stored["run"]
        with tempfile.TemporaryDirectory() as d:
            record("alice", "key-1", TASK, "succeeded", store.read, child, lambda job, ack: acks.update({job: ack}), d,
                   recorded=lambda job: job in acks, delete_object=lambda k: store.pop(k, None))
        self.assertEqual(dict(store), {})  # every staged/render object removed after the ack
        # Retry after a lost queue update: objects are gone, the run is already final -> no error, no new ack.
        with tempfile.TemporaryDirectory() as d:
            out = record("alice", "key-1", TASK, "succeeded", store.read, child, lambda job, ack: self.fail("re-ack"),
                         d, recorded=lambda job: job in acks, delete_object=lambda k: store.pop(k, None))
        self.assertEqual(calls[-1], {"action": "recover", "owner": "alice", "key": "key-1"})
        self.assertEqual(out["status"], "succeeded")

    def test_cleanup_waits_for_the_durable_ack(self):
        store = Store({render_key(TASK, "manifest.json"): manifest_for(), render_key(TASK, "out-00.png"): PNG})
        later = []
        with tempfile.TemporaryDirectory() as d:
            record("alice", "key-1", TASK, "succeeded", store.read, self.succeeded, lambda job, ack: None, d,
                   delete_object=lambda k: store.pop(k, None), defer=later.append)
        self.assertIn(render_key(TASK, "manifest.json"), store)  # untouched until the ack is durable
        later[0]()
        self.assertEqual(dict(store), {})

    def test_cleanup_handed_off_only_after_the_durable_ack(self):
        store = Store({render_key(TASK, "manifest.json"): manifest_for(), render_key(TASK, "out-00.png"): PNG})
        later, handed = [], []
        with tempfile.TemporaryDirectory() as d:
            record("alice", "key-1", TASK, "succeeded", store.read, self.succeeded, lambda job, ack: None, d,
                   delete_object=lambda k: self.fail("writer deleted R2 objects itself"), defer=later.append,
                   cleanup_later=handed.append)
        self.assertEqual(handed, [])          # nothing before the commit
        later[0]()
        self.assertEqual(handed, [TASK])      # then handed off; the writer deletes nothing
        self.assertIn(render_key(TASK, "manifest.json"), store)
        # A failed hand-off is only a leftover (storage), never an error for the recorded run.
        with tempfile.TemporaryDirectory() as d:
            record("alice", "key-2", TASK, "succeeded", store.read, self.succeeded, lambda job, ack: None, d,
                   delete_object=None, defer=later.append,
                   cleanup_later=lambda t: (_ for _ in ()).throw(RuntimeError("spawn failed")))
        later[1]()

    def test_cleanup_deletes_manifest_last(self):
        from render_record import cleanup
        order = []
        store = Store({render_key(TASK, "manifest.json"): manifest_for(), render_key(TASK, "out-00.png"): PNG})
        def delete(k):
            order.append(k)
            store.pop(k, None)
        self.assertEqual(cleanup(TASK, store.read, delete), 10)  # output, started, accepted, failure note, D2 end note, abort, stop, 2 step-preview files, manifest
        self.assertEqual(order[-1], render_key(TASK, "manifest.json"))
        self.assertEqual(dict(store), {})

    def test_no_cleanup_without_terminal_ack(self):
        store = Store({render_key(TASK, "manifest.json"): manifest_for(), render_key(TASK, "out-00.png"): PNG})
        deleted = []
        with tempfile.TemporaryDirectory() as d:
            record("alice", "key-1", TASK, "succeeded", store.read,
                   lambda r: {"id": "r", "job": job_id(TASK), "status": "archive_pending", "outputs": []},
                   lambda *a: None, d, delete_object=deleted.append)
        self.assertEqual(deleted, [])

    def test_success_without_manifest_never_reaches_history(self):
        with self.assertRaises(RecordError):
            self.run_record("succeeded", self.succeeded, store=Store())

    def test_no_ack_until_terminal(self):
        for result in ({"id": "r", "job": job_id(TASK), "status": "archive_pending", "outputs": []},
                       {"id": "r", "job": job_id(OTHER), "status": "succeeded", "outputs": []}):
            _, _, acks = self.run_record("interrupted", result)
            self.assertEqual(acks, [])

    def test_success_ack_needs_checksums(self):
        with self.assertRaises(RecordError):
            acknowledgment(TASK, "alice", {"id": "r", "job": job_id(TASK), "status": "succeeded", "outputs": [{"file": "x"}]})

    def test_request_validation(self):
        for args in (("", "k", TASK, "failed"), ("a", "", TASK, "failed"), ("a", "k", "../x", "failed"),
                     ("a", "k", TASK, "lost"), ("a", "k", TASK, "succeeded")):
            with self.subTest(args), self.assertRaises(ValueError):
                child_request(*args)


FAKE_CHILD = r"""
import {readSync,writeSync} from "node:fs";
let buf=Buffer.alloc(0);
function line(){for(;;){const i=buf.indexOf(10);if(i>=0){const l=buf.subarray(0,i).toString().replace(/\r$/,"");buf=buf.subarray(i+1);return l;}
  const b=Buffer.alloc(4096);let n;
  try{n=readSync(0,b,0,4096,null);}catch(e){if(e.code==="EAGAIN")continue;throw e;}  // Windows pipes only
  if(!n)throw new Error("closed");buf=Buffer.concat([buf,b.subarray(0,n)]);}}
const request=JSON.parse(line());
writeSync(1,JSON.stringify({checkpoint:true,library:{id:"run-1",status:"succeeded"}})+"\n");
if(line()!=="committed")process.exit(3);
writeSync(1,JSON.stringify({result:{echo:request.action}})+"\n");
"""


@unittest.skipUnless(shutil.which("node"), "node not installed")
class ChildProtocolTests(unittest.TestCase):
    def test_commit_before_ack_and_hooks(self):
        from history_child import run_history_child
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "server").mkdir()
            (Path(d) / "server" / "history-service.ts").write_text(FAKE_CHILD, encoding="utf-8")
            (Path(d) / "package.json").write_text('{"type": "module"}', encoding="utf-8")
            order = []
            result = run_history_child({"action": "recover"}, dict(os.environ), lambda: order.append("commit"),
                                       lambda row: order.append(("before", row["id"])),
                                       lambda row: order.append(("after", row["id"])), cwd=d)
        self.assertEqual(result, {"echo": "recover"})
        self.assertEqual(order, [("before", "run-1"), "commit", ("after", "run-1")])



# Serve-mode fake: loops over requests (like RENDERLAB_HISTORY_SERVE=1), echoes its pid, fails on "boom".
FAKE_SERVE = FAKE_CHILD.split("const request=")[0] + r"""
const serve=process.env.RENDERLAB_HISTORY_SERVE==="1";
for(;;){
  let request;try{request=JSON.parse(line());}catch{break;}
  if(request.boom){writeSync(1,JSON.stringify({error:"failed"})+"\n");process.exit(1);}
  writeSync(1,JSON.stringify({result:{pid:process.pid,serve}})+"\n");
  if(!serve)break;
}
"""


@unittest.skipUnless(shutil.which("node"), "node not installed")
class WarmWorkerTests(unittest.TestCase):
    def setUp(self):
        import history_child
        self.hc = history_child
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        d = Path(self.dir.name)
        (d / "server").mkdir()
        (d / "server" / "history-service.ts").write_text(FAKE_SERVE, encoding="utf-8")
        (d / "package.json").write_text('{"type": "module"}', encoding="utf-8")
        self.env = dict(os.environ)
        self.addCleanup(self.drain)

    def drain(self):
        with self.hc._lock:
            for pool in self.hc._idle.values():
                for w in pool:
                    w.close()
            self.hc._idle.clear()

    def call(self, request):
        return self.hc.run_history_child(request, self.env, lambda: self.fail("no checkpoint expected"),
                                         cwd=self.dir.name)

    def test_classification(self):
        warm = self.hc.warm
        for action in ("render_stage", "render_prepare", "get", "list", "file", "delete", "library_project"):
            self.assertTrue(warm({"action": action}), action)
        self.assertFalse(warm({"action": "run"}))                       # long GPU run: one-shot
        self.assertFalse(warm({"action": "batch_prepare"}))
        self.assertFalse(warm({"action": "recover", "job_id": "j"}))     # polls the GPU: one-shot
        self.assertTrue(warm({"action": "recover", "committed_job": {"id": "j"}}))
        self.assertTrue(warm({"action": "recover", "canceled_job": "j"}))
        self.assertTrue(warm({"action": "recover", "unstarted": True}))

    def test_warm_actions_reuse_one_worker(self):
        a, b = self.call({"action": "get"}), self.call({"action": "list"})
        self.assertTrue(a["serve"])
        self.assertEqual(a["pid"], b["pid"])

    def test_failure_retires_the_worker(self):
        first = self.call({"action": "get"})
        with self.assertRaises(RuntimeError):
            self.call({"action": "get", "boom": True})
        self.assertNotEqual(self.call({"action": "get"})["pid"], first["pid"])

    def test_one_shot_actions_never_reuse(self):
        a, b = self.call({"action": "run"}), self.call({"action": "run"})
        self.assertFalse(a["serve"])
        self.assertNotEqual(a["pid"], b["pid"])

    def test_recycled_after_max_uses(self):
        old = self.hc.MAX_USES
        self.hc.MAX_USES = 2
        self.addCleanup(setattr, self.hc, "MAX_USES", old)
        a, b, c = (self.call({"action": "get"}) for _ in range(3))
        self.assertEqual(a["pid"], b["pid"])
        self.assertNotEqual(b["pid"], c["pid"])


if __name__ == "__main__":
    unittest.main()
