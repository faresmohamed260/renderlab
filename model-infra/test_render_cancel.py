"""R7 / O1 cancellation (owner 2026-12-13): offline fault injection, no GPU, no Modal, no paid resources.

docs/architecture/RENDER-CANCELLATION-STUDY.md. The real worker code (render_pool_app.Render) runs against a
ComfyUI stand-in that follows ComfyUI's own source at the pinned revision dea870e: one job at a time; /history/{id}
is {} while the job runs; POST /api/jobs/{id}/cancel sets the interrupt flag only when that job is the one running
(PromptQueue.interrupt_if_running); the flag is cleared when a job starts (execute_async); an interrupted job ends
with status_str "error" and an execution_interrupted message. `stops=False` models a node that never checks the
flag (Kandinsky's own node without the RenderLab module hook). Killing the ComfyUI process ends its job at once.

What is NOT proven here (P7, real GPU): real stop times per model, real GPU memory after a stop, real reuse of a
container after an interrupt, the module hook inside real PyTorch/ComfyUI, and Modal's behaviour.
"""
import http.server
import importlib.util
import json
import sys
import tempfile
import threading
import time
import types
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock, patch

import history_app
import render_pool_app
import render_record
from render_queue import RenderQueue, sqlite_transaction
from render_stage import task_for
from render_worker import CANCEL_BODY, abort_reason, comfy_interrupted, render_key, staged_key
from test_fault_injection import FakeR2

HERE = Path(__file__).resolve().parent
T1, T2, T3 = "1" * 32, "2" * 32, "3" * 32


class FakeComfy:
    def __init__(self, out_dir, steps=30, step_s=0.02, stops=True):
        self.out_dir, self.steps, self.step_s, self.stops = Path(out_dir), steps, step_s, stops
        self.history, self.flag, self.running, self.killed = {}, False, None, False
        self.lock, self.jobs, self.cancel_posts, self.prompts = threading.Lock(), [], [], []
        self.work = threading.Condition(self.lock)
        threading.Thread(target=self._executor, daemon=True).start()
        comfy = self

        class H(http.server.BaseHTTPRequestHandler):
            def _json(self, value, code=200):
                body = json.dumps(value).encode()
                self.send_response(code); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                if self.path == "/prompt":
                    pid = str(uuid.uuid4())
                    graph = json.loads(raw)["prompt"]
                    prefix = next(n["inputs"]["filename_prefix"] for n in graph.values()
                                  if "filename_prefix" in n.get("inputs", {}))
                    with comfy.work:
                        comfy.prompts.append(pid)
                        comfy.jobs.append((pid, prefix))
                        comfy.work.notify()
                    return self._json({"prompt_id": pid})
                if self.path.startswith("/api/jobs/") and self.path.endswith("/cancel"):
                    pid = self.path.split("/")[3]
                    with comfy.lock:  # atomic, like interrupt_if_running; a pending job is dequeued
                        comfy.cancel_posts.append(pid)
                        hit = comfy.running == pid
                        if hit:
                            comfy.flag = True
                        elif any(j[0] == pid for j in comfy.jobs):
                            comfy.jobs[:] = [j for j in comfy.jobs if j[0] != pid]
                            hit = True
                    return self._json({"cancelled": hit})
                self._json({}, 404)

            def do_GET(self):
                if self.path == "/system_stats":
                    return self._json({"devices": [{"vram_free": 20_000_000_000}]})
                if self.path == "/queue":
                    with comfy.lock:
                        running = [[0, comfy.running, {}, {}, []]] if comfy.running else []
                        pending = [[i + 1, pid, {}, {}, []] for i, (pid, _) in enumerate(comfy.jobs)]
                    return self._json({"queue_running": running, "queue_pending": pending})
                if self.path.startswith("/history/"):
                    pid = self.path.split("/")[2]
                    with comfy.lock:
                        entry = comfy.history.get(pid)
                    return self._json({pid: entry} if entry else {})
                self._json({}, 404)

            def log_message(self, *a):
                pass
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.port = self.srv.server_address[1]

    def _executor(self):
        while True:
            with self.work:
                while not self.jobs:
                    self.work.wait()
                pid, prefix = self.jobs.pop(0)
                self.running, self.flag, self.killed = pid, False, False  # execute_async clears the flag
            done = True
            for _ in range(self.steps):
                time.sleep(self.step_s)
                with self.lock:
                    if self.killed:
                        done = None
                        break
                    if self.stops and self.flag:
                        self.flag = False
                        done = False
                        break
            with self.lock:
                if done:
                    name = f"{prefix}_00001_.png"
                    (self.out_dir / name).write_bytes(b"\x89PNG\r\n\x1a\nfake-" + pid.encode())
                    self.history[pid] = {"status": {"completed": True, "status_str": "success", "messages": []},
                                         "outputs": {"9": {"images": [{"filename": name, "subfolder": "",
                                                                        "type": "output"}]}}}
                elif done is False:
                    self.history[pid] = {"status": {"completed": False, "status_str": "error", "messages": [
                        ["execution_interrupted", {"prompt_id": pid, "node_id": "3", "node_type": "KSampler"}]]},
                        "outputs": {}}
                self.running = None

    def kill(self):  # the ComfyUI process dies: its job ends with no history entry, the GPU work stops
        with self.lock:
            self.killed = True
            self.jobs.clear()

    def wait_running(self, n=1, timeout=10):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            with self.lock:
                if self.running is not None and len(self.prompts) >= n:
                    return self.running
            time.sleep(0.005)
        raise AssertionError("ComfyUI stand-in never started the job")


