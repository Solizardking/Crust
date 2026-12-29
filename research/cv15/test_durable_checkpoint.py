import tempfile
import unittest
from pathlib import Path
from research.cv15.durable_checkpoint import publish, load


class DurableCheckpointTest(unittest.TestCase):
    def test_ordinary_successive_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "checkpoint.json"
            for slot in (4, 8, 12):
                checkpoint = {"slot": slot, "fictional_counts": list(range(slot))}
                publish(path, checkpoint)
                self.assertEqual(load(path), checkpoint)
                self.assertEqual(list(Path(tmp).iterdir()), [path])
