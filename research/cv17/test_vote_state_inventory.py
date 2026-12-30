"""Scoped vote-state inventory: real imported local bytes and refusal controls."""
from dataclasses import replace
import json
from pathlib import Path
import struct
import unittest

from research.cv17 import vote_state_inventory as v
from research.cv_state_01 import pilot


class TestVoteInventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshots = [pilot.Evidence().snapshot(p) for p in ("before", "after")]
        cls.rows = [next(r for r in s.accounts.values() if r.owner == v.VOTE) for s in cls.snapshots]

    def test_imported_snapshot_fields(self):
        for slot, row in zip((3,71),self.rows):
            with self.subTest(slot=slot):
                d=v.decode(row)
                self.assertEqual(d["version"],"V4")
                self.assertEqual(d["votes"],[{"latency":0,"slot":slot,"confirmation_count":1}])
                self.assertEqual(d["root"],slot)
                self.assertTrue(d["root_equals_first_vote"])
                self.assertEqual(len(d["bls_pubkey_compressed"]),96)
                self.assertEqual(d["block_commission_bps"],10000)
                self.assertEqual(d["inflation_commission_bps"],0)
                self.assertEqual(d["authorized_voters"],[{"epoch":0,"pubkey":d["withdrawer"]}])
                self.assertEqual(d["decoded_bytes"],295)

    def test_wrong_owner_executable_and_size(self):
        row=self.rows[0]
        for bad in [replace(row,owner="11111111111111111111111111111111"),
                    replace(row,executable=True),replace(row,data=row.data[:-1]),
                    replace(row,data=row.data+b"\0")]:
            with self.assertRaises(v.UnsupportedVoteState):
                v.decode(bad)

    def test_bad_version_option_count_confirmation_and_root_option(self):
        row=self.rows[0]
        # V4 header 4 + 4*32 + 2*2 + 8, then optional 48-byte BLS key.
        # Vote vector: count at 193, first latency at 201, slot at 202,
        # confirmation at 210, root option at 214.
        for offset,raw in ((0,struct.pack("<I",2)),(144,b"\2"),
                           (193,struct.pack("<Q",32)),(210,struct.pack("<I",0)),
                           (214,b"\2"),(223,struct.pack("<Q",65))):
            bad=bytearray(row.data);bad[offset:offset+len(raw)]=raw
            with self.subTest(offset=offset),self.assertRaises(v.UnsupportedVoteState):
                v.decode(replace(row,data=bytes(bad)))

    def test_receipt_matches_and_never_claims_consensus(self):
        replay=v.receipt()
        saved=json.loads(Path(v.__file__).with_name("vote-state-inventory.json").read_text())
        self.assertEqual(replay,saved)
        for k in ("authenticated_by_stake_votes","vote_execution","fork_choice","voting","public_network_used","rust_reference_differential"):
            self.assertIs(replay[k],False)
        self.assertEqual([s["decoded"] for s in replay["snapshots"]],[1,1])
