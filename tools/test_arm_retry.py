"""P4 Arm retry guards: offline only (no Oracle SDK, no network)."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("arm_retry", Path(__file__).resolve().parent.parent / "deploy/oracle/arm_retry.py")
ar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ar)


class ArmRetryGuards(unittest.TestCase):
    def test_only_the_free_arm_shape_passes(self):
        ar.check_free("VM.Standard.A1.Flex", 2, 12)
        ar.check_free("VM.Standard.A1.Flex", 4, 24)
        for shape, ocpus, mem in (("VM.Standard.E5.Flex", 1, 12), ("VM.Standard.A1.Flex", 5, 24),
                                  ("VM.Standard.A1.Flex", 2, 32), ("VM.Standard.E2.1.Micro", 1, 1)):
            with self.assertRaises(SystemExit):
                ar.check_free(shape, ocpus, mem)

    def test_configured_size_is_free(self):
        self.assertEqual(ar.SHAPE, "VM.Standard.A1.Flex")
        self.assertLessEqual(ar.OCPUS, ar.FREE_MAX[0])
        self.assertLessEqual(ar.MEMORY_GB, ar.FREE_MAX[1])

    def test_capacity_errors_retry_others_stop(self):
        self.assertTrue(ar.is_capacity_error("Out of capacity for shape VM.Standard.A1.Flex in availability domain AD-1."))
        self.assertTrue(ar.is_capacity_error("Out of host capacity."))
        self.assertFalse(ar.is_capacity_error("NotAuthorizedOrNotFound"))
        self.assertFalse(ar.is_capacity_error(None))


if __name__ == "__main__":
    unittest.main()
