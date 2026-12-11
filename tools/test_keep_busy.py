"""B5 keep-busy logic: offline only."""
import importlib.util
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("keep_busy", HERE.parent / "deploy/oracle/keep_busy.py")
kb = importlib.util.module_from_spec(spec)
sys.modules["keep_busy"] = kb
spec.loader.exec_module(kb)


class KeepBusyTests(unittest.TestCase):
    def test_usage_excludes_and_includes_steal(self):
        before = kb.read_stat("cpu  100 0 100 800 0 0 0 0 0 0")
        after = kb.read_stat("cpu  300 0 100 1000 0 0 0 100 0 0")   # +200 user, +200 idle, +100 steal
        self.assertEqual(kb.usage(before, after), (40.0, 60.0))

    def test_burn_window_and_real_work_skip(self):
        self.assertTrue(kb.should_burn(0, 0.0))
        self.assertTrue(kb.should_burn(kb.BURN_MINUTES - 1, 10.0))
        self.assertFalse(kb.should_burn(kb.BURN_MINUTES, 0.0))
        self.assertFalse(kb.should_burn(0, kb.REAL_WORK))

    def test_burn_share_clears_oracle_p95_with_margin(self):
        self.assertGreater(kb.BURN_MINUTES / 60, 0.05 * 3)   # at least 3x the 5% of samples p95 needs

    def test_report_p95(self):
        now = 1_000_000
        lines = [f"{now - 60 * i} {25.0 if i % 4 == 0 else 1.0} 30.0" for i in range(100)]
        lines.append(f"{now - 8 * 86400} 99 99")                  # outside the 7-day window
        r = kb.report(lines, now)
        self.assertEqual(r["samples"], 100)
        self.assertEqual(r["p95_cpu"], 25.0)
        self.assertTrue(r["safe"])
        self.assertEqual(kb.report([], now), {"samples": 0})


if __name__ == "__main__":
    unittest.main()
