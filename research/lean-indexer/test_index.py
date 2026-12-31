import dataclasses
import json
import unittest
from crust_sdk.app import address
from crust_sdk.indexer import Block, Index, Scope, Transaction
from replay import build_capture, load_capture

def h(n):
    return address(bytes([n]) * 32)

class IndexTest(unittest.TestCase):
    def setUp(self):
        self.tx = Transaction("ab" * 64, "cd" * 32, "legacy")
        self.a = Block(10, h(1), 8, h(3), (self.tx,))
        self.b = Block(12, h(2), 10, h(1), ())
        self.scope = Scope(h(4), "finalized-reported-fixture", (10,12), (1,0), "00"*32, 8, h(3))
    def test_local_capture(self):
        index = build_capture(load_capture())
        receipt = index.receipt()
        self.assertEqual((receipt["blocks"],receipt["included_transactions"]), (68,162))
        self.assertFalse(receipt["reported_parent_links_checked"])
        self.assertFalse(receipt["consensus_verified"])
        self.assertEqual(receipt, build_capture(load_capture()).receipt())
        self.assertIsNone(index.block(73))
    def test_source_tampering(self):
        raw = load_capture()
        raw["blocks.json"] += b" "
        with self.assertRaises(ValueError):
            build_capture(raw)
    def test_idempotent_and_order_independent(self):
        index = Index(self.scope,(self.a,self.b))
        self.assertEqual(index.receipt(), Index(self.scope,(self.b,self.a,self.a)).receipt())
        self.assertEqual(index.transaction(self.tx.signature), (10,0,self.tx))
        self.assertTrue(index.receipt()["reported_parent_links_checked"])
        self.assertFalse(index.receipt()["consensus_verified"])
    def test_wrong_parent(self):
        with self.assertRaises(ValueError):
            Index(self.scope,(self.a,dataclasses.replace(self.b, previous_blockhash=h(8))))
    def test_wrong_parent_slot(self):
        with self.assertRaises(ValueError):
            Index(self.scope,(self.a,dataclasses.replace(self.b,parent_slot=9)))
    def test_slot_disagreement(self):
        with self.assertRaises(ValueError):
            Index(self.scope,(self.a,self.b,dataclasses.replace(self.a,blockhash=h(5))))
    def test_missing_and_extra(self):
        for blocks in ((self.a,), (self.a,self.b,Block(13,h(6),12,h(2),()))):
            with self.assertRaises(ValueError):
                Index(self.scope,blocks)
    def test_count_mismatch(self):
        with self.assertRaises(ValueError):
            Index(self.scope,(dataclasses.replace(self.a,transactions=()),self.b))
    def test_duplicate_signature(self):
        with self.assertRaises(ValueError):
            Index(dataclasses.replace(self.scope,counts=(1,1)),(self.a,dataclasses.replace(self.b,transactions=(self.tx,))))
    def test_payload_bound(self):
        i = Index(self.scope,(self.a,self.b))
        j = Index(self.scope,(dataclasses.replace(self.a,transactions=(dataclasses.replace(self.tx,wire_sha256="ef"*32),)),self.b))
        self.assertNotEqual(i.receipt()["index_sha256"],j.receipt()["index_sha256"])
    def test_boolean_slot_refused(self):
        with self.assertRaises(ValueError):
            Index(dataclasses.replace(self.scope,slots=(True,12)),(self.a,self.b))
    def test_unknown_commitment_refused(self):
        with self.assertRaises(ValueError):
            Index(dataclasses.replace(self.scope,commitment="verified"),(self.a,self.b))

if __name__ == "__main__":
    unittest.main()

