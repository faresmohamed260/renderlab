"""P2 alert decisions: offline only (no systemd, network, database or email)."""
import importlib.util
import subprocess
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("alerts", Path(__file__).resolve().parent.parent / "deploy/oracle/alerts.py")
al = importlib.util.module_from_spec(spec)
spec.loader.exec_module(al)


class GpuWatch(unittest.TestCase):
    """FMEA X6: the watchdog's report becomes owner alerts; a silent watchdog is itself a problem."""
    def write(self, report):
        import json, tempfile
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        p = Path(d.name) / "w.json"
        if report is not None:
            p.write_text(json.dumps(report))
        return p

    def test_stops_are_events_and_healthy_is_quiet(self):
        c, e = al.gpu_watch_problems(1000, self.write({"t": 990, "stopped": [], "errors": []}))
        self.assertEqual((c, e), ({}, {}))
        c, e = al.gpu_watch_problems(1000, self.write(
            {"t": 990, "stopped": [{"container": "ta-1", "reason": "past_idle_window"}], "errors": []}))
        self.assertEqual(c, {}); self.assertEqual(list(e), ["gpu-stop:ta-1"])

    def test_missing_stale_or_failing_watchdog_is_a_condition(self):
        self.assertIn("gpu:watch", al.gpu_watch_problems(1000, self.write(None))[0])
        self.assertIn("gpu:watch", al.gpu_watch_problems(1000, self.write({"t": 1000 - 301}))[0])
        c, _ = al.gpu_watch_problems(1000, self.write({"t": 999, "errors": ["RuntimeError"]}))
        self.assertIn("gpu:watch-errors", c)


class Plan(unittest.TestCase):
    def test_quiet_when_nothing_changes(self):
        mail, state = al.plan({}, {}, {}, 1000)
        self.assertIsNone(mail)
        mail, _ = al.plan(state, {}, {}, 2000)
        self.assertIsNone(mail)

    def test_new_problem_then_silence_then_reminder_then_fixed(self):
        mail, s = al.plan({}, {"unit:renderlab-api": "API is failed"}, {}, 1000)
        self.assertEqual(mail["subject"], "RenderLab: 1 problem")
        self.assertIn("API is failed", mail["text"])
        mail, s = al.plan(s, {"unit:renderlab-api": "API is failed"}, {}, 1000 + 600)
        self.assertIsNone(mail)  # no repeat every 2 minutes
        mail, s = al.plan(s, {"unit:renderlab-api": "API is failed"}, {}, 1000 + al.REMIND_S)
        self.assertIn("STILL BROKEN", mail["text"])
        mail, s = al.plan(s, {}, {}, 1000 + al.REMIND_S + 120)
        self.assertEqual(mail["subject"], "RenderLab: all clear")
        self.assertIn("FIXED", mail["text"])
        self.assertEqual(s["conditions"], {})

    def test_render_errors_sent_once(self):
        ev = {"render:t1": "GPU render failed (pool face)"}
        mail, s = al.plan({}, {}, ev, 1000)
        self.assertEqual(mail["subject"], "RenderLab: 1 GPU render error")
        mail, s = al.plan(s, {}, ev, 1120)
        self.assertIsNone(mail)
        mail, s = al.plan(s, {}, {}, 90000)  # aged out of the 24 h window: forgotten, no email
        self.assertIsNone(mail)
        self.assertEqual(s["events"], [])

    def test_email_has_no_ids_or_owners(self):
        mail, _ = al.plan({}, {"jobs:uncertain": "2 job(s) need recovery"}, {"render:abc123": "GPU render lost (pool face)"}, 5)
        self.assertNotIn("abc123", mail["text"])
        self.assertNotIn("supabase:", mail["text"])


class Traffic(unittest.TestCase):
    @staticmethod
    def line(ts, status=200, dur=0.05, uri="/v1/jobs"):
        import json
        return json.dumps({"ts": ts, "status": status, "duration": dur, "request": {"uri": uri}})

    def test_quiet_when_healthy_or_too_few(self):
        now = 10_000
        self.assertEqual(al.traffic_problems([self.line(now - 5) for _ in range(50)], now), {})
        self.assertEqual(al.traffic_problems([self.line(now - 5, 500, 9) for _ in range(10)], now), {})

    def test_errors_and_slow(self):
        now = 10_000
        lines = [self.line(now - 5) for _ in range(80)] + [self.line(now - 5, 502, 3.0) for _ in range(20)]
        got = al.traffic_problems(lines, now)
        self.assertIn("20 of 100", got["api:errors"])
        self.assertIn("api:slow", got)

    def test_ignores_old_health_and_garbage(self):
        now = 10_000
        lines = ([self.line(now - 5000, 500) for _ in range(50)] + [self.line(now - 5, 500, uri="/health") for _ in range(50)]
                 + ["not json", "{}"])
        self.assertEqual(al.traffic_problems(lines, now), {})


class Units(unittest.TestCase):
    def test_inactive_daemon_and_failed_oneshot(self):
        def run(cmd, **kw):
            unit = cmd[-1]
            if cmd[1] == "is-active":
                return subprocess.CompletedProcess(cmd, 0, stdout="failed\n" if unit == "renderlab-writer" else "active\n")
            return subprocess.CompletedProcess(cmd, 0 if unit == "renderlab-backup" else 1)
        got = al.unit_problems(al.ROLES["api"], run=run)
        self.assertEqual(got, {"unit:renderlab-writer": "job writer is failed",
                               "unit:renderlab-backup": "hourly history backup: last run failed"})


if __name__ == "__main__":
    unittest.main()
