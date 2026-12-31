"""Tests for CV-17 syscall parity (sol_get_sysvar, sol_set_return_data, sol_get_return_data)
and #1222/#1265 Compute Budget reconciliation."""
import json
import struct
import unittest

from crust_sdk.app import Instruction, address_bytes
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import replay as m4
from research.cv16 import syscalls, sysvars
from research.cv17.syscalls_parity import CV17SyscallBank as Bank
from research.cv17 import clock_reference as ref
from research.cv17.compute_budget import COMPUTE_BUDGET, ComputeBudgetBank, parse_budget
from research.cv17.syscalls_parity import (
    MAX_RETURN_DATA,
    SYSVAR_NOT_FOUND,
    SYSVAR_OOB,
    cv17_syscall_table,
    register_syscalls,
    restore_compute_budget,
)


def _store_bytes_to_stack(base_off, payload):
    return [(0x72, 10, 0, base_off + i, b) for i, b in enumerate(payload)]


def _mov_imm(reg, val):
    return (0xB7, reg, 0, 0, val)


def _mov_reg(dst, src):
    return (0xBF, dst, src, 0, 0)


def _add_imm(reg, val):
    return (0x07, reg, 0, 0, val)


def _call_sys(sys_name):
    h = syscalls.identifier(sys_name)
    return (0x85, 0, 0, 0, h - (1 << 32) if h >= (1 << 31) else h)


def _exit():
    return (0x95, 0, 0, 0, 0)


