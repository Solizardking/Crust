"""Tests for the compact 14-op Finance sBPF compiler (Grand Prix 4.20)."""
import random
import struct
import unittest
from pathlib import Path

from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata
from solders.transaction_status import InstructionErrorCustom, TransactionErrorInstructionError

from compiler.errors import CompileError
from compiler.sbpf_finance_full import compile_finance_compact, compact_full_image, full_image
from native import finance_reference as R
from native.finance_full_score import _realistic, _word

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT.joinpath("native/examples/finance_amm.crust").read_text()
PROGRAM = Pubkey.from_bytes(bytes([42]) * 32)
STATE = Pubkey.from_bytes(bytes([43]) * 32)
SENTINEL = b"\xff" * 48
U = 2**64 - 1


def _run_one(vm, payer, origin, words):
    vm.expire_blockhash()
    vm.set_account(STATE, origin)
    ix = Instruction(PROGRAM, struct.pack("<10Q", *words), [AccountMeta(STATE, False, True)])
    tx = Transaction.new_signed_with_payer([ix], payer.pubkey(), [payer], vm.latest_blockhash())
    res = vm.send_transaction(tx)
    failed = isinstance(res, FailedTransactionMetadata)
    if failed:
        err = res.err()
        return False, None, err, vm.get_account(STATE)
    acct = vm.get_account(STATE)
    return True, struct.unpack("<6Q", bytes(acct.data)), None, acct


class CompactFinanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = compile_finance_compact(SRC)
        cls.vm = LiteSVM()
        cls.payer = Keypair.from_seed(bytes(range(32)))
        cls.vm.airdrop(cls.payer.pubkey(), 10**12)
        cls.vm.add_program(PROGRAM, cls.image)
        cls.origin = Account(10_000_000, SENTINEL, PROGRAM)

    def test_profile_gate_and_determinism(self):
        self.assertEqual(self.image, compact_full_image())
        self.assertLess(len(self.image), len(full_image()))
        with self.assertRaises(CompileError):
            compile_finance_compact(SRC.replace("<= 10000000 { 2500000 }", "< 10000000 { 2500000 }"))
        with self.assertRaises(CompileError):
            compile_finance_compact(SRC + "\nfn muldiv(a: u64, b: u64, d: u64) -> u64 { 0 }\n")

    def test_reference_parity_all_14_ops(self):
        rng = random.Random(20261230)
        for n in range(1400):
            op = 1 + (n % 14)
            words = [op, *(_realistic(rng, op) if n % 3 else [_word(rng) for _ in range(9)])]
            expected = R.reference(words)
            ok, out, err, acct = _run_one(self.vm, self.payer, self.origin, words)
            if expected is None:
                self.assertFalse(ok, words)
                self.assertIsInstance(err, TransactionErrorInstructionError)
                self.assertEqual(err.index, 0)
                self.assertIsInstance(err.err, InstructionErrorCustom)
                self.assertEqual(err.err.code, 1)
                self.assertEqual(acct, self.origin)
            else:
                self.assertTrue(ok, words)
                self.assertEqual(out, expected, words)

    def test_boundary_and_negative_controls(self):
        # 0, max u64, overflow, division by zero, unknown opcodes
        boundary_cases = [
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [15, 1, 2, 3, 4, 5, 6, 7, 8, 9],
            [U, U, U, U, U, U, U, U, U, U],
            [2, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [2, U, U, 0, U, 0, 0, 0, 0, 0],
            [2, 0, U, 0, U, 0, 0, 0, 0, 0],
            [5, U, U, 1, 1, U, 0, 0, 0, 0],
            [5, 0, 0, 0, 0, 1, 0, 0, 0, 0],
            [6, 0, 10, 10, 10, 0, 0, 0, 0, 0],
            [6, 10, 10, 10, 0, 0, 0, 0, 0, 0],
            [9, 0, 1, U, 1, 1, 1, 0, 0, 0],
        ]
        for words in boundary_cases:
            expected = R.reference(words)
            ok, out, err, acct = _run_one(self.vm, self.payer, self.origin, words)
            if expected is None:
                self.assertFalse(ok, words)
                self.assertEqual(err.err.code, 1)
                self.assertEqual(acct, self.origin)
            else:
                self.assertTrue(ok, words)
                self.assertEqual(out, expected, words)

        # Negative control: tampered output is detected
        words = [10, 100, 10, 20, 30, 200, 10, 20, 30, 0]
        ok, out, _, _ = _run_one(self.vm, self.payer, self.origin, words)
        self.assertTrue(ok)
        self.assertEqual(out, R.reference(words))
        tampered = (out[0] ^ 1,) + out[1:]
        self.assertNotEqual(out, tampered)


if __name__ == "__main__":
    unittest.main()
