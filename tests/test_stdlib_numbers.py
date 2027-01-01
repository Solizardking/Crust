"""stdlib/math.crust and stdlib/solana_types.crust against exact arithmetic: interpreted, compiled to Python, and as Solana programs."""
import random
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "sdk/python")]
from tests.test_stdlib import BothBackends, load_stdlib  # noqa: E402

MAX = 2**64 - 1
EDGES = (0, 1, 2, 3, 9999, 10000, 10001, 10**9 - 1, 10**9, 10**9 + 1, 2**32, 2**63, MAX - 1, MAX)


def up(a, b):
    return -(-a // b) if b else None


def fee_up(amount, bps):
    """Rounded up. The source says that it stops when (amount % 10000) * bps does not fit."""
    return up(amount * bps, 10000) if (amount % 10000) * bps <= MAX else None


# What each function should give, as whole numbers without a limit. None, or a number outside u64, means that it has to stop.
MATH = {
    "mul_div_down": (3, lambda a, b, c: a * b // c if c else None),
    "ceil_div": (2, up),
    "abs_diff": (2, lambda a, b: abs(a - b)),
    "clamp": (3, lambda x, lo, hi: max(lo, min(x, hi)) if lo <= hi else lo if x < lo else hi),
    "bps_fee_down": (2, lambda amount, bps: amount * bps // 10000),
    "bps_fee_up": (2, fee_up),
    "amount_after_fee": (2, lambda amount, bps: None if fee_up(amount, bps) is None or fee_up(amount, bps) > MAX else amount - fee_up(amount, bps)),
}
UNITS = {
    "lamports_per_sol": (0, lambda: 10**9), "spl_mint_len": (0, lambda: 82), "spl_token_account_len": (0, lambda: 165), "pubkey_len": (0, lambda: 32),
    "sol_whole": (1, lambda n: n // 10**9), "sol_remainder_lamports": (1, lambda n: n % 10**9), "lamports_from_sol_whole": (1, lambda n: n * 10**9),
    "is_valid_display_decimals": (1, lambda n: n <= 18), "is_valid_mint_decimals_field": (1, lambda n: n <= 255),
}


def inputs(count, many=400):
    r = random.Random(count)
    some = [tuple(r.choice(EDGES) for _ in range(count)) for _ in range(many // 2)]
    return some + [tuple(r.randrange(2 ** r.randrange(1, 65)) for _ in range(count)) for _ in range(many // 2)] if count else [()]


def expected(want):
    return "trap" if want is None or not 0 <= want <= MAX else want


class Numbers(unittest.TestCase):
    def compare(self, name, table):
        both = BothBackends(*load_stdlib(name))
        for fn, (count, exact) in table.items():
            stopped = 0
            for args in inputs(count):
                kind, *value = both(fn, *args)
                want = expected(exact(*args))
                self.assertEqual("trap" if kind == "trap" else value[0], want, (fn, args))
                stopped += want == "trap"
            self.assertLess(stopped, len(inputs(count)), fn)      # not only refusals

    def test_math(self):
        self.compare("math", MATH)

    def test_solana_types(self):
        self.compare("solana_types", UNITS)
        for decimals in (0, 18, 19, 255, 256):
            self.assertEqual(BothBackends(*load_stdlib("solana_types"))("is_valid_display_decimals", decimals), ("ok", decimals <= 18))

    def test_every_function_is_in_a_table(self):
        import re
        for name, table in (("math", MATH), ("solana_types", UNITS)):
            self.assertEqual(set(re.findall(r"^fn (\w+)", (ROOT / f"stdlib/{name}.crust").read_text(encoding="utf-8"), re.M)), set(table))

    def test_the_rounding_of_a_fee(self):
        both = BothBackends(*load_stdlib("math"))
        for amount, bps in [(1, 1), (10000, 25), (10001, 25), (999_999, 30), (MAX, 10000), (0, 30)]:
            (_, down), (_, high), (_, rest) = (both(f, amount, bps) for f in ("bps_fee_down", "bps_fee_up", "amount_after_fee"))
            self.assertIn(high - down, (0, 1))
            self.assertEqual(high == down, amount * bps % 10000 == 0)
            self.assertEqual(rest + high, amount)

    @unittest.skipUnless(find_spec("solders"), "needs the test VM")
    def test_the_same_inside_a_solana_program(self):
        from crust_sdk.programs import build
        from crust_sdk.vm import LocalVm
        for name, table in (("math", MATH), ("solana_types", UNITS)):
            use = f"use std::{name}::{{{', '.join(table)}}};\n"
            calls = []
            for fn, (count, _) in table.items():
                names = ("a", "b", "c")[:count]
                value = f"{fn}({', '.join(names)})"
                calls.append(f"instruction run_{fn}(cell: mut Cell{''.join(f', {n}: u64' for n in names)}) {{ cell.answer = {f'if {value} {{ 1 }} else {{ 0 }}' if fn.startswith('is_') else value}; }}")
            made = build(f"program numbers;\n{use}account Cell {{ answer: u64 }}\ninstruction open(cell: new Cell) {{ cell.answer = 0; }}\n" + "\n".join(calls))
            vm = LocalVm(made)
            cell = vm.address("cell")
            vm._put(cell, 10**9, bytes(vm.app.space("Cell")), vm.app.program_id)
            self.assertTrue(vm.send(vm.app.instruction("open", {"cell": cell})).ok)
            for fn, (count, exact) in table.items():
                for args in inputs(count, 60):
                    got = vm.send(vm.app.instruction(f"run_{fn}", {"cell": cell}, dict(zip("abc", args))))
                    want = expected(exact(*args))
                    self.assertEqual(vm.read("Cell", cell)["answer"] if got.ok else "trap", want, (fn, args))
                    self.assertIn(got.code, (None, 2), (fn, args))


if __name__ == "__main__":
    unittest.main()
