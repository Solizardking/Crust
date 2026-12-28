import json
from pathlib import Path
import unittest
from .replay import report

class LocalLifecycleTest(unittest.TestCase):
    def test_receipt(self):
        self.assertEqual(report(),json.loads(Path(__file__).with_name('receipt.json').read_text()))
    def test_ordinary_lifecycle(self):
        r=report()
        self.assertEqual((r['blocks'],r['ordinary_records'],r['block_commitments_matched']),(100,2000,100))
        self.assertTrue(r['local_database_rollback_matches'])
