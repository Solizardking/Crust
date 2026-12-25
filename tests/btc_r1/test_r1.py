"""Offline native tests, including cases without a Rust amount representation."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
if __package__:
    from . import replay
else:
    sys.path.insert(0, str(HERE.parents[1]))
    import replay
from compiler.interp import call

MODULE = replay.load_amounts()
MAX = replay.LIMIT
U64_MAX = replay.INVALID
BOUNDARIES = (0, 1, MAX - 1, MAX, MAX + 1, U64_MAX)


class NativeAmounts(unittest.TestCase):
    def test_exact_units(self):
        for unit, scale in enumerate((1, 100, 100_000, 1_000_000, 100_000_000)):
            self.assertEqual(call(MODULE, "sats_per_unit", unit), scale)
            for sats in BOUNDARIES + (scale - 1, scale, scale + 1, 123_456_789):
                whole, rem = divmod(sats, scale)
                expected = (whole, rem) if sats <= MAX else (U64_MAX, U64_MAX)
                self.assertEqual(call(MODULE, "whole_units", unit, sats), expected[0])
                self.assertEqual(call(MODULE, "leftover_sats", unit, sats), expected[1])
                self.assertEqual(call(MODULE, "to_sats", unit, whole, rem),
                                 sats if sats <= MAX else U64_MAX)
            # Noncanonical or unbounded components must never reach a trapping operation.
            for whole, rem in [(0, scale), (0, U64_MAX), (U64_MAX, 0)]:
                self.assertEqual(call(MODULE, "to_sats", unit, whole, rem), U64_MAX)
        for unit in (5, U64_MAX):
            self.assertEqual(call(MODULE, "sats_per_unit", unit), 0)
            self.assertEqual(call(MODULE, "to_sats", unit, 0, 0), U64_MAX)
            self.assertEqual(call(MODULE, "whole_units", unit, 1), U64_MAX)
            self.assertEqual(call(MODULE, "leftover_sats", unit, 1), U64_MAX)

    def test_exact_arithmetic(self):
        for a in BOUNDARIES:
            for b in BOUNDARIES:
                self.assertEqual(call(MODULE, "sum_sats", a, b), a + b if a + b <= MAX else U64_MAX)
                self.assertEqual(call(MODULE, "difference_sats", a, b),
                                 a - b if b <= a <= MAX else U64_MAX)

    def test_mismatches_fail(self):
        # A mismatched scalar, a truncated reference, or an extra row must fail.
        fixture = [("sat 1", "1", "1")]
        for out in (b"2\n", b"", b"1\n1\n"):
            with self.assertRaises(ValueError):
                replay.check(fixture, out)


if __name__ == "__main__":
    unittest.main()
