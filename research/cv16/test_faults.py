"""Checks of transactions that the virtual machine stops. They need no Agave: the receipt holds one hash over results that Agave 4.5.2 agreed with."""
import json
from pathlib import Path
import unittest
from unittest import mock

from research.cv14.m1.bank import Unsupported
from research.cv14.m4 import replay as m4
from research.cv16 import bank, fault_reference as faults, sbpf, syscalls
from research.cv16.bank import Bank

RECEIPT = json.loads((Path(__file__).parent / "fault-receipt.json").read_text(encoding="utf-8"))
FIXTURES = faults.fixtures()


def results():
    genesis, elfs, blocks, expected = FIXTURES
    return faults.summary(blocks, expected, faults.local(genesis, elfs, blocks, expected)[1])


class Faults(unittest.TestCase):
    def test_the_receipt_is_current(self):
        self.assertEqual(results(), {k: RECEIPT[k] for k in ("transactions", "failed", "facts_sha256", "cases")})

    def notice(self, title, *patches):
        with self.subTest(title):
            for patch in patches:
                patch.start()
            try:
                facts = results()["facts_sha256"]
            except (AssertionError, Unsupported):
                return
            finally:
                for patch in patches:
                    patch.stop()
            self.assertNotEqual(facts, RECEIPT["facts_sha256"])

    def test_each_wrong_rule_is_noticed(self):
        """Each of these changes one rule. None may give the results that Agave agreed with."""
        def altered(module, old, new):
            source = Path(module.__file__).read_text(encoding="utf-8")
            self.assertEqual(source.count(old), 1, old)
            space = {"__name__": "altered"}
            exec(source.replace(old, new), space)
            return space
        for old, new in (("units, error = self.left, fault.error", "units, error = 0, fault.error"),
                         ("units, error = self.left, fault.error", "units, error = min(self.left, sbpf.MAX_UNITS), fault.error"),
                         ("self.left -= units", "pass"), ("BUILTIN_UNITS, TRANSACTION_UNITS = 3_000,", "BUILTIN_UNITS, TRANSACTION_UNITS = 200_000,"),
                         ("3_000, 1_400_000", "3_000, 1_600_000"), ("if units > self.left:", "if units >= self.left:"),
                         ("if units > self.left:", "if False:"), ("regions, self.left)", "regions)")):
            self.notice(new, mock.patch.object(faults, "Bank", altered(bank, old, new)["Bank"]))
        for old, new in (("if units == limit:", "if units == limit - 1:"), ("if units == limit:", "if units == limit + 1:"),
                         ('Fault("ProgramFailedToComplete", "a program that', 'Fault("ComputationalBudgetExceeded", "a program that'),
                         ('Fault("ProgramFailedToComplete", "a division', 'Fault("ComputationalBudgetExceeded", "a division'),
                         ("find, limit - units)", "find, MAX_UNITS - units)")):
            self.notice(new, mock.patch.object(sbpf, "run", altered(sbpf, old, new)["run"]))
        self.notice("another error for a syscall", mock.patch.object(syscalls.Machine, "pay", lambda machine, units: self.cheap(machine, units)))

    @staticmethod
    def cheap(machine, units):
        if units > machine.left:
            raise syscalls.Fault("ProgramFailedToComplete", "altered")
        machine.left -= units

    def test_a_snapshot_between_blocks_changes_nothing(self):
        genesis, elfs, blocks, _ = FIXTURES
        whole, parts = Bank(genesis, m4.CONFIG, elfs), Bank(genesis, m4.CONFIG, elfs)
        for block in blocks[1:len(faults.cases()) + 1]:
            for _, transaction, _ in block:
                self.assertEqual(whole.execute(transaction), parts.execute(transaction))
            parts = Bank.restore(json.loads(json.dumps(parts.snapshot())))
        self.assertEqual(whole.digest(), parts.digest())


if __name__ == "__main__":
    unittest.main()
