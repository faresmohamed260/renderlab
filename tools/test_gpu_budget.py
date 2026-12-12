"""Spend guard (P3 item 5): worst-case admission, billing lag, unexpected containers, live-container refusal."""
import unittest

import gpu_budget as g


def ledger(cap=0.40):
    return {"cap": cap, "baseline": 0.856, "tests": []}


class GpuBudget(unittest.TestCase):
    def test_rate_matches_the_run_2_bill(self):
        # hour 14:00: A10G 0.2794 + memory 0.0723 + CPU 0.0534 over the same ~1018 container-seconds
        self.assertAlmostEqual(g.RATE_PER_S * 1018, 0.4051, delta=0.002)

    def test_worst_case_must_fit_before_a_test_starts(self):
        led = ledger()
        ok, _ = g.admit(led, "K1", 1, 60, 115, billed_now=0.856)
        self.assertTrue(ok)
        g.settle(led, "K1", 1, 74)
        while True:
            ok, why = g.admit(led, f"T{len(led['tests'])}", 1, 120, 80, billed_now=0.856)
            if not ok:
                break
            g.settle(led, led["tests"][-1]["name"], 1, 200)
        self.assertIn("refused", why)
        self.assertLessEqual(g.spent(led, 0.856), led["cap"])  # never over, by construction

    def test_billing_lag_uses_our_own_charges_when_the_bill_is_behind(self):
        led = ledger()
        g.admit(led, "A", 2, 120, 80, billed_now=0.856)
        g.settle(led, "A", 2, 250)
        self.assertGreater(g.spent(led, billed_now=0.856), 0.2)  # bill shows nothing yet; charges count
        self.assertAlmostEqual(g.spent(led, billed_now=0.856 + 0.39), 0.39)  # bill caught up and is higher

    def test_unexpected_container_is_charged_and_flagged(self):
        led = ledger()
        g.admit(led, "G6", 1, 120, 80, billed_now=0.856)
        t = g.settle(led, "G6", 2, 200)  # run 2: fallback started a second container
        self.assertEqual(t["unexpected_containers"], 1)
        self.assertGreater(t["charged"], t["worst"])

    def test_a_running_container_blocks_the_next_test(self):
        ok, why = g.admit(ledger(), "X", 1, 60, 60, billed_now=0.856, live=1)
        self.assertFalse(ok)
        self.assertIn("still running", why)

    def test_short_test_is_still_charged_its_worst_case(self):
        led = ledger()
        g.admit(led, "S", 1, 60, 30, billed_now=0.856)
        t = g.settle(led, "S", 1, 5)
        self.assertEqual(t["charged"], t["worst"])


if __name__ == "__main__":
    unittest.main()
