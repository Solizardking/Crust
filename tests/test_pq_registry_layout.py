import unittest
from verify.pq_registry_layout import decode_registry_v1, REFERENCE_COMMIT

class LayoutTest(unittest.TestCase):
    def test_documented_public_layout(self):
        raw = bytes([1, 254]) + bytes(range(32)) + bytes(range(32, 64)) + (123).to_bytes(8, "little")
        out = decode_registry_v1(raw)
        self.assertEqual(out["reference_commit"], REFERENCE_COMMIT)
        self.assertEqual(out["version"], 1)
        self.assertEqual(out["bump"], 254)
        self.assertEqual(out["wallet_hex"], bytes(range(32)).hex())
        self.assertEqual(out["commitment_root_hex"], bytes(range(32, 64)).hex())
        self.assertEqual(out["updated_slot"], 123)
        self.assertFalse(out["account_provenance_verified"])
        self.assertFalse(out["vote_authorization"])
    def test_format(self):
        with self.assertRaises(ValueError):
            decode_registry_v1(b"")
        with self.assertRaises(ValueError):
            decode_registry_v1(bytes(74))
    def test_slot_integer(self):
        raw = bytes([1, 1]) + b"w"*32 + b"r"*32 + (2**64-1).to_bytes(8, "little")
        self.assertEqual(decode_registry_v1(raw)["updated_slot"], 2**64-1)

if __name__ == "__main__":
    unittest.main()
