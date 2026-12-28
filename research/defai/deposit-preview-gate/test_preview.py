import unittest
from deposit_preview import preview

class TestPreview(unittest.TestCase):
    def test_exact_amount(self):
        self.assertEqual(preview("devnet", "0.125")["amount_lamports"], "125000000")
    def test_one_lamport(self):
        self.assertEqual(preview("devnet", "0.000000001")["amount_lamports"], "1")
    def test_no_transaction(self):
        x = preview("devnet", "1")
        self.assertIsNone(x["unsigned_transaction"])
        self.assertIsNone(x["program_id"])
        self.assertIsNone(x["fee_lamports"])
        self.assertFalse(x["signed"])
        self.assertFalse(x["broadcast"])
    def test_cluster(self):
        for c in ["mainnet-beta", "edgenet", "unknown"]:
            with self.assertRaises(ValueError): preview(c, "1")
    def test_amount(self):
        for x in ["0", "-1", "1e1", "01", "0.0000000001", "18446744074", 1]:
            with self.assertRaises(ValueError): preview("devnet", x)
if __name__ == "__main__": unittest.main()
