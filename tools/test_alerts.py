"""P2 alert decisions: offline only (no systemd, network, database or email)."""
import importlib.util
import subprocess
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("alerts", Path(__file__).resolve().parent.parent / "deploy/oracle/alerts.py")
al = importlib.util.module_from_spec(spec)
spec.loader.exec_module(al)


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
