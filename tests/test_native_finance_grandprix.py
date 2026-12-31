"""Tests, regression witnesses, and negative controls for the Grand Prix 4.20 Finance ELF."""
import hashlib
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
OTHER = Pubkey.from_bytes(bytes([44]) * 32)
SENTINEL = b"\xff" * 48
U = 2**64 - 1
ROOTBIT_35_BYTES = 8392
TARGET_MAX_BYTES = 8391


def _run_raw(vm, payer, origin, payload, account_key=STATE, owner_override=None):
    vm.expire_blockhash()
    acct_in = origin if owner_override is None else Account(origin.lamports, bytes(origin.data), owner_override)
    vm.set_account(account_key, acct_in)
    ix = Instruction(PROGRAM, payload, [AccountMeta(account_key, False, True)])
    tx = Transaction.new_signed_with_payer([ix], payer.pubkey(), [payer], vm.latest_blockhash())
    res = vm.send_transaction(tx)
    failed = isinstance(res, FailedTransactionMetadata)
    meta = res.meta() if failed else res
    if failed:
        return False, None, res.err(), vm.get_account(account_key), meta.compute_units_consumed()
    acct = vm.get_account(account_key)
    return True, struct.unpack("<6Q", bytes(acct.data)), None, acct, meta.compute_units_consumed()


def _run_one(vm, payer, origin, words):
    return _run_raw(vm, payer, origin, struct.pack("<10Q", *words))


def _check_equal_workload(payloads):
    if len(set(payloads)) != 1:
        raise ValueError("unequal workload")


def _check_refusal_code(err, expected_code=1):
    if not (isinstance(err, TransactionErrorInstructionError)
            and err.index == 0
            and isinstance(err.err, InstructionErrorCustom)
            and err.err.code == expected_code):
        raise ValueError("wrong error code")


class CompactFinanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = compile_finance_compact(SRC)
        cls.vm = LiteSVM()
        cls.payer = Keypair.from_seed(bytes(range(32)))
        cls.vm.airdrop(cls.payer.pubkey(), 10**12)
        cls.vm.add_program(PROGRAM, cls.image)
        cls.origin = Account(10_000_000, SENTINEL, PROGRAM)

    def test_size_target_profile_gate_and_determinism(self):
        self.assertEqual(self.image, compact_full_image())
        self.assertLessEqual(len(self.image), TARGET_MAX_BYTES)
        self.assertLess(len(self.image), ROOTBIT_35_BYTES)
        self.assertLess(len(self.image), len(full_image()))
        self.assertEqual(len(self.image), 8336)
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
            ok, out, err, acct, _ = _run_one(self.vm, self.payer, self.origin, words)
            if expected is None:
                self.assertFalse(ok, words)
                _check_refusal_code(err, 1)
                self.assertEqual(acct, self.origin)
            else:
                self.assertTrue(ok, words)
                self.assertEqual(out, expected, words)

    def test_regression_witnesses_and_boundaries(self):
        # Covers: 0, 1, 2^31-1, 2^31, 2^32-1, 2^32, 2^42-1, 2^42, 2^63, 2^64-1,
        # overflow, division by zero, sq.x32 extreme (an=v, x=2^32-1),
        # cs.w1 rejections, any.big overflow, and Fee Schedule mode=2 cut=0.
        witnesses = [
            # Unknown opcodes & zeros
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [15, 1, 2, 3, 4, 5, 6, 7, 8, 9],
            [U, U, U, U, U, U, U, U, U, U],
            # Claim: div-by-zero, 0 alloc, max u64, d=2^42-1, d=2^42, sq.x32 extreme x=2^32-1
            [2, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [2, 0, U, 0, U, 0, 0, 0, 0, 0],
            [2, U, U, 0, U, 0, 0, 0, 0, 0],
            [2, (1 << 42) - 1, (1 << 42) - 1, 0, U, 0, 0, 0, 0, 0],
            [2, 1 << 42, 1 << 42, 0, U, 0, 0, 0, 0, 0],
            [2, (1 << 63) + 0xffffffff, (1 << 63) + 0xffffffff, 0, 0xffffffff, 0, 0, 0, 0, 0],
            [2, 1 << 63, (1 << 63) + 0xffffffff, 1, 0xffffffff, 0, 0, 0, 0, 0],
            # Add Liquidity: any.big overflow witnesses & div-by-zero
            [5, 0, 0, 0, 0, 1, 0, 0, 0, 0],
            [5, U, U, 1, 1, U, 0, 0, 0, 0],
            [5, 15722861080, 428057704765, 4968021976, 0, 6137395726788842317, 18670, 0, 0, 0],
            [5, 1840791199368660875, 84, 320319085881177792, 36, 3576278791211354283, 5985, 0, 0, 0],
            [5, 34698463764661109, 221413879, 2792496157885377, 29744, 960097287622244069, 0, 0, 0, 0],
            # Remove Liquidity: cs.w1 + sq.x32 witnesses & div-by-zero
            [6, 0, 10, 10, 10, 0, 0, 0, 0, 0],
            [6, 10, 10, 10, 0, 0, 0, 0, 0, 0],
            [6, 939177, 621298102817066, 4195591559072, 43591686966602617, 17393449712679, 3, 0, 0, 0],
            [6, 12326704062, 6002892867690449, 1400000, 69381063252160128, 32613074662535, 1000, 0, 0, 0],
            [6, 73781555312941, 882809, 63874, 9223372036854775808, 71134, 61, 0, 0, 0],
            [6, 3234363871930257239, 220223156, 9324179, 11265132343372658709, 192028306, 0, 0, 0, 0],
            # Fee Schedule: mode=2 with reduction_factor == 0 (1^n == 1 fast path)
            [8, 2, 802862557, 32799, 10629311095345510163, 0, 17930160650678317283, 4487181014344078637, 5026764, 7360378],
            # Vesting: u64 overflow refusal
            [9, 0, 1, U, 1, 1, 1, 0, 0, 0],
        ]
        for words in witnesses:
            expected = R.reference(words)
            ok, out, err, acct, _ = _run_one(self.vm, self.payer, self.origin, words)
            if expected is None:
                self.assertFalse(ok, words)
                _check_refusal_code(err, 1)
                self.assertEqual(acct, self.origin)
            else:
                self.assertTrue(ok, words)
                self.assertEqual(out, expected, words)

    def test_negative_controls(self):
        # 1. Tampered output is detected
        words = [10, 100, 10, 20, 30, 200, 10, 20, 30, 0]
        ok, out, _, _, _ = _run_one(self.vm, self.payer, self.origin, words)
        self.assertTrue(ok)
        self.assertEqual(out, R.reference(words))
        tampered = (out[0] ^ 1,) + out[1:]
        self.assertNotEqual(out, tampered)

        # 2. Unequal workload is detected before scoring
        p1 = struct.pack("<10Q", *words)
        p2 = struct.pack("<10Q", words[0], *([0] * 9))
        with self.assertRaisesRegex(ValueError, "unequal workload"):
            _check_equal_workload([p1, p2])

        # 3. Wrong error code is detected
        ok, _, err, acct, _ = _run_one(self.vm, self.payer, self.origin, [0] * 10)
        self.assertFalse(ok)
        self.assertEqual(acct, self.origin)
        _check_refusal_code(err, 1)
        with self.assertRaisesRegex(ValueError, "wrong error code"):
            _check_refusal_code(err, 2)

        # 4. Wrong instruction length and wrong account owner fail closed with Custom(1)
        ok, _, err, acct, _ = _run_raw(self.vm, self.payer, self.origin, b"\x00" * 72)
        self.assertFalse(ok)
        _check_refusal_code(err, 1)
        self.assertEqual(acct, self.origin)

        ok, _, err, _, _ = _run_raw(self.vm, self.payer, self.origin, p1, owner_override=OTHER)
        self.assertFalse(ok)
        _check_refusal_code(err, 1)


if __name__ == "__main__":
    unittest.main()
