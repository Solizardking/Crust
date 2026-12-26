"""Tests for the fellowship proposal fixtures and feature-flagged preview.

These checks use fictitious local data. They do not call RPC, sign, deploy,
or change the canonical bounty ledger.
"""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import fellowship_preview, fellowship_quote
LEDGER = ROOT / "bounties" / "ledger.json"
QUOTE = ROOT / "fixtures" / "fellowship" / "deployment-quote.local.json"
NETWORK = ROOT / "fixtures" / "fellowship" / "network-estimate.labeled.json"
PROVENANCE = ROOT / "fixtures" / "fellowship" / "provenance-manifest.example.json"
TREASURY = ROOT / "fixtures" / "fellowship" / "treasury-reconciliation.example.json"
SCHEMA = ROOT / "fixtures" / "fellowship" / "status-schema.example.json"


class FellowshipProposalTests(unittest.TestCase):
    def test_local_quote_is_deterministic_and_matches_fixture(self):
        fixture = json.loads(QUOTE.read_text(encoding="utf-8"))
        first = fellowship_quote.build_quote(fixture)
        second = fellowship_quote.build_quote(fixture)
        self.assertEqual(first, second)
        self.assertEqual(fellowship_quote.canonical_bytes(first), fellowship_quote.canonical_bytes(second))
        self.assertEqual(fixture["output"], first)
        self.assertFalse(first["network_dependent"])
        self.assertTrue(first["fictitious"])
        self.assertEqual(first["status"], "proposed")
        counter = first["programs"][0]
        self.assertEqual(counter["elf_bytes"], 1024)
        self.assertEqual(counter["accounts"]["program"]["rent_exempt_lamports"], (128 + 36) * 5080)
        self.assertEqual(counter["accounts"]["programdata"]["data_len"], 45 + 1024)
        self.assertEqual(counter["accounts"]["buffer"]["temporary"], True)
        self.assertEqual(
            counter["peak_working_capital_lamports"],
            counter["locked_capital_lamports"]
            + counter["temporary_buffer_lamports"]
            + counter["fee_lamports"],
        )
        self.assertNotEqual(counter["fee_lamports"], counter["recoverable_deposit_lamports"])

    def test_network_estimate_is_labeled_and_unfetched(self):
        data = json.loads(NETWORK.read_text(encoding="utf-8"))
        self.assertTrue(data["network_dependent"])
        self.assertFalse(data["fetched"])
        self.assertFalse(data["rpc_called"])
        self.assertEqual(data["estimates"], [])
        self.assertIn("NETWORK-DEPENDENT", data["label"])

    def test_provenance_manifest_is_fictitious_and_not_deployed(self):
        data = json.loads(PROVENANCE.read_text(encoding="utf-8"))
        self.assertEqual(data["network_status"], "not_deployed")
        self.assertTrue(data["fictitious"])
        ids = [row["id"] for row in data["programs"]]
        self.assertEqual(ids, ["fictitious-counter", "fictitious-registry"])
        for row in data["programs"]:
            self.assertEqual(row["network_status"], "not_deployed")
            self.assertEqual(len(row["elf_sha256"]), 64)
            self.assertEqual(row["source_commit"], "f" * 40)

    def test_preview_disabled_by_default_and_does_not_touch_ledger(self):
        before = LEDGER.read_bytes()
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(fellowship_preview.FLAG, None)
            preview = fellowship_preview.load_preview()
        self.assertEqual(preview["status"], "disabled")
        self.assertEqual(preview["funded_slots_added"], 0)
        self.assertTrue(preview["canonical_ledger_unchanged"])
        self.assertEqual(LEDGER.read_bytes(), before)

    def test_preview_enabled_keeps_canonical_counts(self):
        ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
        statuses = {}
        for slot in ledger["slots"]:
            statuses[slot["status"]] = statuses.get(slot["status"], 0) + 1
        self.assertEqual(len(ledger["slots"]), 126)
        self.assertEqual(statuses.get("accepted"), 90)
        self.assertEqual(statuses.get("active"), 31)
        self.assertEqual(statuses.get("open"), 5)
        self.assertEqual(statuses.get("paid", 0), 0)
        ids = {slot["slot_id"] for slot in ledger["slots"]}
        self.assertFalse(any(sid.startswith("BUILD-") or sid.startswith("DEP-") for sid in ids))
        preview = fellowship_preview.load_preview({fellowship_preview.FLAG: "1"})
        self.assertEqual(preview["status"], "preview")
        self.assertFalse(preview["payment_authorized"])
        self.assertEqual(preview["funded_slots_added"], 0)
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(schema["allowed_statuses"], ["proposed", "approved", "reserved", "accepted", "paid"])
        after = json.loads(LEDGER.read_text(encoding="utf-8"))
        self.assertEqual(len(after["slots"]), 126)

    def test_treasury_fixture_does_not_invent_a_vault_or_mark_paid(self):
        data = json.loads(TREASURY.read_text(encoding="utf-8"))
        self.assertIsNone(data["multisig_or_vault_address"])
        self.assertFalse(data["payment_authorized"])
        self.assertEqual(data["buckets_lamports"]["actual_finalized_payouts"], 0)
        self.assertEqual(data["canonical_ledger"]["slots"], 126)
        self.assertIsNone(data["buckets_lamports"]["approved_available_reserves"])
        self.assertIn("refundable_deposits", data["do_not_double_count"])

    def test_docs_label_every_new_amount_proposed(self):
        grants = (ROOT / "docs" / "fellowship" / "builder-grants.md").read_text(encoding="utf-8")
        deploy = (ROOT / "docs" / "fellowship" / "deployment-sponsorship.md").read_text(encoding="utf-8")
        self.assertIn("PROPOSAL", grants)
        self.assertIn("PROPOSED", grants)
        self.assertIn("one active paid slot per contributor", grants)
        self.assertIn("DEP-01", deploy)
        self.assertIn("0.25 SOL PROPOSED", deploy)
        self.assertIn("50 SOL is a proposal, not a verified balance", deploy)
        self.assertNotIn("BUILD-01", [slot["slot_id"] for slot in json.loads(LEDGER.read_text())["slots"]])


if __name__ == "__main__":
    unittest.main()
