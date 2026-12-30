import unittest
from research.cv15.account_state import replay
class AccountStateTest(unittest.TestCase):
    def test_ordinary_account_state(self):
        r=replay()
        self.assertEqual(r["transfers"],300)
        self.assertEqual(r["named_account_matches"],1800)
        self.assertEqual(r["field_matches"],7200)
        self.assertEqual(r["projected_commitment_matches"],300)
        self.assertEqual(r["checkpoint_matches"],25)
        self.assertFalse(r["agave_bank_hash_parity"])
        self.assertFalse(r["voting"])
if __name__=="__main__":
    unittest.main()
