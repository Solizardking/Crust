"""The tower of the offline vote-intent engine against what Agave 4.5.2 said, and what a WAL can and cannot show."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import tower_parity  # noqa: E402
from epoch_stakes.vote_intent import DurableVoteIntentWAL, OfflineVoteIntentEngine, WALCorruptionError  # noqa: E402

RECEIPT = json.loads((HERE / "tower-parity-receipt.json").read_text(encoding="utf-8"))


class TowerParityTests(unittest.TestCase):
    def test_last_towers_are_those_of_agave(self) -> None:
        self.assertEqual(RECEIPT["different"], 0)
        self.assertEqual(len(RECEIPT["last_towers"]), tower_parity.KEPT)
        for seed, tower in RECEIPT["last_towers"].items():
            self.assertEqual(tower_parity.towers(tower_parity.slots(int(seed)))[-1], tower, seed)

    def test_a_vote_gains_nothing_until_the_expired_ones_are_replaced(self) -> None:
        # Slot 8 outlives the votes for 2 and 3 but not the one for 1, which three votes have confirmed.
        self.assertEqual(tower_parity.towers([1, 2, 3, 8])[-1], [None, [[1, 3], [8, 1]]])
        self.assertEqual(tower_parity.towers([1, 2, 3, 8, 9])[-1], [None, [[1, 3], [8, 2], [9, 1]]])
        self.assertEqual(tower_parity.towers([1, 2, 3, 8, 9, 10])[-1], [None, [[1, 4], [8, 3], [9, 2], [10, 1]]])

    def test_no_vote_is_locked_for_longer_than_agave_allows(self) -> None:
        for seed in range(200):
            for _, tower in tower_parity.towers(tower_parity.slots(seed)):
                self.assertLessEqual(max(count for _, count in tower), 31)
                self.assertEqual([c for _, c in tower], sorted({c for _, c in tower}, reverse=True))


class WALTests(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "wal.jsonl"
        self.wal = DurableVoteIntentWAL(self.path)
        for slot in (1, 2, 3):
            self.wal.append({"slot": slot})
        self.raw = self.path.read_bytes()

    def test_every_cut_inside_a_record_is_refused(self) -> None:
        ends = {n + 1 for n, byte in enumerate(self.raw) if byte == 10} | {0}
        for length in range(len(self.raw)):
            self.path.write_bytes(self.raw[:length])
            if length not in ends:
                with self.assertRaises(WALCorruptionError, msg=str(length)):
                    DurableVoteIntentWAL(self.path)

    def test_whole_missing_records_show_only_against_a_tip_kept_elsewhere(self) -> None:
        self.path.write_bytes(b"".join(self.raw.splitlines(keepends=True)[:-1]))
        self.assertEqual(len(DurableVoteIntentWAL(self.path).records), 2)
        with self.assertRaises(WALCorruptionError):
            DurableVoteIntentWAL(self.path, expected_tip=self.wal.tip_hash)
        self.path.write_bytes(self.raw)
        self.assertEqual(len(DurableVoteIntentWAL(self.path, expected_tip=self.wal.tip_hash).records), 3)
        self.path.unlink()
        with self.assertRaises(WALCorruptionError):
            DurableVoteIntentWAL(self.path, expected_tip=self.wal.tip_hash)

    def test_a_record_of_another_tower_rule_is_refused(self) -> None:
        path = Path(self.folder.name) / "other.jsonl"
        DurableVoteIntentWAL(path).append({"cluster_genesis": "g", "slot": 5, "bank_hash": "b", "epoch": 1, "intent_digest": "d", "root_slot": 4})
        with self.assertRaises(WALCorruptionError):
            OfflineVoteIntentEngine(cluster_genesis="g", wal_path=path)


if __name__ == "__main__":
    unittest.main()
