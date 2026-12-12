"""Offline tests for render staging (render_stage.py, single path) and the render-queue proof."""
import base64
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from creative_apps import APP_ROOT, REGISTRY
from creative_execution import AppActions, verified_render_ack
from managed_batch import owner_key
from render_record import job_id
from render_stage import bundle, check_record_request, prestage, prestage_batch, stage_run, task_for
from render_worker import parse_bundle, staged_key

PNG = b"\x89PNG-test"


class FakeQueue:
    def __init__(self, pools=("fibo-2",)):
        self.pools, self.tasks = set(pools), []

    def has_pool(self, pool):
        return pool in self.pools

    def __getattr__(self, name):  # single path: staging never adds, queues or reads task rows
        raise AssertionError("staging must not call queue." + name)


def staged(graph=None, files=None):
    return {"entry": {"id": "run-1", "status": "starting"},
            "stage": {"graph": graph or {"9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "x"}}},
                      "files": files if files is not None else
                      [{"name": "input-0.png", "type": "image/png", "data_base64": base64.b64encode(PNG).decode()}]}}


class StageTests(unittest.TestCase):
    def test_task_is_derived_from_owner_and_key(self):
        self.assertEqual(task_for("alice", "k"), task_for("alice", "k"))
        self.assertNotEqual(task_for("alice", "k"), task_for("bob", "k"))
        self.assertNotEqual(task_for("alice", "a\0b"), task_for("alice\0a", "b"))
        self.assertRegex(task_for("alice", "k"), r"^[0-9a-f]{32}$")

    def test_bundle_is_what_the_worker_accepts(self):
        task = task_for("alice", "k")
        request, files = bundle(task, staged()["stage"])
        graph, inputs = parse_bundle(task, request)
        self.assertEqual(inputs, [{"name": "input-0.png", "sha256": hashlib.sha256(PNG).hexdigest(), "size": len(PNG)}])
        self.assertEqual(files, [("input-0.png", PNG, "image/png")])
        for bad in ({"name": "../x.png", "type": "image/png", "data_base64": "eA=="},
                    {"name": "input-0.png", "type": "image/jpeg", "data_base64": "eA=="},
                    {"name": "input-0.png", "type": "image/png", "data_base64": ""}):
            with self.assertRaises(ValueError):
                bundle(task, staged(files=[bad])["stage"])

    def test_stage_run_stages_inputs_then_publishes_request_last(self):
        q, puts, calls = FakeQueue(), [], []
        route = {"modelId": "fibo-2", "batchCount": 1}
        self.assertTrue(stage_run("alice", "k", {"inputs": {}}, route, lambda p: calls.append(p) or staged(), q,
                                  lambda key, data, ctype: puts.append(key)))
        task = task_for("alice", "k")
        self.assertEqual(calls[0]["action"], "render_stage")
        self.assertEqual(puts, [staged_key(task, "input-0.png"), staged_key(task)])  # request.json last

    def test_prestage_outside_writer_then_writer_skips_same_inputs(self):
        q, puts = FakeQueue(), []
        route = {"modelId": "fibo-2", "batchCount": 1}
        prep_calls = []
        out = prestage("alice", "k", route, {"inputs": {}}, q,
                       lambda r: prep_calls.append(r["action"]) or {"prepared": {"p": 1}, "stage": staged()["stage"]},
                       lambda key, data, ctype: puts.append(key), lambda key: 404)
        task = task_for("alice", "k")
        self.assertEqual(prep_calls, ["render_prepare"])
        self.assertEqual(puts, [staged_key(task, "input-0.png")])  # inputs only: no request.json
        writer_calls, writer_puts = [], []
        self.assertTrue(stage_run("alice", "k", {"inputs": {}}, route, lambda p: writer_calls.append(p) or staged(), q,
                                  lambda key, data, ctype: writer_puts.append(key), out))
        self.assertEqual(writer_calls[0]["prepared"], {"p": 1})  # writer skips preparation
        self.assertEqual(writer_puts, [staged_key(task)])  # same inputs: only request.json

    def test_writer_uploads_when_prestaged_inputs_differ(self):
        q, puts = FakeQueue(), []
        other = {"prepared": {}, "inputs": [{"name": "input-0.png", "sha256": "0" * 64, "size": 1}]}
        stage_run("a", "k", {}, {"modelId": "fibo-2", "batchCount": 1}, lambda p: staged(), q,
                  lambda key, data, ctype: puts.append(key), other)
        task = task_for("a", "k")
        self.assertEqual(puts, [staged_key(task, "input-0.png"), staged_key(task)])

    def test_prestage_never_touches_a_published_request(self):
        never = lambda *_: self.fail("must not prepare or upload")
        self.assertIsNone(prestage("a", "k", {"modelId": "fibo-2", "batchCount": 1}, {}, FakeQueue(), never, never,
                                   lambda key: 200))
        self.assertIsNone(prestage("a", "k", {"modelId": "fibo-2", "batchCount": 2}, {}, FakeQueue(), never, never,
                                   never))
        self.assertIsNone(prestage("a", "k", {"modelId": "fibo-2", "batchCount": 1}, {}, FakeQueue(),
                                   lambda r: {"prepared": None, "stage": None}, never, lambda key: 404))

    def test_publish_waits_for_the_durable_save(self):
        later, puts = [], []
        task = task_for("a", "k")
        self.assertTrue(stage_run("a", "k", {}, {"modelId": "fibo-2", "batchCount": 1}, lambda p: staged(), FakeQueue(),
                                  lambda key, data, ctype: puts.append(key), defer=later.append))
        self.assertEqual(puts, [staged_key(task, "input-0.png")])  # the waiting GPU is not told before the commit
        later[0]()
        self.assertEqual(puts[-1], staged_key(task))

    def test_no_pool_or_batch_is_refused_before_staging(self):
        never = lambda *_: self.fail("must not stage")
        for route in ({"modelId": "fibo-2", "batchCount": 2}, {"modelId": "other", "batchCount": 1}):
            with self.assertRaises(ValueError):  # single path: no other path to fall back to
                stage_run("a", "k", {}, route, never, FakeQueue(), never)

    def test_staging_failure_never_publishes(self):
        puts = []
        with self.assertRaises(RuntimeError):
            stage_run("a", "k", {}, {"modelId": "fibo-2", "batchCount": 1}, lambda p: {"entry": {}, "stage": None},
                      FakeQueue(), lambda key, data, ctype: puts.append(key))
        self.assertEqual(puts, [])

    def test_record_request_must_match_the_action(self):
        good = {"action": "render_record", "owner": "alice", "key": "k", "task": task_for("alice", "k"), "outcome": "lost"}
        self.assertEqual(check_record_request(dict(good)), good)
        for change in ({"task": task_for("bob", "k")}, {"outcome": "succeeded?"}, {"extra": 1}):
            with self.assertRaises(ValueError):
                check_record_request({**good, **change})


class PublishFailureTests(unittest.TestCase):
    def test_publish_failure_settles_and_stops_the_gpu(self):
        puts, settled = [], []

        def put(key, data, ctype):
            if key.endswith("request.json"):
                raise RuntimeError("R2 down")
            puts.append(key)
        from unittest import mock
        self.assertTrue(stage_run("alice", "k", {}, {"modelId": "fibo-2", "batchCount": 1}, lambda p: staged(),
                                  FakeQueue(), put, settle_failed=lambda task, failure=None: settled.append((task, failure)),
                                  defer=lambda fn: setattr(self, "go", fn)))
        with mock.patch("time.sleep"), self.assertRaises(RuntimeError):
            self.go()
        task = task_for("alice", "k")
        self.assertIn(staged_key(task, "abort"), puts)
        self.assertEqual(settled, [(task, {"error": "storage_unavailable"})])


class PrestageBatchTests(unittest.TestCase):
    """P4: a batch's shared preparation runs in the waiter, outside the writer."""
    def setUp(self):
        from creative_routing import resolve
        from creative_execution import ROUTE_FIELDS
        resolved = resolve({"appId": "create-image", "values": {"instruction": "A cube"}, "files": {}, "batchCount": 3},
                           app_root=APP_ROOT, registry=REGISTRY)
        self.route = {k: resolved[k] for k in ROUTE_FIELDS}
        self.native = resolved["modelRequest"]
        self.calls = []

    def prepare(self, request):
        self.calls.append(request)
        return {"workflow_id": "fibo-generate", "model_id": "fibo-2", "values": {"seed": 1, "vgl": "x"}}

    def test_shared_preparation_once_and_nothing_else(self):
        out = prestage_batch("alice", "batch-1", self.route, self.native, FakeQueue(), self.prepare, REGISTRY)
        self.assertEqual(out, {"prepared": self.prepare({}), "inputs": []})
        self.assertEqual(self.calls[0]["action"], "batch_prepare")
        self.assertEqual(self.calls[0]["creative"], self.route)
        self.assertEqual((self.calls[0]["owner"], self.calls[0]["key"]), ("alice", "batch-1"))

    def test_writer_prepares_when_prestage_does_not_apply(self):
        q = FakeQueue()
        for route, native, queue in (({**self.route, "batchCount": 1}, self.native, q),
                                     (self.route, self.native, FakeQueue(pools=())),
                                     (self.route, {**self.native, "originals": [{"source": {"run": "r", "file": "f"}}]}, q)):
            self.assertIsNone(prestage_batch("alice", "batch-1", route, native, queue, lambda r: self.fail("prepared"),
                                             REGISTRY))
        self.assertIsNone(prestage_batch("alice", "batch-1", self.route, self.native, q, lambda r: None, REGISTRY))


class AppReserveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.actions = AppActions(self.root, lambda: None, REGISTRY, APP_ROOT, terminal_verified=lambda *_: False)
        self.request = {"action": "app_run", "owner": "alice", "key": "action-1",
                        "request": {"appId": "create-image", "values": {"instruction": "A cube"}, "files": {}}}

    def test_queued_action_no_longer_exists(self):
        with self.assertRaises(ValueError):  # single path: the waiter's queued app run was removed
            self.actions.handle({**self.request, "action": "app_run_queued"}, lambda p: self.fail("ran"))

    def test_reserve_only_commits_identity_and_prepares_nothing(self):
        first = self.actions.handle({**self.request, "action": "app_reserve"}, lambda p: self.fail("prepared"))
        self.assertEqual((first["new"], first["status"]), (True, "reserved"))
        again = self.actions.handle({**self.request, "action": "app_reserve"}, lambda p: self.fail("prepared"))
        self.assertIs(again["new"], False)                   # a repeat never gets a second GPU
        with self.assertRaises(ValueError):                  # same key, other inputs
            self.actions.handle({**self.request, "action": "app_reserve",
                                 "request": {**self.request["request"], "values": {"instruction": "B"}}}, lambda p: None)
        batch = self.actions.handle({**self.request, "key": "b", "action": "app_reserve",
                                     "request": {**self.request["request"], "batchCount": 2}}, lambda p: self.fail("ran"))
        self.assertEqual((batch["new"], batch["status"]), (True, "reserved"))  # parent + child keys reserved
        with self.assertRaises(ValueError):                  # a reserved child key is never reused
            self.actions.handle({**self.request, "key": "b", "action": "app_reserve",
                                 "request": {**self.request["request"], "values": {"instruction": "C"}}}, lambda p: None)

    def test_plain_app_run_keeps_existing_path(self):
        sent = []
        self.actions.handle(self.request, lambda p: sent.append(p["action"]))
        self.assertEqual(sent, ["run"])


class RenderAckTests(unittest.TestCase):
    def test_render_queue_proof(self):
        task = task_for("alice", "k")
        out = {"file": "out-0.png", "type": "image", "name": "out.png", "node": "9", "size_bytes": 3, "sha256": "a" * 64}
        entry = {"id": "run-1", "job": job_id(task), "status": "succeeded", "outputs": [out]}
        ack = {"job_id": job_id(task), "task": task, "source": "render-queue", "status": "succeeded",
               "run_id": "run-1", "outputs": [out]}
        self.assertTrue(verified_render_ack(entry, task, ack))
        for change in ({"task": task_for("bob", "k")}, {"source": "gateway"}, {"run_id": "run-2"},
                       {"status": "failed"}, {"outputs": [{**out, "sha256": "b" * 64}]}):
            self.assertFalse(verified_render_ack(entry, task, {**ack, **change}))
        self.assertFalse(verified_render_ack({**entry, "outputs": []}, task, {**ack, "outputs": []}))


class RemovedOutcomeTests(unittest.TestCase):
    def test_canceled_is_a_user_cancel_outcome(self):
        """R7 / O1: canceled is back, meaning the user stopped the render (any stage) before an image existed."""
        from render_record import child_request
        t = task_for("a", "k")
        self.assertEqual(child_request("a", "k", t, "canceled")["canceled_job"], child_request("a", "k", t, "canceled")["job_id"])
        self.assertNotIn("interrupted_job", child_request("a", "k", t, "canceled"))
        import render_stage
        self.assertFalse(hasattr(render_stage, "cancel_queued_render"))
        self.assertFalse(hasattr(render_stage, "queue_run"))


class RoutingTests(unittest.TestCase):
    def test_every_app_run_goes_to_the_waiter(self):
        from async_jobs import RoutingTransport
        sent = []

        class Fn:
            def __init__(self, name):
                self.name = name

            def spawn(self, payload):
                sent.append((self.name, payload["action"]))
                return type("Call", (), {"object_id": "fc-1"})()
        owner = "supabase:rashyleshocuvpgcooxy:11111111-2222-3333-4444-555555555555"
        t = RoutingTransport(lambda: Fn("history"), lambda: Fn("waiter"))
        t.spawn({"action": "app_run", "owner": owner})
        t.spawn({"action": "app_run", "owner": "supabase:rashyleshocuvpgcooxy:66666666-2222-3333-4444-555555555555"})
        t.spawn({"action": "app_recover", "owner": owner})
        t.spawn({"action": "batch_get", "owner": owner})
        self.assertEqual(sent, [("waiter", "app_run"), ("waiter", "app_run"), ("history", "app_recover"),
                                ("history", "batch_get")])


if __name__ == "__main__":
    unittest.main()
