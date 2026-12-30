"""Tests for v0 message ingress, ALT resolution, and the 4-lane 167/168 Agave 4.5.2 replay."""
import json
from pathlib import Path
import struct
import unittest

from solders.hash import Hash
from solders.instruction import AccountMeta as SAccountMeta, Instruction as SInstruction
from solders.keypair import Keypair
from solders.message import MessageV0
from solders.address_lookup_table_account import AddressLookupTableAccount
from solders.pubkey import Pubkey
from solders.transaction import VersionedTransaction

from crust_sdk.app import SYSTEM_PROGRAM
from research.cv14.m1.bank import Account, Unsupported
from research.cv14.m1.replay import SOL
from research.cv14.m4 import replay as m4
from research.cv17.clock_account import ClockAccountBank
from research.cv17.v0_alt import ALT_PROGRAM, admit_v0, encode_alt, parse_alt, replay_all_four_lanes

HERE = Path(__file__).resolve().parent
RECEIPT = json.loads((HERE / "lanes-receipt.json").read_text(encoding="utf-8"))


class V0AltTests(unittest.TestCase):
    def test_v0_transaction_with_alt_resolves_and_executes(self):
        payer_kp = Keypair()
        dst_kp = Keypair()
        lut_key = Pubkey.new_unique()
        lut_data = encode_alt([bytes(dst_kp.pubkey())], last_extended_slot=1, last_extended_start=0)
        lut_acct = Account(SOL, lut_data, ALT_PROGRAM, False)

        ins = SInstruction(
            Pubkey.from_string(SYSTEM_PROGRAM),
            struct.pack("<IQ", 2, 12345),
            [SAccountMeta(payer_kp.pubkey(), True, True), SAccountMeta(dst_kp.pubkey(), False, True)],
        )
        lut_obj = AddressLookupTableAccount(key=lut_key, addresses=[dst_kp.pubkey()])
        msg = MessageV0.try_compile(payer_kp.pubkey(), [ins], [lut_obj], Hash.default())
        vtx = VersionedTransaction(msg, [payer_kp])
        raw = bytes(vtx)

        payer_s, dst_s = str(payer_kp.pubkey()), str(dst_kp.pubkey())
        bank = ClockAccountBank({payer_s: Account(5 * SOL), dst_s: Account(SOL)}, m4.CONFIG, {})
        tx, _, _ = admit_v0(raw, bank, frozenset({payer_s, dst_s}), {str(lut_key): lut_acct}, current_slot=5)
        out = bank.execute(tx)
        self.assertEqual((out.status, out.error, out.fee, out.units), ("processed", None, 5000, 150))
        self.assertEqual(bank.get(dst_s).lamports, SOL + 12345)
        self.assertEqual(bank.get(payer_s).lamports, 5 * SOL - 5000 - 12345)

    def test_alt_refusals(self):
        k = bytes(Pubkey.new_unique())
        # Wrong owner
        with self.assertRaises(Unsupported):
            parse_alt(Account(SOL, encode_alt([k]), SYSTEM_PROGRAM, False), 10)
        # Deactivated table at slot > deactivation_slot
        with self.assertRaises(Unsupported):
            parse_alt(Account(SOL, encode_alt([k], deactivation_slot=5), ALT_PROGRAM, False), 6)
        # Same-slot extended address not yet active
        active = parse_alt(Account(SOL, encode_alt([k], last_extended_slot=10, last_extended_start=0), ALT_PROGRAM, False), 10)
        self.assertEqual(active, ())

    def test_four_lane_receipt_matches_167_of_168(self):
        live = replay_all_four_lanes()
        self.assertEqual(live, RECEIPT)
        ex = live["four_lane_execution"]
        self.assertEqual((ex["transactions"], ex["same"], ex["different"], ex["blocked"], ex["unsupported"]), (168, 167, 0, 0, 1))
        self.assertEqual(ex["remaining_not_run_by_crust"][0]["title"], "not supported: a memo, a v0 program")


if __name__ == "__main__":
    unittest.main()
