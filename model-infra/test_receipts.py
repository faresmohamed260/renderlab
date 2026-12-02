"""Unit tests of the completion receipt layer (no GPU required)."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("gateway", Path(__file__).parent / "gateway.py")
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)

JOB = "12345678-1234-1234-1234-123456789abc"

class Receipts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original = gateway.RECEIPTS
        gateway.RECEIPTS = Path(self.temp.name)
    def tearDown(self):
        gateway.RECEIPTS = self.original
        self.temp.cleanup()
    def test_complete_roundtrip(self):
        record = {"id": JOB, "status": "succeeded", "outputs": [{"url": "http://127.0.0.1:8189/api/v2/assets/abc/content"}]}
        self.assertTrue(gateway.save_receipt(record))
        self.assertEqual(gateway.read_receipt(JOB), record)
    def test_expired_cannot_overwrite_completed(self):
        self.assertTrue(gateway.save_receipt({"id": JOB, "status": "succeeded"}))
        self.assertFalse(gateway.save_receipt({"id": JOB, "status": "expired"}))
        self.assertEqual(gateway.read_receipt(JOB)["status"], "succeeded")
    def test_pending_not_final(self):
        self.assertFalse(gateway.save_receipt({"id": JOB, "status": "running"}))
        self.assertIsNone(gateway.read_receipt(JOB))
    def test_canceled_retained(self):
        self.assertTrue(gateway.save_receipt({"id": JOB, "status": "canceled"}))
        self.assertEqual(gateway.read_receipt(JOB)["status"], "canceled")
    def test_invalid_id(self):
        with self.assertRaises(ValueError):
            gateway.receipt_path("../../other")

if __name__ == "__main__":
    unittest.main()
