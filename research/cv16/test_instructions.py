"""Checks of the CV-16 interpreter. They need no Agave: the receipt holds one hash over results that Agave 4.5.2 agreed with."""
import json
from pathlib import Path
import struct
import unittest
from unittest import mock

from research.cv14.m1.bank import Account, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m3 import bank as frozen_bank
from research.cv14.m4 import replay as m4
from research.cv16 import instruction_inventory, instructions as isa, ordinary_reference as ordinary, sbpf

RECEIPT = json.loads((Path(__file__).parent / "receipt.json").read_text(encoding="utf-8"))
M4_RECEIPT = json.loads((Path(m4.__file__).parent / "receipt.json").read_text(encoding="utf-8"))
SOURCE = Path(isa.__file__).read_text(encoding="utf-8")
END = [(0xB7, 0, 0, 0, 0), (0x95, 0, 0, 0, 0)]


def start(parts, words=(9, 0)):
    """Runs a program whose account holds ``words``. Returns its result, its units and the words after it."""
    pid, key = name("cv16 test program"), name("cv16 test data")
    regions = sbpf.program_input([(key, Account(SOL, struct.pack(f"<{len(words)}Q", *words), pid), False, True)], b"", pid)
    result, units = sbpf.run(ordinary.assemble(parts), regions)
    return result, units, struct.unpack(f"<{len(words)}Q", next(raw for _, raw, owner in regions if owner))


class Instructions(unittest.TestCase):
    def test_the_receipt_is_current(self):
        _, titles, outcomes, states = ordinary.own()
        self.assertEqual(ordinary.digest(outcomes, states), RECEIPT["ordinary"]["result_sha256"])
        self.assertEqual(len(titles), RECEIPT["ordinary"]["transactions"])
        self.assertEqual(instruction_inventory.report(), RECEIPT["inventory"])

    def test_each_wrong_rule_is_noticed(self):
        """Each of these changes one rule. None may give the results that Agave agreed with."""
        for old, new in (
                ('return signed(value, bits) & U64 ', 'return value & mask '),
                ('count = b % bits ', 'count = min(b, bits) '),
                ('signed(a, bits) >> count) & mask', 'a >> count) & mask'),
                ('signed(a, bits) >> count) & mask', 'signed(a, bits) >> count) & U64'),
                ('return -a & mask', 'return -a & U64'),
                ('"mov": lambda: b}', '"mov": lambda: signed(b, bits) & U64}'),
                ('a, b = left & mask, right & mask', 'a, b = left & mask, right & U32'),
                ('"div": lambda: a // b', '"div": lambda: signed(a, bits) // b & mask'),
                ('"little" if op == LITTLE else "big"', '"big" if op == LITTLE else "little"'),
                ('return left & right & (1 << bits) - 1 != 0', 'return left & right != 0'),
                ('signed(left, bits), signed(right, bits), name[1:]', 'left, right & U64, name[1:]'),
                ('a, b = left & (1 << bits) - 1, right & (1 << bits) - 1', 'a, b = left, right & U64'),
                ('"gt": a > b', '"gt": a >= b'), ('"le": a <= b', '"le": a < b')):
            self.assertEqual(SOURCE.count(old), 1, old)
            space = {"__name__": "altered"}
            exec(SOURCE.replace(old, new), space)
            with self.subTest(new), mock.patch.multiple(isa, compute=space["compute"], swap=space["swap"], holds=space["holds"]):
                try:
                    _, _, outcomes, states = ordinary.own()
                except (AssertionError, Unsupported, ZeroDivisionError):
                    continue
                self.assertNotEqual(ordinary.digest(outcomes, states), RECEIPT["ordinary"]["result_sha256"])

    def test_the_cv14_blocks_still_agree_with_agave(self):
        """All 340 blocks of CV-14 M4, with this interpreter in place of the frozen one."""
        with mock.patch.object(frozen_bank, "sbpf", sbpf):
            self.assertEqual(m4.report()["bank"]["facts_sha256"], M4_RECEIPT["agave"]["facts_sha256"])

    def test_known_values(self):
        for name_, bits, left, right, expected in (
                ("add", 32, 0x7FFFFFFF, 1, 0xFFFFFFFF80000000), ("sub", 32, 0, 1, isa.U64), ("mul", 32, 1 << 31, 1, 0xFFFFFFFF80000000),
                ("or", 32, 1 << 40 | 1, 2, 3), ("mov", 32, 0, -1, isa.U32), ("neg", 32, 1, 0, isa.U32), ("lsh", 32, 1, 33, 2),
                ("arsh", 32, 1 << 31, 31, isa.U32), ("arsh", 64, 1 << 63, 63, isa.U64), ("div", 64, 10, -1, 0), ("mod", 32, 10, 1 << 32 | 3, 1)):
            self.assertEqual(isa.compute(name_, bits, left, right), expected, (name_, bits))
        self.assertEqual(isa.swap(isa.BIG, 16, 0xAABB1234), 0x3412)
        self.assertTrue(isa.holds("slt", 32, 1 << 31, 0))
        self.assertFalse(isa.holds("lt", 32, 1 << 31, 0))

    def test_what_is_outside_the_scope_stops(self):
        load = [(0x79, 2, 1, ordinary.AT, 0), (0x79, 3, 1, ordinary.AT + 8, 0)]
        for title, parts in {
                "64-bit division by zero": [*load, (0x3F, 2, 3, 0, 0)], "32-bit remainder by zero": [*load, (0x9C, 2, 3, 0, 0)],
                "an immediate zero": [*load, (0x37, 2, 0, 0, 0)], "a shift by 64": [*load, (0x67, 2, 0, 0, 64)],
                "a syscall": [(0x85, 0, 0, 0, 1)], "a call": [(0x85, 0, 1, 0, 0)], "a call by register": [*load, (0x8D, 2, 0, 0, 0)],
                "another instruction": [(0x86, 2, 0, 0, 3)], "the stack": [(0x7B, 10, 1, -8, 0)], "an unset register": [(0x0F, 2, 3, 0, 0)],
                "byte order of 8 bits": [*load, (0xDC, 2, 0, 0, 8)]}.items():
            with self.subTest(title), self.assertRaises(Unsupported):
                start([*parts, *END])

    def test_code_that_is_never_reached_is_checked_too(self):
        for bad in ((0x85, 0, 0, 0, 1), (0x86, 2, 0, 0, 3), (0x67, 2, 0, 0, 64)):
            with self.subTest(bad), self.assertRaises(Unsupported):
                start([*END, bad])
        self.assertEqual(start(END), (0, 2, (9, 0)))


if __name__ == "__main__":
    unittest.main()
