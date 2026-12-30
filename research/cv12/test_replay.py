from pathlib import Path
import json
import tempfile
import unittest
from .replay import run

class NativeHostReplay(unittest.TestCase):
    def test_replay(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(Path(d)),json.loads(Path(__file__).with_name('receipt.json').read_text()))
