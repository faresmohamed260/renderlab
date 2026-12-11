"""Offline tests for P4 M4 staging (render_stage.py) and the queued app run / render-queue proof."""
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
from render_stage import bundle, check_record_request, prestage, prestage_batch, queue_run, task_for
from render_worker import parse_bundle, staged_key

PNG = b"\x89PNG-test"


class FakeQueue:
    def __init__(self, pools=("fibo-2",)):
        self.pools, self.tasks = set(pools), []

    def has_pool(self, pool):
        return pool in self.pools

    def task_state(self, owner, key):
        return next(({"phase": "queued"} for t in self.tasks if t["owner"] == owner and t["action_key"] == key), None)

    def enqueue(self, **task):
        self.tasks.append(task)
        return task["task_id"]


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

    def test_queue_run_stages_inputs_then_request_then_queues(self):
        q, puts, calls = FakeQueue(), [], []
        route = {"modelId": "fibo-2", "batchCount": 1}
        self.assertTrue(queue_run("alice", "k", {"inputs": {}}, route, lambda p: calls.append(p) or staged(), q,
                                  lambda key, data, ctype: puts.append(key)))
        task = task_for("alice", "k")
        self.assertEqual(calls[0]["action"], "render_stage")
        self.assertEqual(puts, [staged_key(task, "input-0.png"), staged_key(task)])  # request.json last
        self.assertEqual(q.tasks, [{"job_id": job_id(task), "owner": "alice", "pool": "fibo-2", "input_ref": task,
                                    "task_id": task, "action_key": "k"}])

    def test_prestage_outside_writer_then_writer_skips_same_inputs(self):
        q, puts = FakeQueue(), []
        route = {"modelId": "fibo-2", "batchCount": 1}
        prep_calls = []
        out = prestage("alice", "k", route, {"inputs": {}}, q,
                       lambda r: prep_calls.append(r["action"]) or {"prepared": {"p": 1}, "stage": staged()["stage"]},
                       lambda key, data, ctype: puts.append(key), lambda key: 404)
        task = task_for("alice", "k")
        self.assertEqual(prep_calls, ["render_prepare"])
        self.assertEqual(puts, [staged_key(task, "input-0.png")])  # inputs only: nothing queued, no request.json
        self.assertEqual(q.tasks, [])
        writer_calls, writer_puts = [], []
        self.assertTrue(queue_run("alice", "k", {"inputs": {}}, route, lambda p: writer_calls.append(p) or staged(), q,
                                  lambda key, data, ctype: writer_puts.append(key), out))
        self.assertEqual(writer_calls[0]["prepared"], {"p": 1})  # writer skips preparation
        self.assertEqual(writer_puts, [staged_key(task)])  # same inputs: only request.json
        self.assertEqual(len(q.tasks), 1)

    def test_writer_uploads_when_prestaged_inputs_differ(self):
        q, puts = FakeQueue(), []
        other = {"prepared": {}, "inputs": [{"name": "input-0.png", "sha256": "0" * 64, "size": 1}]}
        queue_run("a", "k", {}, {"modelId": "fibo-2", "batchCount": 1}, lambda p: staged(), q,
                  lambda key, data, ctype: puts.append(key), other)
        task = task_for("a", "k")
        self.assertEqual(puts, [staged_key(task, "input-0.png"), staged_key(task)])

    def test_prestage_never_touches_an_already_staged_task(self):
        never = lambda *_: self.fail("must not prepare or upload")
        q = FakeQueue()
        q.tasks.append({"owner": "a", "action_key": "k"})  # finished earlier, staged files already cleaned up
        self.assertIsNone(prestage("a", "k", {"modelId": "fibo-2", "batchCount": 1}, {}, q, never, never,
                                   lambda key: 404))
        self.assertIsNone(prestage("a", "k", {"modelId": "fibo-2", "batchCount": 1}, {}, FakeQueue(), never, never,
                                   lambda key: 200))
        self.assertIsNone(prestage("a", "k", {"modelId": "fibo-2", "batchCount": 2}, {}, FakeQueue(), never, never,
                                   never))
        self.assertIsNone(prestage("a", "k", {"modelId": "fibo-2", "batchCount": 1}, {}, FakeQueue(),
                                   lambda r: {"prepared": None, "stage": None}, never, lambda key: 404))

    def test_queueing_waits_for_the_durable_save(self):
        q, later = FakeQueue(), []
        self.assertTrue(queue_run("a", "k", {}, {"modelId": "fibo-2", "batchCount": 1}, lambda p: staged(), q,
                                  lambda *_: None, defer=later.append))
        self.assertEqual(q.tasks, [])  # nothing queued (no GPU can start) before the group commit
        later[0]()
        self.assertEqual([t["task_id"] for t in q.tasks], [task_for("a", "k")])

    def test_queue_unreachable_before_staging_uses_existing_path(self):
        class Down(FakeQueue):
            def has_pool(self, pool):
                raise OSError("too many connections")
        self.assertFalse(queue_run("a", "k", {}, {"modelId": "fibo-2", "batchCount": 1},
                                   lambda p: self.fail("must not stage"), Down(), lambda *_: self.fail("no upload")))

    def test_enqueue_failure_settles_run_instead_of_leaving_it_starting(self):
        class Full(FakeQueue):
            def enqueue(self, **task):
                raise OSError("too many connections")
        settled = []
        import time as render_stage_time
        original = render_stage_time.sleep
        render_stage_time.sleep = lambda s: None  # skip the retry pauses
        try:
            with self.assertRaises(OSError):
                queue_run("a", "k", {}, {"modelId": "fibo-2", "batchCount": 1}, lambda p: staged(), Full(),
                          lambda *_: None, settle_failed=settled.append)
        finally:
            render_stage_time.sleep = original
        self.assertEqual(settled, [task_for("a", "k")])

    def test_existing_path_for_batches_and_models_without_pool(self):
        never = lambda *_: self.fail("must not stage")
        self.assertFalse(queue_run("a", "k", {}, {"modelId": "fibo-2", "batchCount": 2}, never, FakeQueue(), never))
        self.assertFalse(queue_run("a", "k", {}, {"modelId": "other", "batchCount": 1}, never, FakeQueue(), never))

    def test_staging_failure_never_queues(self):
        q = FakeQueue()
        with self.assertRaises(RuntimeError):
            queue_run("a", "k", {}, {"modelId": "fibo-2", "batchCount": 1}, lambda p: {"entry": {}, "stage": None}, q,
                      lambda *_: None)
        self.assertEqual(q.tasks, [])

    def test_record_request_must_match_the_action(self):
        good = {"action": "render_record", "owner": "alice", "key": "k", "task": task_for("alice", "k"), "outcome": "lost"}
        self.assertEqual(check_record_request(dict(good)), good)
        for change in ({"task": task_for("bob", "k")}, {"outcome": "succeeded?"}, {"extra": 1}):
            with self.assertRaises(ValueError):
                check_record_request({**good, **change})


