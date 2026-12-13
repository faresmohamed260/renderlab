"""Perceived Performance (owner decisions 2026-12-13): PP1 stages from real events, PP2 timeline, PP3/PP5 measured
ETA and slow flags (inactive without an owner-approved policy), PP4 confirmed waiting count + order measurement,
PP8 per-image state. Offline; no GPU, no network."""
import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import perceived
from perceived import EtaPolicy, eta, segments, slow, stage_of, stage_since
from render_queue import RenderQueue, QueueError, sqlite_transaction, GPU_CALL_LIMIT_SECONDS

POLICY = EtaPolicy(min_samples=3, low_q=0.1, high_q=0.9, window=20, slow_factor=2.0)  # test values only


def tl(**events):
    return json.dumps(events)


class PureLogic(unittest.TestCase):
    def test_production_policy_waits_for_the_owner(self):
        self.assertIsNone(perceived.ETA_POLICY)  # no ETA or slow flag until the owner approves a policy

    def test_policy_validation(self):
        for bad in (dict(min_samples=1), dict(low_q=0.9, high_q=0.1), dict(window=2), dict(slow_factor=1)):
            with self.assertRaises(ValueError):
                EtaPolicy(**{**POLICY.__dict__, **bad})

    def test_stage_mapping_uses_only_recorded_events(self):
        base = {"phase": "submitted", "created": 100.0}
        self.assertEqual(stage_of({**base, "stage": "claimed"}), "preparing")  # not published: still preparing
        pub = {**base, "stage": "claimed", "timeline": tl(published=110)}
        self.assertEqual(stage_of(pub), "starting_gpu")
        self.assertEqual(stage_of(pub, pool_full=False), "starting_gpu")
        self.assertEqual(stage_of(pub, pool_full=True), "waiting_for_gpu")
        self.assertEqual(stage_of({**base, "stage": "gpu_accepted"}), "waiting_in_batch")
        self.assertEqual(stage_of({**base, "stage": "rendering"}), "generating")
        self.assertEqual(stage_of({**base, "phase": "rendered", "stage": "rendering"}), "saving")
        self.assertEqual(stage_of({**base, "phase": "settled", "outcome": "failed"}), "done")
        self.assertEqual(stage_since(pub, "starting_gpu"), 110)
        self.assertEqual(stage_since({**base, "stage": "claimed"}, "preparing"), 100)
        self.assertEqual(stage_of({**base, "stage": "claimed", "timeline": "{not json"}), "preparing")

    def samples(self, n, prep=5, start=10, render=20, save=3, wait=False):
        rows = []
        for i in range(n):
            t0 = 1000.0 * i
            line = {"published": t0 + prep, "rendering": t0 + prep + start + i,
                    "image_ready": t0 + prep + start + i + render + i, "recorded": t0 + prep + start + 2 * i + render + save}
            if wait:
                line["pool_wait"] = t0 + prep + 1
            rows.append({"id": "t%d" % i, "gpu_group": "g%d" % i, "created": t0, "timeline": json.dumps(line)})
        return rows

    def test_segments_from_recorded_timelines(self):
        segs = segments(self.samples(3))
        self.assertEqual(segs["prep"], [5, 5, 5])
        self.assertEqual(segs["start"], [10, 11, 12])
        self.assertEqual(segs["render"], [20, 21, 22])
        self.assertEqual(segs["save"], [3, 3, 3])
        self.assertEqual(segments(self.samples(3, wait=True))["start"], [])  # a queue wait is not a start

    def test_batch_start_uses_the_first_image_render_uses_every_image(self):
        rows = [{"id": "a", "gpu_group": "g", "created": 0, "timeline": tl(published=5, rendering=15, image_ready=35)},
                {"id": "b", "gpu_group": "g", "created": 0, "timeline": tl(published=5, rendering=35, image_ready=55)}]
        segs = segments(rows)
        self.assertEqual((segs["prep"], segs["start"], segs["render"]), ([5], [10], [20, 20]))

    def test_eta_needs_a_policy_and_enough_samples(self):
        segs = segments(self.samples(3))
        self.assertIsNone(eta("generating", 0, segs, None))
        self.assertIsNone(eta("generating", 0, segments(self.samples(2)), POLICY))
        self.assertIsNone(eta("waiting_for_gpu", 0, segs, POLICY))   # no measured turnover: no ETA
        self.assertIsNone(eta("waiting_in_batch", 0, segs, POLICY))  # depends on the images ahead: no ETA
        self.assertIsNone(eta("saving", 0, segs, POLICY))            # the image is already on screen

    def test_eta_range_counts_down_and_never_overshoots(self):
        segs = segments(self.samples(3))  # render 20, 21, 22 -> p10 20.2, p90 21.8
        self.assertEqual(eta("generating", 0, segs, POLICY), {"low": 20, "high": 22})
        self.assertEqual(eta("generating", 10, segs, POLICY), {"low": 10, "high": 12})
        self.assertIsNone(eta("generating", 30, segs, POLICY))  # past the measured upper bound: no invented number
        whole = eta("preparing", 0, segs, POLICY)  # prep + start + render
        self.assertEqual((whole["low"], whole["high"]), (35, 39))

    def test_slow_flag_from_measured_median(self):
        segs = segments(self.samples(3))  # render median 21
        self.assertFalse(slow("generating", 42, segs, POLICY))
        self.assertTrue(slow("generating", 43, segs, POLICY))
        self.assertIsNone(slow("generating", 43, segs, None))
        self.assertIsNone(slow("waiting_for_gpu", 999, segs, POLICY))


class QueueTimeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path, self.now = Path(tmp.name) / "q.db", [1000.0]
        self.q = RenderQueue(lambda: sqlite_transaction(self.path), clock=lambda: self.now[0])
        self.q.create_schema()
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=1, keep_warm_seconds=300)

    def admit(self, n, group=None, owner="o"):
        tid = "%032x" % n
        self.q.admit_direct(task_id=tid, job_id="j" + tid, owner=owner, action_key="k%d" % n, pool="fibo-2",
                            input_ref=tid, group=group)
        return tid

    def test_events_are_recorded_once_in_the_same_writes(self):
        t = self.admit(1)
        self.now[0] = 1001; self.q.direct_started(t, "fc-1")
        self.now[0] = 1005; self.q.mark(t, "published", times={"prompt_done": 1004.5})
        self.now[0] = 1009; self.q.set_stage(t, "gpu_accepted")
        self.now[0] = 1010; self.q.set_stage(t, "rendering")
        self.now[0] = 1011; self.q.set_progress(t, 1, 28)
        self.now[0] = 1012; self.q.set_progress(t, 2, 28)  # first preview stays 1011
        self.now[0] = 1030; self.q.mark_rendered(t, "{}")
        self.now[0] = 1033; self.q.settle(t, "succeeded"); self.q.set_stage(t, "recorded")
        self.now[0] = 1040; self.q.mark(t, "published")  # a repeat never overwrites
        self.assertEqual(self.q.timeline(t), {"admitted": 1000.0, "spawned": 1001.0, "prompt_done": 1004.5,
                                               "published": 1005.0, "gpu_accepted": 1009.0, "rendering": 1010.0,
                                               "first_preview": 1011.0, "image_ready": 1030.0, "recorded": 1033.0})
        with self.assertRaises(QueueError):
            self.q.mark(t, "made_up_event")
        self.assertFalse(self.q.mark("%032x" % 99, "published"))  # unknown task: nothing written

    def test_order_measurement_and_waiting_calls(self):
        a = self.admit(1); self.q.direct_started(a, "fc-a")
        self.now[0] += 1; b = self.admit(2); self.q.direct_started(b, "fc-b")
        self.now[0] += 1; c = self.admit(3); self.q.direct_started(c, "fc-c")
        self.assertEqual(self.q.waiting_calls("fibo-2"), 3)
        self.q.set_stage(c, "gpu_accepted")
        self.assertEqual(self.q.overtaken_by(c), 2)  # served before two earlier calls: out of submit order
        self.q.request_cancel(b, "o")
        self.assertEqual(self.q.overtaken_by(c), 1)  # a canceled call is not waiting
        self.q.set_stage(a, "gpu_accepted")
        self.assertEqual(self.q.overtaken_by(a), 0)
        self.assertEqual(self.q.waiting_calls("fibo-2"), 1)
        self.now[0] += GPU_CALL_LIMIT_SECONDS + 1
        self.assertEqual(self.q.waiting_calls("fibo-2"), 0)  # a stale row cannot keep counting forever


