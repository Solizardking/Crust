import struct
import unittest

from research.cv15.bounded_sysvar_bytes import clock_bytes, history_bytes


class BoundedSysvarTest(unittest.TestCase):
    def test_ordinary_clock(self):
        for slot in range(17):
            raw = clock_bytes(slot)
            self.assertEqual(len(raw), 40)
            self.assertEqual(struct.unpack("<QqQQq", raw), (slot, 0, 0, 1, 0))

    def test_ordinary_history(self):
        for slot in range(17):
            raw = history_bytes(slot)
            self.assertEqual(len(raw), 131097)
            self.assertEqual(struct.unpack_from("<BQ", raw), (1, 16384))
            self.assertEqual(int.from_bytes(raw[9:-16], "little"), (1 << (slot + 1)) - 1)
            self.assertEqual(struct.unpack("<QQ", raw[-16:]), (1048576, slot + 1))
