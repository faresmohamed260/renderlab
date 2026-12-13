"""FMEA fault injection, layer A (offline; GPU, Modal, R2 and the writer stubbed). Each test names the FMEA
row it verifies (docs/architecture/RENDER-FMEA.md). Faults are injected into the real waiter, worker,
recorder, queue, writer and job-store code paths, not into copies."""
import json
import time
import os
import re
import tempfile
import threading
import time as _time
import unittest
from pathlib import Path
from unittest.mock import patch

import modal

import history_app

# Modal audit R4: tests never ask the real Modal for pool counts (a live read is free but not offline).
_OFFLINE_STATS = None
_REAL_POOL_STATS = history_app._pool_stats


def setUpModule():
    global _OFFLINE_STATS
    _OFFLINE_STATS = patch.object(history_app, "_pool_stats", lambda pool, Render=None: {"error": "Offline"})
    _OFFLINE_STATS.start()


def tearDownModule():
    _OFFLINE_STATS.stop()
import render_pool_app
from render_queue import RenderQueue, sqlite_transaction, CallPending
from render_record import record, job_id
from render_worker import (render_key, staged_key, FAILURE_CODES, FAILURE_MESSAGES, StorageError, classify,
                           comfy_failure, prompt_node_error, StepError)

TASK = "0123456789abcdef0123456789abcdef"
TASK2 = "fedcba9876543210fedcba9876543210"
HERE = Path(__file__).resolve().parent


class FakeR2:
    """In-memory R2 with the Signer.request shape (status, body, headers), including create-only PUT
    (If-None-Match: *, 412 when the object exists: R2 behaviour verified live 2026-12-12). Faults by flag."""

    def __init__(self):
        self.objects, self.fail_puts, self.fail_all, self.puts = {}, False, False, []
        self.lock = threading.Lock()

    def request(self, method, key, data=None, ctype=None, timeout=None, create_only=False):
        if self.fail_all:
            raise OSError("network down")
        with self.lock:
            if method == "PUT":
                if self.fail_puts:
                    return 503, b"", {}
                if create_only and key in self.objects:
                    return 412, b"", {}
                self.objects[key] = data
                self.puts.append(key)
                return 200, b"", {}
            if method in ("GET", "HEAD"):
                if key in self.objects:
                    return 200, (self.objects[key] if method == "GET" else b""), {}
                return 404, b"", {}
            if method == "DELETE":
                self.objects.pop(key, None)
                return 204, b"", {}
        raise AssertionError(method)

    def list_keys(self, prefix, **_):
        if self.fail_all:
            raise OSError("network down")
        return [(k, "2026-12-12T00:00:00Z") for k in sorted(self.objects) if k.startswith(prefix)]


class FakeQueue:
    def __init__(self, full=False):
        self.stages, self.progress, self.full = [], [], full  # full: bool, or a callable (checks so far) -> bool
        self.full_checks = 0

    def pool_full(self, pool):
        self.full_checks += 1
        return self.full(self.full_checks) if callable(self.full) else self.full

    def set_progress(self, task, step, total):
        self.progress.append(step)

    def set_stage(self, task, stage):
        self.stages.append(stage)


class FakeCall:
    """Scripted Modal FunctionCall.get(timeout=0): each item is a value to return or an exception to raise."""

    def __init__(self, script, on_get=None):
        self.script, self.on_get, self.gets = list(script), on_get, 0

    def get(self, timeout=None):
        self.gets += 1
        if self.on_get:
            self.on_get(self.gets)
        item = self.script.pop(0) if self.script else TimeoutError()
        if isinstance(item, BaseException):
            raise item
        return item


class Clock:
    """Fake monotonic clock: each read advances `step` seconds."""

    def __init__(self, step=1.0):
        self.t, self.step = 0.0, step

    def __call__(self):
        self.t += self.step
        return self.t


def deliver(r2, call, timeout=30, start_limit=None, queue=None, clock=None):
    queue = queue or FakeQueue()
    cancels = []
    with patch.object(history_app.modal.FunctionCall, "from_id", return_value=call), \
            patch("time.sleep", lambda s: None), \
            patch.object(history_app, "_cancel_call", lambda c: cancels.append(c)), \
            patch.object(history_app, "_task_pool", lambda q, t: "fibo-2"), \
            patch("time.monotonic", clock or Clock(0.001)):
        out = history_app._deliver(r2, queue, TASK, "fc-test", timeout, start_limit=start_limit)
    return out, cancels, queue


MANIFEST = {"version": 1, "task": TASK, "status": "succeeded"}


def sqlite_queue(tmp):
    q = RenderQueue(lambda: sqlite_transaction(Path(tmp) / "q.db"), clock=Clock(0.001))
    q.create_schema()
    q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300)
    return q


def admit(q, task, boot, key="k"):
    return q.admit_direct(task_id=task, job_id="job-" + task[:8], owner="alice", action_key=key + task[:4],
                          pool="fibo-2", input_ref=task, owner_boot=boot)


# ---------------------------------------------------------------------------------------------------- waiter
class WaiterFaults(unittest.TestCase):
    def test_F22_modal_unreachable_is_not_a_render_outcome(self):
        """Network/Modal API errors while polling: keep waiting; the image that arrives is delivered."""
        r2 = FakeR2()

        def arrive(n):
            if n == 4:  # the GPU finishes while Modal was unreachable
                r2.objects[render_key(TASK, "manifest.json")] = json.dumps(MANIFEST).encode()
        faults = [modal.exception.ConnectionError("down"), ConnectionResetError("reset"), OSError("net"),
                  TimeoutError()]
        (got, cause), _, _ = deliver(r2, FakeCall(faults, on_get=arrive))
        self.assertEqual((got, cause), (MANIFEST, None))

    def test_F15_F16_F23_call_status_names_the_cause(self):
        """A real Modal result ends the wait with the cause Modal itself reports (SDK 1.7.0, probe 2026-12-12);
        an unknowable one (expired output) carries no cause, never a guessed one."""
        cases = [(modal.exception.FunctionTimeoutError("t"), "timed_out"),
                 (modal.exception.InternalFailure("i"), "gpu_stopped"),
                 (modal.exception.RemoteError("r"), "gpu_stopped"),
                 (modal.exception.FunctionCallError("f"), "internal_error"),
                 (modal.exception.OutputExpiredError(), None),
                 (RuntimeError("user"), "internal_error")]
        for exc, code in cases:
            with self.subTest(exc=type(exc).__name__):
                (got, cause), _, _ = deliver(FakeR2(), FakeCall([exc]))
                self.assertIsNone(got)
                self.assertEqual(cause, code)

    def test_F22_classifier(self):
        for exc in (OSError(), ConnectionRefusedError(), modal.exception.ConnectionError("x"),
                    modal.exception.ServiceError("x")):
            self.assertTrue(history_app._transport_error(exc), exc)
        for exc in (RuntimeError(), modal.exception.RemoteError("x"), modal.exception.FunctionTimeoutError("x"),
                    modal.exception.InternalFailure("x"), ValueError()):
            self.assertFalse(history_app._transport_error(exc), exc)

    def test_F14_lifecycle_stages_are_recorded_in_order(self):
        """accepted.json -> gpu_accepted, started.json -> rendering, then the manifest is delivered."""
        r2 = FakeR2()

        def progress(n):
            if n == 2:
                r2.objects[render_key(TASK, "accepted.json")] = b"{}"
            if n == 4:
                r2.objects[render_key(TASK, "started.json")] = b"{}"
            if n == 6:
                r2.objects[render_key(TASK, "manifest.json")] = json.dumps(MANIFEST).encode()
        (got, _), _, q = deliver(r2, FakeCall([], on_get=progress))
        self.assertEqual(got, MANIFEST)
        self.assertEqual(q.stages, ["gpu_accepted", "rendering"])

    def test_F14_no_gpu_within_start_limit_is_gpu_unavailable(self):
        """No accepted.json by the pool's start limit: abort first, look once more, then stop the call."""
        r2 = FakeR2()
        (got, cause), cancels, q = deliver(r2, FakeCall([]), timeout=1000, start_limit=10, clock=Clock(1.0))
        self.assertEqual((got, cause), (None, "gpu_unavailable"))
        self.assertIn(staged_key(TASK, "abort"), r2.objects)
        self.assertEqual(cancels, ["fc-test"])
        self.assertEqual(q.stages, [])

    def test_F14_gpu_accepting_at_the_last_moment_is_kept(self):
        """The re-check after the abort finds accepted.json: the call is not cancelled (its GPU stops on the
        abort marker by itself, or it already renders)."""
        r2 = FakeR2()
        real = r2.request

        def request(method, key, *a, **k):
            if method == "PUT" and key == staged_key(TASK, "abort"):
                r2.objects[render_key(TASK, "accepted.json")] = b"{}"  # accepted between the checks
            return real(method, key, *a, **k)
        r2.request = request
        (got, cause), cancels, q = deliver(r2, FakeCall([TimeoutError()] * 4 + [{"task": TASK, "status": "not_started"}]),
                                           timeout=1000, start_limit=2, clock=Clock(1.0))
        self.assertEqual(cancels, [])
        self.assertEqual(got, {"task": TASK, "status": "not_started"})
        self.assertEqual(q.stages, ["gpu_accepted"])

    def test_F14_start_limit_off_only_the_backstop_ends_the_wait(self):
        """start_limit None: nothing aborts before the delivery backstop. N1 fix (2026-12-13): at the backstop a
        task NO GPU ever accepted is a failed start (abort first, call stopped, gpu_unavailable), never "lost"
        with its call still pending in Modal (it could have rendered later, unrecorded)."""
        r2 = FakeR2()
        with patch.object(history_app, "_log_start_limit", lambda *a, **k: None):
            (got, cause), cancels, _ = deliver(r2, FakeCall([]), timeout=50, start_limit=None, clock=Clock(1.0))
        self.assertEqual((got, cause, cancels), (None, "gpu_unavailable", ["fc-test"]))
        self.assertEqual(r2.objects[staged_key(TASK, "abort")], b"{}")

    def test_N1_backstop_with_a_gpu_holding_the_task_hands_it_to_the_reconciler(self):
        """N1 fix: at the backstop, a task a GPU accepted is never recorded as lost while it may still render."""
        r2 = FakeR2()
        r2.objects[render_key(TASK, "accepted.json")] = b"{}"
        with self.assertRaises(history_app.DeliveryBackstop):
            deliver(r2, FakeCall([]), timeout=50, start_limit=None, clock=Clock(1.0))
        self.assertNotIn(staged_key(TASK, "abort"), r2.objects)

    def test_F12_storage_down_while_waiting_does_not_end_the_wait(self):
        r2 = FakeR2()
        r2.fail_all = True

        def heal(n):
            if n == 3:
                r2.fail_all = False
                r2.objects[render_key(TASK, "manifest.json")] = json.dumps(MANIFEST).encode()
        (got, cause), _, _ = deliver(r2, FakeCall([], on_get=heal))
        self.assertEqual((got, cause), (MANIFEST, None))


# ---------------------------------------------------------------------------------------------------- worker
class PoolFullStartLimit(unittest.TestCase):
    """New risk N1 on the submit path (_deliver): while every GPU of the pool is busy (our own evidence), the
    start-limit clock does not run; a task that waits in Modal's queue is not failed as a broken start."""

    def test_clock_paused_while_the_pool_is_full_then_the_limit_applies(self):
        r2 = FakeR2()
        q = FakeQueue(full=lambda n: n <= 50)  # full for the first 50 checks, then a GPU frees
        started = []
        with patch.object(history_app, "_start_failed", lambda queue, task: started.append("failed")), \
                patch.object(history_app, "_log_start_limit", lambda *a, **k: None):
            out, cancels, _ = deliver(r2, FakeCall([]), timeout=10_000, start_limit=120, queue=q, clock=Clock(1.0))
        self.assertEqual(out, (None, "gpu_unavailable"))
        self.assertGreater(q.full_checks, 50)
        self.assertEqual((cancels, started), (["fc-test"], ["failed"]))

    def test_full_pool_pauses_the_limit_only_until_the_backstop(self):
        """N1 investigation (2026-12-13): before the fix, a pool that stayed "full" paused the start limit for good,
        and the backstop then recorded the task as lost with its call still queued at Modal. Now nothing fails
        while the pool is full, and the backstop ends it as a failed start (abort, call stopped). Never re-run."""
        r2 = FakeR2()
        started = []
        with patch.object(history_app, "_start_failed", lambda queue, task: started.append(round(clock.t))), \
                patch.object(history_app, "_log_start_limit", lambda *a, **k: None):
            clock = Clock(1.0)
            out, cancels, _ = deliver(r2, FakeCall([]), timeout=600, start_limit=120, queue=FakeQueue(full=True),
                                      clock=clock)
        self.assertEqual((out, cancels), ((None, "gpu_unavailable"), ["fc-test"]))
        self.assertEqual(len(started), 1)
        self.assertGreaterEqual(started[0], 600)  # not at the 120 s start limit: only at the backstop

    def test_unknown_pool_state_keeps_the_clock_running(self):
        r2 = FakeR2()
        q = FakeQueue()
        q.pool_full = lambda pool: (_ for _ in ()).throw(OSError("db down"))
        with patch.object(history_app, "_start_failed", lambda queue, task: None), \
                patch.object(history_app, "_log_start_limit", lambda *a, **k: None):
            out, cancels, _ = deliver(r2, FakeCall([]), timeout=10_000, start_limit=120, queue=q, clock=Clock(1.0))
        self.assertEqual(out, (None, "gpu_unavailable"))


