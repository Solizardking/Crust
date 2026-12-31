# SPDX-License-Identifier: Apache-2.0
"""Small witness cases and negative controls for the independent comparison."""
from itertools import permutations
import unittest

from review import additional, measure, original, reference


class ConformanceTests(unittest.TestCase):
    def test_distinct_inputs(self):
        old, new = set(original()), set(additional())
        self.assertEqual((len(old), len(new)), (6144, 96))
        self.assertTrue(old.isdisjoint(new))

    def test_witnesses(self):
        for times, expected in [
            ((95, 100, 5), True), ((94, 100, 5), False), ((101, 100, 5), False),
            ((100, 100, 0), True), ((0, 100, 101), True),
        ]:
            self.assertIs(reference("observation_fresh", times), expected)
        for values in permutations((9, 2, 9)):
            self.assertEqual(reference("median_three", values), 9)
        for pair in ((9, 2), (2, 9)):
            self.assertEqual(reference("display_spread", pair), 7)

    def test_bad_results_are_detected_on_either_path(self):
        # Strict expiry, missing future check, middle input, signed spread,
        # and a Python integer standing in for a Boolean.
        for name, args, wrong in [
            ("observation_fresh", (95, 100, 5), False),
            ("observation_fresh", (101, 100, 5), True),
            ("median_three", (9, 2, 9), 2),
            ("display_spread", (2, 9), -7),
            ("observation_fresh", (100, 100, 0), 1),
        ]:
            for path in ("interpreter", "python"):
                with self.subTest(name=name, args=args, path=path):
                    paths = dict.fromkeys(("interpreter", "python"), reference)
                    paths[path] = lambda fn, values: wrong
                    with self.assertRaisesRegex(ValueError, f"^{path} {name}"):
                        measure([(name, args)], paths)
