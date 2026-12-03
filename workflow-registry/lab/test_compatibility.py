"""Only real measured rows become compatibility evidence."""
import unittest
from compatibility import add_run


class CompatibilityTests(unittest.TestCase):
    def test_unknown_gpu_is_not_inferred(self):
        doc = {"version": 1, "measurements": {}}
        add_run(doc, "run-a", {"gpu": "A10", "started": "today"}, [
            {"id": "generate", "app": "fibo-generate", "variant": "full",
             "status": "ok", "peak_vram_gb": 12.97, "seconds": 16.4}])
        self.assertEqual(len(doc["measurements"]), 1)
        self.assertEqual(next(iter(doc["measurements"].values()))["gpu"], "A10")
        with self.assertRaises(ValueError):
            add_run(doc, "run-b", {}, [])


if __name__ == "__main__":
    unittest.main()

