#!/usr/bin/env python3
"""CA-03 tests: generated .crust parses, type-checks, and executes in
Crust's real parser/typechecker/interpreter (compiler.interp), matching
the pinned itertools semantics recorded in receipt.json and the Rust
differential output (differential-raw-output.txt, produced by harness/).
"""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]  # repo root when placed at research/crust-anything/ca03-itertools
sys.path.insert(0, str(ROOT))

from compiler.interp import call, load_module  # noqa: E402
from compiler.parser import parse_source  # noqa: E402
from compiler.typecheck import check_module  # noqa: E402

SOURCE = (HERE / "generated" / "itertools_core.crust").read_text()
RECEIPT = json.loads((HERE / "receipt.json").read_text())
MAX = 2**64 - 1
VALUES = [0, 1, 2, 3, 4, 10, 2**32 - 1, 2**32, 2**63, MAX - 1, MAX]


def sat_add(a, b):
    return min(MAX, a + b)


def sat_mul(a, b):
    return min(MAX, a * b)


class Ca03Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_module(SOURCE)

    def c(self, name, *args):
        return call(self.module, name, *args)

    def test_typechecks_and_counts(self):
        check_module(parse_source(SOURCE))
        self.assertEqual(RECEIPT["supported_rust_bodies"], 12)
        self.assertEqual(RECEIPT["hand_ported_bodies_counted"], 0)
        self.assertEqual(
            RECEIPT["inventory_fn_bodies"],
            RECEIPT["supported_rust_bodies"] + RECEIPT["blocked_fn_bodies"],
        )
        self.assertEqual(
            sum(RECEIPT["blocked_by_reason"].values()),
            RECEIPT["blocked_fn_bodies"],
        )

    def test_size_hint_add(self):
        for a in VALUES:
            for b in VALUES:
                self.assertEqual(self.c("size_hint_add_low", a, b), sat_add(a, b))
                for ap in (False, True):
                    for bp in (False, True):
                        present = ap and bp and a + b <= MAX
                        self.assertEqual(
                            self.c("size_hint_add_hi_present", ap, a, bp, b), present)
                        self.assertEqual(
                            self.c("size_hint_add_hi", ap, a, bp, b),
                            a + b if present else 0)

    def test_size_hint_scalars(self):
        for v in VALUES:
            for x in VALUES:
                self.assertEqual(self.c("size_hint_add_scalar_low", v, x), sat_add(v, x))
                self.assertEqual(self.c("size_hint_sub_scalar_low", v, x), max(0, v - x))
                for p in (False, True):
                    self.assertEqual(
                        self.c("size_hint_add_scalar_hi_present", p, v, x),
                        p and v + x <= MAX)
                    self.assertEqual(
                        self.c("size_hint_sub_scalar_hi_present", p, v, x), p)
                    self.assertEqual(
                        self.c("size_hint_sub_scalar_hi", p, v, x),
                        max(0, v - x) if p else 0)

    def test_size_hint_mul(self):
        # Upstream unit-test cases from src/size_hint.rs::mul_size_hints
        self.assertEqual(self.c("size_hint_mul_low", 3, 3), 9)
        self.assertEqual(self.c("size_hint_mul_hi", True, 4, True, 4), 16)
        self.assertEqual(self.c("size_hint_mul_low", 3, MAX), MAX)
        self.assertFalse(self.c("size_hint_mul_hi_present", True, 4, False, 0))
        self.assertEqual(self.c("size_hint_mul_low", 3, 0), 0)
        self.assertTrue(self.c("size_hint_mul_hi_present", False, 0, True, 0))
        self.assertEqual(self.c("size_hint_mul_hi", False, 0, True, 0), 0)
        for a in VALUES:
            for b in VALUES:
                self.assertEqual(self.c("size_hint_mul_low", a, b), sat_mul(a, b))
                for ap in (False, True):
                    for bp in (False, True):
                        if ap and bp:
                            present = a * b <= MAX
                        elif ap:
                            present = a == 0
                        elif bp:
                            present = b == 0
                        else:
                            present = False
                        self.assertEqual(
                            self.c("size_hint_mul_hi_present", ap, a, bp, b), present,
                            (ap, a, bp, b))
                        self.assertEqual(
                            self.c("size_hint_mul_hi", ap, a, bp, b),
                            a * b if (ap and bp and present) else 0)

    def test_size_hint_max_min(self):
        for a in VALUES:
            for b in VALUES:
                self.assertEqual(self.c("size_hint_max_low", a, b), max(a, b))
                self.assertEqual(self.c("size_hint_min_low", a, b), min(a, b))
                for ap in (False, True):
                    for bp in (False, True):
                        self.assertEqual(
                            self.c("size_hint_max_hi_present", ap, bp), ap and bp)
                        self.assertEqual(
                            self.c("size_hint_max_hi", ap, a, bp, b),
                            max(a, b) if ap and bp else 0)
                        self.assertEqual(
                            self.c("size_hint_min_hi_present", ap, bp), ap or bp)
                        want = min(a, b) if ap and bp else a if ap else b if bp else 0
                        self.assertEqual(
                            self.c("size_hint_min_hi", ap, a, bp, b), want)

    def test_position_and_repeatn(self):
        for f in (False, True):
            for last in (False, True):
                self.assertEqual(self.c("position_is_exactly_one", f, last), f and last)
                self.assertEqual(self.c("position_is_middle", f, last),
                                 not f and not last)
                self.assertEqual(self.c("position_is_first", f, last), f)
                self.assertEqual(self.c("position_is_last", f, last), last)
        for n in [0, 1, 2, 3, 10, MAX]:
            self.assertEqual(self.c("repeatn_next_n", n), n - 1 if n > 1 else 0)
            self.assertEqual(self.c("repeatn_size_hint_low", n), n)
            self.assertEqual(self.c("repeatn_size_hint_hi", n), n)

    def test_rust_differential_output(self):
        """Every line of the pinned-Rust harness output must match Crust."""
        raw = (HERE / "differential-raw-output.txt").read_text().splitlines()
        checked = 0
        for line in raw:
            parts = line.split()
            kind = parts[0]
            if kind == "add":
                _, al, ap, ah, bl, bp, bh, low, hp, hi = parts
                ap, bp = ap == "1", bp == "1"
                self.assertEqual(self.c("size_hint_add_low", int(al), int(bl)), int(low))
                self.assertEqual(
                    self.c("size_hint_add_hi_present", ap, int(ah), bp, int(bh)),
                    hp == "1")
                self.assertEqual(
                    self.c("size_hint_add_hi", ap, int(ah), bp, int(bh)), int(hi))
            elif kind == "mul":
                _, al, ap, ah, bl, bp, bh, low, hp, hi = parts
                ap, bp = ap == "1", bp == "1"
                self.assertEqual(self.c("size_hint_mul_low", int(al), int(bl)), int(low))
                self.assertEqual(
                    self.c("size_hint_mul_hi_present", ap, int(ah), bp, int(bh)),
                    hp == "1")
                self.assertEqual(
                    self.c("size_hint_mul_hi", ap, int(ah), bp, int(bh)), int(hi))
            elif kind == "max":
                _, al, ap, ah, bl, bp, bh, low, hp, hi = parts
                ap, bp = ap == "1", bp == "1"
                self.assertEqual(self.c("size_hint_max_low", int(al), int(bl)), int(low))
                self.assertEqual(
                    self.c("size_hint_max_hi_present", ap, bp), hp == "1")
                self.assertEqual(
                    self.c("size_hint_max_hi", ap, int(ah), bp, int(bh)), int(hi))
            elif kind == "min":
                _, al, ap, ah, bl, bp, bh, low, hp, hi = parts
                ap, bp = ap == "1", bp == "1"
                self.assertEqual(self.c("size_hint_min_low", int(al), int(bl)), int(low))
                self.assertEqual(
                    self.c("size_hint_min_hi_present", ap, bp), hp == "1")
                self.assertEqual(
                    self.c("size_hint_min_hi", ap, int(ah), bp, int(bh)), int(hi))
            elif kind == "add_scalar":
                _, low_in, p, hi_in, x, low, hp, hi = parts
                p = p == "1"
                self.assertEqual(
                    self.c("size_hint_add_scalar_low", int(low_in), int(x)), int(low))
                self.assertEqual(
                    self.c("size_hint_add_scalar_hi_present", p, int(hi_in), int(x)),
                    hp == "1")
                self.assertEqual(
                    self.c("size_hint_add_scalar_hi", p, int(hi_in), int(x)), int(hi))
            elif kind == "sub_scalar":
                _, low_in, p, hi_in, x, low, hp, hi = parts
                p = p == "1"
                self.assertEqual(
                    self.c("size_hint_sub_scalar_low", int(low_in), int(x)), int(low))
                self.assertEqual(
                    self.c("size_hint_sub_scalar_hi_present", p, int(hi_in), int(x)),
                    hp == "1")
                self.assertEqual(
                    self.c("size_hint_sub_scalar_hi", p, int(hi_in), int(x)), int(hi))
            elif kind == "position":
                _, f, last, exactly, middle = parts
                f, last = f == "1", last == "1"
                self.assertEqual(self.c("position_is_exactly_one", f, last),
                                 exactly == "1")
                self.assertEqual(self.c("position_is_middle", f, last), middle == "1")
            elif kind == "repeatn":
                _, n, count, low, hi = parts
                # remaining-count transition iterated n times reaches 0,
                # and size_hint is exactly (n, Some(n))
                self.assertEqual(self.c("repeatn_size_hint_low", int(n)), int(low))
                self.assertEqual(self.c("repeatn_size_hint_hi", int(n)), int(hi))
                remaining, steps = int(n), 0
                while remaining > 0:
                    remaining = self.c("repeatn_next_n", remaining)
                    steps += 1
                self.assertEqual(steps, int(count))
            else:
                self.fail(f"unknown differential line: {line}")
            checked += 1
        self.assertGreater(checked, 1000)

    def test_negative_control(self):
        # Mutated semantics must change results: tests are not vacuous.
        mutated = load_module(SOURCE.replace(
            "if a > U64_MAX - b { U64_MAX }", "if a > U64_MAX - b { 0 }", 1))
        self.assertEqual(call(mutated, "size_hint_add_low", MAX, 1), 0)
        self.assertEqual(self.c("size_hint_add_low", MAX, 1), MAX)
        mutated2 = load_module(SOURCE.replace(
            "if n > 1 { n - 1 } else { 0 }", "if n > 1 { n } else { 0 }", 1))
        self.assertEqual(call(mutated2, "repeatn_next_n", 5), 5)
        self.assertEqual(self.c("repeatn_next_n", 5), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