def bundle(task):
    graph = {"3": {"class_type": "KSampler", "inputs": {"steps": 8}},
             "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "x", "images": ["3", 0]}}}
    return json.dumps({"version": 1, "task": task, "graph": graph, "inputs": []}).encode()


class WorkerCancel(unittest.TestCase):
    """The worker's side: every stage, per image, warm reuse, termination fallback, races."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.scratch = Path(tmp.name)
        (self.scratch / "output").mkdir()
        self.r2 = FakeR2()
        self.retires, self.launches, self.logs = [], [], []

    def worker(self, comfy):
        cls = render_pool_app.Render._get_user_cls()
        w = cls.__new__(cls)
        w.r2, w.pool, w.worker = self.r2, "kandinsky-imagesr-2", "w-cancel"
        w.retired, w.comfy_down, w.vram_ready = False, False, 20_000_000_000
        w.proc = Mock()
        w.proc.poll.return_value = None
        w.proc.kill.side_effect = comfy.kill
        w.scratch = self.scratch
        w._dirs()
        exp = types.ModuleType("modal.experimental")
        exp.stop_fetching_inputs = lambda: self.retires.append("stop")
        quiet = type("P", (), {"client": "c", "__init__": lambda s, *a, **k: None, "start": lambda s: True,
                               "stop": lambda s: None})
        import modal
        for p in (patch.object(render_pool_app, "BASE_PORT", comfy.port),
                  patch.object(render_pool_app, "StepPreviews", quiet),
                  patch.object(render_pool_app, "CANCEL_CHECK_SECONDS", 0.02),
                  patch.object(render_pool_app, "DIRECT_WAIT", 5),
                  patch.dict(sys.modules, {"modal.experimental": exp}),
                  patch.object(modal, "experimental", exp, create=True),
                  patch("render_worker.log_event", lambda event, task, **f: self.logs.append((event, task, f)))):
            p.start(); self.addCleanup(p.stop)
        w._launch_comfy = lambda: self.launches.append("launch")
        return w

    def batch(self, w, tasks, limit=60):
        for t in tasks:
            self.r2.objects[staged_key(t)] = bundle(t)
        return type(w).__dict__["direct_batch"]._get_raw_f()(w, tasks, limit)

    def cancel_when_running(self, comfy, task, nth=1):
        def go():
            comfy.wait_running(nth)
            self.r2.objects[staged_key(task, "abort")] = CANCEL_BODY
        threading.Thread(target=go, daemon=True).start()

    # -- stages ---------------------------------------------------------------------------------------------
    def test_cancel_before_the_gpu_takes_the_image_renders_nothing(self):
        comfy = FakeComfy(self.scratch / "output")
        w = self.worker(comfy)
        self.r2.objects[staged_key(T1, "abort")] = CANCEL_BODY  # canceled while the prompt was written
        out = self.batch(w, [T1])
        self.assertEqual(out[0]["status"], "canceled")
        self.assertEqual(comfy.prompts, [])
        self.assertNotIn(render_key(T1, "manifest.json"), self.r2.objects)

    def test_cancel_after_the_request_before_comfy_starts_renders_nothing(self):
        comfy = FakeComfy(self.scratch / "output")
        w = self.worker(comfy)
        self.r2.objects[staged_key(T1)] = bundle(T1)
        self.r2.objects[staged_key(T1, "abort")] = CANCEL_BODY
        out = w._render_or_fail(T1, 60)
        self.assertEqual(out["status"], "canceled")
        self.assertEqual(comfy.prompts, [])

    def test_cancel_during_inference_stops_that_job_natively_and_keeps_the_container_warm(self):
        comfy = FakeComfy(self.scratch / "output", steps=400)  # ~8 s if never stopped
        w = self.worker(comfy)
        self.cancel_when_running(comfy, T1)
        t0 = time.monotonic()
        out = self.batch(w, [T1])
        self.assertLess(time.monotonic() - t0, 4)
        self.assertEqual(out[0]["status"], "canceled")
        self.assertEqual(comfy.cancel_posts, comfy.prompts)  # targeted: this job's ID only
        self.assertEqual((self.retires, self.launches, w.proc.kill.called), ([], [], False))  # reused, not killed
        self.assertNotIn(render_key(T1, "manifest.json"), self.r2.objects)
        stop = [f for e, t, f in self.logs if e == "render_stopped"][0]
        self.assertEqual((stop["why"], stop["how"]), ("canceled", "stopped"))
        self.assertIn("vram_free", stop)  # GPU memory recorded after every stop (checked live at P7)

    def test_one_image_of_a_batch_canceled_the_others_finish_on_the_same_container(self):
        comfy = FakeComfy(self.scratch / "output", steps=60)
        w = self.worker(comfy)
        self.cancel_when_running(comfy, T2, nth=2)  # the second image, while ComfyUI draws it
        out = self.batch(w, [T1, T2, T3])
        self.assertEqual([o["status"] for o in out], ["succeeded", "canceled", "succeeded"])
        self.assertIn(render_key(T1, "manifest.json"), self.r2.objects)   # finished image kept
        self.assertNotIn(render_key(T2, "manifest.json"), self.r2.objects)
        self.assertIn(render_key(T3, "manifest.json"), self.r2.objects)   # later image unaffected
        self.assertEqual(comfy.cancel_posts, [comfy.prompts[1]])
        self.assertEqual((self.retires, w.proc.kill.called), ([], False))

    def test_canceling_a_later_image_before_it_starts_skips_only_that_one(self):
        comfy = FakeComfy(self.scratch / "output", steps=20)
        w = self.worker(comfy)
        self.r2.objects[staged_key(T3, "abort")] = CANCEL_BODY
        out = self.batch(w, [T1, T2, T3])
        self.assertEqual([o["status"] for o in out], ["succeeded", "succeeded", "canceled"])
        self.assertEqual(len(comfy.prompts), 2)

    def test_whole_batch_canceled_mid_render_keeps_the_finished_image(self):
        comfy = FakeComfy(self.scratch / "output", steps=60)
        w = self.worker(comfy)

        def go():
            comfy.wait_running(2)
            for t in (T2, T3):
                self.r2.objects[staged_key(t, "abort")] = CANCEL_BODY
        threading.Thread(target=go, daemon=True).start()
        out = self.batch(w, [T1, T2, T3])
        self.assertEqual([o["status"] for o in out], ["succeeded", "canceled", "canceled"])
        self.assertEqual(len(comfy.prompts), 2)

    # -- races -----------------------------------------------------------------------------------------------
    def test_cancel_that_lands_as_the_image_finishes_keeps_the_image(self):
        """ComfyUI finished between our check and its cancel: the job cancel finds nothing running, ComfyUI
        reports completed, and the image is delivered (never thrown away for a late stop)."""
        comfy = FakeComfy(self.scratch / "output", steps=10)
        w = self.worker(comfy)
        real = render_pool_app.Render._get_user_cls()._stop_render

        def late(self_, task, prompt_id, why):  # the job completes before the cancel reaches ComfyUI
            while True:
                with comfy.lock:
                    if prompt_id in comfy.history:
                        break
                time.sleep(0.005)
            return real(self_, task, prompt_id, why)
        self.cancel_when_running(comfy, T1)
        with patch.object(type(w), "_stop_render", late):
            out = self.batch(w, [T1])
        self.assertEqual(out[0]["status"], "succeeded")
        self.assertIn(render_key(T1, "manifest.json"), self.r2.objects)

    def test_a_system_stop_marker_never_stops_a_started_render(self):
        """Only the user's cancel body stops a render that is drawing; "{}" only ever guards the start."""
        comfy = FakeComfy(self.scratch / "output", steps=30)
        w = self.worker(comfy)

        def go():
            comfy.wait_running()
            self.r2.objects[staged_key(T1, "abort")] = b"{}"
        threading.Thread(target=go, daemon=True).start()
        out = self.batch(w, [T1])
        self.assertEqual(out[0]["status"], "succeeded")
        self.assertEqual(comfy.cancel_posts, [])

    def test_unreadable_marker_check_keeps_rendering(self):
        comfy = FakeComfy(self.scratch / "output", steps=30)
        w = self.worker(comfy)
        real = self.r2.request
        calls = {"n": 0}

        def flaky(method, key, *a, **k):
            if method == "HEAD" and key == staged_key(T1, "abort"):
                calls["n"] += 1
                if calls["n"] > 3:  # after the start checks: storage blips while it renders
                    raise OSError("network down")
            return real(method, key, *a, **k)
        self.r2.request = flaky
        out = self.batch(w, [T1])
        self.assertEqual(out[0]["status"], "succeeded")

    # -- fallback: a model that cannot be interrupted --------------------------------------------------------
    def test_comfy_that_does_not_confirm_the_stop_is_killed_and_the_container_retired(self):
        comfy = FakeComfy(self.scratch / "output", steps=2000, stops=False)  # never checks the flag
        w = self.worker(comfy)
        self.cancel_when_running(comfy, T1)
        with patch.object(render_pool_app, "STOP_CONFIRM_SECONDS", 0.3):
            t0 = time.monotonic()
            out = self.batch(w, [T1])
        self.assertLess(time.monotonic() - t0, 5)  # not the 40 s the job would take
        self.assertEqual(out[0]["status"], "canceled")
        self.assertTrue(w.proc.kill.called)
        self.assertEqual((self.retires, self.launches), (["stop"], []))  # retired once; D3: no image left, no restart
        stop = [f for e, t, f in self.logs if e == "render_stopped"][0]
        self.assertEqual(stop["how"], "killed")

    def test_after_the_fallback_the_rest_of_the_batch_still_renders(self):
        comfy = FakeComfy(self.scratch / "output", steps=200, stops=False)
        w = self.worker(comfy)
        self.cancel_when_running(comfy, T1)
        comfy_steps = []

        def relaunch():  # the fresh ComfyUI: a normal-length job from now on
            self.launches.append("launch")
            comfy.steps = 10
            comfy_steps.append(comfy.steps)
        w._launch_comfy = relaunch
        with patch.object(render_pool_app, "STOP_CONFIRM_SECONDS", 0.3):
            out = self.batch(w, [T1, T2])
        self.assertEqual([o["status"] for o in out], ["canceled", "succeeded"])
        self.assertEqual(self.retires, ["stop"])  # this container takes no new input after the call

    def test_failed_restart_fails_the_rest_as_renderer_stopped_never_rerun(self):
        comfy = FakeComfy(self.scratch / "output", steps=200, stops=False)
        w = self.worker(comfy)
        self.cancel_when_running(comfy, T1)

        def broken():
            raise RuntimeError("ComfyUI exited during start")
        w._launch_comfy = broken
        with patch.object(render_pool_app, "STOP_CONFIRM_SECONDS", 0.3):
            out = self.batch(w, [T1, T2])
        self.assertEqual([o["status"] for o in out], ["canceled", "failed"])
        self.assertEqual(out[1]["error"], "renderer_stopped")
        self.assertEqual(len(comfy.prompts), 1)

    def test_render_limit_uses_the_same_confirmed_stop(self):
        comfy = FakeComfy(self.scratch / "output", steps=400)
        w = self.worker(comfy)
        self.r2.objects[staged_key(T1)] = bundle(T1)
        out = w._render_or_fail(T1, 0.3)  # the pool limit, scaled down (check_limit allows >= 30 s live)
        self.assertEqual((out["status"], out["error"]), ("failed", "timed_out"))
        self.assertEqual(comfy.cancel_posts, comfy.prompts)
        self.assertFalse(w.proc.kill.called)

    def test_interrupt_state_never_leaks_into_the_next_image(self):
        """ComfyUI clears its flag when a job starts; the next render on the reused container completes."""
        comfy = FakeComfy(self.scratch / "output", steps=60)
        w = self.worker(comfy)
        self.cancel_when_running(comfy, T1)
        self.assertEqual(self.batch(w, [T1])[0]["status"], "canceled")
        self.assertEqual(self.batch(w, [T2])[0]["status"], "succeeded")


    def test_cancel_of_a_job_still_pending_inside_comfy_is_confirmed_without_a_kill(self):
        """ComfyUI removes a pending job on cancel and writes no history for it: that is a confirmed stop."""
        comfy = FakeComfy(self.scratch / "output", steps=10)
        w = self.worker(comfy)
        with comfy.work:  # hold ComfyUI's executor busy so our job stays pending
            comfy.jobs.append(("blocker", "r-blocker"))
            comfy.prompts.append("blocker")
            comfy.work.notify()
        comfy.wait_running()
        with comfy.lock:
            comfy.steps = 2000
        pid = None
        import urllib.request
        req = urllib.request.Request(f"http://127.0.0.1:{comfy.port}/prompt", method="POST",
                                     data=json.dumps({"prompt": json.loads(bundle(T1))["graph"]}).encode())
        with urllib.request.urlopen(req) as r:
            pid = json.load(r)["prompt_id"]
        with patch.object(render_pool_app, "STOP_CONFIRM_SECONDS", 3):
            how = w._stop_render(T1, pid, "canceled")
        self.assertEqual(how, "stopped")
        self.assertFalse(w.proc.kill.called)
        comfy.kill()


class RecordCancel(unittest.TestCase):
    """The recorder settles a user cancel as canceled, never failed; a finished image always wins."""

    def record(self, objects, outcome):
        sent = []
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        render_record.record("o", "k", T1, outcome, lambda key: objects.get(key),
                             lambda req: sent.append(req) or {"status": "canceled"}, lambda j, a: None, tmp.name)
        return sent[0]

    def test_cancel_marker_settles_canceled_from_every_reported_outcome(self):
        for reported in ("canceled", "failed", "interrupted", "lost"):
            objects = {staged_key(T1, "abort"): CANCEL_BODY,
                       render_key(T1, "failure.json"): b'{"error":"gpu_unavailable"}'}
            req = self.record(objects, reported)
            self.assertIn("canceled_job", req, reported)
            self.assertNotIn("interrupted_job", req)

    def test_system_stop_marker_is_not_a_cancel(self):
        req = self.record({staged_key(T1, "abort"): b"{}"}, "interrupted")
        self.assertIn("interrupted_job", req)
        self.assertNotIn("canceled_job", req)

    def test_marker_helpers(self):
        self.assertEqual(abort_reason(CANCEL_BODY), "canceled")
        for other in (b"{}", b"", None, b"x", b'{"reason":"other"}'):
            self.assertEqual(abort_reason(other), "stopped")
        self.assertTrue(comfy_interrupted({"status": {"messages": [["execution_interrupted", {}]]}}))
        self.assertFalse(comfy_interrupted({"status": {"messages": [["execution_error", {}]]}}))
        self.assertFalse(comfy_interrupted(None))


class OracleCancel(unittest.TestCase):
    """cancel_render / batch_cancel on the writer; never overwrites a system stop; Modal call only when unused."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.now = 1000.0
        self.q = RenderQueue(lambda: sqlite_transaction(Path(tmp.name) / "q.db"), clock=lambda: self.now)
        self.q.create_schema()
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300)
        self.r2, self.cancels = FakeR2(), []
        for p in (patch("queue_db.render_queue", lambda: self.q),
                  patch.object(history_app, "_r2", lambda: self.r2),
                  patch.object(history_app, "_cancel_call", lambda c: self.cancels.append(c))):
            p.start(); self.addCleanup(p.stop)

    def admit(self, key, group=None, call="fc-1"):
        t = task_for("o", key)
        self.q.admit_direct(task_id=t, job_id="job-" + t, owner="o", action_key=key, pool="fibo-2", input_ref=t,
                            group=group)
        self.q.direct_started(t, call)
        return t

    def test_cancel_writes_the_user_marker_and_cancels_an_unused_single_call(self):
        t = self.admit("k1")
        out = history_app.cancel_render("o", "k1")
        self.assertEqual(out, {"requested": True, "confirmed": False, "reason": "Stop requested"})
        self.assertEqual(self.r2.objects[staged_key(t, "abort")], CANCEL_BODY)
        self.assertEqual(self.cancels, ["fc-1"])  # no GPU had it yet: frees Modal's queue

    def test_a_call_a_gpu_already_holds_is_left_to_the_worker(self):
        t = self.admit("k1")
        self.r2.objects[render_key(t, "accepted.json")] = b"{}"
        history_app.cancel_render("o", "k1")
        self.assertEqual(self.cancels, [])  # per image on the warm container, never a Modal cancel

    def test_one_image_of_a_batch_never_cancels_the_shared_call(self):
        a = self.admit("b0", group="g")
        self.admit("b1", group="g")
        history_app.cancel_render("o", "b0")
        self.assertEqual(self.r2.objects[staged_key(a, "abort")], CANCEL_BODY)
        self.assertEqual(self.cancels, [])  # b1 still needs the call
        history_app.cancel_render("o", "b1")
        self.assertEqual(self.cancels, ["fc-1"])  # now nothing in it can be used

    def test_a_system_stop_is_never_overwritten(self):
        t = self.admit("k1")
        self.r2.objects[staged_key(t, "abort")] = b"{}"
        out = history_app.cancel_render("o", "k1")
        self.assertFalse(out["requested"])
        self.assertEqual(self.r2.objects[staged_key(t, "abort")], b"{}")

    def test_a_finished_render_cannot_be_canceled(self):
        t = self.admit("k1")
        self.q.settle(t, "succeeded")
        self.assertFalse(history_app.cancel_render("o", "k1")["requested"])
        self.assertNotIn(staged_key(t, "abort"), self.r2.objects)

    def test_repeat_cancel_is_idempotent(self):
        self.admit("k1")
        self.assertTrue(history_app.cancel_render("o", "k1")["requested"])
        self.assertTrue(history_app.cancel_render("o", "k1")["requested"])

    def test_cancel_before_the_task_row_exists_still_stops_the_gpu_later(self):
        out = history_app.cancel_render("o", "early")  # the submit function has not claimed it yet
        self.assertTrue(out["requested"])
        self.assertEqual(self.r2.objects[staged_key(task_for("o", "early"), "abort")], CANCEL_BODY)

    def test_system_stops_are_create_only_and_never_hide_a_cancel(self):
        t = self.admit("k1")
        history_app.cancel_render("o", "k1")
        self.assertEqual(history_app._put_abort(self.r2, t), (200,))  # "a marker exists": the stop is safe
        self.assertEqual(self.r2.objects[staged_key(t, "abort")], CANCEL_BODY)  # still the user's cancel
        src = (HERE / "history_app.py").read_text(encoding="utf-8")
        self.assertNotIn('"abort"), b"{}", "application/json", timeout=60)', src.replace(
            'b"{}", "application/json", timeout=60, create_only=True)', ""))

    def test_batch_cancel_one_image_targets_only_that_child(self):
        sent = []
        record = {"route": {"batchCount": 3}}
        raw = history_app.batch_cancel.local
        with patch.object(history_app.state, "read_file", lambda p: [json.dumps(record).encode()]), \
                patch("creative_execution.verified_cancel_route", lambda rec, o, k, h: {"batchCount": 3}), \
                patch.object(history_app.history_action, "remote", lambda req: sent.append(req) or {"requested": True}):
            raw("o", "batch", "h", 1)
            with self.assertRaises(ValueError):
                raw("o", "batch", "h", 3)
            with self.assertRaises(ValueError):
                raw("o", "batch", None, 1)
        from managed_batch import child_key
        self.assertEqual(sent, [{"action": "render_cancel", "owner": "o", "key": child_key("o", "batch", 1)}])

    def test_record_maps_a_canceled_result(self):
        self.assertEqual(history_app._record_outcome({"status": "canceled"}, "canceled"), "canceled")
        self.assertEqual(history_app._record_outcome({"status": "canceled"}, "lost"), "canceled")


class SupabaseCancel(unittest.TestCase):
    """D1 (owner 2026-12-13): the cancel decision is saved in the render queue (Supabase Postgres in production;
    the same RenderQueue code on SQLite here) BEFORE the GPU's R2 marker. Partial failures between Supabase, R2
    and Modal are injected one at a time."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.tmp = tmp
        self.now = 1000.0
        self.q = RenderQueue(lambda: sqlite_transaction(Path(tmp.name) / "q.db"), clock=lambda: self.now)
        self.q.create_schema()
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300, start_limit_seconds=120)
        self.r2, self.cancels, self.spawned, self.sent = FakeR2(), [], [], []
        for p in (patch("queue_db.render_queue", lambda: self.q),
                  patch.object(history_app, "_r2", lambda: self.r2),
                  patch.object(history_app, "_cancel_call", lambda c: self.cancels.append(c))):
            p.start(); self.addCleanup(p.stop)

    def admit(self, key, group=None, call="fc-1"):
        t = task_for("o", key)
        self.q.admit_direct(task_id=t, job_id="job-" + t, owner="o", action_key=key, pool="fibo-2", input_ref=t,
                            group=group)
        self.q.direct_started(t, call)
        return t

    # -- persistence order and partial failures -----------------------------------------------------------
    def test_supabase_down_refuses_the_cancel_and_writes_nothing(self):
        t = self.admit("k1")
        with patch.object(self.q, "request_cancel", side_effect=OSError("database unreachable")):
            with self.assertRaises(OSError):
                history_app.cancel_render("o", "k1")
        self.assertNotIn(staged_key(t, "abort"), self.r2.objects)  # nothing half done
        self.assertEqual(self.cancels, [])

    def test_r2_down_keeps_the_saved_cancel_and_the_reconciler_delivers_it(self):
        t = self.admit("k1")
        self.r2.fail_all = True
        out = history_app.cancel_render("o", "k1")
        self.assertEqual(out, {"requested": True, "confirmed": False, "reason": "Stop requested"})  # saved
        self.assertEqual(self.q.undelivered_cancels(), [t])
        self.assertEqual(self.cancels, [])  # cannot prove no GPU holds it: the Modal call is left alone
        self.r2.fail_all = False
        self.assertEqual(history_app.deliver_cancels(self.r2, self.q), {t: "delivered"})
        self.assertEqual(self.r2.objects[staged_key(t, "abort")], CANCEL_BODY)
        self.assertEqual(self.q.undelivered_cancels(), [])

    def test_modal_cancel_failure_never_undoes_the_saved_cancel(self):
        t = self.admit("k1")
        with patch.object(history_app, "_cancel_call", side_effect=RuntimeError("modal down")):
            out = history_app.cancel_render("o", "k1")
        self.assertTrue(out["requested"])
        self.assertEqual(self.q.canceled_tasks([t]), {t})
        self.assertEqual(self.r2.objects[staged_key(t, "abort")], CANCEL_BODY)  # the GPU still stops

    def test_a_system_stop_first_supersedes_the_cancel(self):
        t = self.admit("k1")
        self.r2.objects[staged_key(t, "abort")] = b"{}"
        self.assertFalse(history_app.cancel_render("o", "k1")["requested"])
        self.assertEqual(self.q.canceled_tasks([t]), set())  # the system stop decides the outcome
        self.assertEqual(self.r2.objects[staged_key(t, "abort")], b"{}")

    def test_settled_task_saves_nothing_and_other_owners_are_refused(self):
        t = self.admit("k1")
        self.q.settle(t, "succeeded")
        self.assertEqual(self.q.request_cancel(t, "o"), "settled")
        self.assertEqual(self.q.canceled_tasks([t]), set())
        t2 = self.admit("k2")
        from render_queue import QueueError
        with self.assertRaises(QueueError):
            self.q.request_cancel(t2, "mallory")
        self.assertEqual(self.q.request_cancel(t2, "o"), "saved")
        self.assertEqual(self.q.request_cancel(t2, "o"), "repeat")

    def test_modal_call_cancelled_from_the_saved_state_not_r2(self):
        a = self.admit("b0", group="g")
        b = self.admit("b1", group="g")
        history_app.cancel_render("o", "b0")
        self.assertEqual(self.cancels, [])
        del self.r2.objects[staged_key(a, "abort")]  # R2 lost the first marker: the saved decision still counts
        history_app.cancel_render("o", "b1")
        self.assertEqual(self.cancels, ["fc-1"])
        self.assertEqual(self.q.canceled_tasks([a, b]), {a, b})

    # -- C10: storage down after the cancel; C11: cancel before the GPU starts -------------------------------
    def test_C10_settle_failed_reports_canceled_from_supabase_while_r2_is_down(self):
        t = self.admit("k1")
        self.q.request_cancel(t, "o")
        sent = []
        with patch.object(history_app, "run_history_child", lambda req, *a: sent.append(req) or {"status": "canceled"}), \
                patch.object(history_app, "_settle_batch_child", lambda *a: None):
            history_app._settle_failed("o", "k1")(t, {"error": "storage_unavailable"})
        self.assertIn("canceled_job", sent[0])
        self.assertNotIn("failure", sent[0])

    def test_C10_stage_run_publish_failure_never_overwrites_the_user_marker(self):
        from render_stage import stage_run
        t = task_for("o", "k1")
        self.r2.objects[staged_key(t, "abort")] = CANCEL_BODY

        def put(key, data, ctype):
            raise OSError("storage down")
        q = type("Q", (), {"has_pool": staticmethod(lambda p: True)})()
        staged = {"entry": {}, "stage": {"graph": {"9": {"inputs": {"filename_prefix": "x"}}}, "inputs": []}}
        with patch("render_stage.bundle", lambda task, stage: (b"{}", [])), patch("time.sleep", lambda s: None):
            with self.assertRaises(OSError):
                stage_run("o", "k1", {}, {"modelId": "fibo-2", "batchCount": 1}, lambda p: staged, q, put,
                          settle_failed=lambda task, note: None,
                          put_abort=lambda task: history_app._put_abort(self.r2, task))
        self.assertEqual(self.r2.objects[staged_key(t, "abort")], CANCEL_BODY)

    def test_recorder_settles_canceled_from_supabase_without_the_r2_marker(self):
        sent = []
        render_record.record("o", "k", T1, "interrupted", lambda key: None,
                             lambda req: sent.append(req) or {"status": "canceled"}, lambda j, a: None,
                             self.tmp.name, canceled=True)
        self.assertIn("canceled_job", sent[0])

    def generate(self, key, count=1):
        from test_fault_injection import FakeCall, Clock
        route = {"contractVersion": 1, "catalogRevision": "r", "appId": "a", "implementationId": "i",
                 "modelId": "fibo-2", "modeId": "m", "workflowId": "w", "variant": "v", "batchCount": count}
        writer = []

        def remote(req):
            writer.append(req["action"])
            if req["action"] == "app_reserve":
                return {"new": True, "status": "reserved"}
            if req["action"] == "render_cancel_reserved":
                return {"status": "canceled"}
            if req["action"] == "render_direct_start":
                raise RuntimeError("stop here: the publish step is not under test")
            if req["action"] == "render_fail":
                return {"status": "failed"}
            raise AssertionError(req["action"])

        class Worker:
            class direct_batch:
                @staticmethod
                def spawn(tasks, limit=None):
                    self.spawned.append(list(tasks))
                    self.markers_at_spawn = {t: self.r2.objects.get(staged_key(t, "abort")) for t in tasks}
                    return type("C", (), {"object_id": "fc-" + key})()
        with patch("creative_routing.resolve", return_value=route), \
                patch.object(history_app.history_action, "remote", remote), \
                patch.object(history_app, "_prestage", lambda *a, **k: None), \
                patch.object(history_app, "_pool_worker", lambda R, p: Worker), \
                patch.object(history_app.modal.Cls, "from_name", lambda *a, **k: object()), \
                patch.object(history_app.modal.FunctionCall, "from_id", return_value=FakeCall([])), \
                patch("time.sleep", lambda s: None), patch("time.monotonic", Clock(1.0)):
            out = history_app._render_direct({"owner": "o", "key": key, "request": {}})
        return out, writer

    def test_C11_cancel_saved_before_the_claim_starts_no_gpu(self):
        t = task_for("o", "early")
        self.assertEqual(history_app.cancel_render("o", "early")["requested"], True)  # no task row yet
        out, writer = self.generate("early")
        self.assertEqual(self.spawned, [])  # no GPU, no cost
        self.assertEqual(writer, ["app_reserve", "render_cancel_reserved"])
        self.assertEqual(out, {"status": "canceled"})
        self.assertEqual(self.q.task_phase(t), "settled")

    def test_C11_one_image_canceled_early_has_its_marker_before_the_gpu_starts(self):
        from managed_batch import child_key
        a, b = task_for("o", child_key("o", "bk", 0)), task_for("o", child_key("o", "bk", 1))
        self.q.request_cancel(b, "o")  # saved while R2 was down: no marker yet
        self.generate("bk", count=2)
        self.assertEqual(self.spawned, [[a, b]])  # image 0 still renders
        self.assertEqual(self.markers_at_spawn, {a: None, b: CANCEL_BODY})


