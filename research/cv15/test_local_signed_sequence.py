import unittest
from research.cv15.local_signed_sequence import replay
class SignedSequenceTest(unittest.TestCase):
    def test_ordinary_sequence(self):
        r = replay()
        self.assertEqual(r["signed_reference_transactions"], 200)
        self.assertEqual(r["message_matches"], 200)
        self.assertEqual(r["balance_matches"], 800)
        self.assertEqual(r["checkpoint_matches"], 20)
        self.assertFalse(r["reference_bank_hash_parity"])
        self.assertFalse(r["voting"])
if __name__ == "__main__":
    unittest.main()
