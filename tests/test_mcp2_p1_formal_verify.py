"""Tests for Crust MCP 2.0 P1-A: Formal Verification API (3A) & Local Async Job Prototype (3B)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio import formal_verify_mcp, toolchain, verification_jobs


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
        self.assertEqual(good["status"], "verified_scoped")
        self.assertTrue(good["verified"])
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

        kernel_res = toolchain.call_tool("crust_lean_check_receipt", {"target_id": "lean-once", "run_kernel": True})
        # If lean is installed, must pass kernel check; if not, must report unknown (never fake pass)
        self.assertIn(kernel_res["status"], ("verified_scoped", "unknown"))
        if kernel_res["status"] == "verified_scoped":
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


class VerificationJobsPrototypeTests(unittest.TestCase):
    def test_tenant_isolation_cancellation_and_refusals(self):
        mgr = verification_jobs.VerificationJobManager(max_per_principal=2)

        j1 = mgr.prepare_job(principal="alice", target_id="sbpf-hello", check_kind="receipt_reproof")
        self.assertEqual(j1["state"], "queued")
        self.assertTrue(j1["sandbox_profile"]["network_disabled"])
        self.assertFalse(j1["sandbox_profile"]["can_deploy"])

        # Same tenant reads job and artifact
        self.assertEqual(mgr.get_job(principal="alice", job_id=j1["job_id"])["job_id"], j1["job_id"])
        art = mgr.get_artifact(principal="alice", artifact_id=j1["artifact_id"])
        self.assertEqual(art["payload"]["target_id"], "sbpf-hello")

        # Cross-tenant read/cancel MUST fail
        with self.assertRaises(KeyError):
            mgr.get_job(principal="bob", job_id=j1["job_id"])
        with self.assertRaises(KeyError):
            mgr.get_artifact(principal="bob", artifact_id=j1["artifact_id"])
        with self.assertRaises(KeyError):
            mgr.cancel_job(principal="bob", job_id=j1["job_id"])

        # Unpinned deps / custom tactics MUST be refused
        refused = mgr.prepare_job(principal="alice", target_id="lean-once", check_kind="lean_kernel", custom_tactics=True)
        self.assertEqual(refused["state"], "refused")

        # Quota enforcement
        j2 = mgr.prepare_job(principal="alice", target_id="sbpf-counter", check_kind="elf_abi_check")
        with self.assertRaises(ValueError):
            mgr.prepare_job(principal="alice", target_id="sbpf-canary", check_kind="receipt_reproof")

        # Cancellation frees quota
        cancelled = mgr.cancel_job(principal="alice", job_id=j1["job_id"])
        self.assertEqual(cancelled["state"], "cancelled")
        j3 = mgr.prepare_job(principal="alice", target_id="sbpf-canary", check_kind="receipt_reproof")
        self.assertEqual(j3["state"], "queued")

        # Timeout & unavailable state transitions
        mgr.transition(job_id=j2["job_id"], new_state="timeout", reason="exceeded 30s cpu cap")
        self.assertEqual(mgr.get_job(principal="alice", job_id=j2["job_id"])["state"], "timeout")

        # Unknown / injection target refused
        with self.assertRaises(ValueError):
            mgr.prepare_job(principal="alice", target_id="sbpf-hello; rm -rf /")

    def test_mcp_job_tools_end_to_end(self):
        job = toolchain.call_tool("crust_verify_prepare", {
            "principal": "mcp_test_user",
            "target_id": "sbpf-hello",
            "check_kind": "receipt_reproof",
        })
        self.assertEqual(job["state"], "queued")

        st = toolchain.call_tool("crust_verify_job_status", {
            "principal": "mcp_test_user",
            "job_id": job["job_id"],
        })
        self.assertEqual(st["job_id"], job["job_id"])

        other = toolchain.call_tool("crust_verify_job_status", {
            "principal": "other_tenant",
            "job_id": job["job_id"],
        })
        self.assertEqual(other["status"], "not_found")

        art = toolchain.call_tool("crust_verify_artifact", {
            "principal": "mcp_test_user",
            "artifact_id": job["artifact_id"],
        })
        self.assertEqual(art["payload"]["target_id"], "sbpf-hello")


if __name__ == "__main__":
    unittest.main()