class DirectStageTests(unittest.TestCase):
    def test_direct_publishes_request_only_after_commit_and_never_queues(self):
        q, puts, deferred = FakeQueue(), [], []
        route = {"modelId": "fibo-2", "batchCount": 1}
        self.assertTrue(queue_run("alice", "k", {"inputs": {}}, route, lambda p: staged(), q,
                                  lambda key, data, ctype: puts.append(key), defer=deferred.append, direct=True))
        task = task_for("alice", "k")
        self.assertEqual(puts, [staged_key(task, "input-0.png")])  # GPU not told yet: run not durable
        self.assertEqual(q.tasks, [])                                # the task row already exists
        deferred[0]()                                                # after the group commit
        self.assertEqual(puts[-1], staged_key(task))

    def test_direct_publish_failure_settles_and_stops_the_gpu(self):
        q, puts, settled = FakeQueue(), [], []

        def put(key, data, ctype):
            if key.endswith("request.json"):
                raise RuntimeError("R2 down")
            puts.append(key)
        from unittest import mock
        self.assertTrue(queue_run("alice", "k", {}, {"modelId": "fibo-2", "batchCount": 1}, lambda p: staged(), q, put,
                                  settle_failed=settled.append, defer=lambda fn: setattr(self, "go", fn), direct=True))
        with mock.patch("time.sleep"), self.assertRaises(RuntimeError):
            self.go()
        task = task_for("alice", "k")
        self.assertIn(staged_key(task, "abort"), puts)
        self.assertEqual(settled, [task])

    def test_direct_prestage_ignores_its_own_claim_but_not_a_published_request(self):
        q = FakeQueue()
        q.tasks.append({"owner": "alice", "action_key": "k"})
        prep = lambda r: {"prepared": {"p": 1}, "stage": staged()["stage"]}
        route = {"modelId": "fibo-2", "batchCount": 1}
        self.assertIsNone(prestage("alice", "k", route, {}, q, prep, lambda *a: None, lambda key: 404))
        self.assertIsNotNone(prestage("alice", "k", route, {}, q, prep, lambda *a: None, lambda key: 404, direct=True))
        self.assertIsNone(prestage("alice", "k", route, {}, q, prep, lambda *a: None, lambda key: 200, direct=True))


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
        from managed_batch import child_key
        q.tasks.append({"owner": "alice", "action_key": child_key("alice", "batch-1", 0)})  # already queued: repeat
        self.assertIsNone(prestage_batch("alice", "batch-1", self.route, self.native, q, lambda r: self.fail("again"),
                                         REGISTRY))

    def test_app_run_hands_staged_preparation_to_queue_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            seen = []
            actions = AppActions(Path(tmp), lambda: None, REGISTRY, APP_ROOT, terminal_verified=lambda *_: False,
                                 queue_batch=lambda owner, key, payload, route, invoke, staged=None:
                                 seen.append(staged) or True)
            req = {"action": "app_run_queued", "owner": "alice", "key": "b-1",
                   "request": {"appId": "create-image", "values": {"instruction": "A cube"}, "files": {}, "batchCount": 2}}
            good = {"prepared": {"values": {"seed": 1}}, "inputs": []}
            actions.handle({**req, "staged": good}, lambda p: self.fail("old path"))
            self.assertEqual(seen, [good])
            with self.assertRaises(ValueError):  # a batch never carries single-render inputs
                actions.handle({**req, "key": "b-2", "staged": {"prepared": {}, "inputs": [{"name": "x"}]}},
                               lambda p: self.fail("old path"))


class QueuedAppRunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.queued, self.sent = [], []

        def queue(owner, key, payload, route, invoke, staged=None):
            self.queued.append((owner, key, route["modelId"]))
            self.save_run(owner, key, route)
            return True
        self.actions = AppActions(self.root, lambda: None, REGISTRY, APP_ROOT, terminal_verified=lambda *_: False,
                                  queue_run=queue)
        self.request = {"action": "app_run", "owner": "alice", "key": "action-1",
                        "request": {"appId": "create-image", "values": {"instruction": "A cube"}, "files": {}}}

    def save_run(self, owner, key, route):
        rid = "20261210-010203001-abcd"
        d = self.root / "runs" / rid
        d.mkdir(parents=True, exist_ok=True)
        (d / "meta.json").write_text(json.dumps({"id": rid, "owner": owner, "status": "starting", "job": None,
            "actionHash": owner_key(owner, owner_key(owner, key)), "creative": copy.deepcopy(route)}), encoding="utf-8")

    def test_only_the_waiter_queues(self):
        result = self.actions.handle({**self.request, "action": "app_run_queued"}, lambda p: self.fail("old path"))
        self.assertEqual(result["status"], "starting")
        self.assertEqual(self.queued, [("alice", "action-1", "fibo-2")])
        again = self.actions.handle({**self.request, "action": "app_run_queued"}, lambda p: self.fail("replayed"))
        self.assertEqual(again["status"], "starting")
        self.assertEqual(len(self.queued), 1)  # reserved action: never queued twice

    def test_queued_batch_goes_to_queue_batch_and_falls_back_when_off(self):
        batch = {**self.request, "action": "app_run_queued",
                 "request": {**self.request["request"], "batchCount": 2}}
        handed = []
        self.actions.queue_batch = lambda owner, key, payload, route, invoke, staged=None: handed.append(
            (owner, key, route["batchCount"], payload["creative"]["batchCount"])) or True
        self.actions.handle(batch, lambda p: self.fail("old batch path"))
        self.assertEqual(handed, [("alice", "action-1", 2, 2)])
        self.assertEqual(self.queued, [])  # never the single-run queue
        old = []
        self.actions.queue_batch = lambda *a: False  # pool off: the existing batch path
        self.actions.handle({**batch, "key": "action-2"}, lambda p: old.append(p["action"]))
        self.assertEqual(old, ["batch_run"])
        plain = []                         # a direct (non-waiter) batch never uses the queue
        self.actions.queue_batch = lambda *a: self.fail("queued without the waiter")
        self.actions.handle({**batch, "action": "app_run", "key": "action-3"}, lambda p: plain.append(p["action"]))
        self.assertEqual(plain, ["batch_run"])

    def test_staged_envelope_reaches_queue_and_is_checked(self):
        seen = []
        self.actions.queue_run = lambda owner, key, payload, route, invoke, staged=None: seen.append(staged) or \
            self.save_run(owner, key, route) or True
        good = {"prepared": {"model_id": "fibo-2"}, "inputs": []}
        self.actions.handle({**self.request, "action": "app_run_queued", "staged": good}, lambda p: self.fail("old"))
        self.assertEqual(seen, [good])
        with self.assertRaises(ValueError):
            self.actions.handle({**self.request, "key": "action-2", "action": "app_run_queued", "staged": {"x": 1}},
                                lambda p: self.fail("old"))
        with self.assertRaises(ValueError):  # only the waiter's queued action may carry a staged render
            self.actions.handle({**self.request, "key": "action-3", "staged": good}, lambda p: self.fail("old"))

    def test_reserve_only_commits_identity_and_prepares_nothing(self):
        first = self.actions.handle({**self.request, "action": "app_reserve"}, lambda p: self.fail("prepared"))
        self.assertEqual((first["new"], first["status"]), (True, "reserved"))
        self.assertEqual(self.queued, [])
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
        self.assertEqual(self.queued, [])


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


