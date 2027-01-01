# SPDX-License-Identifier: Apache-2.0
"""Offline ticket/v1 parity check. Run from a Crust checkout."""
import hashlib
import importlib.util
import json
import platform
import re
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = HERE / "record.crust"
CASES = HERE / "cases.json"


def parts(text, places):
    if type(text) is not str or not re.fullmatch(
        rf"(0|[1-9][0-9]{{0,13}})(?:\.([0-9]{{0,{places-1}}}[1-9]))?", text
    ):
        raise ValueError("non-canonical amount")
    units, _, fraction = text.partition(".")
    return int(units), int(fraction.ljust(places, "0"))


def normalize(record, compiled):
    if set(record) not in ({"amount", "quote"}, {"amount", "quote", "fee_bps"}):
        raise ValueError("unexpected fields")
    amount = compiled.amount_micro(*parts(record["amount"], 6))
    quote = compiled.quote_nano(*parts(record["quote"], 9))
    fee = record.get("fee_bps")
    if fee is not None and (type(fee) is not int or not 0 <= fee < 2**64):
        raise ValueError("not u64")
    present = "fee_bps" in record
    state = compiled.fee_state(present, present and fee is None, fee or 0)
    cost = compiled.charge_micro(amount, fee) if state == 2 else None
    return [amount, quote, state, fee, cost]


def reference(row):
    def scaled(value, precision):
        if not isinstance(value, str) or not 1 <= len(value) <= 24:
            raise ValueError
        integer, dot, tail = value.partition(".")
        if not integer.isascii() or not integer.isdigit() or str(int(integer)) != integer:
            raise ValueError
        if dot and (not tail.isascii() or not tail.isdigit() or tail.endswith("0")
                    or len(tail) > precision):
            raise ValueError
        result = int(Decimal(value).scaleb(precision))
        if result >= 1 << 64:
            raise ValueError
        return result

    fields = row.copy()
    amount = scaled(fields.pop("amount", None), 6)
    quote = scaled(fields.pop("quote", None), 9)
    if not fields:
        return [amount, quote, 0, None, None]
    if list(fields) != ["fee_bps"]:
        raise ValueError
    fee = fields["fee_bps"]
    if fee is None:
        return [amount, quote, 1, None, None]
    if type(fee) is not int or fee not in range(101):
        raise ValueError
    return [amount, quote, 2, fee, amount * fee // 10_000]


def build():
    def compiler(*args):
        subprocess.run([sys.executable, "-m", "compiler", *args], cwd=ROOT, check=True)

    print("Python", platform.python_version())
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "compiled.py"
        compiler("check", SOURCE)
        compiler("compile", SOURCE, "--target", "python", "--out", target)
        for file in (SOURCE, CASES, Path(__file__), target):
            print(file.name, hashlib.sha256(file.read_bytes()).hexdigest())
        spec = importlib.util.spec_from_file_location("ticket", target)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


class Parity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = build()

    def test_records(self):
        for name, row, expected in json.loads(CASES.read_text(encoding="utf-8")):
            with self.subTest(case=name):
                if expected is None:
                    with self.assertRaises(ValueError):
                        reference(row)
                    error = self.module.CrustTrap if name in {
                        "amount-add", "amount-mul", "quote-add", "quote-mul", "fee-limit"
                    } else ValueError
                    with self.assertRaises(error):
                        normalize(row, self.module)
                else:
                    self.assertEqual(reference(row), expected)
                    self.assertEqual(normalize(row, self.module), expected)

    def test_invalid_decimals(self):
        for field, scale in (("amount", 6), ("quote", 9)):
            for bad in ("", "00", "01", "-0", "+1", "1.", ".1", " 1", "1\n", "١",
                        "1e0", "0.10", "0." + "0" * scale + "1", 0, 1.25, False):
                row = {"amount": "0", "quote": "0", field: bad}
                with self.subTest(field=field, bad=bad):
                    with self.assertRaises(ValueError):
                        reference(row)
                    with self.assertRaises(ValueError):
                        normalize(row, self.module)

    def test_component_guards(self):
        for fn, args in ((self.module.amount_micro, (0, 10**6)),
                         (self.module.quote_nano, (0, 10**9)),
                         (self.module.fee_state, (False, True, 0)),
                         (self.module.fee_state, (True, True, 1)),
                         (self.module.charge_micro, (1, 101))):
            with self.subTest(fn=fn.__name__, args=args), self.assertRaises(self.module.CrustTrap):
                fn(*args)


if __name__ == "__main__":
    unittest.main()
