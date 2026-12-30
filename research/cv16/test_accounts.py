"""Checks of changed accounts. They need no Agave: the receipt holds one hash over results that Agave 4.5.2 agreed with."""
import json
from pathlib import Path
import unittest
from unittest import mock

from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL
from research.cv14.m4 import replay as m4
from research.cv16 import account_reference as reference, bank, sbpf
from research.cv16.test_memory import results

RECEIPT = json.loads((Path(__file__).parent / "account-receipt.json").read_text(encoding="utf-8"))
FIXTURES = reference.fixtures()
RULES = (
    ("if self.grown + length - len(data) > sbpf.GROWTH", "if self.grown + length - len(data) > sbpf.GROWTH + 1"), ("if self.grown + length - len(data) > sbpf.GROWTH", "if self.grown + length - len(data) >= sbpf.GROWTH"),
    ("self.grown += sum(len(data) - size for", "self.grown += sum(0 for"), ("            self.grown += length - len(data)\n", "            self.grown += max(0, length - len(data))\n"),
    ("if lamports < old.lamports and not mine:", "if False:"), ("if lamports != old.lamports and not can_write:", "if False:"),
    ('                return "ExternalAccountLamportSpend"\n            if lamports != old.lamports and not can_write:\n                return "ReadonlyLamportChange"\n',
     '                return "ReadonlyLamportChange" if not can_write else "ExternalAccountLamportSpend"\n            if lamports != old.lamports and not can_write:\n                return "ReadonlyLamportChange"\n'),
    ("len(old.data) + sbpf.SPARE, sbpf.LONGEST", "len(old.data) + sbpf.SPARE + 1, sbpf.LONGEST"), ("len(old.data) + sbpf.SPARE, sbpf.LONGEST", "len(old.data) + sbpf.SPARE - 1, sbpf.LONGEST"),
    ("if length != len(old.data) and data.error:", "if False:"), ("if length != len(old.data) and data.error:", "if length > len(old.data) and data.error:"),
    ("bytes(data[:length]).ljust", "bytes(data[:len(old.data)][:length]).ljust"), ("bytes(data[:length]).ljust(length, ", "bytes(data).ljust(length, "),
    ("(not mine or not can_write or any(kept))", "(not can_write or any(kept))"), ("(not mine or not can_write or any(kept))", "(not mine or any(kept))"),
    ("(not mine or not can_write or any(kept))", "(not mine or not can_write)"), ("(not mine or not can_write or any(kept))", "(not mine or not can_write or any(old.data))"),
    ("old.owner == ins.program_id, key", "owner == ins.program_id, key"), ('return "UnbalancedInstruction" if total else None', "return None"),
    ('return "UnbalancedInstruction" if total else None', 'return "UnbalancedInstruction" if total > 0 else None'),
    ("data=kept, owner=owner)", "data=kept)"), ("replace(old, lamports=lamports, data", "replace(old, data"), ("dict.fromkeys(a.address for a in ins.accounts)", "dict.fromkeys(a.address for a in reversed(ins.accounts))"))


class Accounts(unittest.TestCase):
    def test_the_receipt_is_current(self):
        self.assertEqual(results(FIXTURES), {k: RECEIPT[k] for k in ("transactions", "failed", "facts_sha256", "cases")})

    def altered(self, source):
        """The results with a bank made from this source. It keeps the usual class, so that everything else still knows it."""
        space = {"__name__": "copy"}
        exec(source, space)
        with mock.patch.object(bank.Bank, "_keep", space["Bank"].__dict__["_keep"]):
            return results(FIXTURES)["facts_sha256"]

    def test_each_wrong_rule_is_noticed(self):
        source = Path(bank.__file__).read_text(encoding="utf-8")
        self.assertEqual(self.altered(source), RECEIPT["facts_sha256"])         # an unaltered copy changes nothing
        for old, new in RULES:
            self.assertEqual(source.count(old), 1, old)
            with self.subTest(new):
                try:
                    facts = self.altered(source.replace(old, new))
                except AssertionError:
                    continue
                self.assertNotEqual(facts, RECEIPT["facts_sha256"])

    def test_the_growth_of_a_whole_transaction_is_noticed(self):
        run = sbpf.run
        for title, change in (("creating an account does not count", mock.patch.object(bank.Bank, "_create", bank.FrozenBank._create)),
                              ("a write can always take more", mock.patch.object(sbpf, "run", lambda elf, regions, left, room: run(elf, regions, left)))):
            with self.subTest(title), change:
                try:
                    facts = results(FIXTURES)["facts_sha256"]
                except AssertionError:
                    continue
                self.assertNotEqual(facts, RECEIPT["facts_sha256"])

    def test_a_changed_account_survives_a_snapshot(self):
        case = reference.Case("snapshot")
        at = case.places()
        case.run(reference.length(at["own"], 60) + reference.lamports(at["own"], -5) + reference.lamports(at["foreign"], 5) + reference.owner(at["zeros"], reference.OTHER))
        held, files, tx = case.finish()
        first = bank.Bank(held, m4.CONFIG, files)
        self.assertIsNone(first.execute(tx).error)
        again = bank.Bank.restore(json.loads(json.dumps(first.snapshot())))
        self.assertEqual(again.digest(), first.digest())
        self.assertEqual((len(again.get(case.keys["own"]).data), again.get(case.keys["zeros"]).owner), (60, reference.OTHER))

    def test_the_incinerator_is_refused(self):
        case = reference.Case("incinerator")
        case.run([])
        held, files, tx = case.finish()
        metas = (*tx.instructions[0].accounts, AccountMeta(bank.INCINERATOR, False, True))
        with self.assertRaises(Unsupported):
            bank.Bank(held | {bank.INCINERATOR: Account(SOL)}, m4.CONFIG, files).execute(Transaction(tx.payer, (Instruction(tx.instructions[0].program_id, metas, b""),)))


if __name__ == "__main__":
    unittest.main()
