import json
import unittest
from .replay import HERE, report

class M2Replay(unittest.TestCase):
    def test_receipt(self):
        self.assertEqual(report(),json.loads((HERE/'receipt.json').read_text()))
