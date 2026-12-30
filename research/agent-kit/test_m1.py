"""Unit tests for M1 verification, negative controls, manifest-bound intent, and Anton bundle export."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from anton_export import judge_theorem_status, verify_statement_identity
from manifest_validator import (
    bind_intent_digest,
    default_fixture_manifest,
    verify_bound_intent,
    verify_manifest_integrity,
)
from verify_m1 import ROOT, run_m1_verification


class M1VerificationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.bundle_dir = Path(cls._tmp.name) / "anton-bundle"
        with patch("socket.socket", side_effect=AssertionError("network forbidden")):
            cls.evidence = run_m1_verification(anton_bundle_dir=cls.bundle_dir)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_lean_m0_and_m1_theorems_kernel_checked_standard_axioms_only(self):
        lean = self.evidence["evidence_layers"]["1_lean_source_model"]
        self.assertTrue(lean["kernel_ran"])
        self.assertTrue(lean["lean_version"].startswith("Lean (version 4.36.0,"))
        self.assertEqual(lean["m0_model"]["theorem_count"], 6)
        self.assertEqual(lean["m1_model"]["theorem_count"], 14)
        self.assertTrue(lean["m0_model"]["all_standard_axioms_only"])
        self.assertTrue(lean["m1_model"]["all_standard_axioms_only"])
        for mut in lean["mutation_negative_controls"]:
            self.assertTrue(mut["rejected_as_expected"], f"mutation not rejected: {mut}")

    def test_crust_proof_and_negative_controls(self):
        crust = self.evidence["evidence_layers"]["2_crust_source_and_elf_proof"]
        self.assertEqual(crust["status"], "proved")
        self.assertEqual(crust["rules_proved"], 10)
        self.assertEqual(crust["elf_bytes"], 1552)
        controls = {c["control"]: c for c in crust["negative_controls"]}
        self.assertTrue(controls["remove_budget_guard"]["passed_negative_control"])
        self.assertEqual(controls["remove_budget_guard"]["caught_by"], "verify/program.py")
        self.assertTrue(controls["alter_nonce_update"]["passed_negative_control"])
        self.assertEqual(controls["alter_nonce_update"]["caught_by"], "verify/program.py")
        self.assertTrue(controls["alter_owner_immutability"]["passed_negative_control"])
        self.assertEqual(controls["alter_owner_immutability"]["caught_by"], "verify/program.py")
        self.assertTrue(controls["widened_tool_allowlist_without_rule"]["passed_negative_control"])
        self.assertEqual(controls["widened_tool_allowlist_without_rule"]["caught_by"], "interface_correspondence")

    def test_interface_correspondence_and_deployment_boundaries(self):
        corr = self.evidence["evidence_layers"]["3_interface_correspondence"]
        self.assertTrue(corr["passed"])
        self.assertEqual(corr["crust_tool_ids"], [1, 2])
        deploy = self.evidence["evidence_layers"]["5_deployment_evidence"]
        self.assertFalse(deploy["deployed"])
        self.assertFalse(deploy["real_funds_used"])
        self.assertFalse(deploy["production_or_mainnet_go"])
        self.assertTrue(deploy["owner_approval_required"])

    def test_manifest_and_bound_intent_negative_controls(self):
        manifest = default_fixture_manifest()
        self.assertEqual(len(verify_manifest_integrity(manifest)), 64)
        proposal = {"tool": "fixture_quote", "nonce": 0, "amount": 10}
        bound_sha, _ = bind_intent_digest(manifest, proposal, expected_action_kind="read_only_fixture_quote")
        verify_bound_intent(manifest, proposal, bound_sha, expected_action_kind="read_only_fixture_quote")

        tampered = copy.deepcopy(manifest)
        tampered["tools"][0]["max_amount"] = 1
        with self.assertRaises(ValueError):
            verify_manifest_integrity(tampered)

        with self.assertRaises(ValueError):
            bind_intent_digest(manifest, proposal, expected_action_kind="read_only_fixture_risk")

        with self.assertRaises(ValueError):
            verify_bound_intent(manifest, proposal, "ff" * 32)

        with self.assertRaises(ValueError):
            bind_intent_digest(manifest, {**proposal, "signer": "spoofed"})

    def test_anton_bundle_export_and_statement_identity_rejection(self):
        manifest_path = self.bundle_dir / "bundle-manifest.json"
        self.assertTrue(manifest_path.is_file())
        bundle = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertFalse(bundle["network_submission"])
        self.assertFalse(bundle["paid_proving"])
        self.assertFalse(bundle["api_keys_used"])
        self.assertTrue(bundle["owner_approval_required"])
        self.assertEqual(bundle["summary"]["total"], 20)
        self.assertEqual(bundle["summary"]["proved"], 20)
        self.assertEqual(bundle["summary"]["unresolved"], 0)

        with tempfile.TemporaryDirectory() as tmp:
            tampered_lean = Path(tmp) / "Constitution.lean"
            orig = (ROOT / "Constitution.lean").read_text(encoding="utf-8")
            tampered_lean.write_text(
                orig.replace("step s p = s", "step s p = step s p"),
                encoding="utf-8",
            )
            mismatches = verify_statement_identity(
                bundle,
                [(tampered_lean, "CrustAgent"), (ROOT / "ConstitutionM1.lean", "CrustAgentM1")],
            )
            self.assertTrue(any("CrustAgent.refused_unchanged" in m for m in mismatches))

        self.assertEqual(judge_theorem_status("t", ["sorryAx"], False, True)[0], "unresolved")
        self.assertEqual(judge_theorem_status("t", ["customAx"], False, True)[0], "unresolved")
        self.assertEqual(judge_theorem_status("t", ["propext"], True, True)[0], "unresolved")
        self.assertEqual(judge_theorem_status("t", None, False, False)[0], "not_run")
        self.assertEqual(judge_theorem_status("t", None, False, True, refuted=True)[0], "refuted")
        self.assertEqual(judge_theorem_status("t", ["propext", "Quot.sound"], False, True)[0], "proved")


if __name__ == "__main__":
    unittest.main()
