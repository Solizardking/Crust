import base64
import struct
import unittest

from research.cv14.m4.ledger import blockhash
from research.cv15.bounded_sysvar_bytes import CLOCK, HISTORY, clock_bytes, history_bytes
from research.cv15.bounded_hash_sysvars import RECENT, SLOT_HASHES, encode, slot_hash_bytes
from research.cv15.initial_snapshot_replay import address_bytes, replay


class InitialSnapshotReplayTest(unittest.TestCase):
    def test_ordinary_fixture_progression(self):
        def fixture(key, data):
            return {"key": address_bytes(key), "lamports": (128 + len(data))*6960,
                    "owner": address_bytes("Sysvar1111111111111111111111111111111111111"),
                    "executable": False, "data": base64.b64encode(data).decode()}
        initial = [
            fixture(CLOCK, clock_bytes(0)),
            fixture(HISTORY, history_bytes(0)),
            fixture(RECENT, encode([blockhash(0) + struct.pack("<Q", 5000)], 6008)),
        ]
        states = list(replay(initial))
        self.assertEqual(len(states), 17)
        self.assertNotIn(SLOT_HASHES, states[0][0])
        self.assertEqual(len({digest for _, digest in states}), 17)
        for n, (state, _) in enumerate(states[1:], 1):
            self.assertEqual(base64.b64decode(state[SLOT_HASHES]["data"]),
                             slot_hash_bytes([d for _, d in states[:n]]))