class BatchStatusAndRestart(unittest.TestCase):
    """D2: each image's end is reported on its own; D3: ComfyUI restarts only for an image that renders."""

    def test_D2_delivery_returns_a_canceled_image_while_its_batch_call_still_runs(self):
        from test_fault_injection import FakeCall, FakeQueue
        r2 = FakeR2()
        r2.objects[render_key(T2, "accepted.json")] = b"{}"
        ended = {"version": 1, "task": T2, "pool": "fibo-2", "status": "canceled", "worker": "w"}
        r2.objects[render_key(T2, "ended.json")] = json.dumps(ended).encode()
        call = FakeCall([])  # the batch call never returns during this test
        with patch.object(history_app.modal.FunctionCall, "from_id", return_value=call), \
                patch("time.sleep", lambda s: None):
            out = history_app._deliver(r2, FakeQueue(), T2, "fc-1", 60)
        self.assertEqual(out, (ended, None))
        self.assertLessEqual(call.gets, 1)

    def test_D2_an_end_note_for_another_task_is_ignored(self):
        from test_fault_injection import FakeCall, FakeQueue
        r2 = FakeR2()
        r2.objects[render_key(T2, "accepted.json")] = b"{}"
        r2.objects[render_key(T2, "ended.json")] = json.dumps({"task": T3, "status": "canceled"}).encode()
        with patch.object(history_app.modal.FunctionCall, "from_id",
                          return_value=FakeCall([TimeoutError()] * 3 + [[{"task": T2, "status": "succeeded"}]])), \
                patch("time.sleep", lambda s: None):
            out = history_app._deliver(r2, FakeQueue(), T2, "fc-1", 60)
        self.assertEqual(out[0]["status"], "succeeded")


