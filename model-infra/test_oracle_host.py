"""P7 5c: offline tests for the Oracle-host stand-ins (no network, no Modal)."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oracle_host as oh  # noqa: E402


class Values(unittest.TestCase):
    def test_round_trip_with_bytes(self):
        value = {"a": [1, "x", b"\x00\xff"], "b": {"c": None, "d": True}}
        self.assertEqual(oh.decode(oh.encode(value)), value)

    def test_reserved_key_refused(self):
        with self.assertRaises(ValueError):
            oh.encode({"__bytes__": "x"})

    def test_errors_keep_known_types_only(self):
        self.assertEqual(oh.error_reply(ValueError("bad"))["error"], "ValueError")
        self.assertEqual(oh.error_reply(OSError("disk"))["error"], "RuntimeError")
        with self.assertRaises(ValueError):
            oh.raise_reply({"error": "ValueError", "message": "bad"})
        with self.assertRaises(RuntimeError):
            oh.raise_reply({"error": "SystemExit", "message": "x"})


class Calls(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = oh.CALLS
        oh.CALLS = Path(self.tmp.name)

    def tearDown(self):
        oh.CALLS = self.old
        self.tmp.cleanup()

    def test_spawn_result_survives_on_disk(self):
        fn = oh.LocalFunction(lambda x: {"double": x * 2}, "f")
        call = fn.spawn(21)
        self.assertEqual(call.get(timeout=5), {"double": 42})
        self.assertEqual(oh.CallStore.result(call.object_id), {"double": 42})

    def test_pending_then_done(self):
        gate = oh.threading.Event()
        fn = oh.LocalFunction(lambda: gate.wait(5) and "done", "slow")
        call = fn.spawn()
        with self.assertRaises(TimeoutError):
            oh.CallStore.result(call.object_id)
        gate.set()
        self.assertEqual(call.get(timeout=5), "done")

    def test_failure_reported_not_rerun(self):
        runs = []

        def boom():
            runs.append(1)
            raise ValueError("no")
        call = oh.LocalFunction(boom, "boom").spawn()
        with self.assertRaises(ValueError):
            call.get(timeout=5)
        with self.assertRaises(ValueError):
            oh.CallStore.result(call.object_id)
        self.assertEqual(runs, [1])

    def test_running_at_restart_is_lost(self):
        call_id = "local-" + "a" * 32
        oh.CallStore.start(call_id)  # process "stopped" before finishing
        with self.assertRaisesRegex(RuntimeError, "not re-run"):
            oh.CallStore.result(call_id)

    def test_bad_call_id(self):
        with self.assertRaises(ValueError):
            oh.CallStore.path("../etc/passwd")


class App(unittest.TestCase):
    def test_unknown_schedule_fails_closed(self):
        app = oh.LocalApp("t")
        with self.assertRaises(RuntimeError):
            app.function(schedule=object())(lambda: None)

    def test_unwraps_and_registers(self):
        app = oh.LocalApp("t")

        def history_inspect(x):
            return x

        class Partial:  # shape of modal's @modal.concurrent result
            pass
        partial = Partial()
        partial.raw_f = history_inspect
        fn = app.function(cpu=1)(partial)
        self.assertIs(app.functions["history_inspect"], fn)
        self.assertEqual(fn.remote(3), 3)
        self.assertEqual(fn.backlog, 0)


class Progress(unittest.TestCase):
    def test_local_history_reads_and_stays_inside(self):
        import job_progress
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "app-actions").mkdir()
            (Path(d) / "app-actions" / "x.json").write_text('{"ok": 1}')
            reader = job_progress.VolumeReader.__new__(job_progress.VolumeReader)
            reader._volumes, reader._local = {}, Path(d)
            self.assertEqual(reader.json(job_progress.HISTORY_VOLUME, "app-actions/x.json"), {"ok": 1})
            self.assertIsNone(reader.json(job_progress.HISTORY_VOLUME, "app-actions/missing.json"))
            self.assertAlmostEqual(reader.mtime(job_progress.HISTORY_VOLUME, "app-actions/x.json"), time.time(), delta=60)
            with self.assertRaises(ValueError):
                reader.json(job_progress.HISTORY_VOLUME, "../outside.json")


class Transport(unittest.TestCase):
    def test_local_receipts_go_to_the_writer(self):
        import async_jobs
        t = async_jobs.ModalTransport(lambda: None)
        with self.assertRaises(RuntimeError):
            t.poll("local-" + "b" * 32)  # not reachable from a Modal host
        t.local_poll = lambda r: {"status": "succeeded"}
        self.assertEqual(t.poll("local-" + "b" * 32), {"status": "succeeded"})

        def pending(r):
            raise TimeoutError("pending")
        t.local_poll = pending
        with self.assertRaises(async_jobs.Pending):
            t.poll("local-" + "b" * 32)


if __name__ == "__main__":
    unittest.main()
