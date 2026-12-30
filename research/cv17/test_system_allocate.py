"""Tests for the System Program Allocate (kind 8) lane."""
import struct
import unittest

from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, Instruction
from research.cv14.m1.bank import Account, MAX_DATA, Transaction, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import replay as m4
from research.cv17.system_allocate import AllocateBank
from research.cv_state_01 import pilot, state


def _allocate(acct, space, signer=True, writable=True):
    return Instruction(SYSTEM_PROGRAM, (AccountMeta(acct, signer, writable),), struct.pack("<IQ", 8, space))


class SystemAllocateTests(unittest.TestCase):
    def test_zero_and_nonzero_allocate(self):
        payer, target = name("alloc-payer"), name("alloc-target")
        bank = AllocateBank({payer: Account(5 * SOL), target: Account(SOL)}, m4.CONFIG, {})
        out0 = bank.execute(Transaction(payer, (_allocate(payer, 0),)))
        self.assertEqual((out0.status, out0.error, out0.fee, out0.units), ("processed", None, 5000, 150))
        self.assertEqual(len(bank.get(payer).data), 0)

        out1 = bank.execute(Transaction(payer, (_allocate(target, 64),)))
        self.assertEqual((out1.status, out1.error, out1.fee, out1.units), ("processed", None, 10000, 150))
        self.assertEqual(bank.get(target).data, bytes(64))

        # Second allocate on non-empty data fails with Custom(0) (AccountAlreadyInUse)
        out2 = bank.execute(Transaction(payer, (_allocate(target, 16),)))
        self.assertEqual((out2.status, out2.error), ("failed", "InstructionError(0, Custom(0))"))

    def test_allocate_error_cases(self):
        payer, other, non_sys = name("alloc-p"), name("alloc-o"), name("alloc-ns")
        bank = AllocateBank({
            payer: Account(5 * SOL),
            other: Account(SOL),
            non_sys: Account(SOL, b"", name("some-prog")),
        }, m4.CONFIG, {})

        # Missing signature
        out = bank.execute(Transaction(payer, (_allocate(other, 8, signer=False),)))
        self.assertEqual((out.status, out.error), ("failed", "InstructionError(0, MissingRequiredSignature)"))

        # Non-system owner -> Custom(0)
        out = bank.execute(Transaction(payer, (_allocate(non_sys, 8, signer=True),)))
        self.assertEqual((out.status, out.error), ("failed", "InstructionError(0, Custom(0))"))

        # Exceeds MAX_DATA -> Custom(3)
        out = bank.execute(Transaction(payer, (_allocate(payer, MAX_DATA + 1),)))
        self.assertEqual((out.status, out.error), ("failed", "InstructionError(0, Custom(3))"))

        # Read-only -> Unsupported
        with self.assertRaises(Unsupported):
            bank.execute(Transaction(payer, (_allocate(other, 8, signer=True, writable=False),)))

    def test_unlocks_cv_state_01_tx44_against_agave(self):
        """Re-run #1259's real Agave 4.5.2 corpus with AllocateBank: 164->165 matched, 0 different, 0 blocked."""
        ev = pilot.Evidence()
        orig_bank = state.Bank
        try:
            state.Bank = AllocateBank
            _, _, summary = pilot.compare(ev)
        finally:
            state.Bank = orig_bank
        self.assertEqual(summary["transactions"], 168)
        self.assertEqual(summary["same"], 165)
        self.assertEqual(summary["different"], 0)
        self.assertEqual(summary["blocked"], 0)
        self.assertEqual(summary["unsupported"], 3)


if __name__ == "__main__":
    unittest.main()