class WorkerFaults(unittest.TestCase):
    def worker(self, r2, name="w-test"):
        cls = render_pool_app.Render._get_user_cls()
        w = cls.__new__(cls)
        w.r2, w.pool, w.worker, w.limit, w.retired = r2, "fibo-2", name, 60, False
        w.comfy_down = False
        w.proc = type("P", (), {"poll": staticmethod(lambda: None)})()  # ComfyUI process alive
        return w

    def healthy(self):  # ComfyUI answers /system_stats
        class Ok:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        return patch.object(render_pool_app, "urlopen", lambda *a, **k: Ok())

    def test_F20_storage_failure_is_reported_as_storage(self):
        r2 = FakeR2()
        w = self.worker(r2)
        with self.healthy(), patch.object(type(w), "_render", side_effect=StorageError("Storage write failed (503)")):
            out = w._render_or_fail(TASK)
        self.assertEqual((out["status"], out["error"]), ("failed", "storage_unavailable"))
        self.assertEqual(json.loads(r2.objects[render_key(TASK, "failure.json")]), {"error": "storage_unavailable"})

    def test_F20_put_failure_raises_storage_error(self):
        r2 = FakeR2()
        r2.fail_puts = True
        with self.assertRaises(StorageError):
            self.worker(r2)._put("k", b"x", "application/json")

    def test_F20_get_network_failure_raises_storage_error(self):
        r2 = FakeR2()
        r2.fail_all = True
        with self.assertRaises(StorageError):
            self.worker(r2)._get("k")

    def test_other_render_exception_is_render_error(self):
        w = self.worker(FakeR2())
        with self.healthy(), patch.object(type(w), "_render", side_effect=KeyError("bad graph")):
            self.assertEqual(w._render_or_fail(TASK)["error"], "render_error")

    def test_comfy_that_stopped_mid_render_is_renderer_stopped_and_retires(self):
        """Owner decision 2: a render exception while ComfyUI is gone is renderer_stopped (not render_error),
        and the container stops taking inputs. The image is never re-run."""
        import sys
        import types
        w = self.worker(FakeR2())
        stops = []
        exp = types.ModuleType("modal.experimental")
        exp.stop_fetching_inputs = lambda: stops.append(1)
        polls = iter([None, 1])  # alive before the render, exited after it failed
        w.proc = type("P", (), {"poll": staticmethod(lambda: next(polls))})()
        refused = render_pool_app.URLError(ConnectionRefusedError())
        answers = iter([None, refused])

        def probe(*a, **k):
            err = next(answers)
            if err:
                raise err
            return self.healthy().new()
        with patch.dict(sys.modules, {"modal.experimental": exp}), patch.object(modal, "experimental", exp, create=True), \
                patch.object(render_pool_app, "urlopen", probe), \
                patch.object(type(w), "_render", side_effect=ConnectionResetError("comfy gone")):
            out = w._render_or_fail(TASK)
        self.assertEqual((out["status"], out["error"]), ("failed", "renderer_stopped"))
        self.assertEqual((stops, w.retired), ([1], True))

    def test_abort_is_the_only_stop_marker(self):
        """Single path: the queue render (and its `stop` marker) is gone; abort stops a waiting GPU."""
        r2 = FakeR2()
        r2.objects[staged_key(TASK, "stop")] = b"{}"  # an old marker means nothing now
        r2.objects[staged_key(TASK)] = b"bundle"
        w = self.worker(r2)
        self.assertTrue(w._published(TASK, time.monotonic()))
        r2.objects[staged_key(TASK, "abort")] = b"{}"
        self.assertFalse(w._published(TASK, time.monotonic()))  # abort wins even over a published request
        src = Path(render_pool_app.__file__).read_text(encoding="utf-8")
        self.assertNotIn('"stop")', src)

    def test_F14_acceptance_marker_written_first(self):
        r2 = FakeR2()
        w = self.worker(r2)
        with patch.object(type(w), "_published", return_value=False):
            out = w._direct_one(TASK, 0, w._accept([TASK]))
        self.assertEqual(json.loads(r2.objects[render_key(TASK, "accepted.json")])["worker"], "w-test")
        self.assertEqual(out["status"], "not_started")

    def test_F14_acceptance_write_failure_is_storage_unavailable(self):
        r2 = FakeR2()
        r2.fail_puts = True
        w = self.worker(r2)
        unaccepted = w._accept([TASK])
        self.assertEqual(unaccepted, [TASK])
        self.assertEqual(w._direct_one(TASK, 0, unaccepted)["status"], "failed")

    def test_F12_storage_down_while_waiting_for_request(self):
        w = self.worker(FakeR2())
        with patch.object(type(w), "_published", side_effect=OSError("down")):
            out = w._direct_one(TASK, 0, [])
        self.assertEqual(out["error"], "storage_unavailable")

    def _render_with_claim(self, r2, w):
        """Run the real _render up to the claim with the bundle, inputs and ComfyUI stubbed."""
        import render_worker
        r2.objects[staged_key(TASK)] = b"bundle"
        w.scratch = Path(tempfile.mkdtemp())

        def no_comfy(*a, **k):
            raise AssertionError("ComfyUI must not be called by the losing worker")
        with patch.object(render_worker, "parse_bundle", return_value=({}, [])), \
                patch.object(render_worker, "isolate_outputs", side_effect=lambda g, t: g), \
                patch.object(render_pool_app, "urlopen", no_comfy), \
                patch.object(render_pool_app, "StepPreviews", side_effect=AssertionError("no previews")):
            return w._render(TASK)

    def test_F16_F21_rerun_after_crash_never_renders_again(self):
        """Another worker already claimed (started.json): the re-run reports gpu_stopped, no ComfyUI call."""
        r2 = FakeR2()
        r2.objects[render_key(TASK, "started.json")] = json.dumps({"worker": "w-first", "started": 1}).encode()
        out = self._render_with_claim(r2, self.worker(r2, "w-second"))
        self.assertEqual((out["status"], out["error"]), ("interrupted", "gpu_stopped"))
        self.assertEqual(json.loads(r2.objects[render_key(TASK, "started.json")])["worker"], "w-first")

    def test_F21_claim_is_atomic_under_a_race(self):
        """16 workers claim one task at once: exactly one wins (create-only PUT; R2 behaviour verified live)."""
        r2 = FakeR2()
        wins, barrier = [], threading.Barrier(16)

        def claim(i):
            w = self.worker(r2, f"w{i}")
            barrier.wait()
            if w._put_new(render_key(TASK, "started.json"), json.dumps({"worker": w.worker}).encode(), "application/json"):
                wins.append(i)
        threads = [threading.Thread(target=claim, args=(i,)) for i in range(16)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(wins), 1)

    def test_F17_comfy_failures_are_named(self):
        oom = {"status": {"status_str": "error", "completed": False, "messages": [
            ["execution_error", {"node_type": "KSampler", "exception_type": "torch.OutOfMemoryError"}]]}}
        node = {"status": {"status_str": "error", "completed": False, "messages": [
            ["execution_error", {"node_type": "VAEDecode", "exception_type": "RuntimeError"}]]}}
        self.assertEqual(comfy_failure(oom), ("gpu_out_of_memory", None))
        self.assertEqual(comfy_failure(node), ("render_error", "VAEDecode"))
        self.assertEqual(comfy_failure(None)[0], "render_error")
        body = json.dumps({"error": {}, "node_errors": {"7": {"class_type": "CLIPTextEncode", "errors": []}}}).encode()
        self.assertEqual(prompt_node_error(body), "CLIPTextEncode")
        self.assertIsNone(prompt_node_error(b"not json"))


# -------------------------------------------------------------------------------------------------- recorder
class RecorderFaults(unittest.TestCase):
    def run_record(self, outcome, r2):
        calls = []

        def child(request):
            calls.append(request)
            return {"id": "r", "job": job_id(TASK), "status": "failed", "outputs": []}
        with tempfile.TemporaryDirectory() as d:
            record("alice", "key-1", TASK, outcome, lambda k: r2.objects.get(k), child, lambda *a: None, d)
        return calls[0]

    def test_F13_never_published_is_not_gpu_stopped(self):
        r2 = FakeR2()
        history_app._note_failure(r2, TASK, "not_published")
        self.assertEqual(self.run_record("interrupted", r2)["failure"], {"error": "not_published"})

    def test_F13_gpu_reason_wins_over_waiter_note(self):
        """Notes are create-only: whoever observed the cause first keeps it (the GPU writes before returning)."""
        r2 = FakeR2()
        r2.objects[render_key(TASK, "failure.json")] = b'{"error":"timed_out"}'
        history_app._note_failure(r2, TASK, "not_published")
        self.assertEqual(self.run_record("interrupted", r2)["failure"], {"error": "timed_out"})

    def test_no_evidence_says_not_confirmed(self):
        """Nobody observed why (note write failed): the user is told it could not be confirmed, not a guess."""
        r2 = FakeR2()
        r2.fail_puts = True
        history_app._note_failure(r2, TASK, "not_published")  # no exception
        self.assertEqual(self.run_record("interrupted", r2)["failure"], {"error": "not_confirmed"})

    def test_F26_orphan_reconciler_cleans_only_settled_tasks(self):
        r2 = FakeR2()
        for t in (TASK, TASK2, "a" * 32):
            r2.objects[render_key(t, "started.json")] = b"{}"
            r2.objects[staged_key(t)] = b"{}"

        class Q:
            def task_phase(self, t):
                return {TASK: "settled", TASK2: "submitted"}.get(t)
        report = history_app.render_orphans(signer=r2, queue=Q())
        self.assertEqual((report["cleaned"], report["active"], report["unowned"]), (1, 1, 1))
        self.assertNotIn(render_key(TASK, "started.json"), r2.objects)
        self.assertIn(render_key(TASK2, "started.json"), r2.objects)  # active: never touched
        self.assertIn(render_key("a" * 32, "started.json"), r2.objects)  # no row: only counted


