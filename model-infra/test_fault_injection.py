"""FMEA fault injection, layer A (offline; GPU and Modal stubbed). Each test names the FMEA row it
verifies (docs/architecture/RENDER-FMEA.md). Faults are injected into the real waiter, worker and
recorder code paths, not into copies."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import modal

import history_app
import render_pool_app
from render_record import record, job_id
from render_worker import render_key, FAILURE_CODES, StorageError

TASK = "0123456789abcdef0123456789abcdef"
HERE = Path(__file__).resolve().parent


class FakeR2:
    """In-memory R2 with the Signer.request shape: (status, body, headers). Faults by key or method."""

    def __init__(self):
        self.objects, self.fail_puts, self.puts = {}, False, []

    def request(self, method, key, data=None, ctype=None, timeout=None):
        if method == "PUT":
            if self.fail_puts:
                return 503, b"", {}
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


class FakeQueue:
    def set_progress(self, *a):
        pass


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


def deliver(r2, call, timeout=30):
    with patch.object(history_app.modal.FunctionCall, "from_id", return_value=call), \
            patch("time.sleep", lambda s: None):
        return history_app._deliver(r2, FakeQueue(), TASK, "fc-test", timeout)


MANIFEST = {"version": 1, "task": TASK, "status": "succeeded"}


class WaiterFaults(unittest.TestCase):
    def test_F22_modal_unreachable_is_not_a_render_outcome(self):
        """Network/Modal API errors while polling: keep waiting; the image that arrives is delivered."""
        r2 = FakeR2()

        def arrive(n):
            if n == 4:  # the GPU finishes while Modal was unreachable
                r2.objects[render_key(TASK, "manifest.json")] = json.dumps(MANIFEST).encode()
        faults = [modal.exception.ConnectionError("down"), ConnectionResetError("reset"), OSError("net"),
                  TimeoutError()]
        got = deliver(r2, FakeCall(faults, on_get=arrive))
        self.assertEqual(got, MANIFEST)

    def test_F22_real_call_results_still_decide(self):
        """A real Modal result (timeout, internal failure, remote/user exception) ends the wait."""
        for exc in (modal.exception.FunctionTimeoutError("t"), modal.exception.InternalFailure("i"),
                    modal.exception.RemoteError("r"), modal.exception.OutputExpiredError(), RuntimeError("user")):
            with self.subTest(exc=type(exc).__name__):
                self.assertIsNone(deliver(FakeR2(), FakeCall([exc])))

    def test_F22_classifier(self):
        for exc in (OSError(), ConnectionRefusedError(), modal.exception.ConnectionError("x"),
                    modal.exception.ServiceError("x")):
            self.assertTrue(history_app._transport_error(exc), exc)
        for exc in (RuntimeError(), modal.exception.RemoteError("x"), modal.exception.FunctionTimeoutError("x"),
                    modal.exception.InternalFailure("x"), ValueError()):
            self.assertFalse(history_app._transport_error(exc), exc)


class WorkerFaults(unittest.TestCase):
    def worker(self, r2):
        w = render_pool_app.Render._get_user_cls().__new__(render_pool_app.Render._get_user_cls())
        w.r2, w.pool, w.worker = r2, "fibo-2", "w-test"
        return w

    def test_F20_storage_failure_is_reported_as_storage(self):
        r2 = FakeR2()
        w = self.worker(r2)
        with patch.object(type(w), "_render", side_effect=StorageError("Storage write failed (503)")):
            out = w._render_or_fail(TASK)
        self.assertEqual((out["status"], out["error"]), ("failed", "storage_unavailable"))
        self.assertEqual(json.loads(r2.objects[render_key(TASK, "failure.json")]), {"error": "storage_unavailable"})

    def test_F20_put_failure_raises_storage_error(self):
        r2 = FakeR2()
        r2.fail_puts = True
        with self.assertRaises(StorageError):
            self.worker(r2)._put("k", b"x", "application/json")

    def test_other_render_exception_is_render_error(self):
        w = self.worker(FakeR2())
        with patch.object(type(w), "_render", side_effect=KeyError("bad graph")):
            self.assertEqual(w._render_or_fail(TASK)["error"], "render_error")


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
        r2 = FakeR2()
        r2.objects[render_key(TASK, "failure.json")] = b'{"error":"timed_out"}'
        history_app._note_failure(r2, TASK, "not_published")
        self.assertEqual(self.run_record("interrupted", r2)["failure"], {"error": "timed_out"})

    def test_F13_note_write_failure_is_tolerated(self):
        r2 = FakeR2()
        r2.fail_puts = True
        history_app._note_failure(r2, TASK, "not_published")  # no exception
        self.assertEqual(self.run_record("interrupted", r2)["failure"], {"error": "gpu_stopped"})


class MessageParity(unittest.TestCase):
    def test_every_code_has_the_same_message_everywhere(self):
        from async_jobs import FAILURES
        ts = (HERE.parent / "workflow-registry/server/failures.ts").read_text(encoding="utf-8")
        ts_map = dict(re.findall(r'^\s+(\w+): "([^"]+)",$', ts, re.M))
        for code in FAILURE_CODES:
            self.assertIn(code, ts_map, code)
            self.assertEqual(FAILURES[code], ts_map[code], code)


if __name__ == "__main__":
    unittest.main()
