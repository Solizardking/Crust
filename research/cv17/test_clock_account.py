"""Tests for the read-only Clock/Rent sysvar account lane."""
import struct
import unittest

from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import replay as m4
from research.cv16 import sysvars
from research.cv17 import clock_reference as clock_ref
from research.cv17.clock_account import SYSVAR_OWNER, ClockAccountBank
from research.cv17.compute_budget import COMPUTE_BUDGET
from research.cv_state_01 import pilot, state


class ClockAccountTests(unittest.TestCase):
    def test_readonly_clock_account_succeeds_and_writable_or_missing_refused(self):
        elf = clock_ref.file([[*clock_ref.START, *clock_ref.FINISH]])
        pid, payer = name("clk-acct-prog"), name("clk-acct-payer")
        clk_data = sysvars.clock(4, 1798657147, 0, 1, 1798657149)

        # Without sysvar in bank -> fail closed
        bank_no_clk = ClockAccountBank({payer: Account(5 * SOL)}, m4.CONFIG, {pid: elf})
        tx_ro = Transaction(payer, (Instruction(pid, (AccountMeta(sysvars.CLOCK, False, False),), b""),))
        with self.assertRaisesRegex(Unsupported, "an account of the runtime"):
            bank_no_clk.execute(tx_ro)

        # With sysvar in bank -> read-only succeeds
        bank = ClockAccountBank({payer: Account(5 * SOL)}, m4.CONFIG, {pid: elf}, {sysvars.CLOCK: clk_data})
        shown = bank.get(sysvars.CLOCK)
        self.assertEqual(shown.owner, SYSVAR_OWNER)
        self.assertEqual(shown.data, clk_data)
        self.assertEqual(shown.lamports, 1169280)
        out = bank.execute(tx_ro)
        self.assertEqual((out.status, out.error, out.fee), ("processed", None, 5000))

        # Writable or signer sysvar -> refused
        for signer, writable in ((False, True), (True, False), (True, True)):
            bad_tx = Transaction(payer, (Instruction(pid, (AccountMeta(sysvars.CLOCK, signer, writable),), b""),))
            with self.assertRaisesRegex(Unsupported, "sysvar as a signer or a writable"):
                bank.execute(bad_tx)

    def test_readonly_clock_account_with_priority_fee(self):
        elf = clock_ref.file([[*clock_ref.START, *clock_ref.FINISH]])
        pid, payer = name("clk-pf-prog"), name("clk-pf-payer")
        clk_data = sysvars.clock(4, 1798657147, 0, 1, 1798657149)
        set_limit = Instruction(COMPUTE_BUDGET, (), b"\x02" + struct.pack("<I", 10_000))
        set_price = Instruction(COMPUTE_BUDGET, (), b"\x03" + struct.pack("<Q", 2_500_000))
        read_clk = Instruction(pid, (AccountMeta(sysvars.CLOCK, False, False),), b"")
        tx = Transaction(payer, (set_limit, set_price, read_clk))

        # Without sysvar in bank -> still fails closed even with priority fee
        bank_no_clk = ClockAccountBank({payer: Account(5 * SOL)}, m4.CONFIG, {pid: elf})
        with self.assertRaisesRegex(Unsupported, "an account of the runtime"):
            bank_no_clk.execute(tx)

        # With sysvar in bank -> executes and charges base 5000 + priority 25000 = 30000
        bank = ClockAccountBank({payer: Account(5 * SOL)}, m4.CONFIG, {pid: elf}, {sysvars.CLOCK: clk_data})
        out = bank.execute(tx)
        self.assertEqual((out.status, out.error, out.fee), ("processed", None, 30_000))
        self.assertEqual(bank.get(payer).lamports, 5 * SOL - 30_000)

    def test_unlocks_cv_state_01_tx45_against_agave(self):
        """Re-run #1259's real Agave 4.5.2 corpus with ClockAccountBank: 165->166 matched, 0 different, 0 blocked."""
        ev = pilot.Evidence()
        before = ev.snapshot("before")
        snap_sysvars = {sysvars.CLOCK: before.accounts[sysvars.CLOCK].data, sysvars.RENT: before.accounts[sysvars.RENT].data}

        class SnapClockBank(ClockAccountBank):
            def __init__(self, accounts, config, programs, sv=None):
                super().__init__(accounts, config, programs, sv or snap_sysvars)

        orig_bank = state.Bank
        orig_init = state.Run.__init__

        def patched_init(self, snapshot, scope):
            orig_init(self, snapshot, scope)
            self.scope = self.scope | {sysvars.CLOCK, sysvars.RENT}

        try:
            state.Bank = SnapClockBank
            state.Run.__init__ = patched_init
            _, _, summary = pilot.compare(ev)
        finally:
            state.Bank = orig_bank
            state.Run.__init__ = orig_init

        self.assertEqual(summary["transactions"], 168)
        self.assertEqual(summary["same"], 166)
        self.assertEqual(summary["different"], 0)
        self.assertEqual(summary["blocked"], 0)
        self.assertEqual(summary["unsupported"], 2)


if __name__ == "__main__":
    unittest.main()
