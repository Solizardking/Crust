"""Tests for sBPF v0 loader/VM and full 68-block / 168-transaction Agave 4.5.2 replay."""
import json
from pathlib import Path
import unittest

from research.cv16 import sbpf
from research.cv17 import block_replay, sbpf_v0
from research.cv_state_01 import pilot

HERE = Path(__file__).resolve().parent
RECEIPT = json.loads((HERE / "block-replay-receipt.json").read_text(encoding="utf-8"))


class FullBlockReplayTests(unittest.TestCase):
    def test_memo_v0_exact_3225_cu_against_agave_4_5_2(self):
        snap = pilot.Evidence().snapshot("before")
        elf = snap.accounts[block_replay.MEMO_V0].data
        regions = sbpf.program_input([], b"hello", block_replay.MEMO_V0)
        ret, units = sbpf_v0.run_v0(elf, regions, limit=200_000)
        self.assertEqual((ret, units), (0, 3225))

    def test_full_68_block_168_tx_replay_matches_receipt_and_slot_72_snapshot(self):
        live = block_replay.run_full_block_replay()
        self.assertEqual(live, RECEIPT)
        ex = live["execution"]
        self.assertEqual((ex["transactions"], ex["same"], ex["different"], ex["unsupported"], ex["blocked"]), (168, 168, 0, 0, 0))
        ag = live["slot_72_state_agreement"]
        self.assertEqual(ag["modeled_scope_accounts_total"], 30)
        self.assertEqual(ag["modeled_scope_accounts_same"], 30)
        self.assertEqual(ag["modeled_scope_accounts_different"], [])
        self.assertEqual(ag["stale_accounts_remaining"], 0)
        self.assertTrue(ag["recent_blockhashes_same"])
        self.assertEqual(ag["recent_blockhashes_count"], 73)

    def test_deterministic_final_state_hash_across_runs(self):
        r1 = block_replay.run_full_block_replay()
        r2 = block_replay.run_full_block_replay()
        self.assertEqual(r1["final_state_sha256"], r2["final_state_sha256"])
        self.assertEqual(r1["output_sha256"], r2["output_sha256"])


if __name__ == "__main__":
    unittest.main()
