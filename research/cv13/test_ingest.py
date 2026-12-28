import json
from pathlib import Path
import tempfile
import unittest
from .ingest import HERE, PIN, digest, project, report, ingest

class LocalEnvelope(unittest.TestCase):
    def test_capture_and_receipt(self):
        raw=(HERE/'block.json').read_bytes()
        self.assertEqual(digest(raw),PIN)
        self.assertEqual(report(raw,32),json.loads((HERE/'receipt.json').read_text()))
    def test_ordinary_reopen(self):
        raw=(HERE/'block.json').read_bytes()
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/'observation.db'
            self.assertEqual(ingest(file,[(raw,32)]),ingest(file,[(raw,32)]))
    def test_scope_boundary(self):
        bare=json.loads((HERE/'block.json').read_bytes())
        bare['result']['transactions']=[{'version':'legacy'}]
        with self.assertRaisesRegex(ValueError,'only accepts empty'):
            project(json.dumps(bare).encode(),32)
