"""Comprehensive tests & 10,000-vector seeded differential/negative suite for Crust Lean Indexer (I0-I2)."""
from __future__ import annotations

import hashlib
from pathlib import Path
import random
import sqlite3
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from indexer import (  # noqa: E402
    CV_STATE_01_GENESIS,
    ChainIndexStore,
    IndexedBlock,
    IndexedTx,
    load_cv_state_01,
    verify_merkle_proof,
)


def _b58_hash(seed: int) -> str:
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    digest = hashlib.sha256(f"bh-{seed}".encode()).digest()
    return "".join(alphabet[b % len(alphabet)] for b in digest) + "111111111111"


class CvState01AndWalTests(unittest.TestCase):
    def test_cv_state_01_pinned_68_blocks_162_txs_6_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "cv.sqlite"
            store = load_cv_state_01(db)
            st = store.status_receipt()
            self.assertEqual(st["schema"], "crust/chain-index/v1")
            self.assertEqual(st["commitment"], "confirmed-local")
            self.assertEqual(st["block_count"], 68)
            self.assertEqual(st["transaction_count"], 162)
            self.assertEqual(st["excluded_events"].get("simulation_refusal"), 6)
            self.assertEqual(st["covered_slot_range"], [5, 72])
            self.assertFalse(st["evidence_layers"]["cryptographic_consensus"])

            # Verify Merkle witness for block 72
            b72 = store.get_block_with_proof(72)
            self.assertEqual(b72["status"], "indexed")
            self.assertTrue(b72["inclusion_witness"]["verified_locally"])

            # Verify outside-range slot is honestly labeled
            b999 = store.get_block_with_proof(999)
            self.assertEqual(b999["status"], "outside_covered_range")

            # Verify SQLite WAL mode & durability across reopen
            mode = store.conn.execute("PRAGMA journal_mode;").fetchone()[0]
            self.assertEqual(mode.lower(), "wal")
            root_before = st["dataset_root"]
            store.close()

            reopened = ChainIndexStore(
                db,
                genesis=CV_STATE_01_GENESIS,
                commitment="confirmed-local",
                source_sha256=st["source_sha256"],
            )
            self.assertEqual(reopened.status_receipt()["dataset_root"], root_before)
            reopened.close()

    def test_strict_finalized_fixture_and_rollback_control(self):
        genesis = _b58_hash(1)
        anchor = _b58_hash(2)
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "fin.sqlite"
            store = ChainIndexStore(
                db,
                genesis=genesis,
                commitment="finalized-reported-fixture",
                source_sha256="b" * 64,
                anchor_slot=10,
                anchor_blockhash=anchor,
            )
            bh11 = _b58_hash(11)
            res = store.ingest_block(IndexedBlock(
                genesis=genesis, slot=11, blockhash=bh11,
                parent_slot=10, previous_blockhash=anchor,
                transactions=(IndexedTx("aa" * 64, 0, "11" * 32, "legacy", ("Prog111111111111111111111111111111111111111",)),),
            ))
            self.assertEqual(res, "inserted")

            # Idempotent re-ingest succeeds
            self.assertEqual(store.ingest_block(IndexedBlock(
                genesis=genesis, slot=11, blockhash=bh11,
                parent_slot=10, previous_blockhash=anchor,
                transactions=(IndexedTx("aa" * 64, 0, "11" * 32, "legacy", ("Prog111111111111111111111111111111111111111",)),),
            )), "idempotent")

            # Conflicting block at slot 11 MUST refuse and roll back cleanly
            with self.assertRaises(ValueError):
                store.ingest_block(IndexedBlock(
                    genesis=genesis, slot=11, blockhash=_b58_hash(999),
                    parent_slot=10, previous_blockhash=anchor,
                    transactions=(),
                ))

            # Fork / wrong previous_blockhash at slot 12 MUST refuse
            with self.assertRaises(ValueError):
                store.ingest_block(IndexedBlock(
                    genesis=genesis, slot=12, blockhash=_b58_hash(12),
                    parent_slot=11, previous_blockhash=_b58_hash(777),
                    transactions=(),
                ))

            # Mixed genesis MUST refuse
            with self.assertRaises(ValueError):
                store.ingest_block(IndexedBlock(
                    genesis=_b58_hash(888), slot=12, blockhash=_b58_hash(12),
                    parent_slot=11, previous_blockhash=bh11,
                    transactions=(),
                ))

            # Simulation refusal (in_block=False) MUST refuse
            with self.assertRaises(ValueError):
                store.ingest_block(IndexedBlock(
                    genesis=genesis, slot=12, blockhash=_b58_hash(12),
                    parent_slot=11, previous_blockhash=bh11,
                    transactions=(IndexedTx("cc" * 64, 0, "22" * 32, "legacy", (), in_block=False),),
                ))

            # Unsupported transaction version MUST refuse
            with self.assertRaises(ValueError):
                store.ingest_block(IndexedBlock(
                    genesis=genesis, slot=12, blockhash=_b58_hash(12),
                    parent_slot=11, previous_blockhash=bh11,
                    transactions=(IndexedTx("dd" * 64, 0, "33" * 32, "v99"),),
                ))

            # Verify rollback left only slot 11 intact
            st = store.status_receipt()
            self.assertEqual(st["block_count"], 1)
            self.assertEqual(st["transaction_count"], 1)
            store.close()

    def test_10000_seeded_valid_and_invalid_vectors(self):
        """Run 10,000 deterministic seeded vectors: valid inserts, idempotent repeats,
        slot skips, forks, conflicts, mixed genesis, bad versions, simulations, truncation."""
        rng = random.Random(20261231)
        genesis = _b58_hash(500)
        anchor = _b58_hash(501)
        store = ChainIndexStore(
            ":memory:",
            genesis=genesis,
            commitment="finalized-reported-fixture",
            source_sha256="c" * 64,
            anchor_slot=0,
            anchor_blockhash=anchor,
        )
        chain_hashes = {0: anchor}
        last_slot = 0
        valid_blocks: dict[int, IndexedBlock] = {}
        inserted_count = 0
        idempotent_count = 0
        refused_count = 0

        for i in range(10_000):
            case = i % 10
            if case in (0, 1, 2, 3):
                # Valid sequential or slot-skip block
                step = 1 if case < 3 else rng.choice([2, 3])
                slot = last_slot + step
                bh = _b58_hash(10_000 + i)
                tx = IndexedTx(
                    signature=hashlib.sha512(f"sig-{i}".encode()).hexdigest(),
                    ordinal=0,
                    wire_sha256=hashlib.sha256(f"wire-{i}".encode()).hexdigest(),
                    version="legacy" if i % 2 == 0 else "v0",
                )
                blk = IndexedBlock(
                    genesis=genesis,
                    slot=slot,
                    blockhash=bh,
                    parent_slot=last_slot,
                    previous_blockhash=chain_hashes[last_slot],
                    transactions=(tx,),
                )
                self.assertEqual(store.ingest_block(blk), "inserted")
                chain_hashes[slot] = bh
                valid_blocks[slot] = blk
                last_slot = slot
                inserted_count += 1
            elif case == 4 and valid_blocks:
                # Idempotent repeat of exact previously ingested block
                blk = valid_blocks[last_slot]
                self.assertEqual(store.ingest_block(blk), "idempotent")
                idempotent_count += 1
            elif case == 5 and valid_blocks:
                # Conflicting block at existing slot -> refuse
                blk = valid_blocks[last_slot]
                bad = IndexedBlock(
                    genesis=genesis, slot=blk.slot, blockhash=_b58_hash(900_000 + i),
                    parent_slot=blk.parent_slot, previous_blockhash=blk.previous_blockhash,
                    transactions=(),
                )
                with self.assertRaises(ValueError):
                    store.ingest_block(bad)
                refused_count += 1
            elif case == 6:
                # Fork / wrong previous_blockhash -> refuse
                bad = IndexedBlock(
                    genesis=genesis, slot=last_slot + 1, blockhash=_b58_hash(800_000 + i),
                    parent_slot=last_slot, previous_blockhash=_b58_hash(700_000 + i),
                    transactions=(),
                )
                with self.assertRaises(ValueError):
                    store.ingest_block(bad)
                refused_count += 1
            elif case == 7:
                # Mixed genesis -> refuse
                bad = IndexedBlock(
                    genesis=_b58_hash(600_000 + i), slot=last_slot + 1, blockhash=_b58_hash(500_000 + i),
                    parent_slot=last_slot, previous_blockhash=chain_hashes[last_slot],
                    transactions=(),
                )
                with self.assertRaises(ValueError):
                    store.ingest_block(bad)
                refused_count += 1
            elif case == 8:
                # Attempted simulation refusal -> refuse
                bad_tx = IndexedTx(
                    signature=hashlib.sha512(f"sim-{i}".encode()).hexdigest(),
                    ordinal=0,
                    wire_sha256=hashlib.sha256(f"simw-{i}".encode()).hexdigest(),
                    version="legacy",
                    in_block=False,
                )
                bad = IndexedBlock(
                    genesis=genesis, slot=last_slot + 1, blockhash=_b58_hash(400_000 + i),
                    parent_slot=last_slot, previous_blockhash=chain_hashes[last_slot],
                    transactions=(bad_tx,),
                )
                with self.assertRaises(ValueError):
                    store.ingest_block(bad)
                refused_count += 1
            else:
                # Truncated signature or unsupported tx version -> refuse
                bad_tx = IndexedTx(
                    signature="abcd",
                    ordinal=0,
                    wire_sha256="1234",
                    version="v2-unsupported",
                )
                bad = IndexedBlock(
                    genesis=genesis, slot=last_slot + 1, blockhash=_b58_hash(300_000 + i),
                    parent_slot=last_slot, previous_blockhash=chain_hashes[last_slot],
                    transactions=(bad_tx,),
                )
                with self.assertRaises(ValueError):
                    store.ingest_block(bad)
                refused_count += 1

        self.assertEqual(inserted_count + idempotent_count + refused_count, 10_000)
        self.assertEqual(inserted_count, 4_000)
        self.assertEqual(idempotent_count, 1_000)
        self.assertEqual(refused_count, 5_000)
        st = store.status_receipt()
        self.assertEqual(st["block_count"], 4_000)
        self.assertEqual(st["transaction_count"], 4_000)
        store.close()


if __name__ == "__main__":
    unittest.main()