class CancelTests(unittest.TestCase):
    class Q:
        def __init__(self, phase, race=None):
            self.phase, self.race, self.canceled = phase, race, []

        def task_state(self, owner, key):
            return None if self.phase is None else {"phase": self.phase}

        def cancel_queued(self, task, owner):
            if self.race:  # dispatcher took it first
                self.phase = self.race
                return False
            self.canceled.append(task)
            self.phase = "canceled"
            return True

    def test_queued_render_is_canceled_and_recorded(self):
        from render_stage import cancel_queued_render
        q, recorded = self.Q("queued"), []
        out = cancel_queued_render("a", "k", q, recorded.append)
        self.assertTrue(out["requested"])
        self.assertEqual(q.canceled, [task_for("a", "k")])
        self.assertEqual(recorded, [task_for("a", "k")])

    def test_started_render_is_never_stopped(self):
        from render_stage import cancel_queued_render
        for q in (self.Q("submitted"), self.Q("settled"), self.Q("queued", race="dispatching")):
            out = cancel_queued_render("a", "k", q, lambda t: self.fail("must not record"))
            self.assertFalse(out["requested"])

    def test_not_a_queued_render(self):
        from render_stage import cancel_queued_render
        self.assertIsNone(cancel_queued_render("a", "k", self.Q(None), lambda t: self.fail("no")))

    def test_repeat_records_a_cancel_that_was_cut_off(self):
        from render_stage import cancel_queued_render
        recorded = []
        self.assertTrue(cancel_queued_render("a", "k", self.Q("canceled"), recorded.append)["requested"])
        self.assertEqual(recorded, [task_for("a", "k")])

    def test_cancel_is_its_own_history_outcome(self):
        from render_record import child_request, job_id
        r = child_request("a", "k", task_for("a", "k"), "canceled")
        self.assertEqual(r["canceled_job"], job_id(task_for("a", "k")))
        self.assertNotIn("interrupted_job", r)


class RoutingTests(unittest.TestCase):
    def test_only_canary_single_runs_go_to_the_waiter(self):
        from async_jobs import RoutingTransport
        sent = []

        class Fn:
            def __init__(self, name):
                self.name = name

            def spawn(self, payload):
                sent.append((self.name, payload["action"]))
                return type("Call", (), {"object_id": "fc-1"})()
        owner = "11111111-2222-3333-4444-555555555555"
        t = RoutingTransport(lambda: Fn("history"), lambda: Fn("waiter"), [owner])
        t.spawn({"action": "app_run", "owner": owner})
        t.spawn({"action": "app_run", "owner": "66666666-2222-3333-4444-555555555555"})
        t.spawn({"action": "app_recover", "owner": owner})
        # Signed-in API owners carry the project prefix (live bug found 2026-12-10: never matched).
        t.spawn({"action": "app_run", "owner": "supabase:rashyleshocuvpgcooxy:" + owner})
        t.spawn({"action": "app_run", "owner": "other:rashyleshocuvpgcooxy:" + owner})
        t.spawn({"action": "app_run", "owner": "supabase:rashyleshocuvpgcooxy:" + owner + "x"})
        self.assertEqual(sent, [("waiter", "app_run"), ("history", "app_run"), ("history", "app_recover"),
                                ("waiter", "app_run"), ("history", "app_run"), ("history", "app_run")])
        with self.assertRaises(ValueError):
            RoutingTransport(lambda: None, lambda: None, ["not-an-id"])


if __name__ == "__main__":
    unittest.main()
