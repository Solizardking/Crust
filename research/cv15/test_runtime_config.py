import unittest
from research.cv15.runtime_config import replay
class RuntimeConfigTest(unittest.TestCase):
    def test_ordinary_configuration(self):
        r=replay()
        self.assertEqual(r["epoch_checks"],600)
        self.assertEqual(r["rent_checks"],387)
        self.assertFalse(r["bank_hash_parity"])
        self.assertFalse(r["voting"])
if __name__=="__main__":
    unittest.main()