class SqliteReader:
    """The API's statement() shape on SQLite: %s placeholders, renderlab_jobs schema via ATTACH."""

    def __init__(self, queue_path):
        self.queue_path = queue_path

    @contextlib.contextmanager
    def statement(self):
        con = sqlite3.connect(":memory:")
        con.row_factory = sqlite3.Row
        con.execute("ATTACH DATABASE ? AS renderlab_jobs", (str(self.queue_path),))

        class Db:
            def execute(self, sql, params=()):
                return con.execute(sql.replace("%s", "?"), params)
        try:
            yield Db()
        finally:
            con.close()


class ApiReads(QueueTimeline):
    """render_progress SQL run for real (SQLite), plus job_progress output built from it."""

    def setUp(self):
        super().setUp()
        from render_progress import ProgressReads
        self.reads = ProgressReads(SqliteReader(self.path), clock=lambda: self.now[0])

    def test_waiting_count_is_confirmed_earlier_requests_only(self):
        busy = self.admit(1); self.q.direct_started(busy, "fc-1"); self.q.set_stage(busy, "gpu_accepted")
        self.now[0] += 1; a = self.admit(2); self.q.direct_started(a, "fc-2")
        self.now[0] += 1; b = self.admit(3); self.q.direct_started(b, "fc-3")
        self.now[0] += 1; me = self.admit(4, owner="me"); self.q.direct_started(me, "fc-4")
        self.now[0] += 1; later = self.admit(5); self.q.direct_started(later, "fc-5")
        row = self.reads.tasks("me", ["k4"])["k4"]
        self.assertEqual(self.reads.waiting(row), {"full": True, "ahead": 2})  # other owners count; later ones not
        self.q.request_cancel(a, "o")
        self.assertEqual(self.reads.waiting(row)["ahead"], 1)
        self.q.settle(busy, "succeeded")
        self.assertEqual(self.reads.waiting(row)["full"], False)
        self.assertEqual(self.reads.tasks("other", ["k4"]), {})  # never another owner's row

    def test_samples_newest_first_successful_only(self):
        for n, outcome in ((1, "succeeded"), (2, "failed"), (3, "succeeded")):
            t = self.admit(n); self.q.direct_started(t, "fc"); self.now[0] += 10; self.q.settle(t, outcome)
        self.assertEqual([r["id"][-1] for r in self.reads.samples("fibo-2", 5)], ["3", "1"])
        with self.assertRaises(ValueError):
            self.reads.samples("fibo-2", 0)

    def progress(self, route, policy=None):
        from job_progress import Progress
        from managed_batch import owner_key

        class Files:
            def json(self, volume, path):
                return {"owner": "o", "key": "act", "route": route} if path == "app-actions/" + owner_key("o", "act") + ".json" else None

            def mtime(self, volume, path):
                return 999
        return Progress(Files(), tasks=self.reads, policy=policy, clock=lambda: self.now[0])("o", "act", 990)

    def test_single_image_walks_every_real_stage(self):
        from render_stage import task_for
        route = {"batchCount": 1}
        self.assertEqual(self.progress(route)["stage"], "preparing")  # reserved, nothing admitted yet
        t = task_for("o", "act")
        self.q.admit_direct(task_id=t, job_id="j", owner="o", action_key="act", pool="fibo-2", input_ref=t, group=t)
        self.q.direct_started(t, "fc")
        self.assertEqual(self.progress(route)["stage"], "preparing")  # prompt not published
        self.now[0] = 1005; self.q.mark(t, "published")
        v = self.progress(route)
        self.assertEqual((v["stage"], v.get("waiting")), ("starting_gpu", None))
        self.q.set_stage(t, "gpu_accepted"); self.q.set_stage(t, "rendering"); self.q.set_progress(t, 7, 28)
        v = self.progress(route)
        self.assertEqual((v["stage"], v["step"], v["total"], v["eta"], v["slow"]), ("generating", 7, 28, None, None))
        self.q.mark_rendered(t, "{}")
        self.assertEqual(self.progress(route)["stage"], "saving")
        self.q.settle(t, "failed"); self.q.set_error(t, json.dumps({"error": "render_error"}))
        v = self.progress(route)
        self.assertEqual(v["stage"], "done")
        self.assertEqual(v["error"]["code"], "render_error")

    def test_waiting_for_a_full_pool_shows_the_confirmed_count(self):
        from render_stage import task_for
        other = self.admit(1); self.q.direct_started(other, "fc-0"); self.q.set_stage(other, "gpu_accepted")
        self.now[0] += 1; early = self.admit(2); self.q.direct_started(early, "fc-1")
        self.now[0] += 1
        t = task_for("o", "act")
        self.q.admit_direct(task_id=t, job_id="j", owner="o", action_key="act", pool="fibo-2", input_ref=t, group=t)
        self.q.direct_started(t, "fc"); self.q.mark(t, "published")
        v = self.progress({"batchCount": 1})
        self.assertEqual((v["stage"], v["waiting"], v["eta"]), ("waiting_for_gpu", {"ahead": 1}, None))

    def test_batch_images_are_independent_with_exact_place_on_their_gpu(self):
        from managed_batch import child_key
        from render_stage import task_for
        tasks = [task_for("o", child_key("o", "act", i)) for i in range(3)]
        for i, t in enumerate(tasks):
            self.q.admit_direct(task_id=t, job_id="j%d" % i, owner="o", action_key=child_key("o", "act", i),
                                pool="fibo-2", input_ref=t, group="g")
            self.q.direct_started(t, "fc"); self.q.mark(t, "published"); self.q.set_stage(t, "gpu_accepted")
        self.q.set_stage(tasks[0], "rendering"); self.q.set_progress(tasks[0], 3, 28)
        self.q.settle(tasks[1], "canceled")
        v = self.progress({"batchCount": 3})
        imgs = v["batch"]["images"]
        self.assertEqual([i["stage"] for i in imgs], ["generating", "done", "waiting_in_batch"])
        self.assertEqual(imgs[0]["step"], 3)
        self.assertEqual(imgs[1]["outcome"], "canceled")
        self.assertEqual(imgs[2]["imagesAhead"], 1)  # image 1 ended: only image 0 is ahead on this GPU
        self.assertEqual((v["stage"], v["batch"]["done"], v["eta"]), ("generating", 1, None))

    def test_eta_appears_only_with_a_policy_and_measured_samples(self):
        from render_stage import task_for
        for n in range(3):  # three measured successful renders: render 20 s each
            s = self.admit(10 + n); self.q.direct_started(s, "fc")
            self.q.mark(s, times={"published": self.now[0] + 1, "rendering": self.now[0] + 5,
                                  "image_ready": self.now[0] + 25})
            self.q.settle(s, "succeeded")
        t = task_for("o", "act")
        self.q.admit_direct(task_id=t, job_id="j", owner="o", action_key="act", pool="fibo-2", input_ref=t, group=t)
        self.q.direct_started(t, "fc"); self.q.mark(t, "published"); self.q.set_stage(t, "gpu_accepted")
        self.q.set_stage(t, "rendering")
        self.now[0] += 5
        self.assertIsNone(self.progress({"batchCount": 1})["eta"])  # no owner policy: nothing shown
        v = self.progress({"batchCount": 1}, policy=POLICY)
        self.assertEqual(v["eta"], {"low": 15, "high": 15 + 1})
        self.assertFalse(v["slow"])

    def test_a_read_failure_drops_progress_never_guesses(self):
        import async_jobs
        from render_stage import task_for

        class Broken:
            def tasks(self, owner, keys):
                raise OSError("database unreachable")
        store = async_jobs.JobStore(Path(self.path).with_name("r.db"), type("T", (), {"spawn": lambda s, p: "fc"})(),
                                    clock=lambda: 1000)
        from job_progress import Progress

        class Files:
            def json(self, volume, path):
                return {"owner": "o", "key": "k", "route": {"batchCount": 1}}

            def mtime(self, volume, path):
                return 1
        store.progress = Progress(Files(), tasks=Broken())
        jid = store.submit({"owner": "o", "key": "k", "request": {}})["id"]
        self.assertNotIn("progress", store.status("o", jid))  # the receipt answer stands without a made-up stage


