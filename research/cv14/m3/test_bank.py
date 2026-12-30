import json
import struct
import unittest
from unittest import mock

from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import PAYER, SOL, START, name, touched
from . import sbpf
from .agave import cases
from .bank import Bank
from .cases import TOP, assemble, random_programs, random_runs, scenarios, stock
from .replay import CONFIG, HERE, hashes, report

AGAVE = json.loads((HERE / "agave-receipt.json").read_text())
PROGRAM, DATA = name("test program"), name("test data")
EXIT = (0x95, 0, 0, 0, 0)
RETURN = [(0xB7, 0, 0, 0, 0), EXIT]


def run(*parts, data=bytes(8)):
    """Run a small program on one account."""
    bank = Bank({**START, DATA: Account(SOL, data, PROGRAM)}, CONFIG, {PROGRAM: assemble(list(parts))})
    before = bank.digest()
    try:
        return bank.execute(Transaction(PAYER, (Instruction(PROGRAM, (AccountMeta(DATA, False, True),), b""),))), bank.get(DATA).data
    except Unsupported:
        if bank.digest() != before:
            raise AssertionError("a stopped run changed the bank")
        raise


class ProgramTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app, cls.elf = stock()
        cls.programs = {cls.app.program_id: cls.elf}

    def test_litesvm_receipt(self):
        self.assertEqual(report(), json.loads((HERE / "receipt.json").read_text()))

    def test_agave_receipt_is_for_these_sources_and_cases(self):
        self.assertEqual(AGAVE["source_sha256"], hashes("agave.py", "../m2/agave.py"))
        programs, seen = {**self.programs, **random_programs()}, 0
        for title, accounts, tx in cases(self.app, programs):
            seen += 1
            if title in AGAVE["named_cases"]:
                got = vars(Bank(accounts, CONFIG, programs).execute(tx))
                self.assertEqual({k: got[k] for k in ("status", "error", "fee", "units")}, AGAVE["named_cases"][title], title)
        self.assertEqual(seen, AGAVE["transactions"])

    def test_unknown_instructions_stop_the_run(self):
        known = {0x18, 0x05, 0x95, *sbpf.SIZES, *sbpf.STORE_IMM, *sbpf.STORE_REG, *sbpf.ALU, *(op | 5 for op in sbpf.JUMP), *(op | 13 for op in sbpf.JUMP)}
        for op in set(range(256)) - known:
            with self.subTest(hex(op)), self.assertRaisesRegex(Unsupported, "instruction"):
                run((0xB7, 2, 0, 0, 1), (op, 2, 2, 0, 1) if op & 7 != 5 else (op, 2, 2, 2, 1), *RETURN)

    def test_what_a_program_may_not_do_stops_the_run(self):
        load = (0x79, 2, 1, 96, 0)
        for title, parts in {
            "a register without a value": [(0xBF, 2, 3, 0, 0)], "the frame pointer": [(0xB7, 10, 0, 0, 1)],
            "past the data": [(0x79, 2, 1, 97, 0)], "write past the data": [(0x7A, 1, 0, 97, 0)],
            "write the lamports": [(0x7A, 1, 0, 80, 0)], "write the owner": [(0x7A, 1, 0, 48, 0)],
            "no memory": [(0xB7, 2, 0, 0, 0), (0x79, 3, 2, 0, 0)], "a large result": [load, (0x18, 0, 0, 0, 1 << 32), EXIT],
        }.items():
            with self.subTest(title), self.assertRaises(Unsupported):
                run(*parts, *RETURN)
        with self.assertRaisesRegex(Unsupported, "past the code"):
            run((0xB7, 0, 0, 0, 0))
        with self.assertRaisesRegex(Unsupported, "all its units"):
            run((0x05, 0, 0, 0, 0), EXIT)       # jumps to itself

    def test_arithmetic_at_the_limits(self):
        word = lambda n: struct.pack("<Q", n & TOP)
        load, store = (0x79, 2, 1, 96, 0), (0x7B, 1, 2, 96, 0)
        for start, op, want in ((TOP, (0x07, 2, 0, 0, 1), 0), (0, (0x07, 2, 0, 0, -1), TOP), (5, (0xB7, 2, 0, 0, -2), TOP - 1),
                                (1, (0x18, 2, 0, 0, 1 << 63), 1 << 63)):
            outcome, data = run(load, op, store, *RETURN, data=word(start))
            self.assertEqual((outcome.status, data), ("processed", word(want)))

    def test_other_files_are_refused(self):
        sbpf.load(self.elf)
        for at in (*range(20), 24, 32, 48, 52, 54, 56, 64, 68, 72, 80, 96, 104):
            with self.subTest(at), self.assertRaises(Unsupported):
                sbpf.load(self.elf[:at] + bytes([self.elf[at] ^ 1]) + self.elf[at + 1:])
        for size in (0, 63, 127, 500):
            with self.assertRaises(Unsupported):
                sbpf.load(self.elf[:size])

    def test_programs_are_part_of_the_state(self):
        bank = Bank(START, CONFIG, self.programs)
        self.assertNotEqual(bank.digest(), Bank(START, CONFIG, {}).digest())
        saved = json.loads(json.dumps(bank.snapshot()))
        self.assertEqual(Bank.restore(saved).digest(), bank.digest())
        saved["programs"][self.app.program_id] = assemble(RETURN).hex()
        with self.assertRaises(ValueError):
            Bank.restore(saved)
        with self.assertRaises(ValueError):
            Bank({**START, self.app.program_id: Account(1)}, CONFIG, self.programs)
        with self.assertRaises(Unsupported):
            Bank(START, CONFIG, {}).execute(Transaction(PAYER, (Instruction(self.app.program_id, (), b""),)))

    def test_wrong_interpreters_are_caught(self):
        """Each mistake must change the outcome or the state of at least one case."""
        programs = {**self.programs, **random_programs()}
        todo = [*scenarios(self.app), *random_runs()]

        def results():
            out = []
            for _, accounts, tx in todo:
                bank = Bank({k: a for k, a in accounts.items() if a.lamports}, CONFIG, programs)
                try:
                    out.append((bank.execute(tx), {k: bank.get(k) for k in touched(tx)}))
                except Unsupported as e:
                    out.append(str(e))
            return out
        right = results()
        for op, test in sbpf.JUMP.items():
            with self.subTest(jump=hex(op)), mock.patch.dict(sbpf.JUMP, {op: lambda a, b, test=test: not test(a, b)}):
                self.assertNotEqual(results(), right)
        for a, b in ((0x20, 0x30), (0xA0, 0xB0)):
            with self.subTest(edge=hex(a)), mock.patch.dict(sbpf.JUMP, {a: sbpf.JUMP[b], b: sbpf.JUMP[a]}):
                self.assertNotEqual(results(), right)
        for op, other in ((0x07, "mov"), (0x0F, "sub"), (0x1F, "add"), (0xBF, "add")):
            with self.subTest(alu=hex(op)), mock.patch.dict(sbpf.ALU, {op: other}):
                self.assertNotEqual(results(), right)
        for table, op, size in ((sbpf.SIZES, 0x61, 2), (sbpf.STORE_REG, 0x63, 2), (sbpf.STORE_IMM, 0x7A, 4)):
            with self.subTest(size=hex(op)), mock.patch.dict(table, {op: size}):
                self.assertNotEqual(results(), right)


if __name__ == "__main__":
    unittest.main()
