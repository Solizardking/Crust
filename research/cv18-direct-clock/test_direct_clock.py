import unittest
from direct_clock import extract, instrument, ANCHOR, MARK

class Direct(unittest.TestCase):
    def log(self,rows):
        return "\n".join(f"info {MARK} slot={s} nanos={t}" for s,t in rows)
    def test_exact(self):
        self.assertEqual(extract(self.log([(3,7),(4,10)]),3,4),{"3":7,"4":10})
    def test_missing(self):
        with self.assertRaises(ValueError): extract(self.log([(3,7)]),3,4)
    def test_conflict(self):
        with self.assertRaises(ValueError): extract(self.log([(3,7),(3,8)]),3,3)
    def test_malformed(self):
        with self.assertRaises(ValueError): extract(f"{MARK} slot=3 nanos=nan",3,3)
    def test_reverse(self):
        with self.assertRaises(ValueError): extract(self.log([(3,10),(4,7)]),3,4)
    def test_duplicate_equal(self):
        self.assertEqual(extract(self.log([(3,7),(3,7)]),3,3),{"3":7})
    def test_instrument(self):
        s=instrument("fn f() {\n"+ANCHOR+"\n}")
        self.assertIn(MARK,s)
        for x in ("unknown",s,ANCHOR+"\n"+ANCHOR):
            with self.assertRaises(ValueError): instrument(x)
if __name__=="__main__": unittest.main()