class EndToEndTimeline(unittest.TestCase):
    """A whole single render through the real _render_direct and _deliver (writer, Modal and R2 stubbed): every
    lifecycle event lands in the timeline, the order check is logged, and one render_timeline line is written."""

    def test_full_render_records_every_event(self):
        import history_app
        from render_stage import task_for
        from render_worker import render_key
        from test_fault_injection import FakeR2, FakeCall, sqlite_queue
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        q, r2 = sqlite_queue(tmp.name), FakeR2()
        sent = []
        q.publish = lambda db, owner, value: sent.append((value["stage"], value.get("step"))) or True  # PP6
        task = task_for("alice", "k")
        steps = [[("accepted.json", b"{}")], [("started.json", b"{}"), ("progress.json", b'{"step":1,"total":4}')],
                 [("manifest.json", json.dumps({"version": 1, "task": task, "status": "succeeded",
                                                "outputs": []}).encode())]]

        def sleep(_):
            if steps:
                for name, body in steps.pop(0):
                    r2.objects[render_key(task, name)] = body
        route = {"contractVersion": 1, "catalogRevision": "r", "appId": "a", "implementationId": "i",
                 "modelId": "fibo-2", "modeId": "m", "workflowId": "w", "variant": "v", "batchCount": 1}

        def remote(req):
            return {"app_reserve": {"new": True, "status": "reserved"}, "render_direct_start": None,
                    "render_record": {"status": "succeeded"}, "app_get": {"status": "succeeded"}}[req["action"]]

        class Worker:
            class direct_batch:
                @staticmethod
                def spawn(tasks, limit=None):
                    return type("C", (), {"object_id": "fc-1"})()
        out = io.StringIO()
        with patch("queue_db.render_queue", return_value=q), \
                patch("creative_routing.resolve", return_value=route), \
                patch.object(history_app.history_action, "remote", remote), \
                patch.object(history_app, "_r2", return_value=r2), \
                patch.object(history_app, "_prestage", lambda *a, **k: {"staged": True}), \
                patch.object(history_app, "_pool_worker", lambda R, p: Worker), \
                patch.object(history_app.modal.Cls, "from_name", lambda *a, **k: object()), \
                patch.object(history_app.modal.FunctionCall, "from_id", return_value=FakeCall([])), \
                patch("time.sleep", sleep), contextlib.redirect_stdout(out):
            view = history_app._render_direct({"owner": "alice", "key": "k", "request": {}})
        self.assertEqual(view, {"status": "succeeded"})
        line = q.timeline(task)
        for event in ("admitted", "spawned", "prompt_done", "published", "gpu_accepted", "rendering",
                      "first_preview", "image_ready", "recorded"):
            self.assertIn(event, line)
        self.assertNotIn("pool_wait", line)
        logs = [json.loads(l) for l in out.getvalue().splitlines() if l.startswith("{")]
        accepted = next(l for l in logs if l.get("event") == "gpu_accepted")
        self.assertEqual(accepted["earlier_waiting"], 0)  # option C: measured, not assumed
        timeline = next(l for l in logs if l.get("event") == "render_timeline")
        self.assertEqual(timeline["outcome"], "succeeded")
        self.assertIn("image_ready", timeline)
        self.assertEqual(sent, [("starting_gpu", None), ("starting_gpu", None), ("waiting_in_batch", None), ("generating", None),
                                ("generating", 1), ("saving", None), ("done", None)])  # PP6: each change once (+1 first wait check)

    def test_timeline_failures_never_affect_the_render(self):
        import history_app

        class Broken:
            def mark(self, *a, **k):
                raise OSError("db down")

            def timeline(self, task):
                raise OSError("db down")

            def overtaken_by(self, task):
                raise OSError("db down")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            history_app._mark(Broken(), "t", "published")
            history_app._log_timeline(Broken(), "t", "succeeded")
            self.assertIsNone(history_app._overtaken(Broken(), "t"))
        self.assertIn("timeline_mark_skipped", out.getvalue())
        self.assertIn("render_timeline_skipped", out.getvalue())


if __name__ == "__main__":
    unittest.main()
