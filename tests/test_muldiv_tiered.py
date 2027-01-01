"""Shared 3-tier muldiv agrees with Python integers, including rejects."""
import importlib.util
import random
import struct
import unittest

from compiler.sbpf_finance_wide import muldiv_probe_image, muldiv_tiered_probe_image

U = (1 << 64) - 1


def muldiv(a, b, d):
    if d == 0 or a * b // d > U:
        return None
    return a * b // d


@unittest.skipUnless(importlib.util.find_spec("solders"), "solders not installed")
class TieredMuldivTests(unittest.TestCase):
    def runner(self, image):
        from solders.account import Account
        from solders.instruction import AccountMeta, Instruction
        from solders.keypair import Keypair
        from solders.litesvm import LiteSVM
        from solders.pubkey import Pubkey
        from solders.transaction import Transaction
        from solders.transaction_metadata import TransactionMetadata

        vm = LiteSVM()
        payer = Keypair.from_seed(bytes(range(32)))
        vm.airdrop(payer.pubkey(), 10**12)
        pid, key = Pubkey.from_bytes(bytes([42]) * 32), Pubkey.from_bytes(bytes([43]) * 32)
        vm.add_program(pid, image)
        origin = Account(10_000_000, b"\xff" * 48, pid)

        def run(a, b, d):
            vm.expire_blockhash()
            vm.set_account(key, origin)
            payload = struct.pack("<10Q", 0, a, b, d, *[0] * 6)
            ix = Instruction(pid, payload, [AccountMeta(key, False, True)])
            tx = Transaction.new_signed_with_payer(
                [ix], payer.pubkey(), [payer], vm.latest_blockhash())
            ok = isinstance(vm.send_transaction(tx), TransactionMetadata)
            return ok, struct.unpack("<6Q", bytes(vm.get_account(key).data))

        return run

    def test_tiered_matches_python_and_legacy_helper(self):
        tiered, legacy = self.runner(muldiv_tiered_probe_image()), self.runner(muldiv_probe_image())
        rng = random.Random(20261226)
        cases = [
            (0, 0, 1), (1, 1, 1), (7, 3, 2), (U, 1, 1), (1, U, 1), (U, U, 1), (U, U, U),
            (1, 1, 0), ((1 << 40) - 1, (1 << 42), (1 << 43) - 1),
            (1 << 40, 1 << 42, 1 << 43), (1 << 32, 1 << 32, 2), (2**63, 2, 1),
        ]
        for _ in range(800):
            cases.append(tuple(rng.getrandbits(rng.choice([1, 16, 32, 40, 43, 63, 64]))
                               for _ in range(3)))
        for a, b, d in cases:
            want = muldiv(a, b, d)
            for run in (tiered, legacy):
                ok, out = run(a, b, d)
                if want is None:
                    self.assertFalse(ok, (a, b, d))
                    self.assertEqual(out, (U,) * 6)
                else:
                    self.assertTrue(ok, (a, b, d, out))
                    self.assertEqual(out, (1, want, U, U, U, U), (a, b, d))


if __name__ == "__main__":
    unittest.main()