# ----------------------------------------------------------------------------------------- queue / ownership
class OwnershipFaults(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.q = sqlite_queue(self.tmp.name)

    def submitted(self, task, boot):
        self.assertEqual(admit(self.q, task, boot), "direct")
        self.q.direct_started(task, "fc-" + task[:4])

    def collect(self, boot, poll=None):
        recorded = []
        report = self.q.collect(poll or (lambda c: (_ for _ in ()).throw(CallPending())),
                                lambda row, outcome: recorded.append((row["id"], outcome, row.get("cause"))) or "interrupted",
                                boot=boot, cause=history_app.call_failure)
        return report, recorded

    def test_F5_live_owner_keeps_its_task_restarted_owner_loses_it(self):
        self.submitted(TASK, "boot-old")
        report, _ = self.collect("boot-old")
        self.assertIn(TASK, report["pending"])  # its own waiter still follows it
        report, recorded = self.collect("boot-new", poll=lambda c: {"status": "failed"})
        self.assertEqual([r[0] for r in recorded], [TASK])  # taken over at once, not after 45 minutes

    def test_F24_released_task_is_recorded_on_the_next_pass(self):
        self.submitted(TASK, "boot-a")
        self.assertTrue(self.q.release_direct(TASK))
        _, recorded = self.collect("boot-a", poll=lambda c: {"status": "failed"})
        self.assertEqual([r[0] for r in recorded], [TASK])

    def test_F23_dispatcher_passes_the_call_cause(self):
        self.submitted(TASK, "boot-a")
        self.q.release_direct(TASK)

        def poll(c):
            raise modal.exception.FunctionTimeoutError("t")
        _, recorded = self.collect("boot-a", poll=poll)
        self.assertEqual(recorded, [(TASK, "lost", "timed_out")])

    def test_stage_moves_forward_only(self):
        admit(self.q, TASK, "b")
        self.assertTrue(self.q.set_stage(TASK, "rendering"))
        self.assertFalse(self.q.set_stage(TASK, "gpu_accepted"))
        self.assertTrue(self.q.set_stage(TASK, "recorded"))

    def test_X2_observed_cause_is_kept_on_the_task_row(self):
        admit(self.q, TASK, "b")
        history_app._note_failure(FakeR2(), TASK, "timed_out", self.q)
        with self.q.transaction() as db:
            error = db.execute("SELECT error FROM render_tasks WHERE id=?", (TASK,)).fetchone()["error"]
        self.assertEqual(json.loads(error), {"error": "timed_out", "stage": "rendering"})

    def test_F12_close_unstarted_frees_the_slot(self):
        admit(self.q, TASK, "b")
        self.assertTrue(self.q.close_unstarted(TASK))
        self.assertEqual(self.q.task_phase(TASK), "settled")
        self.assertFalse(self.q.close_unstarted(TASK))  # idempotent


# --------------------------------------------------------------------------------------- writer: render_fail
class FakeActions:
    def __init__(self, count=1, run=None):
        self.rec = {"owner": "alice", "key": "k", "route": {"batchCount": count}}
        self.run, self.failed = run, []

    def record(self, owner, key):
        return self.rec

    def _run(self, owner, key):
        return self.run

    def _batch(self, owner, key):
        return self.run

    def fail_reserved(self, owner, key, note):
        self.failed.append(note)

    def _result(self, record):
        return {"status": "failed" if self.failed else "running"}


class RenderFailFaults(unittest.TestCase):
    def call(self, actions, r2, settled):
        with patch.object(history_app, "_r2", return_value=r2), \
                patch.object(history_app, "_settle_failed",
                             lambda o, k: (lambda task, note: settled.append((task, note)))):
            return history_app._render_fail({"action": "render_fail", "owner": "alice", "key": "k",
                                             "failure": {"error": "prompt_busy"}}, actions)

    def test_F7_F10_reservation_without_run_is_failed_with_its_reason(self):
        actions = FakeActions(run=None)
        out = self.call(actions, FakeR2(), [])
        self.assertEqual(actions.failed, [{"error": "prompt_busy"}])
        self.assertEqual(out["status"], "failed")

    def test_F12_unpublished_run_is_aborted_and_settled(self):
        from render_stage import task_for
        r2, settled = FakeR2(), []
        self.call(FakeActions(run={"id": "r"}), r2, settled)
        task = task_for("alice", "k")
        self.assertIn(staged_key(task, "abort"), r2.objects)
        self.assertEqual(settled, [(task, {"error": "prompt_busy"})])

    def test_published_run_is_never_cut_off(self):
        from render_stage import task_for
        r2, settled = FakeR2(), []
        task = task_for("alice", "k")
        r2.objects[staged_key(task)] = b"{}"
        self.call(FakeActions(run={"id": "r"}), r2, settled)
        self.assertEqual(settled, [])
        self.assertNotIn(staged_key(task, "abort"), r2.objects)

    def test_bad_note_is_rejected(self):
        with self.assertRaises(ValueError):
            history_app._render_fail({"action": "render_fail", "owner": "a", "key": "k",
                                      "failure": {"error": "made_up"}}, FakeActions())


# -------------------------------------------------------------------------------------- writer: boot recovery
class BootRecovery(unittest.TestCase):
    def test_F3_F5_restart_takes_over_tasks_and_fails_lost_reservations(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        q = sqlite_queue(tmp.name)
        r2 = FakeR2()
        unpublished, published = TASK, TASK2
        admit(q, unpublished, "boot-old", key="a")
        admit(q, published, "boot-old", key="b")
        r2.objects[staged_key(published)] = b"{}"
        root = Path(tmp.name) / "history"
        (root / "app-actions").mkdir(parents=True)
        lost, alive = root / "app-actions" / "lost.json", root / "app-actions" / "alive.json"
        for p, k in ((lost, "lost"), (alive, "alive")):
            p.write_text(json.dumps({"owner": "alice", "key": k, "route": {"batchCount": 1}}))
        old = history_app.BOOT_AT - 60
        os.utime(lost, (old, old))
        failed = []

        class Actions:
            def __init__(self, *a, **k):
                pass

            def _run(self, owner, key):
                return {"id": "r"} if key == "alive" else None

            def fail_reserved(self, owner, key, note):
                failed.append((key, note))

        class Writer:
            def exclusive(self):
                import contextlib
                return contextlib.nullcontext()
        dispatched = []
        with patch("creative_execution.AppActions", Actions), patch.object(history_app, "_writer", Writer()):
            report = history_app.reconcile_boot(queue=q, root=root, signer=r2, reconcile=lambda: dispatched.append(1))
        self.assertEqual(q.task_phase(unpublished), "settled")  # never published: closed, GPU wait aborted
        self.assertIn(staged_key(unpublished, "abort"), r2.objects)
        self.assertEqual(q.orphaned_direct("boot-new"), [])  # published one released to the reconciler
        self.assertEqual(failed, [("lost", {"error": "server_restarted"})])  # alive.json is newer than boot
        self.assertEqual((report["closed"], report["released"], report["reservations_failed"]), (1, 1, 1))
        self.assertEqual(dispatched, [1])


# --------------------------------------------------------------------- submit path: reserve + GPU start (F7/F8)
class Stop(BaseException):
    """Ends _render_direct at the writer's render_direct_start, after the claim step has fully run."""


class DirectStartFaults(unittest.TestCase):
    """The real _render_direct up to render_direct_start, with the writer, Modal, R2 and prompt stubbed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.q = sqlite_queue(self.tmp.name)
        self.r2, self.writer, self.cancels = FakeR2(), [], []

    def run_direct(self, reserve=None, spawn=None, started=True, count=1, start=None):
        from render_stage import task_for
        route = {"contractVersion": 1, "catalogRevision": "r", "appId": "a", "implementationId": "i",
                 "modelId": "fibo-2", "modeId": "m", "workflowId": "w", "variant": "v", "batchCount": count}

        def remote(req):
            self.writer.append(req["action"])
            if req["action"] == "app_reserve":
                return reserve(req) if reserve else {"new": True, "status": "reserved"}
            if req["action"] == "app_get":
                if getattr(self, "get_fails", False):
                    raise RuntimeError("writer still down")
                return self.view
            if req["action"] == "render_fail":
                return {"status": "failed", "failure": req["failure"]}
            if req["action"] == "render_direct_start" and start:
                return start(req)
            raise Stop()

        class Worker:
            class direct_batch:
                @staticmethod
                def spawn(tasks, limit=None):
                    assert limit == 60, limit  # R2: the pool's render limit travels with the call
                    if spawn:
                        return spawn(tasks)
                    return type("C", (), {"object_id": "fc-half"})()
        q = self.q
        if not started:
            q.direct_started = lambda task, call: False
        self.view = None
        with patch("queue_db.render_queue", return_value=q), \
                patch("creative_routing.resolve", return_value=route), \
                patch.object(history_app.history_action, "remote", remote), \
                patch.object(history_app, "_r2", return_value=self.r2), \
                patch.object(history_app, "_prestage", lambda *a, **k: None), \
                patch.object(history_app, "_pool_worker", lambda R, p: Worker), \
                patch.object(history_app.modal.Cls, "from_name", lambda *a, **k: object()), \
                patch.object(history_app, "_cancel_call", lambda c: self.cancels.append(c)):
            try:
                out = history_app._render_direct({"owner": "alice", "key": "k", "request": {}})
            except Stop:
                out = "stopped-at-start"
        if count > 1:
            from managed_batch import child_key
            return out, [task_for("alice", child_key("alice", "k", i)) for i in range(count)]
        return out, task_for("alice", "k")

    def test_F11b_batch_ended_before_publishing_stops_the_gpu_wait_and_closes_every_task(self):
        """GPU G1 2026-12-12: the batch's preparation failed inside render_direct_start; its children were
        never published. Before the fix the GPU idled 300 s and the recorder retried run-less tasks forever."""
        def start(req):
            raise RuntimeError("Batch ended before its renders were published")
        out, tasks = self.run_direct(count=4, start=start)
        self.assertEqual(out["status"], "failed")
        self.assertEqual(out["failure"]["stage"], "saving")
        self.assertEqual(self.writer, ["app_reserve", "render_direct_start", "render_fail"])
        from render_worker import staged_key
        for task in tasks:
            self.assertIn(staged_key(task, "abort"), self.r2.objects)  # the waiting GPU stops now, not at 300 s
            self.assertNotIn(staged_key(task), self.r2.objects)  # nothing was ever published
            self.assertEqual(self.q.task_phase(task), "settled")  # slot freed, nothing left for the recorder
        self.assertEqual(self.cancels, ["fc-half"] * 4)

    def test_F7_reserve_raises_before_saving_raises_and_starts_nothing(self):
        def reserve(req):
            raise RuntimeError("writer bug")
        with self.assertRaises(RuntimeError):  # single path: no other path; the job fails with this error
            self.run_direct(reserve=reserve)  # app_get answers None: nothing was saved
        self.assertEqual(self.writer, ["app_reserve", "app_get"])
        self.assertEqual(self.q.busy(), False)  # no GPU claimed, nothing started

    def test_F7_reserve_raises_after_saving_fails_now_with_the_reason(self):
        def reserve(req):
            self.view = {"status": "reserved"}  # the record was committed, then the call raised
            raise RuntimeError("after commit")
        out, task = self.run_direct(reserve=reserve)
        self.assertEqual(out["status"], "failed")  # at once, not after the job's backstop
        self.assertEqual(out["failure"], {"error": "internal_error", "stage": "saving"})
        self.assertEqual(self.writer, ["app_reserve", "app_get", "render_fail"])  # never app_run
        self.assertIsNone(self.q.task_phase(task))

    def test_F7_reserve_and_state_both_unknown_raises_never_blind(self):
        def reserve(req):
            raise RuntimeError("writer down")
        self.get_fails = True
        with self.assertRaises(RuntimeError):  # the job's own check decides; nothing failed blind
            self.run_direct(reserve=reserve)
        self.assertEqual(self.writer, ["app_reserve", "app_get"])
        self.assertFalse(self.q.busy())

    def test_F8_spawn_fails_job_fails_gpu_unavailable_never_handed_on_or_retried(self):
        """Single path: a GPU call that cannot be made fails the job with gpu_unavailable (stage starting). No
        waiting list takes it over, and the spawn is never tried again."""
        spawns = []

        def spawn(tasks):
            spawns.append(tasks)
            raise modal.exception.ConnectionError("modal api down")
        out, task = self.run_direct(spawn=spawn)
        self.assertEqual(out["status"], "failed")
        self.assertEqual(out["failure"], {"error": "gpu_unavailable"})  # a named cause needs no stage
        self.assertEqual(len(spawns), 1)
        self.assertEqual(self.writer, ["app_reserve", "render_fail"])  # never render_direct_start
        self.assertEqual(self.q.task_phase(task), "settled")
        self.assertIn(staged_key(task, "abort"), self.r2.objects)  # a call that reached Modal stops at once
        self.assertNotIn(staged_key(task), self.r2.objects)  # nothing published: nothing can render it

    def test_F8_call_made_but_claim_lost_call_is_cancelled(self):
        out, task = self.run_direct(started=False)
        self.assertEqual(self.cancels, ["fc-half"])  # the half-made GPU call is stopped (container terminated)
        self.assertEqual(out["status"], "failed")
        self.assertEqual(self.q.task_phase(task), "settled")

    def test_more_renders_than_gpus_are_all_submitted_modal_queues_them(self):
        """Owner decisions 3-5: no cross-pool budget, pool cap or fair order here. With max_gpus=4, a fifth
        render is still submitted at once (Modal holds it until a container frees)."""
        for i in range(4):
            admit(self.q, ("%032x" % (i + 1)), history_app.BOOT, key="busy%d" % i)
        out, task = self.run_direct()
        self.assertEqual(out, "stopped-at-start")  # reached the writer's render_direct_start
        self.assertEqual(self.q.task_phase(task), "submitted")


# ------------------------------------------------- claim held by a crashed worker: never a permanently stuck job
class ClaimCrashFaults(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.q = sqlite_queue(self.tmp.name)
        self.r2 = FakeR2()
        self.r2.objects[render_key(TASK, "started.json")] = b'{"worker":"dead"}'  # claim taken, then crashed

    def test_waiter_alive_modal_reports_container_lost(self):
        out, cancels, _ = deliver(self.r2, FakeCall([modal.exception.RemoteError("terminated")]))
        self.assertEqual(out[1], "gpu_stopped")

    def test_waiter_and_writer_dead_dispatcher_settles_it(self):
        admit(self.q, TASK, "boot-old")
        self.q.direct_started(TASK, "fc-dead")
        recorded = []

        def poll(call):
            raise modal.exception.RemoteError("container terminated")
        report = self.q.collect(poll, lambda row, o: recorded.append((row["id"], o, row.get("cause"))) or "interrupted",
                                boot="boot-new", cause=history_app.call_failure)
        self.assertEqual(recorded, [(TASK, "lost", "gpu_stopped")])
        self.assertEqual(self.q.task_phase(TASK), "settled")

    def test_modal_rerun_returns_and_ends_the_wait(self):
        """The re-run loses the claim and returns at once (worker test F16/F21), so the call ends: the waiter
        gets that result and moves on; nothing keeps the task open."""
        reply = {"task": TASK, "status": "interrupted", "error": "gpu_stopped"}
        out, _, _ = deliver(self.r2, FakeCall([reply]))
        self.assertEqual(out, (reply, None))

    def test_call_pending_forever_is_bounded_by_the_function_timeout(self):
        admit(self.q, TASK, "boot-old")
        self.q.direct_started(TASK, "fc-hung")
        passes = [CallPending(), CallPending(), modal.exception.FunctionTimeoutError("t")]

        def poll(call):
            raise passes.pop(0)
        rec = lambda row, o: "interrupted"
        for _ in range(2):
            self.assertEqual(self.q.collect(poll, rec, boot="boot-new", cause=history_app.call_failure)["pending"], [TASK])
        self.q.collect(poll, rec, boot="boot-new", cause=history_app.call_failure)
        self.assertEqual(self.q.task_phase(TASK), "settled")


# --------------------------------------------------------- partial writes at each recording transition
class TransitionFaults(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.q = sqlite_queue(self.tmp.name)
        admit(self.q, TASK, "boot-old")
        self.q.direct_started(TASK, "fc-1")
        self.q.release_direct(TASK)

    def test_crash_after_rendered_before_record_is_recorded_without_polling(self):
        self.assertTrue(self.q.mark_rendered(TASK, json.dumps(MANIFEST)))
        polls, recorded = [], []
        self.q.collect(lambda c: polls.append(c), lambda row, o: recorded.append(o) or "succeeded")
        self.assertEqual((polls, recorded, self.q.task_phase(TASK)), ([], ["succeeded"], "settled"))

    def test_record_fails_midway_task_stays_and_is_recorded_once_later(self):
        attempts = []

        def record_fn(row, outcome):
            attempts.append(outcome)
            if len(attempts) == 1:
                raise RuntimeError("history written, reply lost")  # partial write: ack may exist
            return "succeeded"
        poll = lambda c: {"status": "succeeded"}
        r1 = self.q.collect(poll, record_fn)
        self.assertEqual((r1["deferred"], self.q.task_phase(TASK)), ([TASK], "rendered"))  # kept, not lost
        self.q.collect(poll, record_fn)
        self.assertEqual(len(attempts), 1)  # bounded backoff: not asked again at once
        with self.q.transaction() as db:  # the backoff (30 s) has passed
            db.execute("UPDATE render_tasks SET record_after=0 WHERE id=?", (TASK,))
        self.q.collect(poll, record_fn)
        self.assertEqual(self.q.task_phase(TASK), "settled")
        self.q.collect(poll, record_fn)
        self.assertEqual(len(attempts), 2)  # settled: never recorded again

    def test_settle_after_record_is_idempotent(self):
        self.assertTrue(self.q.settle(TASK, "failed"))
        self.assertFalse(self.q.settle(TASK, "succeeded"))  # a late duplicate cannot change the outcome


# --------------------------------------------------------------- cleanup never deletes live work (F26)
class CleanupSafety(unittest.TestCase):
    def objects(self, r2, tasks):
        for t in tasks:
            for name in ("started.json", "accepted.json", "manifest.json", "outputs/0.png"):
                r2.objects[render_key(t, name)] = b"{}"
            r2.objects[staged_key(t)] = b"{}"
        r2.objects["v1/history/archive/keep.png"] = b"x"  # a final output elsewhere in the bucket

    def test_every_live_phase_is_kept_only_settled_is_cleaned(self):
        phases = {"dispatching": "2" * 32, "submitted": "3" * 32, "rendered": "4" * 32, "settled": "6" * 32}
        r2 = FakeR2()
        self.objects(r2, phases.values())
        by_task = {t: p for p, t in phases.items()}

        class Q:
            def task_phase(self, t):
                return by_task.get(t)
        with patch("render_record.cleanup", wraps=__import__("render_record").cleanup):
            report = history_app.render_orphans(signer=r2, queue=Q())
        self.assertEqual((report["cleaned"], report["active"]), (1, 3))
        for phase, t in phases.items():
            left = [k for k in r2.objects if t in k]
            if phase == "settled":
                self.assertEqual(left, [], phase)
            else:
                self.assertEqual(len(left), 5, phase)  # every object of a live task stays
        self.assertIn("v1/history/archive/keep.png", r2.objects)  # outside the render prefixes: never touched

    def test_database_down_deletes_nothing(self):
        r2 = FakeR2()
        self.objects(r2, [TASK])
        before = dict(r2.objects)

        class Q:
            def task_phase(self, t):
                raise RuntimeError("database down")
        with self.assertRaises(RuntimeError):
            history_app.render_orphans(signer=r2, queue=Q())
        self.assertEqual(r2.objects, before)

    def test_listing_fails_deletes_nothing(self):
        r2 = FakeR2()
        self.objects(r2, [TASK])
        r2.fail_all = True
        with self.assertRaises(OSError):
            history_app.render_orphans(signer=r2, queue=type("Q", (), {"task_phase": lambda s, t: "settled"})())
        r2.fail_all = False
        self.assertIn(render_key(TASK, "started.json"), r2.objects)

    def test_boot_recovery_never_touches_tasks_of_the_live_process(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        q = sqlite_queue(tmp.name)
        admit(q, TASK, history_app.BOOT)  # owned by this (live) writer process
        root = Path(tmp.name) / "h"
        (root / "app-actions").mkdir(parents=True)

        class Writer:
            def exclusive(self):
                import contextlib
                return contextlib.nullcontext()
        with patch.object(history_app, "_writer", Writer()):
            report = history_app.reconcile_boot(queue=q, root=root, signer=FakeR2(), reconcile=lambda: None)
        self.assertEqual(q.task_phase(TASK), "dispatching")
        self.assertEqual((report["closed"], report["released"]), (0, 0))


class JournalFaults(unittest.TestCase):
    def test_F28_journal_write_fails_reply_still_delivered_never_pending_forever(self):
        import oracle_host as oh
        runs = []

        def work():
            runs.append(1)
            return {"status": "succeeded"}
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with patch.object(oh, "CALLS", Path(tmp.name)),                 patch.object(oh.CallStore, "finish", side_effect=OSError(28, "No space left on device")):
            call = oh.LocalFunction(work, "work").spawn()
            self.assertEqual(call.get(timeout=5), {"status": "succeeded"})
            _time.sleep(0.05)
            self.assertEqual(oh.CallStore.result(call.object_id), {"status": "succeeded"})  # not "pending"
        self.assertEqual(runs, [1])  # never re-run


class CorrelationFaults(unittest.TestCase):
    def test_X1_every_render_log_line_carries_the_task_id(self):
        """Deferred/skip events in the render paths are JSON with the task ID the queue, R2 and GPU use."""
        import io, contextlib
        from render_stage import task_for
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            history_app._log("prestage_skipped", RuntimeError("x"), "alice", "k")
        event = json.loads(out.getvalue())
        self.assertEqual((event["event"], event["task"], event["error"]),
                         ("prestage_skipped", task_for("alice", "k"), "RuntimeError"))
        source = (HERE / "history_app.py").read_text(encoding="utf-8")
        render_part = source[source.index("def _stage_run("):source.index("def render_reconcile(")]
        self.assertNotIn('print("', render_part)  # no free-text lines left in the render lifecycle


# ---------------------------------------------------------------------------------------- job store / API
class JobStoreFaults(unittest.TestCase):
    def test_F4_unreachable_vs_unknown(self):
        from async_jobs import unreachable, transport_failure, Pending
        import httpx
        self.assertTrue(unreachable(FileNotFoundError()))
        self.assertTrue(unreachable(ConnectionRefusedError()))
        self.assertTrue(unreachable(httpx.ConnectError("x")))
        self.assertFalse(unreachable(httpx.ReadTimeout("x")))  # may have been delivered: unknown
        self.assertTrue(transport_failure(httpx.ReadTimeout("x")))
        self.assertFalse(transport_failure(Pending()))
        self.assertFalse(transport_failure(ValueError()))

    def test_F2_database_outage_is_named(self):
        import psycopg
        from auth_api import unavailable
        r = unavailable(psycopg.OperationalError("down"), "generic")
        self.assertEqual((r.status_code, json.loads(r.body)["code"]), (503, "database_unavailable"))
        self.assertNotIn("code", json.loads(unavailable(RuntimeError("x"), "generic").body))

    def test_internal_error_names_the_step_never_details(self):
        from async_jobs import public_error, failure_of
        stored = failure_of({"result": {"error": {"code": "internal_error", "stage": "prompt", "message": "secret"}}})
        self.assertEqual(json.loads(stored), {"code": "internal_error", "stage": "prompt"})
        self.assertEqual(public_error(stored)["message"], "Something went wrong on our side while writing the prompt. Try again.")

    def test_classify(self):
        import psycopg
        self.assertEqual(classify(StorageError("x"), "saving")["error"], "storage_unavailable")
        self.assertEqual(classify(psycopg.OperationalError("x"), "saving")["error"], "database_unavailable")
        self.assertEqual(classify(StepError("prompt_busy"), "prompt")["error"], "prompt_busy")
        self.assertEqual(classify(KeyError("x"), "prompt"), {"error": "internal_error", "stage": "prompt"})


# --------------------------------------------------------------------------------------------- prompt codes
class PromptFaults(unittest.TestCase):
    def test_F10_prompt_causes_map_to_codes(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "fibo_prep", HERE.parent / "workflow-registry/models/fibo-2/preparation.py")
        prep = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prep)
        d = lambda **c: {"error": "x", "diagnostic": [c]}  # noqa: E731
        self.assertEqual(prep.prompt_code(d(type="RateLimitError", status=429)), "prompt_busy")
        self.assertEqual(prep.prompt_code(d(type="APIError", status=503)), "prompt_unavailable")
        self.assertEqual(prep.prompt_code(d(type="PermissionDeniedError", status=403)), "prompt_setup")
        self.assertEqual(prep.prompt_code(d(type="ContentFilteredError")), "prompt_rejected")
        self.assertEqual(prep.prompt_code({"error": "x"}), "prompt_failed")
        for code in ("prompt_busy", "prompt_unavailable", "prompt_setup", "prompt_rejected", "prompt_failed",
                     "prompt_timeout"):
            self.assertIn(code, FAILURE_CODES)

    def test_F9_child_failure_keeps_only_a_valid_code(self):
        from history_child import ChildError
        self.assertEqual(ChildError("prompt_busy").code, "prompt_busy")
        self.assertIsNone(ChildError("rm -rf /").code)
        self.assertIsNone(ChildError(None).code)
        self.assertEqual(classify(ChildError("prompt_busy"), "prompt")["error"], "prompt_busy")


# ------------------------------------------------------------------------------------------------- host / X3
class HostFaults(unittest.TestCase):
    def test_X3_low_disk_alert(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("alerts", HERE.parent / "deploy/oracle/alerts.py")
        alerts = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(alerts)

        class St:
            def __init__(self, free):
                self.f_bavail, self.f_frsize = free, 1
        self.assertEqual(alerts.disk_problems(("/",), statvfs=lambda p: St(10 * 2**30), need=12 * 2**30).keys(),
                         {"disk:/"})
        self.assertEqual(alerts.disk_problems(("/",), statvfs=lambda p: St(40 * 2**30), need=12 * 2**30), {})


class MessageParity(unittest.TestCase):
    def test_every_code_has_the_same_message_everywhere(self):
        from async_jobs import FAILURES
        ts = (HERE.parent / "workflow-registry/server/failures.ts").read_text(encoding="utf-8")
        ts_map = dict(re.findall(r'^\s+(\w+): "([^"]+)",$', ts, re.M))
        for code in FAILURE_CODES:
            self.assertIn(code, ts_map, code)
            self.assertEqual(FAILURES[code], ts_map[code].replace('\\"', '"'), code)
        self.assertIs(FAILURES, FAILURE_MESSAGES)


if __name__ == "__main__":
    unittest.main()


class RequestCheckFaults(unittest.TestCase):
    """FMEA F0 (GPU G1 2026-12-12): the writer's own check, on the real checked-in apps and registry."""
    import creative_apps as _ca
    ROOT, REG = _ca.APP_ROOT, _ca.REGISTRY
    OK = {"appId": "create-image", "values": {"instruction": "a red ceramic cube on a wooden table", "seed": 1,
                                              "steps": 4, "width": 1024, "height": 1024}, "files": {}}

    def check(self, request):
        return history_app._check_request(request, "o", "k", app_root=self.ROOT, registry=self.REG)

    def test_valid_request_passes(self):
        self.assertIsNone(self.check(self.OK))

    def test_each_g1_invalid_request_is_a_definite_rejection(self):
        from render_worker import RequestRejected, rejection_detail
        for values, text in (({"width": 1536, "height": 1536}, "Width × height must not exceed 1,572,864 pixels."),
                             ({"steps": 9}, "Steps: out of range")):
            with self.assertRaises(RequestRejected) as ctx:
                self.check({**self.OK, "values": {**self.OK["values"], **values}})
            self.assertEqual(rejection_detail(ctx.exception), text)
        with self.assertRaises(RequestRejected):
            self.check({**self.OK, "appId": "no-such-app"})

    def test_broken_catalog_is_a_server_error_not_the_users_fault(self):
        from render_worker import RequestRejected
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(Exception) as ctx:
                history_app._check_request(self.OK, app_root=Path(tmp) / "missing", registry=self.REG)
            self.assertNotIsInstance(ctx.exception, RequestRejected)

    def test_render_wait_rejects_before_reserving_anything(self):
        from render_worker import RequestRejected
        bad = {**self.OK, "values": {**self.OK["values"], "steps": 9}}
        real = history_app._check_request
        with patch.object(history_app, "_check_request",
                          side_effect=lambda r, o, k: real(r, o, k, app_root=self.ROOT, registry=self.REG)), \
                patch.object(history_app, "_render_direct", side_effect=AssertionError("reached")) as direct, \
                patch.object(history_app, "_prestage", side_effect=AssertionError("reached")):
            with self.assertRaises(RequestRejected):
                history_app.render_wait.local({"action": "app_run", "owner": "o", "key": "k", "request": bad})
        direct.assert_not_called()

    def test_rejection_keeps_its_type_across_the_writer_socket(self):
        from oracle_host import error_reply, raise_reply
        from render_worker import RequestRejected
        with self.assertRaises(RequestRejected):
            raise_reply(error_reply(RequestRejected("Steps: out of range")))


class CatalogCacheFaults(unittest.TestCase):
    """F0 latency: the validated catalog is reused only while no checked-in file changes."""

    def setUp(self):
        import shutil
        import creative_apps
        self.ca = creative_apps
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.apps = Path(self.tmp.name) / "apps"
        shutil.copytree(creative_apps.APP_ROOT, self.apps, ignore=shutil.ignore_patterns("tests", "__pycache__"))

    def test_cached_until_a_file_changes(self):
        first = self.ca.catalog(self.apps, self.ca.REGISTRY)
        with patch.object(self.ca, "_build_catalog", side_effect=AssertionError("rebuilt")):
            self.assertEqual(self.ca.catalog(self.apps, self.ca.REGISTRY), first)
        manifest = self.apps / "create-image" / "app.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["description"] = data["description"] + " Changed."
        os.replace(manifest, manifest.with_suffix(".old"))  # a deploy writes a new file
        manifest.write_text(json.dumps(data), encoding="utf-8")
        second = self.ca.catalog(self.apps, self.ca.REGISTRY)
        self.assertNotEqual(second["catalogRevision"], first["catalogRevision"])

    def test_callers_get_independent_copies(self):
        a = self.ca.catalog(self.apps, self.ca.REGISTRY)
        a["apps"].clear()
        self.assertTrue(self.ca.catalog(self.apps, self.ca.REGISTRY)["apps"])

    def test_node_packages_are_not_walked(self):
        self.assertIn("node_modules", self.ca.SKIP_DIRS)


class GpuWatchFaults(unittest.TestCase):
    """FMEA X6 (G4/G5 2026-12-12): containers nothing waits for are found and stopped gracefully; a container
    that may serve a render is never touched."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.q = RenderQueue(lambda: sqlite_transaction(Path(self.tmp.name) / "q.db"), clock=lambda: self.now)
        self.now = 10_000.0
        self.q.create_schema()
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300,
                        start_limit_seconds=120)
        self.containers, self.stopped = [], []
        self.file = Path(self.tmp.name) / "watch.json"
        history_app._WATCH.update(first={}, primed=False, suspect=set())
        self.addCleanup(history_app._WATCH.update, first={}, primed=False, suspect=set())

    def watch2(self):
        """Two passes one period apart: a container is stopped only when unexplained on both."""
        self.watch()
        self.now += 60
        return self.watch()

    def watch(self, **kw):
        return history_app.render_gpu_watch(queue=self.q, list_containers=lambda: list(self.containers),
                                            stop=self.stopped.append, clock=lambda: self.now,
                                            report_file=self.file, **kw)

    def test_a_stop_stays_in_the_report_until_the_alert_job_can_read_it(self):
        """Lost signal (live 2026-12-12): the 14:23 stop was overwritten by the next 60 s report before the
        2-minute alert check read it, so no email. Stops now stay in the file for 24 h."""
        self.containers = ["ta-late"]
        r = self.watch2()                            # unexplained on two passes: stopped
        self.assertEqual([s["container"] for s in r["stopped"]], ["ta-late"])
        self.containers = []
        for _ in range(3):                           # three more passes, nothing new
            self.now += 60; self.watch()
        kept = json.loads(self.file.read_text())["stopped"]
        self.assertEqual([(s["container"], s["reason"]) for s in kept], [("ta-late", r["stopped"][0]["reason"])])
        self.now += 86400; self.watch()              # after 24 h it is dropped
        self.assertEqual(json.loads(self.file.read_text())["stopped"], [])

    def test_no_warm_notes_exist_any_more(self):
        """Single path: every GPU call is made after its task row is committed, so the watchdog needs no warm-up
        notes (the fallback path that warmed a GPU before its row is gone)."""
        for name in ("_note_warm", "_note_warm_calls", "_warm_holds", "_publish_gate", "_warm_gpus", "WARM_FILE"):
            self.assertFalse(hasattr(history_app, name), name)
        import inspect
        self.assertNotIn("warm_file", inspect.signature(history_app.render_gpu_watch).parameters)

    def admit(self, task="a" * 32):
        self.q.admit_direct(task_id=task, job_id="job-" + task[:6], owner="o", action_key="k" + task[:6], pool="fibo-2",
                            input_ref=task, owner_boot="b")
        return task

    def test_open_render_protects_every_container(self):
        self.admit(); self.containers = ["ta-1", "ta-2"]
        self.watch(); self.now += 10_000
        r = self.watch()
        self.assertEqual((r["open"], self.stopped), (1, []))

    def test_idle_container_within_keep_warm_is_kept_then_stopped_after(self):
        t = self.admit(); self.q.close_unstarted(t)  # settled at now
        self.containers = ["ta-warm"]
        self.watch()
        self.now += 300 + 120 + 60 - 61
        self.watch2(); self.assertEqual(self.stopped, [])  # second pass exactly at the edge: kept
        self.now += 2
        self.watch(); self.assertEqual(self.stopped, [])   # first unexplained pass: only a suspect
        self.now += 60
        r = self.watch()
        self.assertEqual(self.stopped, ["ta-warm"])
        self.assertEqual(r["stopped"], [{"container": "ta-warm", "reason": "past_idle_window"}])
        self.assertEqual(json.loads(self.file.read_text())["stopped"][0]["container"], "ta-warm")

    def test_container_started_long_after_the_last_render_is_stopped(self):
        t = self.admit(); self.q.close_unstarted(t)
        self.watch()  # primed with no containers
        self.now += 120 + 60 + 1
        self.containers = ["ta-late"]  # G5: started after the cancel, nothing waits for it
        r = self.watch2()
        self.assertEqual(r["stopped"], [{"container": "ta-late", "reason": "started_after_last_render"}])

    def test_container_seen_within_the_start_bound_is_kept(self):
        t = self.admit(); self.q.close_unstarted(t)
        self.watch()
        self.now += 100
        self.containers = ["ta-fresh"]
        self.watch(); self.assertEqual(self.stopped, [])

    def test_containers_running_before_the_watch_started_are_judged_by_idle_time_only(self):
        t = self.admit(); self.q.close_unstarted(t)
        self.now += 250  # writer restarted while a warm container idles
        self.containers = ["ta-old"]
        self.watch(); self.assertEqual(self.stopped, [])

    def test_crash_loop_each_new_boot_is_stopped_and_reported(self):
        t = self.admit(); self.q.close_unstarted(t)
        self.watch()
        for i in range(3):
            self.now += 200
            self.containers = [f"ta-boot-{i}"]
            self.watch2()
        self.assertEqual(self.stopped, ["ta-boot-0", "ta-boot-1", "ta-boot-2"])

    def test_no_render_ever_means_nothing_may_run(self):
        self.containers = ["ta-x"]
        r = self.watch2()
        self.assertEqual(self.stopped, ["ta-x"]); self.assertIsNone(r["last"])

    def test_container_of_a_new_task_is_protected_from_its_first_sighting(self):
        """Commit before submit: the task row exists before Modal can start its container, so the container is
        explained (open task) on every pass, while the prompt is still being written."""
        t = self.admit(); self.q.close_unstarted(t)
        self.now += 1000
        self.watch()  # primed, nothing open
        self.admit("b" * 32)  # the row is committed, then the GPU call is made
        self.containers = ["ta-new"]
        for _ in range(5):
            self.now += 60
            self.assertEqual(self.watch()["open"], 1)
        self.assertEqual(self.stopped, [])

    def test_listing_failure_stops_nothing_and_is_reported(self):
        def boom():
            raise RuntimeError("modal down")
        r = history_app.render_gpu_watch(queue=self.q, list_containers=boom, stop=self.stopped.append,
                                         clock=lambda: self.now, report_file=self.file)
        self.assertEqual((self.stopped, r["errors"]), ([], ["RuntimeError"]))
        self.assertEqual(json.loads(self.file.read_text())["errors"], ["RuntimeError"])

    def test_database_failure_stops_nothing(self):
        self.containers = ["ta-1"]
        with patch.object(self.q, "gpu_activity", side_effect=OSError("db down")):
            r = self.watch()
        self.assertEqual((self.stopped, r["errors"]), ([], ["OSError"]))

    def test_stop_failure_is_reported_and_the_rest_continue(self):
        self.containers = ["ta-a", "ta-b"]
        calls = []
        def stop(cid):
            calls.append(cid)
            if cid == "ta-a":
                raise RuntimeError("cli failed")
        for _ in range(2):
            r = history_app.render_gpu_watch(queue=self.q, list_containers=lambda: self.containers, stop=stop,
                                             clock=lambda: self.now, report_file=self.file)
        self.assertEqual(calls, ["ta-a", "ta-b"]); self.assertEqual(r["errors"], ["RuntimeError"])

    def test_only_render_app_containers_are_listed_and_stops_are_graceful(self):
        # The exact shape `modal container list --json` printed live (Modal 1.7, 2026-12-12).
        rows = [{"container_id": "ta-r", "app_id": "ap-1", "app_name": "renderlab-render",
                 "start_time": "2026-12-12 12:37:10+02:00"},
                {"container_id": "ta-other", "app_id": "ap-2", "app_name": "renderlab-fmea-gpu",
                 "start_time": "2026-12-12 12:37:10+02:00"}]
        with patch.object(history_app, "_modal_cli", return_value=json.dumps(rows)):
            self.assertEqual(history_app._render_containers(), ["ta-r"])
        for bad in ([{"Container ID": "ta-r", "App Name": "renderlab-render"}], {"x": 1}):
            with patch.object(history_app, "_modal_cli", return_value=json.dumps(bad)):
                with self.assertRaises(ValueError):
                    history_app._render_containers()
        with patch.object(history_app, "_modal_cli") as cli:
            history_app._stop_container_gracefully("ta-r")
        cli.assert_called_once_with("container", "stop", "--graceful", "--yes", "ta-r")

    def test_cancel_always_terminates_the_container(self):
        """Owner decision 1: one render per container for every model, so a cancel never affects another render
        (M13 removed) and always terminates the container (X6: a plain cancel left it running)."""
        calls = []
        class Call:
            def cancel(self, terminate_containers=False):
                calls.append(terminate_containers)
        with patch.object(history_app.modal.FunctionCall, "from_id", return_value=Call()):
            history_app._cancel_call("fc-1")
            history_app._cancel_call("fc-2")
            history_app._cancel_call(None)  # no call was made: nothing to cancel
        self.assertEqual(calls, [True, True])

    def test_scheduled_every_minute(self):
        from oracle_host import SCHEDULES
        self.assertEqual(SCHEDULES["render_gpu_watch_every"], ("every", history_app.WATCH_PERIOD_SECONDS, None))


class LocalVolumeFaults(unittest.TestCase):
    """GPU G1 2026-12-12: the Oracle LocalVolume lacked read_file/batch_upload, so batch_canceled raised and
    every creative batch failed before staging. The volume calls history_app makes must work on disk."""

    def setUp(self):
        from oracle_host import LocalVolume
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.vol = LocalVolume(self.tmp.name)

    def test_read_missing_is_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            b"".join(self.vol.read_file("batch-cancel/x.json"))

    def test_upload_is_create_only_and_readable(self):
        import io
        with self.vol.batch_upload() as up:
            up.put_file(io.BytesIO(b'{"a":1}'), "batch-cancel/x.json")
        self.assertEqual(b"".join(self.vol.read_file("batch-cancel/x.json")), b'{"a":1}')
        with self.assertRaises(FileExistsError):
            with self.vol.batch_upload() as up:
                up.put_file(io.BytesIO(b'{"a":2}'), "batch-cancel/x.json")
        self.assertEqual(b"".join(self.vol.read_file("batch-cancel/x.json")), b'{"a":1}')  # never overwritten
        self.assertEqual([p.name for p in Path(self.tmp.name, "batch-cancel").iterdir()], ["x.json"])  # no temp left

    def test_paths_outside_the_state_directory_are_refused(self):
        with self.assertRaises(ValueError):
            b"".join(self.vol.read_file("../outside.json"))

    def test_batch_canceled_on_the_real_volume(self):
        import io
        from managed_batch import owner_key
        owner = "supabase:" + "a" * 20 + ":00000000-0000-4000-8000-000000000001"
        with patch.object(history_app, "state", self.vol):
            self.assertFalse(history_app.batch_canceled(owner, "k1"))  # raised AttributeError before the fix
            with self.vol.batch_upload() as up:
                up.put_file(io.BytesIO(json.dumps({"owner": owner, "key": "k1"}).encode()),
                            "batch-cancel/" + owner_key(owner, "k1") + ".json")
            self.assertTrue(history_app.batch_canceled(owner, "k1"))

    def test_history_app_state_is_the_history_directory(self):
        self.assertEqual(str(history_app.state.root).replace("\\", "/"), "/history")


class DirectStartBatchFaults(unittest.TestCase):
    """The writer's render_direct_start for a batch whose _stage_batch ended with unpublished children."""

    def run_start(self, children):
        from managed_batch import digest

        class Actions:
            def record(self, owner, key):
                return {"route": {"requestHash": digest({}), "batchCount": 4}}

            def _batch(self, owner, key):
                return None

            def _result(self, record):
                return {"status": "running"}
        with patch("creative_routing.resolve", return_value={"modelRequest": {}}), \
                patch.object(history_app, "_stage_batch", lambda *a, **k: {"children": children}):
            return history_app._direct_start({"action": "render_direct_start", "owner": "o", "key": "k",
                                              "request": {}, "staged": None},
                                             Actions(), None)

    def test_skipped_children_raise_so_the_direct_path_closes_them(self):
        with self.assertRaises(RuntimeError):
            self.run_start([{"status": "skipped"}] * 4)

    def test_staged_children_return_normally(self):
        self.assertEqual(self.run_start([{"status": "dispatching"}] * 4), {"status": "running"})

    def test_old_envelope_with_direct_field_is_rejected(self):
        with self.assertRaises(ValueError):  # single path: the per-image direct/queue flag is gone
            history_app._direct_start({"action": "render_direct_start", "owner": "o", "key": "k", "request": {},
                                       "staged": None, "direct": [True] * 4}, None, None)


# ------------------------------------------------- X6 crash-loop containment + queue-path start limit (2026-12-12)
class CrashLoopContainment(unittest.TestCase):
    """A GPU that never accepts its task is stopped at the pool's start limit (submit function and reconciler),
    and repeated failed starts pause the pool (no new GPU starts) until a trial start succeeds. Single path: the
    breaker is enforced where every GPU call is made (_render_direct); there is no dispatcher."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.now = 1000.0
        self.q = RenderQueue(lambda: sqlite_transaction(Path(self.tmp.name) / "q.db"), clock=lambda: self.now)
        self.q.create_schema()
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300,
                        start_limit_seconds=120)
        self.r2 = FakeR2()
        self.cancels = []
        p = patch.object(history_app, "_cancel_call", lambda c: self.cancels.append(c))
        p.start(); self.addCleanup(p.stop)

    def queued_task(self, n=1):
        """A submitted task whose submit function is gone (the reconciler owns it)."""
        tid = "%032x" % (n * 7919 + int(self.now))
        self.q.admit_direct(task_id=tid, job_id=f"j-{tid[-8:]}", owner="o", action_key=f"k-{tid[-8:]}", pool="fibo-2",
                            input_ref=tid)
        self.q.direct_started(tid, "fc-" + tid)
        self.q.release_direct(tid)
        return tid

    def submit(self, key):
        """A new action through the real _render_direct, stubbed up to the writer's render_direct_start.
        Returns "started" (GPU call made), "paused" (refused, nothing reserved) or "followed" (a repeat)."""
        from render_worker import GpuPaused
        resolved = {"contractVersion": 1, "catalogRevision": "r", "appId": "create-image", "implementationId": "i",
                    "modelId": "fibo-2", "modeId": "m", "workflowId": "w", "variant": "lite", "batchCount": 1}
        spawned = []

        def remote(req):
            if req["action"] == "app_get":
                return None
            if req["action"] == "app_reserve":
                return {"new": True, "status": "reserved"}
            raise Stop()

        class Worker:
            class direct_batch:
                @staticmethod
                def spawn(tasks, limit=None):
                    spawned.append(tasks)
                    return type("C", (), {"object_id": "fc-" + tasks[0]})()
        with patch("queue_db.render_queue", return_value=self.q), \
                patch("creative_routing.resolve", return_value=resolved), \
                patch.object(history_app.history_action, "remote", remote), \
                patch.object(history_app, "_r2", return_value=self.r2), \
                patch.object(history_app, "_prestage", lambda *a, **k: None), \
                patch.object(history_app, "_pool_worker", lambda R, p: Worker), \
                patch.object(modal.Cls, "from_name", lambda *a, **k: object()):
            try:
                out = history_app._render_direct({"owner": "o", "key": key, "request": {}})
            except GpuPaused:
                self.assertEqual(spawned, [])
                return "paused"
            except Stop:
                self.assertEqual(len(spawned), 1)
                return "started"
        self.assertEqual(spawned, [])
        return "followed" if out is None else out

    def row(self, tid):
        with self.q.transaction() as db:
            return dict(db.execute("SELECT * FROM render_tasks WHERE id=?", (tid,)).fetchone())

    def test_breaker_opens_after_two_failed_starts_and_closes_on_a_good_start(self):
        self.assertIsNone(self.q.start_failed("fibo-2"))
        self.assertEqual(self.q.paused("fibo-2"), 0)
        until = self.q.start_failed("fibo-2")
        self.assertEqual(until, self.now + 600)
        self.assertAlmostEqual(self.q.paused("fibo-2"), 600)
        self.now += 601
        self.assertEqual(self.q.paused("fibo-2"), 0)  # trial allowed
        self.assertIsNotNone(self.q.start_failed("fibo-2"))  # trial failed: paused again at once
        self.q.start_ok("fibo-2")
        self.assertEqual(self.q.paused("fibo-2"), 0)
        self.assertIsNone(self.q.start_failed("fibo-2"))  # count restarted

    def test_paused_pool_starts_nothing_until_the_pause_ends(self):
        self.q.start_failed("fibo-2"); self.q.start_failed("fibo-2")
        self.assertEqual(self.submit("p1"), "paused")
        self.now += 601
        self.assertEqual(self.submit("p2"), "started")  # the trial

    def test_queue_path_start_limit_aborts_first_then_stops_the_call(self):
        tid = self.queued_task()
        row = self.row(tid)
        self.assertFalse(history_app._start_check(self.r2, self.q, row, now=self.now + 119))
        self.assertTrue(history_app._start_check(self.r2, self.q, row, now=self.now + 121))
        from render_worker import staged_key
        self.assertIn(staged_key(tid, "abort"), self.r2.objects)  # the one stop marker
        self.assertNotIn(staged_key(tid, "stop"), self.r2.objects)
        self.assertEqual(self.cancels, ["fc-" + tid])
        self.assertEqual(self.q.pool("fibo-2")["start_failures"], 1)

    def test_queue_path_gpu_that_accepted_is_never_stopped(self):
        from render_worker import render_key
        tid = self.queued_task()
        self.r2.objects[render_key(tid, "accepted.json")] = b"{}"
        self.assertFalse(history_app._start_check(self.r2, self.q, self.row(tid), now=self.now + 500))
        self.assertEqual(self.cancels, [])
        self.assertEqual(self.row(tid)["stage"], "gpu_accepted")

    def test_queue_path_accept_at_the_last_moment_is_not_stopped(self):
        from render_worker import render_key
        tid = self.queued_task()
        real = self.r2.request
        def racing(method, key, *a, **k):  # the GPU accepts right after the abort marker is written
            out = real(method, key, *a, **k)
            if method == "PUT" and key.endswith("/abort"):
                self.r2.objects[render_key(tid, "accepted.json")] = b"{}"
            return out
        self.r2.request = racing
        self.assertFalse(history_app._start_check(self.r2, self.q, self.row(tid), now=self.now + 500))
        self.assertEqual(self.cancels, [])  # its own abort check stops it instead (render_pool_app._published)

    def test_collect_fails_the_task_with_gpu_unavailable_at_the_start_limit(self):
        tid = self.queued_task()
        seen = []
        def poll(call):
            raise CallPending()
        def record(row, outcome):
            seen.append((outcome, row.get("cause")))
            return "failed"
        r = self.q.collect(poll, record, start_check=lambda row: True)
        self.assertEqual((r["recorded"], seen), ([tid], [("failed", "gpu_unavailable")]))

    def test_collect_never_start_checks_an_accepted_task(self):
        tid = self.queued_task()
        self.q.set_stage(tid, "gpu_accepted")
        r = self.q.collect(lambda c: (_ for _ in ()).throw(CallPending()), lambda row, o: "failed",
                           start_check=lambda row: self.fail("accepted task checked"))
        self.assertEqual(r["pending"], [tid])

    def test_paused_pool_refuses_a_new_action_before_reserving(self):
        from render_worker import GpuPaused
        self.q.start_failed("fibo-2"); self.q.start_failed("fibo-2")
        calls = []
        def remote(req):
            calls.append(req["action"])
            return None  # app_get: no such action yet
        resolved = {"contractVersion": 1, "catalogRevision": "r", "appId": "create-image", "implementationId": "i",
                    "modelId": "fibo-2", "modeId": "m", "workflowId": "w", "variant": "lite", "batchCount": 1}
        with patch("queue_db.render_queue", return_value=self.q), \
                patch("creative_routing.resolve", return_value=resolved), \
                patch.object(history_app, "history_action", type("H", (), {"remote": staticmethod(remote)})):
            with self.assertRaises(GpuPaused):
                history_app._render_direct({"owner": "o", "key": "k1", "request": {"appId": "create-image"}})
        self.assertEqual(calls, ["app_get"])  # nothing reserved, no GPU started

    def test_paused_pool_still_answers_an_existing_action(self):
        self.q.start_failed("fibo-2"); self.q.start_failed("fibo-2")
        def remote(req):
            return {"status": "succeeded"} if req["action"] == "app_get" else {"new": False}
        resolved = {"contractVersion": 1, "catalogRevision": "r", "appId": "create-image", "implementationId": "i",
                    "modelId": "fibo-2", "modeId": "m", "workflowId": "w", "variant": "lite", "batchCount": 1}
        with patch("queue_db.render_queue", return_value=self.q), \
                patch("creative_routing.resolve", return_value=resolved), \
                patch.object(history_app, "history_action", type("H", (), {"remote": staticmethod(remote)})):
            self.assertIsNone(history_app._render_direct({"owner": "o", "key": "k1", "request": {"appId": "x"}}))


    # ---- item 4 (2026-12-12): concurrency, half-open, recovery, repeated crash loops -----------------
    def pool_row(self):
        with self.q.transaction() as db:
            return dict(db.execute("SELECT start_failures, paused_until FROM render_pools WHERE id='fibo-2'").fetchone())

    def test_concurrent_failed_starts_count_every_one_and_pause_once(self):
        def fail():
            self.q.start_failed("fibo-2")
        threads = [threading.Thread(target=fail) for _ in range(8)]
        [t.start() for t in threads]; [t.join() for t in threads]
        row = self.pool_row()
        self.assertEqual(row["start_failures"], 8)  # no lost increment
        self.assertEqual(row["paused_until"], self.now + 600)
        self.assertEqual(self.q.breaker("fibo-2"), "open")

    def test_half_open_starts_exactly_one_trial_even_with_many_new_renders(self):
        self.q.start_failed("fibo-2"); self.q.start_failed("fibo-2")
        self.now += 601
        self.assertEqual(self.q.breaker("fibo-2"), "half_open")
        self.assertEqual([self.submit(f"h{i}") for i in range(3)], ["started", "paused", "paused"])
        self.assertEqual(self.q.breaker("fibo-2"), "open")  # trial pending: no second GPU

    def test_N1_start_limit_waits_while_the_pool_is_full_then_runs(self):
        """New risk N1 (single path): Modal holds inputs above max_containers in its own queue. A task waiting
        there must not be failed as a broken start while every GPU of the pool is busy (our evidence: accepted,
        unsettled GPU calls >= max_gpus); once one frees, its clock starts and the limit applies normally."""
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=1, keep_warm_seconds=300, start_limit_seconds=120)
        busy = self.queued_task(1)
        self.q.set_stage(busy, "rendering")
        waiting = self.queued_task(2)
        row = self.row(waiting)
        self.assertFalse(history_app._start_check(self.r2, self.q, row, now=self.now + 1000))  # pool full
        self.assertEqual((self.cancels, self.q.pool("fibo-2")["start_failures"]), ([], 0))
        self.q.settle(busy, "succeeded")
        self.assertTrue(history_app._start_check(self.r2, self.q, row, now=self.now + 1000))  # free GPU, no accept
        self.assertEqual(self.cancels, ["fc-" + waiting])

    def test_N1_backstop_ends_the_pause_even_while_the_pool_stays_full(self):
        """N1 investigation (2026-12-13): the reconciler's pause now ends at POOL_WAIT_BACKSTOP_SECONDS (the same
        bound as the submit path); before the fix a pool that never freed kept the task waiting forever."""
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=1, keep_warm_seconds=300, start_limit_seconds=120)
        busy = self.queued_task(1)
        self.q.set_stage(busy, "rendering")
        waiting = self.queued_task(2)
        row = self.row(waiting)
        with patch.object(self.q, "pool_full", lambda pool: True):  # the pool never frees
            self.assertFalse(history_app._start_check(self.r2, self.q, row,
                                                      now=self.now + history_app.POOL_WAIT_BACKSTOP_SECONDS - 10))
            self.assertTrue(history_app._start_check(self.r2, self.q, row,
                                                     now=self.now + history_app.POOL_WAIT_BACKSTOP_SECONDS + 10))
        self.assertEqual(self.cancels, ["fc-" + waiting])

    def test_concurrent_submits_get_one_trial(self):
        self.q.start_failed("fibo-2"); self.q.start_failed("fibo-2")
        self.now += 601
        got = []
        threads = [threading.Thread(target=lambda: got.append(self.q.take_trial("fibo-2"))) for _ in range(8)]
        [t.start() for t in threads]; [t.join() for t in threads]
        self.assertEqual(sorted(got), [False] * 7 + [True])

    def test_trial_accepted_closes_the_breaker_and_the_rest_start(self):
        self.q.start_failed("fibo-2"); self.q.start_failed("fibo-2")
        self.now += 601
        self.assertEqual(self.submit("r0"), "started")
        self.q.start_ok("fibo-2")  # the trial GPU accepted its task
        self.assertEqual(self.q.breaker("fibo-2"), "closed")
        self.assertEqual([self.submit("r1"), self.submit("r2")], ["started", "started"])

    def test_trial_that_fails_again_pauses_at_once_never_a_second_crash_loop_burst(self):
        self.q.start_failed("fibo-2"); self.q.start_failed("fibo-2")
        for cycle in range(3):  # the model stays broken: each cooldown lets exactly ONE GPU try
            self.now = self.pool_row()["paused_until"] + 1
            self.assertEqual([self.submit(f"f{cycle}-{i}") for i in range(3)], ["started", "paused", "paused"])
            until = self.q.start_failed("fibo-2")  # its start limit passed: failed again
            self.assertEqual(until, self.now + 600)  # paused again at once (count kept, not reset)
            self.assertEqual(self.submit(f"f{cycle}-x"), "paused")
        self.assertEqual(self.pool_row()["start_failures"], 5)

    def test_trial_never_judged_lease_expires_then_the_next_render_is_the_trial(self):
        from render_queue import BREAKER_TRIAL_EXTRA_SECONDS
        self.q.start_failed("fibo-2"); self.q.start_failed("fibo-2")
        self.now += 601
        self.assertEqual(self.submit("l0"), "started")
        self.now += 120 + BREAKER_TRIAL_EXTRA_SECONDS - 1
        self.assertEqual(self.submit("l1"), "paused")
        self.now += 2  # writer died before judging the trial: the lease ends
        self.assertEqual(self.submit("l2"), "started")

    def test_half_open_repeat_is_followed_and_never_takes_the_trial(self):
        self.q.start_failed("fibo-2"); self.q.start_failed("fibo-2")
        self.now += 601
        calls = []

        def remote(req):
            calls.append(req["action"])
            return {"status": "rendering"}  # app_get: the action exists
        resolved = {"contractVersion": 1, "catalogRevision": "r", "appId": "create-image", "implementationId": "i",
                    "modelId": "fibo-2", "modeId": "m", "workflowId": "w", "variant": "lite", "batchCount": 1}
        with patch("queue_db.render_queue", return_value=self.q), \
                patch("creative_routing.resolve", return_value=resolved), \
                patch.object(history_app, "history_action", type("H", (), {"remote": staticmethod(remote)})):
            self.assertIsNone(history_app._render_direct({"owner": "o", "key": "k1", "request": {"appId": "x"}}))
        self.assertEqual(calls, ["app_get"])  # followed by the caller; nothing reserved
        self.assertEqual(self.q.breaker("fibo-2"), "half_open")  # the trial is still free
        self.assertEqual(self.submit("new"), "started")


class AsyncPausedFault(unittest.TestCase):
    def test_gpu_paused_settles_the_job_at_once_as_gpu_unavailable(self):
        import test_async_jobs as t
        from render_worker import GpuPaused
        case = t.RequestValidationFaults("test_writer_rejection_settles_at_once_and_deletes")
        case.setUp()
        jid = case.store.submit({"action": "app_run", "owner": t.OWNER, **t.REQ})["id"]
        case.transport.results["fc-private-1"] = GpuPaused("paused")
        v = case.store.status(t.OWNER, jid)
        self.assertEqual((v["status"], v["error"]["code"]), ("failed", "gpu_paused"))


# ------------------------------------------- duplicate GPU allocation on the fallback path (live G6, 2026-12-12)
class AlertSubjectFaults(unittest.TestCase):
    """Live 2026-12-12: a watchdog stop was emailed as 'GPU render error'. The subject names what happened."""

    def test_subjects(self):
        import sys
        sys.path.insert(0, str(HERE.parent / "deploy" / "oracle"))
        import alerts
        subject = lambda ev: alerts.plan({}, {}, ev, 1000)[0]["subject"]
        self.assertEqual(subject({"gpu-stop:ta-x": "s"}), "RenderLab: stopped 1 idle GPU")
        self.assertEqual(subject({"render:t": "e"}), "RenderLab: 1 GPU render error")
        self.assertEqual(subject({"render:t": "e", "gpu-stop:a": "s", "gpu-stop:b": "s"}),
                         "RenderLab: 1 GPU render error, stopped 2 idle GPUs")


# ------------------------------------------------ F8 hand-over before publication (found offline 2026-12-12)
# ------------------------------------------------ G7 wrong R2 secret on the GPU (CPU-only chain, 2026-12-12)
class WrongSecretChain(unittest.TestCase):
    """The GPU's R2 key is rejected (403 on every request). Found offline: its reason was dropped, because it can
    write no failure.json and the recorder ignored the reason in the call result. Now the writer, whose own key
    works, leaves the note."""

    class Rejecting(FakeR2):
        def request(self, method, key, data=None, ctype=None, timeout=None, create_only=False):
            return 403, b"<Code>SignatureDoesNotMatch</Code>", {}

    def worker_result(self, method):
        cls = render_pool_app.Render._get_user_cls()
        w = cls.__new__(cls)
        w.r2, w.pool, w.worker, w.limit, w.retired = self.Rejecting(), "fibo-2", "w-g7", 60, False
        w.comfy_down = False
        raw = type(w).__dict__[method]._get_raw_f()
        with patch.object(type(w), "_render", side_effect=AssertionError("must not render")):
            return raw(w, [TASK])[0]

    def test_gpu_reports_storage_unavailable_without_rendering(self):
        out = self.worker_result("direct_batch")
        self.assertEqual((out["status"], out["error"]), ("failed", "storage_unavailable"))

    def test_reconciler_keeps_the_reason_from_the_call_result(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        q = sqlite_queue(tmp.name)
        tid = TASK
        admit(q, tid, "gone-boot")
        q.direct_started(tid, "fc-g7")
        q.release_direct(tid)
        seen = {}
        def record(row, outcome):
            seen.update(outcome=outcome, cause=row.get("cause"))
            return "failed"
        q.collect(lambda call: self.worker_result("direct_batch"), record)
        self.assertEqual(seen, {"outcome": "failed", "cause": "storage_unavailable"})
        self.assertEqual(q.task_phase(tid), "settled")

    def test_writer_note_then_recorder_reads_storage_unavailable(self):
        from render_record import read_failure
        writer_r2 = FakeR2()  # the writer's own key works
        history_app._note_failure(writer_r2, TASK, "storage_unavailable")
        self.assertEqual(read_failure(writer_r2.objects[render_key(TASK, "failure.json")]),
                         {"error": "storage_unavailable"})


# ------------------------------------------------ F17 node error, whole chain on CPU (2026-12-12)
F17_FIXTURE = HERE / "contracts" / "f17_node_error_chain.json"


class NodeErrorChain(unittest.TestCase):
    """The REAL worker `_render` posts the graph to a ComfyUI stand-in on 127.0.0.1 that answers /prompt with a
    400 + node_errors (ComfyUI's documented shape); then the REAL recorder builds the history request. The result
    is pinned in a fixture that the TypeScript API test (workflow-registry/test/failures.test.ts) turns into the
    user's message. Only ComfyUI itself and the GPU are not real here (G2a covered those live)."""

    def comfy_400(self):
        import http.server
        body = json.dumps({"error": {"type": "prompt_outputs_failed_validation", "message": "Prompt outputs failed validation"},
                           "node_errors": {"3": {"errors": [{"type": "value_smaller_than_min", "message": "steps -5 < 1"}],
                                                 "dependent_outputs": ["9"], "class_type": "KSampler"}}}).encode()

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                self.send_response(400); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        return srv.server_address[1]

    def test_node_error_reaches_the_history_request_with_the_node_type(self):
        import render_record
        port = self.comfy_400()
        r2 = FakeR2()
        graph = {"3": {"class_type": "KSampler", "inputs": {"steps": -5}},
                 "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "x", "images": ["3", 0]}}}
        r2.objects[staged_key(TASK)] = json.dumps({"version": 1, "task": TASK, "graph": graph, "inputs": []}).encode()
        cls = render_pool_app.Render._get_user_cls()
        w = cls.__new__(cls)
        w.r2, w.pool, w.worker, w.limit, w.retired = r2, "fibo-2", "w-f17", 60, False
        w.comfy_down = False
        w.proc = type("P", (), {"poll": staticmethod(lambda: None)})()  # the ComfyUI stand-in is up
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        w.scratch = Path(tmp.name)
        w._dirs()  # what the container does at boot
        quiet = type("P", (), {"client": "f17", "__init__": lambda s, *a, **k: None, "start": lambda s: True, "stop": lambda s: None})
        with patch.object(render_pool_app, "BASE_PORT", port), patch.object(render_pool_app, "StepPreviews", quiet):
            out = w._render_or_fail(TASK)
        self.assertEqual((out["status"], out["error"], out.get("node_type")), ("failed", "render_error", "KSampler"))
        sent = []
        render_record.record("owner-f17", "key-f17", TASK, "failed", lambda k: r2.objects.get(k),
                             lambda req: sent.append(req) or {"status": "failed"}, lambda job, ack: None, tmp.name)
        self.assertEqual(sent[0]["failure"], {"error": "render_error", "node_type": "KSampler"})
        self.assertEqual(json.loads(F17_FIXTURE.read_text()), {"failure": sent[0]["failure"]})


# ------------------------------------------------ owner's four claims about GPU start failure (2026-12-12)
START_FAIL_FIXTURE = HERE / "contracts" / "gpu_start_failure_chain.json"


class StartFailureClaims(unittest.TestCase):
    """Owner question 2026-12-12, verified on the real code paths (Modal, R2, writer stubbed; no GPU):
    1. Generate -> GPU never starts -> specific error -> terminal failed.
    2. That job is never started again, also across several breaker cooldowns.
    3. A GPU call is made only for a new user action (single path: nothing waits in our own queue).
    4. No new action -> nothing started, in any breaker state."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.now = 1000.0
        self.q = RenderQueue(lambda: sqlite_transaction(Path(self.tmp.name) / "q.db"), clock=lambda: self.now)
        self.q.create_schema()
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300,
                        start_limit_seconds=120)
        self.r2, self.spawned, self.sent = FakeR2(), [], []

    # -- claim 1: the real direct path (what Generate runs), the GPU call never accepts its task
    def generate(self, key):
        import render_record
        from render_stage import task_for
        route = {"contractVersion": 1, "catalogRevision": "r", "appId": "a", "implementationId": "i",
                 "modelId": "fibo-2", "modeId": "m", "workflowId": "w", "variant": "v", "batchCount": 1}
        task = task_for("alice", key)
        writer = []

        def child(req):  # the history writer's answer to the recorder's request
            self.sent.append(req)
            return {"job": req["job_id"], "status": "failed", "owner": "alice", "id": "run-" + key}

        def remote(req):
            writer.append(req["action"])
            if req["action"] == "app_reserve":
                return {"new": True, "status": "reserved"}
            if req["action"] == "render_direct_start":
                self.r2.objects[staged_key(task)] = b"{}"  # the writer publishes the request
                return None
            if req["action"] == "render_record":  # the REAL recorder, reading the REAL failure note from R2
                return render_record.record("alice", key, task, req["outcome"], lambda k: self.r2.objects.get(k),
                                            child, lambda job, ack: None, self.tmp.name)
            if req["action"] == "app_get":
                return {"status": "failed"}
            raise AssertionError(req["action"])

        class Worker:
            class direct_batch:
                @staticmethod
                def spawn(tasks, limit=None):
                    assert type(limit) is int, limit  # R2
                    self.spawned.extend(tasks)
                    return type("C", (), {"object_id": "fc-" + key})()
        with patch("queue_db.render_queue", return_value=self.q), \
                patch("creative_routing.resolve", return_value=route), \
                patch.object(history_app.history_action, "remote", remote), \
                patch.object(history_app, "_r2", return_value=self.r2), \
                patch.object(history_app, "_prestage", lambda *a, **k: None), \
                patch.object(history_app, "_pool_worker", lambda R, p: Worker), \
                patch.object(history_app.modal.Cls, "from_name", lambda *a, **k: object()), \
                patch.object(history_app.modal.FunctionCall, "from_id", return_value=FakeCall([])), \
                patch.object(history_app, "_cancel_call", lambda c: None), \
                patch("time.sleep", lambda s: None), patch("time.monotonic", Clock(1.0)):
            try:
                out = history_app._render_direct({"owner": "alice", "key": key, "request": {}})
            except Exception as exc:
                if type(exc).__name__ != "GpuPaused":
                    raise
                out = "paused"
        return out, task, writer

    def test_claim1_gpu_never_starts_job_fails_with_gpu_unavailable_and_is_final(self):
        out, task, writer = self.generate("k1")
        self.assertEqual(self.spawned, [task])  # one GPU call, for this click
        self.assertEqual(writer, ["app_reserve", "render_direct_start", "render_record", "app_get"])
        self.assertEqual(json.loads(self.r2.objects[render_key(task, "failure.json")]), {"error": "gpu_unavailable"})
        req = self.sent[0]
        self.assertEqual((req["interrupted_job"], req["failure"]), (job_id(task), {"error": "gpu_unavailable"}))
        self.assertEqual(self.q.task_phase(task), "settled")  # terminal in the queue
        self.assertIn(staged_key(task, "abort"), self.r2.objects)  # its GPU, if it ever boots, will not render
        self.assertEqual(FAILURE_MESSAGES["gpu_unavailable"], "No GPU could be started in time. Try again in a minute.")
        # The history writer turns this request into the failed job; the TypeScript test reads this fixture.
        self.assertEqual(json.loads(START_FAIL_FIXTURE.read_text()), {"failure": req["failure"]})

    # -- claim 2: never started again, through several cooldowns
    def test_claim2_failed_jobs_never_start_again_across_cooldown_cycles(self):
        _, t1, _ = self.generate("k1")
        _, t2, _ = self.generate("k2")  # second failed start: breaker opens
        self.assertEqual(self.q.breaker("fibo-2"), "open")
        for cycle in range(5):
            self.now += 601 + (self.q.paused("fibo-2") or 0)
            for _ in range(3):  # several reconciler passes per cycle; and the same clicks repeated
                self.q.collect(lambda c: {"status": "failed"}, lambda row, o: "failed")
                self.assertIsNone(self.generate("k1")[0])
                self.assertIsNone(self.generate("k2")[0])
            self.assertEqual(self.spawned, [t1, t2], f"cycle {cycle}")  # only the two original clicks
            self.assertEqual((self.q.task_phase(t1), self.q.task_phase(t2)), ("settled", "settled"))

    def test_claim2_clicking_again_with_the_same_request_starts_no_gpu(self):
        _, task, _ = self.generate("k1")
        out, _, writer = self.generate("k1")  # the same action key (a repeat, e.g. a page reload)
        self.assertIsNone(out)  # followed by render_wait, which returns the stored failed job
        self.assertEqual((self.spawned, writer), ([task], []))  # nothing reserved, no GPU call
        self.assertEqual(self.q.admit_direct(task_id=task, job_id=job_id(task), owner="alice", action_key="k1",
                                             pool="fibo-2", input_ref=task), "exists")  # never a second task
        self.assertEqual(self.q.task_phase(task), "settled")

    def test_claim3_no_finished_task_can_be_started_or_reopened(self):
        done = {}
        for name, finish in (("failed", "failed"), ("interrupted", "interrupted"), ("succeeded", "succeeded")):
            tid = ("%032x" % (len(done) + 11))
            self.q.admit_direct(task_id=tid, job_id="j-" + name, owner="o", action_key="k-" + name, pool="fibo-2",
                                input_ref=tid)
            self.q.direct_started(tid, "fc-" + tid)
            self.q.release_direct(tid)
            self.q.collect(lambda c, f=finish: {"status": f}, lambda row, o: o)
            done[name] = tid
        for name, tid in done.items():  # no way back for them
            self.assertEqual(self.q.task_phase(tid), "settled", name)
            self.assertFalse(self.q.close_unstarted(tid))
            self.assertFalse(self.q.direct_started(tid, "fc-again"))
            self.assertEqual(self.q.admit_direct(task_id=tid, job_id="j-" + name, owner="o", action_key="k-" + name,
                                                 pool="fibo-2", input_ref=tid), "exists")

    def test_claim4_no_new_action_no_gpu_in_any_breaker_state(self):
        """There is no dispatcher: the reconciler, boot reconciliation and the breaker never make a GPU call."""
        self.q.start_failed("fibo-2"); self.q.start_failed("fibo-2")
        for cycle in range(6):  # open -> half-open -> (no trial taken) ...
            self.now += 700
            self.assertEqual(self.q.breaker("fibo-2"), "half_open")
            self.q.collect(lambda c: {"status": "failed"}, lambda row, o: "failed")
            self.assertEqual(self.spawned, [])
            self.assertEqual(self.q.breaker("fibo-2"), "half_open")  # no trial lease taken: nothing to try
        self.q.start_ok("fibo-2")
        self.q.collect(lambda c: {"status": "failed"}, lambda row, o: "failed")
        self.assertEqual(self.spawned, [])  # closed: still nothing

    def test_claim4_exactly_one_gpu_start_site_reached_only_from_a_user_request(self):
        """Source inventory (single path): exactly ONE GPU call site in the writer/API code: claim() inside
        _render_direct, reached only from render_wait, which only the API calls for a user's app_run. The
        reconciler and boot reconciliation never spawn a GPU."""
        import ast
        tree = ast.parse((HERE / "history_app.py").read_text(encoding="utf-8"))
        sites, spawns = set(), []
        for fn in ast.walk(tree):
            if isinstance(fn, ast.FunctionDef):
                for n in ast.walk(fn):
                    if isinstance(n, ast.Attribute) and n.attr == "spawn" and isinstance(n.value, ast.Attribute) \
                            and n.value.attr in ("render", "direct", "direct_batch", "warm"):
                        sites.add((fn.name, n.value.attr))
        self.assertEqual(sites, {("_render_direct", "direct_batch"), ("claim", "direct_batch")})  # claim is nested
        reconcile = next(f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "render_reconcile")
        boot = next(f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "reconcile_boot")
        for fn in (reconcile, boot):
            text = ast.unparse(fn)
            self.assertNotIn("direct_batch", text, fn.name)
            self.assertNotIn("_pool_worker", text, fn.name)
        src = (HERE / "history_app.py").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"(?<!def )\b_render_direct\(", src)), 1)  # the call in render_wait
        for gone in ("render_dispatch", "_warm_gpus", "_dispatch_spawn", "direct_to_queue", "app_run_queued"):
            self.assertNotIn(gone, src)
        self.assertIn("render_wait", (HERE / "auth_api.py").read_text(encoding="utf-8"))


class ModalAuditR2R3R4(unittest.TestCase):
    """Modal platform audit 2026-12-12: R2 per-call render limit, R3 fresh vs restored start, R4 pool counts."""

    def test_R2_limit_is_a_call_argument_not_a_pool_parameter(self):
        import ast
        src = (HERE / "render_pool_app.py").read_text(encoding="utf-8")
        cls = next(n for n in ast.parse(src).body if isinstance(n, ast.ClassDef) and n.name == "Render")
        params = [t.target.id for t in cls.body if isinstance(t, ast.AnnAssign)
                  and "modal.parameter" in ast.unparse(t.value)]
        self.assertEqual(params, ["pool"])  # only what changes the boot (one render per container: no slots)
        for m in ("direct_batch",):
            f = next(x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name == m)
            self.assertIn("limit", [a.arg for a in f.args.args])
        seen = {}

        class Bound:
            def __call__(self, **kw):
                seen.update(kw)
                return "worker"

        options = {}

        class R:
            @staticmethod
            def with_options(**kw):
                options.update(kw)
                return Bound()
        pool = {"id": "fibo-2", "gpu": "A10G", "keep_warm_seconds": 300, "max_gpus": 3, "render_limit_seconds": 80}
        self.assertEqual(history_app._pool_worker(R, pool), "worker")
        self.assertEqual(seen, {"pool": "fibo-2"})
        # Owner decision 4: the pool's GPU limit is Modal's own per-pool max_containers (no budget of ours).
        self.assertEqual(options, {"gpu": "A10G", "scaledown_window": 300, "max_containers": 3})
        self.assertEqual(history_app._render_limit(pool), 80)
        self.assertEqual(history_app._render_limit({}), 60)

    def test_R2_worker_validates_the_limit(self):
        from render_worker import check_limit, BundleError
        self.assertEqual(check_limit(115), 115)
        for bad in (29, 1801, 60.0, "60", True, None):
            with self.assertRaises(BundleError):
                check_limit(bad)

    def test_R2_worker_uses_the_call_limit_for_the_render_deadline(self):
        src = (HERE / "render_pool_app.py").read_text(encoding="utf-8")
        self.assertIn("deadline = time.monotonic() + limit", src)
        self.assertNotIn("self.limit", src)

    def test_R3_boot_kind_from_modal_mechanics(self):
        from render_worker import boot_kind
        snap = {"MODAL_ENABLE_SNAP_RESTORE": "1", "MODAL_TASK_ID": "ta-1"}
        self.assertEqual(boot_kind({"MODAL_TASK_ID": "ta-1"}, "ta-1", False), "fresh")  # no snapshot task
        self.assertEqual(boot_kind({"MODAL_ENABLE_SNAP_RESTORE": "0"}, None, True), "fresh")
        self.assertEqual(boot_kind(snap, "ta-1", True), "snapshot_created")
        self.assertEqual(boot_kind(snap, "ta-0", True), "restored")
        # missing evidence is reported as unknown, never guessed
        self.assertEqual(boot_kind(snap, "ta-0", False), "unknown")
        self.assertEqual(boot_kind(snap, None, True), "unknown")
        self.assertEqual(boot_kind({"MODAL_ENABLE_SNAP_RESTORE": "1"}, "ta-0", True), "unknown")

    def test_R3_accepted_marker_carries_the_boot_kind_to_the_writer_log(self):
        r2 = FakeR2()
        from render_worker import render_key
        r2.objects[render_key("a" * 32, "accepted.json")] = json.dumps({"worker": "w", "boot": "restored"}).encode()
        self.assertEqual(history_app._accepted_boot(r2, "a" * 32), "restored")
        r2.objects[render_key("b" * 32, "accepted.json")] = json.dumps({"worker": "w", "boot": "<script>"}).encode()
        self.assertIsNone(history_app._accepted_boot(r2, "b" * 32))  # only known labels are logged
        self.assertIsNone(history_app._accepted_boot(r2, "c" * 32))  # missing: None, never raises
        src = (HERE / "render_pool_app.py").read_text(encoding="utf-8")
        self.assertIn('"boot": getattr(self, "boot", None)', src)

    def test_R4_reading_separates_counts_from_inference(self):
        read = history_app.pool_stats_reading
        base = {"backlog": 1, "num_total_runners": 0, "num_running_inputs": 0, "input_headroom": 0}
        self.assertEqual(read(base), "no_container")
        self.assertEqual(read({**base, "num_total_runners": 1}), "container_not_ready")
        self.assertEqual(read({**base, "num_total_runners": 1, "num_running_inputs": 1}), "pool_full")
        self.assertEqual(read({**base, "num_total_runners": 1, "num_running_inputs": 1, "input_headroom": 1}),
                         "running")
        self.assertEqual(read({"error": "AuthError"}), "unknown")
        self.assertEqual(read({"backlog": 1}), "unknown")

    def test_R4_pool_stats_never_raise(self):
        def boom(*a, **k):
            raise RuntimeError("modal down")
        with patch.object(history_app, "_pool_worker", boom):
            self.assertEqual(_REAL_POOL_STATS({"id": "fibo-2"}, Render=object()),
                             {"error": "RuntimeError"})

    def test_R4_start_limit_logs_modal_counts_and_reading(self):
        logged = []
        counts = {"backlog": 1, "num_total_runners": 1, "num_running_inputs": 0, "input_headroom": 1}
        with patch.object(history_app, "_pool_stats", lambda pool, Render=None: counts), \
                patch("render_worker.log_event", lambda e, t, **f: logged.append((e, f))):
            history_app._log_start_limit("t" * 32, {"id": "fibo-2"}, 121.0, "direct")
        self.assertEqual(logged, [("gpu_start_limit", {"seconds": 121.0, "path": "direct", "pool_stats": counts,
                                                         "pool_stats_reading": "container_not_ready"})])

    def test_R4_watchdog_report_has_modal_counts_and_the_stop_rule_is_unchanged(self):
        counts = {"backlog": 0, "num_total_runners": 1, "num_running_inputs": 0, "input_headroom": 1}
        with tempfile.TemporaryDirectory() as d:
            q = RenderQueue(lambda: sqlite_transaction(Path(d) / "q.db"), clock=lambda: 1000.0)
            q.create_schema()
            q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300)
            report = history_app.render_gpu_watch(queue=q, list_containers=lambda: [], stop=lambda c: None,
                                                  clock=lambda: 1000.0, report_file=Path(d) / "w.json",
                                                  pool_stats=lambda pool: counts)
        self.assertEqual(report["pools"], {"fibo-2": {"modal": counts, "reading": "container_not_ready", "waiting_ours": 0}})
        self.assertEqual(report["stopped"], [])
