"""Tests for Crust MCP 2.0 P1-A: Formal Verification API (3A) & Local Async Job Prototype (3B)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio.caller import LOCAL
from studio import toolchain


class FormalVerifySyncTests(unittest.TestCase):
    def test_verification_targets_and_program_evidence(self):
        res = toolchain.call_tool("crust_verification_targets", {})
        self.assertEqual(res["schema"], "crust/verification-targets/v1")
        self.assertGreaterEqual(res["count"], 7)

        lean_only = toolchain.call_tool("crust_verification_targets", {"language": "lean4"})
        self.assertTrue(all(t["language"] == "lean4" for t in lean_only["targets"]))

        ev = toolchain.call_tool("crust_program_evidence", {"target_id": "sbpf-hello"})
        self.assertEqual(ev["schema"], "crust/program-evidence/v1")
        self.assertTrue(ev["source"]["available"])
        self.assertFalse(ev["blanket_verified_badge"])
        self.assertIsNotNone(ev["recorded_receipt"])

        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_program_evidence", {"target_id": "../../etc/passwd"})

    def test_verify_receipt_positive_mismatch_and_duplicate_key_refusal(self):
        ev = toolchain.call_tool("crust_program_evidence", {"target_id": "sbpf-hello"})
        good_elf_sha = ev["recorded_receipt"]["record"]["elf_sha256"]

        good = toolchain.call_tool("crust_verify_receipt", {
            "receipt_json": json.dumps({"target_id": "sbpf-hello", "elf_sha256": good_elf_sha}),
        })
        self.assertEqual((good["status"], good["rebuild"]), ("hash_match", "done"))
        self.assertFalse(good["verified"])                  # the right hash is not a proof
        self.assertFalse(good["self_attestation_accepted"])

        # Wrong ELF hash -> mismatch (self-attestation rejected)
        bad = toolchain.call_tool("crust_verify_receipt", {
            "receipt_json": json.dumps({"target_id": "sbpf-hello", "elf_sha256": "0" * 64}),
        })
        self.assertEqual(bad["status"], "mismatch")
        self.assertFalse(bad["verified"])

        # Duplicate JSON key -> MUST be refused
        dup_json = '{"target_id": "sbpf-hello", "elf_sha256": "' + ("0" * 64) + '", "elf_sha256": "' + good_elf_sha + '"}'
        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_verify_receipt", {"receipt_json": dup_json})

        # Unknown target -> unknown
        unk = toolchain.call_tool("crust_verify_receipt", {
            "receipt_json": json.dumps({"target_id": "unpinned-user-program", "elf_sha256": good_elf_sha}),
        })
        self.assertEqual(unk["status"], "unknown")
        self.assertFalse(unk["verified"])

        # Oversize receipt -> refused
        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_verify_receipt", {"receipt_json": "{" + (" " * 40000) + "}"})

    def test_lean_check_receipt_static_and_kernel(self):
        static_res = toolchain.call_tool("crust_lean_check_receipt", {"target_id": "lean-once", "run_kernel": False})
        self.assertEqual(static_res["status"], "static_clean_kernel_not_run")
        self.assertEqual(static_res["forbidden_tokens"], [])

        kernel_res = toolchain.call_tool("crust_lean_check_receipt", {"target_id": "lean-once", "run_kernel": True}, LOCAL)
        # Without Lean the answer is unknown. With it, the kernel accepts this file, but the file
        # prints no axioms, so the answer must not be verified_scoped.
        self.assertIn(kernel_res["status"], ("accepted_axioms_not_shown", "unknown"))
        if kernel_res["status"] == "accepted_axioms_not_shown":
            self.assertEqual(kernel_res["exit_code"], 0)

        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_lean_check_receipt", {"target_id": "sbpf-hello"})

    def test_verify_solana_program_and_proof_workflow(self):
        ev = toolchain.call_tool("crust_program_evidence", {"target_id": "sbpf-counter"})
        sha = ev["recorded_receipt"]["record"]["elf_sha256"]

        ok = toolchain.call_tool("crust_verify_solana_program", {
            "program_id_or_target": "counter",
            "observed_elf_sha256": sha,
        })
        self.assertEqual(ok["status"], "catalog_supported")
        self.assertEqual(ok["byte_parity"], "exact_elf_match")

        diff = toolchain.call_tool("crust_verify_solana_program", {
            "program_id_or_target": "counter",
            "observed_elf_sha256": "f" * 64,
        })
        self.assertEqual(diff["byte_parity"], "elf_mismatch")

        unsup = toolchain.call_tool("crust_verify_solana_program", {
            "program_id_or_target": "11111111111111111111111111111111",
        })
        self.assertEqual(unsup["status"], "unsupported")
        self.assertIn("local_workflow", unsup)

        # Reuses #1380's merged crust_verification_workflow instead of duplicating it
        wf = toolchain.call_tool("crust_verification_workflow", {})
        self.assertEqual(wf["schema"], "crust/mcp-verification-workflow/v1")
        self.assertFalse(wf["proof_executed"])


if __name__ == "__main__":
    unittest.main()
