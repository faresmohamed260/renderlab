"""P3 fast dead-worker detection: heartbeat, liveness and stall watchdog (offline; GPU stubbed)."""
import ast
import json
import threading
import unittest
from pathlib import Path

from render_worker import Heartbeat, Liveness, Watchdog, render_key, DEAD_AFTER_SECONDS, HEARTBEAT_SECONDS

T1, T2 = "a" * 32, "b" * 32
HERE = Path(__file__).resolve().parent


class Clock:
    def __init__(self, t=0.0):
        self.t = t

    def __call__(self):
        return self.t


class HeartbeatTests(unittest.TestCase):
    def test_beats_every_pending_task_and_stops_for_finished_ones(self):
        writes = []
        hb = Heartbeat([T1, T2], lambda k, b, c: writes.append((k, json.loads(b))), "w1", interval=3600)
        hb.start()
        self.assertEqual([k for k, _ in writes], [render_key(T1, "alive.json"), render_key(T2, "alive.json")])
        hb.done(T1)  # its manifest comes next: nothing may be written for it afterwards
        writes.clear()
        hb.beat()
        self.assertEqual([k for k, _ in writes], [render_key(T2, "alive.json")])
        self.assertEqual(writes[0][1]["worker"], "w1")
        hb.stop()
        writes.clear()
        hb.beat()
        self.assertEqual(writes, [])

    def test_done_waits_for_a_beat_in_progress(self):
        entered, release, order = threading.Event(), threading.Event(), []

        def put(k, b, c):
            entered.set()
            release.wait(5)
            order.append("beat")
        hb = Heartbeat([T1], put, "w", interval=3600)
        t = threading.Thread(target=hb.beat)
        t.start()
        entered.wait(5)
        d = threading.Thread(target=lambda: (hb.done(T1), order.append("done")))
        d.start()
        release.set()
        t.join(5)
        d.join(5)
        self.assertEqual(order, ["beat", "done"])

    def test_a_failed_write_is_tolerated(self):
        def put(k, b, c):
            raise OSError("r2 down")
        Heartbeat([T1], put, "w", interval=3600).beat()  # no exception


class LivenessTests(unittest.TestCase):
    def test_never_judges_a_call_without_any_beat(self):
        clock = Clock()
        live = Liveness(clock)
        live.observe(None)
        clock.t = 10_000
        self.assertFalse(live.lost())  # older worker: the call result and render limit decide

    def test_lost_after_silence_alive_while_beating(self):
        clock = Clock()
        live = Liveness(clock)
        for n in range(1, 6):  # beating every 10 s
            live.observe(json.dumps({"n": n}).encode())
            clock.t += HEARTBEAT_SECONDS
            self.assertFalse(live.lost())
        clock.t += DEAD_AFTER_SECONDS  # same content keeps coming back: no new beat
        live.observe(json.dumps({"n": 5}).encode())
        self.assertTrue(live.lost())

    def test_a_missing_object_after_beats_counts_as_silence(self):
        clock = Clock()
        live = Liveness(clock)
        live.observe(b'{"n":1}')
        clock.t = DEAD_AFTER_SECONDS + 1
        live.observe(None)
        self.assertTrue(live.lost())

    def test_well_within_the_old_limit(self):
        self.assertLess(DEAD_AFTER_SECONDS + HEARTBEAT_SECONDS, 1800 / 10)


class WatchdogTests(unittest.TestCase):
    def test_stalled_only_without_activity(self):
        clock = Clock()
        dog = Watchdog(clock, stall=300)
        clock.t = 299
        self.assertFalse(dog.stalled())
        dog.touch()
        clock.t = 598
        self.assertFalse(dog.stalled())
        clock.t = 600
        self.assertTrue(dog.stalled())


class WiringTests(unittest.TestCase):
    """The GPU is stubbed in tests (owner 2026-12-11), so check the wiring in the source."""

    def test_worker_beats_and_stops_before_manifest(self):
        src = (HERE / "render_pool_app.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Render")
        m = {f.name: ast.unparse(f) for f in cls.body if isinstance(f, ast.FunctionDef)}
        for name in ("direct", "direct_batch"):
            self.assertIn("Heartbeat(", m[name])
            self.assertIn("beat.stop()", m[name])
        render = m["_render"]
        self.assertLess(render.index("beat.done(task)"), render.index("render_key(task, 'manifest.json'), json.dumps(result)"))
        self.assertIn("watchdog.stalled()", render)
        self.assertIn("/interrupt", render)
        self.assertIn("render_stalled", render)
        self.assertIn("watchdog.touch()", src)

    def test_waiter_cancels_a_lost_worker_and_never_restarts(self):
        src = (HERE / "history_app.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        deliver = ast.unparse(next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_deliver"))
        self.assertIn("alive.lost()", deliver)
        self.assertIn("call.cancel()", deliver)
        for forbidden in ("spawn(", "admit_direct", "enqueue("):
            self.assertNotIn(forbidden, deliver)

    def test_cleanup_removes_the_heartbeat(self):
        self.assertIn('render_key(task, "alive.json")', (HERE / "render_record.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
