import json
import unittest
from unittest import mock

from crust_sdk.app import SYSTEM_PROGRAM, TOKEN_PROGRAM, AccountMeta, Instruction
from . import bank as module
from .bank import Account, Bank, Config, NotObserved, Transaction, Unsupported
from .replay import A, B, HERE, NEW, PAYER, PROGRAM, SOL, START, compare, create, report, transfer

CONFIG = Config(5000, 6960)


class BankTest(unittest.TestCase):
    def test_every_comparison_matches_the_receipt(self):
        got = json.loads(json.dumps(report()))
        self.assertEqual(got, json.loads((HERE / "receipt.json").read_text(encoding="utf-8")))
        self.assertEqual(set(got["sequence"]["outcomes"]), {"processed", "failed", "rejected"})

    def test_what_is_outside_the_interface_is_never_an_outcome(self):
        two = (AccountMeta(A, True, True), AccountMeta(B, False, True))
        allocate = Instruction(SYSTEM_PROGRAM, (AccountMeta(A, True, True),), b"\x08\0\0\0" + bytes(8))
        for title, tx in {
            "another program": Transaction(PAYER, (Instruction(TOKEN_PROGRAM, two, b"\x03" + bytes(8)),)),
            "another System instruction": Transaction(PAYER, (transfer(A, B, 1), allocate)),
            "extra bytes": Transaction(PAYER, (Instruction(SYSTEM_PROGRAM, two, transfer(A, B, 1).data + b"\0"),)),
            "a read-only receiver": Transaction(PAYER, (Instruction(
                SYSTEM_PROGRAM, (two[0], AccountMeta(B, False, False)), transfer(A, B, 1).data),)),
            "no instructions": Transaction(PAYER, ()),
            "too many bytes": Transaction(PAYER, (transfer(A, B, 1),) * 80),
            "a payer with data": Transaction(NEW, (transfer(A, B, 1),)),
        }.items():
            bank = Bank({**START, NEW: Account(SOL, b"x", PROGRAM)}, CONFIG)
            before = bank.digest()
            with self.subTest(title):
                with self.assertRaises(Unsupported):
                    bank.execute(tx)
                self.assertEqual(bank.digest(), before)

    def test_a_field_that_was_not_observed_is_not_guessed(self):
        for field in ("lamports", "data", "owner", "executable"):
            with self.subTest(field), self.assertRaisesRegex(NotObserved, field):
                Bank({A: Account(**{"lamports": 1, field: None})}, CONFIG)

    def test_a_changed_snapshot_is_refused(self):
        saved = Bank(START, CONFIG).snapshot()
        self.assertEqual(Bank.restore(saved).accounts, Bank(START, CONFIG).accounts)
        for change in (lambda s: s["accounts"][A].update(lamports="1"), lambda s: s["accounts"].pop(B),
                       lambda s: s["config"].update(rent_per_byte=1), lambda s: s.update(schema="x")):
            copy = json.loads(json.dumps(saved))
            change(copy)
            with self.assertRaises(ValueError):
                Bank.restore(copy)

    def test_the_comparison_catches_a_wrong_bank(self):
        from .reference import Reference
        right = dict(module._RULE)
        for rule, wrong in {"debit": lambda a, b: a - b + 1, "credit": lambda a, b: a + b - 1,
                            "transaction_fee": lambda n, each: each, "exempt_minimum": lambda n, each: 0}.items():
            tx = Transaction(PAYER, (transfer(A, NEW, 1) if rule == "exempt_minimum" else transfer(A, B, 5),))
            with self.subTest(rule), mock.patch.dict(module._RULE, {**right, rule: wrong}), self.assertRaises(AssertionError):
                compare(Bank(START, CONFIG), Reference(START), tx, set(START) | {NEW})

    def test_sol_is_only_moved_or_paid_as_a_fee(self):
        bank = Bank(START, CONFIG)
        total = sum(a.lamports for a in bank.accounts.values())
        outcome = bank.execute(Transaction(PAYER, (create(A, NEW, SOL, 8), transfer(PAYER, NEW, 4))))
        self.assertEqual(sum(a.lamports for a in bank.accounts.values()), total - outcome.fee)


if __name__ == "__main__":
    unittest.main()
