"""Regression tests ensuring CV-16 and CV-17 runtime syscall profiles stay isolated.

Importing research.cv17.syscalls_parity, sbpf_v0, or block_replay must never mutate
research.cv16.syscalls.RUN. CV-16 and CV-17 test suites must pass in the same Python
process regardless of discovery or execution order, while leaving frozen CV-16 files
and historical receipts byte-identical.
"""
import unittest

from crust_sdk.app import Instruction, address_bytes
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import replay as m4
from research.cv16 import instructions as isa, sbpf, syscalls, sysvars
from research.cv16.bank import Bank
from research.cv17 import block_replay, clock_reference as ref, sbpf_v0, syscalls_parity
from research.cv17.syscalls_parity import (
    CV17_EXTRA_SYSCALLS,
    CV17SyscallBank,
    cv17_syscall_profile,
    cv17_syscall_table,
)


def _call_sys(sys_name):
    h = syscalls.identifier(sys_name)
    return (0x85, 0, 0, 0, h - (1 << 32) if h >= (1 << 31) else h)


class SyscallProfileIsolationTests(unittest.TestCase):
    def test_imports_do_not_mutate_cv16_registry(self):
        self.assertIsNotNone(sbpf_v0)
        self.assertIsNotNone(block_replay)
        self.assertEqual(len(syscalls.RUN), 20)
        for extra in CV17_EXTRA_SYSCALLS:
            self.assertNotIn(syscalls.identifier(extra), syscalls.RUN)

    def test_cv17_table_is_copy_and_has_23_syscalls(self):
        t1 = cv17_syscall_table()
        t2 = cv17_syscall_table()
        self.assertIsNot(t1, syscalls.RUN)
        self.assertIsNot(t1, t2)
        self.assertEqual(len(t1), 23)
        t1[0xDEADBEEF] = lambda m: 0
        self.assertNotIn(0xDEADBEEF, syscalls.RUN)
        self.assertNotIn(0xDEADBEEF, cv17_syscall_table())

    def test_cv16_bank_refuses_cv17_syscalls_while_cv17_bank_executes_and_restores(self):
        clk_id = address_bytes(sysvars.CLOCK)
        prog = ref.file([[
            *[(0x72, 10, 0, -64 + i, b) for i, b in enumerate(clk_id)],
            (0xBF, 1, 10, 0, 0), (0x07, 1, 0, 0, -64),
            (0xBF, 2, 10, 0, 0), (0x07, 2, 0, 0, -128),
            (0xB7, 3, 0, 0, 0), (0xB7, 4, 0, 0, 40),
            _call_sys("sol_get_sysvar"),
            (0x95, 0, 0, 0, 0),
        ]])
        payer, pid = name("iso-payer"), name("iso-prog")
        clk = {sysvars.CLOCK: sysvars.clock(4, 1798657147, 0, 1, 1798657149)}

        cv16_bank = Bank({payer: Account(5 * SOL)}, m4.CONFIG, {pid: prog}, clk)
        with self.assertRaisesRegex(Unsupported, "a syscall"):
            cv16_bank.execute(Transaction(payer, (Instruction(pid, (), b""),)))

        cv17_bank = CV17SyscallBank({payer: Account(5 * SOL)}, m4.CONFIG, {pid: prog}, clk)
        out = cv17_bank.execute(Transaction(payer, (Instruction(pid, (), b""),)))
        self.assertEqual((out.status, out.error), ("processed", None))

        # After CV-17 execution, CV-16 registry is restored to 20 syscalls and still refuses CV-17 syscalls.
        self.assertEqual(len(syscalls.RUN), 20)
        with self.assertRaisesRegex(Unsupported, "a syscall"):
            cv16_bank.execute(Transaction(payer, (Instruction(pid, (), b""),)))

    def test_profile_context_restores_on_exception(self):
        self.assertEqual(len(syscalls.RUN), 20)
        with self.assertRaises(RuntimeError):
            with cv17_syscall_profile():
                self.assertEqual(len(syscalls.RUN), 23)
                raise RuntimeError("boom")
        self.assertEqual(len(syscalls.RUN), 20)

    def test_refusal_under_default_vs_cv17_profile(self):
        prog = ref.file([[_call_sys("sol_set_return_data"), (0x95, 0, 0, 0, 0)]])
        code, _, _ = sbpf.load(prog)
        self.assertEqual(isa.refusal(code), "a syscall")
        with cv17_syscall_profile():
            self.assertIsNone(isa.refusal(code))
        self.assertEqual(isa.refusal(code), "a syscall")

    def test_register_syscalls_does_not_mutate_cv16(self):
        before = set(syscalls.RUN.keys())
        names = syscalls_parity.register_syscalls()
        self.assertEqual(names, tuple(CV17_EXTRA_SYSCALLS))
        self.assertEqual(set(syscalls.RUN.keys()), before)


if __name__ == "__main__":
    unittest.main()
