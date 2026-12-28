import json
from pathlib import Path
import unittest
from .replay import report


class NativeReplay(unittest.TestCase):
    def test_receipt_and_scope(self):
        r = report()
        self.assertEqual(r, json.loads(Path(__file__).with_name('receipt.json').read_text()))
        self.assertEqual(r['successful_relocations_executed'], 4000)
        self.assertEqual(r['block_commitments_matched'], 200)
        self.assertEqual(r['proof_status'], 'proved')
        self.assertTrue(r['ordinary_local_vm_transaction_rollback_matches'])
        self.assertTrue(r['persisted_final_data_match'])
