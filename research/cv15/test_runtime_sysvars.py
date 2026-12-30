import unittest
from research.cv15.runtime_sysvars import replay
class SysvarObservationTest(unittest.TestCase):
    def test_ordinary_runtime_snapshot(self):
        r = replay()
        self.assertEqual(r["typed_field_matches"], 13)
        self.assertEqual([a["bytes"] for a in r["accounts"]], [40, 17, 33])
        self.assertTrue(all(a["runtime_owner_match"] for a in r["accounts"]))
        self.assertFalse(r["agave_bank_hash_parity"])
        self.assertFalse(r["voting"])
if __name__=="__main__":
    unittest.main()
