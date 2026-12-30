import json
import unittest
from pathlib import Path
from .replay_doc import report

class DocProjectionTests(unittest.TestCase):
    def test_receipt(self):
        self.assertEqual(report(), json.loads(Path(__file__).with_name('receipt.json').read_text()))
    def test_reopen(self):
        out = report()
        self.assertTrue(out['reopen_matches'])
        self.assertEqual((out['transactions'], out['accounts'], out['observed_fee']), (1, 3, 5000))
