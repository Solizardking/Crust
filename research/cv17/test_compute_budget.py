"""Tests for the ordinary Compute Budget lane (finishing #1222 on #1253+#1259)."""
import struct
import unittest

from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import replay as m4
from research.cv17.compute_budget import COMPUTE_BUDGET, ComputeBudgetBank, parse_budget
from research.cv_state_01 import pilot, state


def _transfer(src, dst, lamports):
    return Instruction(SYSTEM_PROGRAM, (AccountMeta(src, True, True), AccountMeta(dst, False, True)), struct.pack("<IQ", 2, lamports))


def _set_limit(units):
    return Instruction(COMPUTE_BUDGET, (), b"\x02" + struct.pack("<I", units))


def _set_price(micro_lamports):
    return Instruction(COMPUTE_BUDGET, (), b"\x03" + struct.pack("<Q", micro_lamports))


class ComputeBudgetTests(unittest.TestCase):
    def test_ordinary_limit_and_priority_fee(self):
        a, b = name("cb-a"), name("cb-b")
        bank = ComputeBudgetBank({a: Account(5 * SOL)}, m4.CONFIG, {})
        tx = Transaction(a, (_set_limit(1000), _set_price(2_500_000), _transfer(a, b, SOL)))
        out = bank.execute(tx)
        self.assertEqual(out.status, "processed")
        self.assertIsNone(out.error)
        self.assertEqual(out.units, 450)
        # base 5000 + ceil(1000 * 2_500_000 / 1_000_000) = 5000 + 2500 = 7500
        self.assertEqual(out.fee, 7500)
        self.assertEqual(bank.get(b).lamports, SOL)
        self.assertEqual(bank.get(a).lamports, 4 * SOL - 7500)

    def test_exceeding_low_compute_limit_fails_with_fee(self):
        a, b = name("cb-low-a"), name("cb-low-b")
        bank = ComputeBudgetBank({a: Account(5 * SOL)}, m4.CONFIG, {})
        tx = Transaction(a, (_set_limit(200), _transfer(a, b, SOL)))
        out = bank.execute(tx)
        self.assertEqual(out.status, "failed")
        self.assertEqual(out.error, "InstructionError(1, ComputationalBudgetExceeded)")
        self.assertEqual(out.fee, 5000)
        self.assertEqual(out.units, 200)
        self.assertEqual(bank.get(b).lamports, 0)

    def test_heap_and_loaded_data_size_and_refusals(self):
        a, b = name("cb-h-a"), name("cb-h-b")
        heap_ok = Instruction(COMPUTE_BUDGET, (), b"\x01" + struct.pack("<I", 64 * 1024))
        loaded_ok = Instruction(COMPUTE_BUDGET, (), b"\x04" + struct.pack("<I", 1024 * 1024))
        self.assertEqual(parse_budget((heap_ok, loaded_ok, _transfer(a, b, 1))), (9000, 0))
        for bad in (
            (_set_limit(1000), _set_limit(2000)),
            (Instruction(COMPUTE_BUDGET, (AccountMeta(a, False, False),), b"\x02" + struct.pack("<I", 1000)),),
            (Instruction(COMPUTE_BUDGET, (), b"\x01" + struct.pack("<I", 1000)),),
            (Instruction(COMPUTE_BUDGET, (), b"\x04" + struct.pack("<I", 0)),),
            (Instruction(COMPUTE_BUDGET, (), b"\x09" + struct.pack("<I", 1)),),
        ):
            with self.assertRaises(Unsupported):
                parse_budget(bad)

    def test_unlocks_cv_state_01_tx42_and_tx47_against_agave(self):
        """Re-run #1259's real Agave 4.5.2 corpus with ComputeBudgetBank: 162->164 matched, 0 different, 0 blocked."""
        ev = pilot.Evidence()
        orig_bank = state.Bank
        try:
            state.Bank = ComputeBudgetBank
            _, _, summary = pilot.compare(ev)
        finally:
            state.Bank = orig_bank
        self.assertEqual(summary["transactions"], 168)
        self.assertEqual(summary["same"], 164)
        self.assertEqual(summary["different"], 0)
        self.assertEqual(summary["blocked"], 0)
        self.assertEqual(summary["unsupported"], 4)


if __name__ == "__main__":
    unittest.main()
