"""P4 load-test math: offline only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import load_test as lt  # noqa: E402


class LoadTestMath(unittest.TestCase):
    def test_percentiles(self):
        self.assertEqual(lt.pct(list(range(1, 101)), 95), 95)
        self.assertEqual(lt.pct([0.2], 50), 0.2)
        self.assertIsNone(lt.pct([], 95))

    def test_server_timing(self):
        self.assertEqual(lt.server_ms("app;dur=12.5"), 12.5)
        self.assertIsNone(lt.server_ms(None))
        self.assertIsNone(lt.server_ms("db;dur=3"))

    def test_summary_flags_targets_and_errors(self):
        r = lt.Results()
        for _ in range(20):
            r.add("library", 0.2, 100)
            r.add("thumbnail", 0.4)
        r.add("status", 0, error="HTTPError 503")
        rows = {x["measure"]: x for x in r.summary()["rows"]}
        self.assertTrue(rows["library"]["meets"])
        self.assertEqual(rows["library"]["server_p95"], 0.1)
        self.assertFalse(rows["thumbnail"]["meets"])
        self.assertEqual(rows["status"]["errors"], 1)
        self.assertFalse(rows["status"]["meets"])


if __name__ == "__main__":
    unittest.main()
