from pathlib import Path
import sqlite3
import tempfile
import unittest

try:
    import solders
except ModuleNotFoundError:
    solders = None


@unittest.skipUnless(solders, "requires solders 0.29.0")
class Checkpoints(unittest.TestCase):
    def test_resume(self):
        from native.cv08 import worker
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.db", Path(tmp)/"b.db"
            ref = worker(a, 4)
            worker(b, 2)
            resumed = worker(b, 4)
            self.assertEqual(resumed, dict(ref, start=2))
            self.assertEqual(ref["rejected"], 80)

    def test_corruption(self):
        from native.cv08 import worker
        for sql in ("UPDATE accounts SET data=zeroblob(24) WHERE k=0",
                    "DELETE FROM blocks WHERE h=1",
                    "UPDATE blocks SET events=zeroblob(64) WHERE h=2",
                    "UPDATE blocks SET errors=0 WHERE h=1"):
            with self.subTest(sql=sql), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp)/"test.db"
                worker(path, 2)
                db = sqlite3.connect(path)
                db.execute(sql)
                db.commit()
                db.close()
                with self.assertRaises(ValueError):
                    worker(path, 3)

    def test_distinct_keys_and_order(self):
        from native.cv08 import initial, root, chain, ZERO
        self.assertNotEqual(root(initial()), root(initial()[::-1]))
        self.assertNotEqual(chain(ZERO, 1, b"ab", initial(), 0),
                            chain(ZERO, 1, b"ba", initial(), 0))
