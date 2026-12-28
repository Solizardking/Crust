import json
import unittest
from .replay import HERE, report

class Continuity(unittest.TestCase):
    def test_fixed_capture(self):
        self.assertEqual(report(),json.loads((HERE/'receipt.json').read_text()))
