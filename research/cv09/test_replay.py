import tempfile
from pathlib import Path
import unittest
from .replay import fixture, advance, digest

class ReplayTests(unittest.TestCase):
    def test_full_matches_reference(self):
        with tempfile.TemporaryDirectory() as d:
            initial, blocks, expected = fixture()
            height, got = advance(Path(d)/'one.db', initial, blocks)
            self.assertEqual(height, 100)
            self.assertEqual(got, expected)
            self.assertEqual(sum(got.values()), sum(initial.values()))
    def test_checkpoint_matches(self):
        with tempfile.TemporaryDirectory() as d:
            initial, blocks, expected = fixture()
            p = Path(d)/'resume.db'
            self.assertEqual(advance(p, initial, blocks, stop=50)[0], 50)
            self.assertEqual(advance(p, initial, blocks), (100, expected))
    def test_deterministic_fixture(self):
        self.assertEqual(digest(fixture()), digest(fixture()))

if __name__ == '__main__': unittest.main()
