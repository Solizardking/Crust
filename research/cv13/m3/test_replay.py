import json
from pathlib import Path
import tempfile
import unittest
from .replay import HERE, run

class NativeObservation(unittest.TestCase):
    def test_fixed_projection(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(Path(d)),json.loads((HERE/'receipt.json').read_text()))
