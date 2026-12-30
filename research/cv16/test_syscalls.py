"""Checks of syscalls and read-only data. They need no Agave: the receipt holds one hash over results that Agave 4.5.2 agreed with."""
import json
from pathlib import Path
import unittest
from unittest import mock

from research.cv14.m1.bank import Account, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import replay as m4
from research.cv16 import instructions as isa, ordinary_reference as ordinary, sbpf, syscalls, syscalls_reference as reference
from research.cv16.bank import Bank

RECEIPT = json.loads((Path(__file__).parent / "receipt.json").read_text(encoding="utf-8"))["syscalls"]
SOURCE = Path(syscalls.__file__).read_text(encoding="utf-8")
LOADER = Path(sbpf.__file__).read_text(encoding="utf-8")


def answers():
    _, titles, outcomes, states = ordinary.own(list(reference.cases()))
    return len(titles), ordinary.digest(outcomes, states)


def start(elf):
    pid, key = name("cv16 test program"), name("cv16 test data")
    return sbpf.run(elf, sbpf.program_input([(key, Account(SOL, bytes(512), pid), False, True)], b"", pid))


class Syscalls(unittest.TestCase):
    def test_the_receipt_is_current(self):
        self.assertEqual(answers(), (RECEIPT["transactions"], RECEIPT["result_sha256"]))
        self.assertEqual(len(list(reference.outside())), RECEIPT["fail_in_agave_and_stop_here"])

    def notice(self, altered):
        with altered:
            try:
                result = answers()
            except (AssertionError, Unsupported, IndexError, ValueError):
                return
            self.assertNotEqual(result[1], RECEIPT["result_sha256"])

    def test_each_wrong_rule_is_noticed(self):
        """Each of these changes one rule. None may give the results that Agave agreed with."""
        for old, new in (
                ("BASE, MEMORY, PER_UNIT, HASH = 100, 10, 250, 85", "BASE, MEMORY, PER_UNIT, HASH = 99, 10, 250, 85"),
                ("BASE, MEMORY, PER_UNIT, HASH = 100, 10, 250, 85", "BASE, MEMORY, PER_UNIT, HASH = 100, 11, 250, 85"),
                ("BASE, MEMORY, PER_UNIT, HASH = 100, 10, 250, 85", "BASE, MEMORY, PER_UNIT, HASH = 100, 10, 249, 85"),
                ("BASE, MEMORY, PER_UNIT, HASH = 100, 10, 250, 85", "BASE, MEMORY, PER_UNIT, HASH = 100, 10, 250, 84"),
                ("if units > self.left", "if units > self.left - 5"), ("m.pay(max(BASE, size))", "m.pay(BASE + size)"),
                ("m.pay(BASE * len(parts))", "pass"), ("m.pay(sum(size for _, size in parts))", "pass"),
                ("m.pay(max(MEMORY, size // 2))", "m.pay(size // 2)"), ("m.pay(max(MEMORY, size // 2))", "m.pay(max(MEMORY, (size + 1) // 2))"),
                ("abs(to - start) < size", "abs(to - start) <= size"), ("if not size:", "if False:"),
                ("bytes([value & 255])", "bytes([value >> 8 & 255])"), ("next((x - y for", "next((y - x for"),
                ("next((x - y for", "next(((x > y) - (x < y) for"), ('struct.pack("<i"', 'struct.pack("<q"'),
                ("m.frame.height if", "m.frame.height - 1 if"), ("    m.pay(BASE)\n    return m.left", "    left = m.left\n    m.pay(BASE)\n    return left"),
                ("total.update(data)", "total = hashlib.sha256(data)")):
            self.assertEqual(SOURCE.count(old), 1, old)
            space = {"__name__": "altered"}
            exec(SOURCE.replace(old, new), space)
            with self.subTest(new):
                self.notice(mock.patch.multiple(syscalls, RUN={**syscalls.RUN, **space["RUN"]}, Machine=space["Machine"]))
        for old, new in (("CONSTANTS, CODE, STACK, HEAP, INPUT = 0,", "CONSTANTS, CODE, STACK, HEAP, INPUT = 8,"), ("parts[0]\n", "parts[0][:-8]\n"),
                         ("put(0, syscalls.RUN[imm & isa.U32](machine) or 0)", "syscalls.RUN[imm & isa.U32](machine)"),
                         ("\n            units = limit - machine.left\n", "\n            units = limit - machine.left + 1\n")):
            self.assertEqual(LOADER.count(old), 1, old)
            space = {"__name__": "altered"}
            exec(LOADER.replace(old, new), space)
            with self.subTest(new):
                self.notice(mock.patch.multiple(sbpf, run=space["run"], load=space["load"]))

    def test_what_is_outside_the_scope_stops(self):
        """All of these fail in Agave. Here they stop, and are never taken as a success."""
        for title, elf in reference.outside():
            with self.subTest(title), self.assertRaises(Unsupported):
                start(elf)

    def test_other_syscalls_are_refused_before_the_program_starts(self):
        end = [(0xB7, 0, 0, 0, 0), (0x95, 0, 0, 0, 0)]
        refused = [n for n in syscalls.NAMES if syscalls.identifier(n) not in syscalls.RUN]
        self.assertEqual(len(refused), len(syscalls.NAMES) - 16)
        for what in refused:
            with self.subTest(what), self.assertRaisesRegex(Unsupported, "this program: a syscall"):
                start(ordinary.assemble([*end, (isa.CALL, 0, 0, 0, syscalls.identifier(what))]))

    def test_known_identifiers(self):
        self.assertEqual(len({syscalls.identifier(n) for n in syscalls.NAMES}), len(syscalls.NAMES))
        self.assertEqual(syscalls.identifier("sol_log_"), 0x207559BD)       # the number that compiler/sbpf_hello.py uses
        self.assertEqual(syscalls.identifier(""), 0)

    def test_a_program_with_read_only_data_survives_a_snapshot(self):
        pid, elf = name("cv16 hello"), reference.compile_hello(reference.HELLO)
        bank = Bank({}, m4.CONFIG, {pid: elf})
        again = Bank.restore(bank.snapshot())
        self.assertEqual((again.files, again.digest()), ({pid: elf}, bank.digest()))
        with self.assertRaises(ValueError):
            Bank({pid: Account(SOL)}, m4.CONFIG, {pid: elf})


if __name__ == "__main__":
    unittest.main()