class SyscallsParityTests(unittest.TestCase):
    def test_three_syscalls_registered_reaching_23_of_44(self):
        added = register_syscalls()
        table = cv17_syscall_table()
        self.assertEqual(len(added), 3)
        for n in added:
            self.assertIn(syscalls.identifier(n), table)
            self.assertNotIn(syscalls.identifier(n), syscalls.RUN)
        registered = [n for n in syscalls.NAMES if syscalls.identifier(n) in table]
        self.assertEqual(len(registered), 23)
        cv16_registered = [n for n in syscalls.NAMES if syscalls.identifier(n) in syscalls.RUN]
        self.assertEqual(len(cv16_registered), 20)

    def test_sol_get_sysvar_clock_ok_oob_not_found_and_missing(self):
        clk_id = address_bytes(sysvars.CLOCK)
        unknown_id = bytes(32)
        prog_ok = ref.file([[
            *_store_bytes_to_stack(-64, clk_id),
            _mov_reg(1, 10), _add_imm(1, -64),
            _mov_reg(2, 10), _add_imm(2, -128),
            _mov_imm(3, 0), _mov_imm(4, 40),
            _call_sys("sol_get_sysvar"),
            _exit(),
        ]])
        prog_oob = ref.file([[
            *_store_bytes_to_stack(-64, clk_id),
            _mov_reg(1, 10), _add_imm(1, -64),
            _mov_reg(2, 10), _add_imm(2, -128),
            _mov_imm(3, 32), _mov_imm(4, 16),
            _call_sys("sol_get_sysvar"),
            _exit(),
        ]])
        prog_nf = ref.file([[
            *_store_bytes_to_stack(-64, unknown_id),
            _mov_reg(1, 10), _add_imm(1, -64),
            _mov_reg(2, 10), _add_imm(2, -128),
            _mov_imm(3, 0), _mov_imm(4, 8),
            _call_sys("sol_get_sysvar"),
            _exit(),
        ]])

        payer = name("sp-payer")
        p_ok, p_oob, p_nf = name("sp-ok"), name("sp-oob"), name("sp-nf")
        clk_data = sysvars.clock(4, 1798657147, 0, 1, 1798657149)
        bank = Bank({payer: Account(5 * SOL)}, m4.CONFIG, {p_ok: prog_ok, p_oob: prog_oob, p_nf: prog_nf}, {sysvars.CLOCK: clk_data})

        out_ok = bank.execute(Transaction(payer, (Instruction(p_ok, (), b""),)))
        self.assertEqual((out_ok.status, out_ok.error), ("processed", None))

        out_oob = bank.execute(Transaction(payer, (Instruction(p_oob, (), b""),)))
        self.assertEqual((out_oob.status, out_oob.error), ("failed", f"InstructionError(0, Custom({SYSVAR_OOB}))"))

        out_nf = bank.execute(Transaction(payer, (Instruction(p_nf, (), b""),)))
        self.assertEqual((out_nf.status, out_nf.error), ("failed", f"InstructionError(0, Custom({SYSVAR_NOT_FOUND}))"))

        bank_no_clk = Bank({payer: Account(5 * SOL)}, m4.CONFIG, {p_ok: prog_ok})
        with self.assertRaisesRegex(Unsupported, "sysvar that this bank does not have"):
            bank_no_clk.execute(Transaction(payer, (Instruction(p_ok, (), b""),)))

    def test_set_and_get_return_data_and_overflow_fault(self):
        prog_rw = ref.file([[
            *_store_bytes_to_stack(-32, b"crust"),
            _mov_reg(1, 10), _add_imm(1, -32),
            _mov_imm(2, 5),
            _call_sys("sol_set_return_data"),
            _mov_reg(1, 10), _add_imm(1, -128),
            _mov_imm(2, 16),
            _mov_reg(3, 10), _add_imm(3, -96),
            _call_sys("sol_get_return_data"),
            _exit(),
        ]])
        prog_big = ref.file([[
            _mov_reg(1, 10), _add_imm(1, -32),
            _mov_imm(2, MAX_RETURN_DATA + 1),
            _call_sys("sol_set_return_data"),
            _exit(),
        ]])
        payer, p_rw, p_big = name("rd-payer"), name("rd-rw"), name("rd-big")
        bank = Bank({payer: Account(5 * SOL)}, m4.CONFIG, {p_rw: prog_rw, p_big: prog_big})

        out_rw = bank.execute(Transaction(payer, (Instruction(p_rw, (), b""),)))
        self.assertEqual((out_rw.status, out_rw.error), ("failed", "InstructionError(0, Custom(5))"))
        self.assertEqual(bank.return_data, (p_rw, b"crust"))

        out_big = bank.execute(Transaction(payer, (Instruction(p_big, (), b""),)))
        self.assertEqual((out_big.status, out_big.error), ("failed", "InstructionError(0, ProgramFailedToComplete)"))

    def test_return_data_cleared_between_transactions_and_top_level_instructions(self):
        prog_set_fail = ref.file([[
            *_store_bytes_to_stack(-32, b"secret"),
            _mov_reg(1, 10), _add_imm(1, -32),
            _mov_imm(2, 6),
            _call_sys("sol_set_return_data"),
            _mov_imm(0, 1),
            _exit(),
        ]])
        prog_set_ok = ref.file([[
            *_store_bytes_to_stack(-32, b"secret"),
            _mov_reg(1, 10), _add_imm(1, -32),
            _mov_imm(2, 6),
            _call_sys("sol_set_return_data"),
            _mov_imm(0, 0),
            _exit(),
        ]])
        prog_get = ref.file([[
            _mov_reg(1, 10), _add_imm(1, -128),
            _mov_imm(2, 16),
            _mov_reg(3, 10), _add_imm(3, -96),
            _call_sys("sol_get_return_data"),
            _exit(),
        ]])
        payer, p_fail, p_ok, p_get = name("rd-iso-payer"), name("rd-iso-fail"), name("rd-iso-ok"), name("rd-iso-get")
        bank = Bank({payer: Account(5 * SOL)}, m4.CONFIG, {p_fail: prog_set_fail, p_ok: prog_set_ok, p_get: prog_get})

        # Failed tx 1 sets return_data; tx 2 must see 0 bytes (exit 0 -> processed).
        out1 = bank.execute(Transaction(payer, (Instruction(p_fail, (), b""),)))
        self.assertEqual((out1.status, out1.error), ("failed", "InstructionError(0, Custom(1))"))
        out2 = bank.execute(Transaction(payer, (Instruction(p_get, (), b""),)))
        self.assertEqual((out2.status, out2.error), ("processed", None))

        # Two sibling top-level instructions in one tx: instruction 1 must not see instruction 0's return_data.
        out3 = bank.execute(Transaction(payer, (Instruction(p_ok, (), b""), Instruction(p_get, (), b""))))
        self.assertEqual((out3.status, out3.error), ("processed", None))

    def test_compute_budget_1222_reconciliation(self):
        """Covers #1222 edge cases (limit(0), u32 max clamp, trailing bytes, snapshot restore with sysvars)."""
        lim = lambda u, tail=b"": Instruction(COMPUTE_BUDGET, (), b"\x02" + struct.pack("<I", u) + tail)
        self.assertEqual(parse_budget([lim(0)]), (0, 0))
        self.assertEqual(parse_budget([lim(151)]), (151, 0))
        self.assertEqual(parse_budget([lim((1 << 32) - 1)]), (1_400_000, 0))
        self.assertEqual(parse_budget([lim(9, b"tail")]), (9, 0))

        payer = name("cb-snap-payer")
        clk = {sysvars.CLOCK: sysvars.clock(4, 1798657147, 0, 1, 1798657149)}
        bank = ComputeBudgetBank({payer: Account(5 * SOL)}, m4.CONFIG, {}, clk)
        saved = json.loads(json.dumps(bank.snapshot()))
        restored = restore_compute_budget(ComputeBudgetBank, saved)
        self.assertEqual(restored.digest(), bank.digest())
        self.assertEqual(restored.sysvars, clk)
        saved["schema"] = "wrong/schema"
        with self.assertRaises(ValueError):
            restore_compute_budget(ComputeBudgetBank, saved)


if __name__ == "__main__":
    unittest.main()
