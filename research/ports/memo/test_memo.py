import json
from pathlib import Path
import unittest
from .replay import report

class MemoModelTest(unittest.TestCase):
    def test_receipt(self):
        self.assertEqual(report(),json.loads(Path(__file__).with_name('receipt.json').read_text()))
