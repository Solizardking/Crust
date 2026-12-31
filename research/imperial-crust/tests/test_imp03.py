# SPDX-License-Identifier: Apache-2.0
"""IMP-03 tests for the independent Fraction-based reference.

Fictional records only. Run from the repository root:
    python3 research/imperial-crust/tests/test_imp03.py -v
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "python"))

import imp03_reference as ref  # noqa: E402

USD = ref.MICRO_PER_USD


class WorkedExamples(unittest.TestCase):
    def test_fee_example(self):
        # $10,000 at 1 bp -> $1.
        self.assertEqual(ref.fee_micro(10_000 * USD, 1), 1_000_000)

    def test_funding_example(self):
        # $20,000 at 0.001%/hour (rate_e9 10000) for 24h -> $4.80.  # pragma: allowlist secret
        self.assertEqual(ref.funding_hourly_micro(20_000 * USD, 10_000), 200_000)
        self.assertEqual(ref.funding_micro_twostep(20_000 * USD, 10_000, 86_400), 4_800_000)
        self.assertEqual(ref.funding_micro_exact(20_000 * USD, 10_000, 86_400), 4_800_000)


class FloorAndBoundaries(unittest.TestCase):
    def test_zero_and_one_unit(self):
        self.assertEqual(ref.fee_micro(0, 1), 0)
        self.assertEqual(ref.fee_micro(1, 1), 0)  # floor, never rounds up
        self.assertEqual(ref.fee_micro(9_999, 1), 0)
        self.assertEqual(ref.fee_micro(10_000, 1), 1)

    def test_fee_floor_discards_remainder(self):
        # 15.000001 USD at 1 bp: exact 1500.0001 micro, floored to 1500.  # pragma: allowlist secret
        self.assertEqual(ref.fee_micro(15_000_001, 1), 1_500)

    def test_largest_u64_notional(self):
        self.assertEqual(ref.fee_micro(ref.U64_MAX, 100), ref.U64_MAX // 100)

    def test_overflow_and_bounds_refused(self):
        with self.assertRaises(ValueError):
            ref.fee_micro(ref.U64_MAX + 1, 1)
        with self.assertRaises(ValueError):
            ref.fee_micro(10_000 * USD, 101)
        with self.assertRaises(ValueError):
            ref.builder_fee_micro(10_000 * USD, 11)
        with self.assertRaises(ValueError):
            ref.fee_micro(-1, 1)
        with self.assertRaises(TypeError):
            ref.fee_micro(1.5, 1)


class TwoStepFunding(unittest.TestCase):
    def test_twostep_never_above_exact(self):
        for notional in (0, 1, 999_999, 1_999_999, 15_000_001, 20_000 * USD):
            for seconds in (0, 1, 3599, 3600, 86_400):  # pragma: allowlist secret
                self.assertLessEqual(
                    ref.funding_micro_twostep(notional, 10_000, seconds),
                    ref.funding_micro_exact(notional, 10_000, seconds),
                )

    def test_twostep_divergence_is_documented(self):
        # Hourly floor discards 0.99999 micro/h; over 24h the two-step  # pragma: allowlist secret
        # amount is 456 micro vs 479 micro single-step exact.
        self.assertEqual(ref.funding_hourly_micro(1_999_999, 10_000), 19)
        self.assertEqual(ref.funding_micro_twostep(1_999_999, 10_000, 86_400), 456)
        self.assertEqual(ref.funding_micro_exact(1_999_999, 10_000, 86_400), 479)

    def test_sub_hour_and_zero_hold(self):
        self.assertEqual(ref.funding_micro_twostep(20_000 * USD, 10_000, 0), 0)
        self.assertEqual(ref.funding_micro_twostep(20_000 * USD, 10_000, 1800), 100_000)  # pragma: allowlist secret


class DisplayReconciliation(unittest.TestCase):
    def test_cents_plus_remainder_reconstructs(self):
        for amount in (0, 1, 9_999, 10_000, 10_001, 1_500, 4_800_000, ref.U64_MAX):
            cents, remainder = ref.display_split(amount)
            self.assertLess(remainder, 10_000)
            self.assertEqual(ref.reconcile_micro(cents, remainder), amount)

    def test_remainder_bound_enforced(self):
        with self.assertRaises(ValueError):
            ref.reconcile_micro(1, 10_000)


class MissingFunding(unittest.TestCase):
    def test_absent_and_null_stay_unavailable(self):
        base = {"notional_micro": 10_000 * USD, "hold_seconds": 3600}  # pragma: allowlist secret
        self.assertEqual(ref.funding_display(base)["state"], "unavailable")
        self.assertIsNone(ref.funding_display(base)["amount_micro"])
        null_rate = dict(base, rate_e9=None)
        self.assertEqual(ref.funding_display(null_rate)["state"], "unavailable")
        null_hold = {"notional_micro": 10_000 * USD, "rate_e9": 10_000,
                     "hold_seconds": None}
        self.assertEqual(ref.funding_display(null_hold)["state"], "unavailable")

    def test_present_zero_rate_is_a_real_zero(self):
        out = ref.funding_display({"notional_micro": 10_000 * USD,
                                   "rate_e9": 0, "hold_seconds": 3600})  # pragma: allowlist secret
        self.assertEqual(out["state"], "present")
        self.assertEqual(out["amount_micro"], 0)
        self.assertEqual(out["reconciled_micro"], 0)


if __name__ == "__main__":
    unittest.main()