class WorkerBatchReporting(WorkerCancel):
    def test_D2_canceled_image_is_reported_before_the_next_image_finishes(self):
        comfy = FakeComfy(self.scratch / "output", steps=40)
        w = self.worker(comfy)
        self.cancel_when_running(comfy, T2, nth=2)
        out = self.batch(w, [T1, T2, T3])
        self.assertEqual([o["status"] for o in out], ["succeeded", "canceled", "succeeded"])
        puts = self.r2.puts
        self.assertLess(puts.index(render_key(T2, "ended.json")), puts.index(render_key(T3, "manifest.json")))
        self.assertNotIn(render_key(T1, "ended.json"), self.r2.objects)  # finished images use their manifest

    def test_D3_no_restart_when_the_rest_of_the_batch_is_canceled(self):
        comfy = FakeComfy(self.scratch / "output", steps=2000, stops=False)
        w = self.worker(comfy)

        def go():
            comfy.wait_running()
            for t in (T1, T2):
                self.r2.objects[staged_key(t, "abort")] = CANCEL_BODY
        threading.Thread(target=go, daemon=True).start()
        with patch.object(render_pool_app, "STOP_CONFIRM_SECONDS", 0.3):
            out = self.batch(w, [T1, T2])
        self.assertEqual([o["status"] for o in out], ["canceled", "canceled"])
        self.assertEqual(self.launches, [])  # nothing left to render: no restart
        self.assertTrue(w.proc.kill.called)

    def test_D3_restart_happens_just_before_the_next_rendering_image(self):
        comfy = FakeComfy(self.scratch / "output", steps=200, stops=False)
        w = self.worker(comfy)
        self.cancel_when_running(comfy, T1)
        order = []
        real_kill = w.proc.kill.side_effect

        def kill():
            order.append("kill"); real_kill()

        def relaunch():
            order.append("restart"); comfy.steps = 10
        w.proc.kill.side_effect = kill
        w._launch_comfy = relaunch
        with patch.object(render_pool_app, "STOP_CONFIRM_SECONDS", 0.3):
            out = self.batch(w, [T1, T2])
        self.assertEqual([o["status"] for o in out], ["canceled", "succeeded"])
        self.assertEqual(order, ["kill", "restart"])
        self.assertLess(self.r2.puts.index(render_key(T1, "ended.json")), len(self.r2.puts))
        self.assertTrue(any(e == "comfy_restarted" for e, t, f in self.logs))


