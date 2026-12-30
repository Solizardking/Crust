"""Integration tests for #1259 (CV-STATE-01) + #1253 (CV-17 Clock/Rent/abort/panic)."""
import hashlib
import json
from pathlib import Path
import unittest

from research.cv16 import sysvars
from research.cv16.bank import Bank
from research.cv17 import state_integration
from research.cv_state_01 import pilot, state

HERE = Path(__file__).resolve().parent
RECEIPT = json.loads((HERE / "state-integration-receipt.json").read_text(encoding="utf-8"))
FROZEN_1259_RECEIPT_SHA = "696523317d1d09b2e4dd3ab6625ae8cad1a8283857a36db6a22f480252f99fd1"
FROZEN_1259_OUTPUT_SHA = "392f6b7de23e11dc568d2b805f88b0e2ce8a381f6cb6086a583ebd1b2e850a35"


class StateIntegration(unittest.TestCase):
    def test_combined_receipt_matches_live_run(self):
        self.assertEqual(state_integration.receipt(), RECEIPT)

    def test_author_1259_artifacts_untouched_and_zero_regressions(self):
        cv_dir = HERE.parent / "cv_state_01"
        self.assertEqual(hashlib.sha256((cv_dir / "receipt.json").read_bytes()).hexdigest(), FROZEN_1259_RECEIPT_SHA)
        self.assertEqual(hashlib.sha256((cv_dir / "crust-output.jsonl").read_bytes()).hexdigest(), FROZEN_1259_OUTPUT_SHA)
        replay = RECEIPT["cv_state_01_replay"]
        self.assertTrue(replay["output_identical_to_1259"])
        self.assertTrue(replay["last_state_identical_to_1259"])
        self.assertEqual(replay["regressions"], [])
        self.assertEqual(replay["execution"], {"transactions": 168, "same": 162, "different": 0, "unsupported": 5, "blocked": 1})
        self.assertEqual(set(replay["expected_source_sha256_deltas"]), {"research/cv16/bank.py", "research/cv16/sbpf.py"})

    def test_separate_local_sysvar_fixtures_all_match(self):
        fx = RECEIPT["separate_local_sysvar_fixtures"]
        self.assertEqual(fx["snapshot_slot"], 4)
        self.assertTrue(fx["checkpoint_roundtrip_preserved_sysvars"])
        self.assertEqual(len(fx["cases"]), 4)
        for c in fx["cases"]:
            self.assertTrue(c["matched"], c)

    def test_tampered_snapshot_sysvar_changes_bank_digest(self):
        before = pilot.Evidence().snapshot("before")
        cfg = state.config(before)
        good = {sysvars.CLOCK: before.accounts[sysvars.CLOCK].data, sysvars.RENT: before.accounts[sysvars.RENT].data}
        altered = {sysvars.CLOCK: sysvars.clock(before.slot + 1, 0, 0, 0, 0), sysvars.RENT: before.accounts[sysvars.RENT].data}
        self.assertNotEqual(Bank({}, cfg, {}, good).digest(), Bank({}, cfg, {}, altered).digest())


if __name__ == "__main__":
    unittest.main()
