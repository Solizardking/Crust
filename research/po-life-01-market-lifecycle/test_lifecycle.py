"""Unit tests for the PO-LIFE-01 offline market lifecycle model and verifier."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import lifecycle_model as lm
import verify_lifecycle as vl


class TestPoLife01Lifecycle(unittest.TestCase):
    def test_seven_stages_and_invariants(self) -> None:
        records = lm.build_expected_records()
        stage_names = [s["stage"] for s in records["stages"]]
        self.assertEqual(
            stage_names,
            ["init", "updates", "deposits", "positions", "funding", "settlement", "closure"],
        )
        final_state = records["stages"][-1]["state"]
        self.assertTrue(final_state["closed"])
        self.assertEqual(final_state["vault_balance_e6"], 0)
        for acct in final_state["accounts"].values():
            self.assertEqual(acct["collateral_e6"], 0)
            self.assertEqual(acct["position_qty_e6"], 0)

    def test_seven_negative_controls_refuse(self) -> None:
        records = lm.build_expected_records()
        self.assertEqual(len(records["negative_controls"]), 7)
        for item in records["negative_controls"]:
            self.assertTrue(item["refused"], msg=item)

    def test_records_file_parity_and_checksums(self) -> None:
        vl.verify_records()
        vl.verify_checksums()
        raw = json.loads((ROOT / "expected_state_records.json").read_text(encoding="utf-8"))
        self.assertEqual(raw["pinned_upstream"]["bounty_issue"], 1202)
        self.assertEqual(raw["pinned_upstream"]["master_issue"], 1197)


if __name__ == "__main__":
    unittest.main()
