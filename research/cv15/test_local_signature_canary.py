import unittest
from research.cv15.local_signature_canary import replay

class LocalSignatureCanaryTest(unittest.TestCase):
    def test_ordinary_transfers(self):
        result = replay()
        self.assertEqual(result["message_matches"], 3)
        self.assertEqual(result["signed_reference_transactions"], 3)
        self.assertEqual(result["balance_matches"], 6)
        self.assertFalse(result["bank_signature_verification"])
        self.assertFalse(result["voting"])

if __name__ == "__main__":
    unittest.main()
