"""Dashboard B4/B5 verdict: offline only (no SSH)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import status_data as sd  # noqa: E402

GOOD = {"samples": 10080, "days": 7.0, "p95_cpu": 23.0}


class SafetyLevelTests(unittest.TestCase):
    def test_all_good(self):
        self.assertEqual(sd.safety_level("success", 0.5, {"api": GOOD, "prompt": GOOD})[0], "ok")

    def test_still_building_record_is_warn(self):
        young = {"samples": 90, "days": 0.1, "p95_cpu": 22.7}
        self.assertEqual(sd.safety_level("success", 0.5, {"api": young, "prompt": GOOD})[0], "warn")

    def test_stale_or_failed_backup_is_bad(self):
        self.assertEqual(sd.safety_level("success", 3, {"api": GOOD})[0], "bad")
        self.assertEqual(sd.safety_level("exit-code", 0.2, {"api": GOOD})[0], "bad")

    def test_below_line_or_silent_is_bad(self):
        low = {"samples": 2000, "days": 1.4, "p95_cpu": 18.0}
        self.assertEqual(sd.safety_level("success", 0.5, {"api": low})[0], "bad")
        self.assertEqual(sd.safety_level("success", 0.5, {"api": None})[0], "bad")


if __name__ == "__main__":
    unittest.main()
