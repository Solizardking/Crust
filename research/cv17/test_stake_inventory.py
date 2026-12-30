import json
from dataclasses import replace
from pathlib import Path
import unittest

from research.cv17 import stake_inventory as s
from research.cv17.vote_state_inventory import UnsupportedVoteState
from research.cv_state_01 import pilot


class StakeInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snaps=[pilot.Evidence().snapshot(p) for p in ("before","after")]
        cls.rows=[next(r for r in snap.accounts.values() if r.owner==s.STAKE) for snap in cls.snaps]

    def test_link_actual_delegation_not_vote_balance(self):
        for snap,row in zip(self.snaps,self.rows):
            got=s.inventory(snap)
            self.assertEqual((got["decoded"],got["unsupported"]),(1,0))
            found=got["stake_accounts"][0]
            self.assertTrue(found["target_vote_account_decoded"])
            self.assertEqual(found["state"]["delegated_lamports"],999999997717120)
            self.assertNotEqual(found["state"]["delegated_lamports"],row.lamports)
            self.assertEqual(found["state"]["decoded_bytes"],197)
            self.assertTrue(found["state"]["bootstrap_epoch_marker"])

    def test_wrong_owner_bad_variant_flags_length(self):
        row=self.rows[0]
        for r in (replace(row,owner="11111111111111111111111111111111"),
                  replace(row,executable=True),replace(row,data=row.data[:-1]),
                  replace(row,data=b"\x01"+row.data[1:]),
                  replace(row,data=row.data[:196]+b"\x80"+row.data[197:])):
            with self.assertRaises(UnsupportedVoteState):
                s.decode(r)

    def test_receipt_and_false_claims(self):
        r=s.receipt()
        self.assertEqual(r,json.loads(Path(s.__file__).with_name("stake-vote-inventory.json").read_text()))
        for flag in ("effective_stake_computed","stake_set_authenticated","rust_reference_differential","voting","public_network_used"):
            self.assertFalse(r[flag])