class ModuleInterruptHook(unittest.TestCase):
    """Kandinsky investigation: the RenderLab hook makes ComfyUI's own interrupt stop any PyTorch module."""

    def load(self):
        class InterruptProcessingException(BaseException):
            pass
        mm = types.ModuleType("comfy.model_management")
        mm.InterruptProcessingException = InterruptProcessingException
        mm.interrupt_processing = False

        def throw():  # ComfyUI's own semantics (model_management.py at dea870e)
            if mm.interrupt_processing:
                mm.interrupt_processing = False
                raise InterruptProcessingException()
        mm.throw_exception_if_processing_interrupted = throw
        comfy = types.ModuleType("comfy"); comfy.model_management = mm
        hooks, compiling = [], {"v": False}
        torch = types.ModuleType("torch")
        torch.compiler = types.SimpleNamespace(is_compiling=lambda: compiling["v"])
        torch.nn = types.SimpleNamespace(modules=types.SimpleNamespace(module=types.SimpleNamespace(
            register_module_forward_pre_hook=lambda f: hooks.append(f) or "handle")))
        with patch.dict(sys.modules, {"torch": torch, "comfy": comfy, "comfy.model_management": mm}):
            spec = importlib.util.spec_from_file_location("renderlab_module_interrupt", HERE / "comfy_module_interrupt.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        return mod, mm, hooks, compiling

    def test_hook_registered_globally_and_adds_no_nodes(self):
        mod, _, hooks, _ = self.load()
        self.assertEqual(hooks, [mod.stop_if_interrupted])
        self.assertEqual((mod.NODE_CLASS_MAPPINGS, mod.NODE_DISPLAY_NAME_MAPPINGS), ({}, {}))

    def test_flag_stops_a_plain_module_mid_forward_and_is_consumed(self):
        mod, mm, hooks, _ = self.load()
        self.assertIsNone(hooks[0](object(), ()))  # nothing set: no effect
        mm.interrupt_processing = True
        swallowed = False
        try:
            try:
                hooks[0](object(), ())
            except Exception:  # model code's broad handlers must not swallow it
                swallowed = True
        except mm.InterruptProcessingException:
            pass
        self.assertFalse(swallowed)
        self.assertFalse(mm.interrupt_processing)  # consumed, like ComfyUI's own check

    def test_skipped_while_compiling(self):
        _, mm, hooks, compiling = self.load()
        compiling["v"] = True
        mm.interrupt_processing = True
        self.assertIsNone(hooks[0](object(), ()))
        self.assertTrue(mm.interrupt_processing)

    def test_installed_into_comfy_custom_nodes_in_the_render_image(self):
        src = (HERE / "render_pool_app.py").read_text(encoding="utf-8")
        self.assertIn('add_local_file(root / "comfy_module_interrupt.py", f"{COMFY}/custom_nodes/renderlab_module_interrupt.py")',
                      src)

    def test_kandinsky_workflow_compiles_nothing(self):
        """The hook is skipped under torch.compile; our Kandinsky workflow compiles nothing, so it applies."""
        wf = json.loads((HERE.parent / "workflow-registry" / "apps" / "kandinsky-imagesr-upscale" /
                         "workflow.api.json").read_text(encoding="utf-8"))
        nodes = [n for n in (wf.get("prompt", wf) if isinstance(wf, dict) else {}).values()
                 if isinstance(n, dict) and n.get("class_type") == "LoadKandinskyImageSR"]
        self.assertTrue(nodes)
        for n in nodes:
            for k in ("compile_vae_decoder", "compile_vae_encoder", "compile_dit"):
                self.assertFalse(n["inputs"].get(k, False))


class N1Constants(unittest.TestCase):
    def test_call_limit_matches_the_render_app(self):
        from render_queue import GPU_CALL_LIMIT_SECONDS
        self.assertEqual(GPU_CALL_LIMIT_SECONDS, render_pool_app.RENDER_TIMEOUT + 300)
        src = (HERE / "render_pool_app.py").read_text(encoding="utf-8")
        self.assertIn("timeout=RENDER_TIMEOUT + 300", src)
        self.assertGreater(history_app.POOL_WAIT_BACKSTOP_SECONDS, GPU_CALL_LIMIT_SECONDS)


if __name__ == "__main__":
    unittest.main()
