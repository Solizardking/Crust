import struct
import unittest

from research.cv15.bounded_hash_sysvars import recent_bytes, slot_hash_bytes
from research.cv14.m4.ledger import blockhash


class HashSysvarTest(unittest.TestCase):
    def test_ordinary_recent(self):
        seed = [blockhash(0) + struct.pack("<Q", 5000)]
        data = recent_bytes(seed, 2, 5000)
        self.assertEqual(len(data), 6008)
        self.assertEqual(struct.unpack_from("<Q", data)[0], 3)
        self.assertEqual(data[8:40], blockhash(2))
        self.assertEqual(data[48:80], blockhash(1))
        self.assertEqual(data[88:128], seed[0])
        self.assertFalse(any(data[128:]))

    def test_ordinary_slots(self):
        data = slot_hash_bytes([blockhash(0), blockhash(1)])
        self.assertEqual(len(data), 20488)
        self.assertEqual(struct.unpack_from("<QQ", data), (2, 1))
        self.assertEqual(data[16:48], blockhash(1))
        self.assertEqual(struct.unpack_from("<Q", data, 48)[0], 0)
        self.assertEqual(data[56:88], blockhash(0))
        self.assertFalse(any(data[88:]))
