"""Conformance suite: aristotle-agent integration adapter.

Run from the repository root:

    python3 -m unittest discover -s conformance/tests -p "check_*.py" -v

Everything here is offline: the stub backend is the only backend that
submits, and the CLI backend is exercised with a fake runner. No Harmonic
call is made and no credit is spent.
"""
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from conformance.aristotle import (
    ARISTOTLE_AGENT_COMMIT, CliAristotleBackend, NoVerdictError,
    StubAristotleBackend, build_proof_request, bundle_content_hash,
    evidence_from_result, property_name, run_intake, write_bundle)
from conformance.proof_request import (
    ProofRequestError, validate_kernel_check_evidence)

SOURCE_TEXT = (ROOT / "Transition.lean").read_text()
REQUEST = build_proof_request(
    "synthetic:proof-request:1", "Crust.P1.consume_once",
    "Transition.lean", SOURCE_TEXT.encode(), b"synthetic-artifact-bytes")
PROP = "consume_once"


def _result(task_status, prop_status, name=PROP):
    return {"project_id": "stub-project-0001", "task_status": task_status,
            "properties": [{"name": name, "status": prop_status,
                            "evidence": "STUB", "why": "test outcome",
                            "source": "Transition.lean:1", "artifacts": []}]}


class BundleTests(unittest.TestCase):
    def test_write_bundle_shape_and_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = write_bundle(REQUEST, SOURCE_TEXT, tmp)
            files = {p.name for p in Path(tmp).iterdir()}
            self.assertEqual(files, {"Transition.lean", "SPEC.md",
                                     "PROMPT.txt", "manifest.json"})
            spec = (Path(tmp) / "SPEC.md").read_text()
            # aristotle-agent's canonical property shape (spec.py patterns).
            match = re.search(r"^\s*[-*]\s+\*\*R-\d+\s+`?([A-Za-z][A-Za-z0-9_\-]*)`?\*\*",
                              spec, re.M)
            self.assertIsNotNone(match)
            self.assertEqual(match.group(1), PROP)
            contents = {name: (Path(tmp) / name).read_bytes()
                        for name in manifest["files"]}
            self.assertEqual(manifest["content_hash"],
                             bundle_content_hash(contents))
            self.assertEqual(manifest["backend"]["commit"],
                             ARISTOTLE_AGENT_COMMIT)
            on_disk = json.loads((Path(tmp) / "manifest.json").read_text())
            self.assertEqual(on_disk, manifest)

    def test_property_name_rules(self):
        self.assertEqual(property_name("Crust.P1.consume_once"), "consume_once")
        self.assertEqual(property_name("consume_once"), "consume_once")
        with self.assertRaises(ProofRequestError):
            property_name("Crust.P1.9lives")

    def test_secret_scan_blocks_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ProofRequestError):
                write_bundle(REQUEST, "theorem x := by sorry -- PRIVATE KEY", tmp)
            with self.assertRaises(ProofRequestError):
                write_bundle(REQUEST, "-----BEGIN RSA PRIVATE KEY-----", tmp)


class EvidenceConversionTests(unittest.TestCase):
    def test_proved_on_complete_task_mints_checked_evidence(self):
        intake = evidence_from_result(REQUEST, _result("COMPLETE", "PROVED"))
        evidence = intake["kernel_check_evidence"]
        validate_kernel_check_evidence(evidence)
        self.assertEqual(evidence["outcome"], "kernel_checked")
        self.assertEqual(evidence["checker_exit_code"], 0)
        self.assertEqual(intake["backend"]["task_status"], "COMPLETE")
        self.assertEqual(intake["backend"]["property"]["status"], "PROVED")
        caveats = " ".join(intake["caveats"])
        self.assertIn("host-only", caveats)
        self.assertIn("no Solana/SBF target", caveats)

    def test_refuted_on_complete_task_is_rejected_with_counterexample_kept(self):
        result = _result("COMPLETE", "REFUTED")
        result["properties"][0]["evidence"] = "COUNTEREXAMPLE"
        intake = evidence_from_result(REQUEST, result)
        evidence = intake["kernel_check_evidence"]
        validate_kernel_check_evidence(evidence)
        self.assertEqual(evidence["outcome"], "kernel_rejected")
        self.assertEqual(intake["backend"]["property"]["evidence"],
                         "COUNTEREXAMPLE")

    def test_no_verdict_states_mint_nothing(self):
        for task_status, prop_status in (
                ("OUT_OF_BUDGET", "PROVED"),       # partial: no verdict at all
                ("COMPLETE_WITH_ERRORS", "PROVED"),
                ("COMPLETE", "UNRESOLVED"),
                ("COMPLETE", "IN_PROGRESS"),
                ("IN_PROGRESS", "PROVED"),
                ("FAILED", "PROVED"),
                ("CANCELED", "PROVED")):
            with self.subTest(task=task_status, prop=prop_status):
                with self.assertRaises(NoVerdictError):
                    evidence_from_result(REQUEST,
                                         _result(task_status, prop_status))

    def test_missing_property_and_bare_flag_are_not_evidence(self):
        with self.assertRaises(NoVerdictError):
            evidence_from_result(REQUEST, _result("COMPLETE", "PROVED",
                                                  name="some_other_theorem"))
        # A bare supplied status flag, with no task status, proves nothing.
        with self.assertRaises(NoVerdictError):
            evidence_from_result(REQUEST, {"properties": [
                {"name": PROP, "status": "PROVED"}]})

    def test_evidence_log_binds_the_verbatim_result(self):
        result = _result("COMPLETE", "PROVED")
        intake = evidence_from_result(REQUEST, result)
        canonical = json.dumps(result, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=True).encode("ascii")
        self.assertEqual(intake["kernel_check_evidence"]["log_sha256"],
                         hashlib.sha256(canonical).hexdigest())


class BackendTests(unittest.TestCase):
    def test_stub_backend_end_to_end(self):
        backend = StubAristotleBackend({PROP: ("COMPLETE", "PROVED")})
        with tempfile.TemporaryDirectory() as tmp:
            manifest, intake = run_intake(REQUEST, SOURCE_TEXT, backend, tmp)
            self.assertEqual(manifest["theorem"], REQUEST["theorem"])
            self.assertEqual(
                intake["kernel_check_evidence"]["outcome"], "kernel_checked")
            self.assertEqual(len(backend.submitted), 1)
            self.assertEqual(backend.submitted[0]["content_hash"],
                             manifest["content_hash"])

    def test_stub_backend_default_outcome_is_no_verdict(self):
        backend = StubAristotleBackend()
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(NoVerdictError):
                run_intake(REQUEST, SOURCE_TEXT, backend, tmp)

    def test_cli_backend_submit_is_gated_off_by_default(self):
        calls = []
        backend = CliAristotleBackend(
            runner=lambda cmd: calls.append(cmd) or (0, "", ""), environ={})
        with tempfile.TemporaryDirectory() as tmp:
            write_bundle(REQUEST, SOURCE_TEXT, tmp)
            with self.assertRaises(RuntimeError):
                backend.submit(tmp, "prompt", "crust/test")
        self.assertEqual(calls, [])  # nothing was invoked, nothing submitted

    def test_cli_backend_parses_verify_report_and_props(self):
        verify_out = ("\ntask: COMPLETE  project: proj-123\n"
                      "STATUS      NAME\nPROVED      consume_once\n")
        props_out = "STATUS      NAME\nPROVED      consume_once\n"

        def runner(cmd):
            if "verify" in cmd:
                return 0, verify_out, ""
            return 0, props_out, ""

        backend = CliAristotleBackend(
            runner=runner, environ={"CRUST_ARISTOTLE_LIVE": "1"})
        with tempfile.TemporaryDirectory() as tmp:
            write_bundle(REQUEST, SOURCE_TEXT, tmp)
            submission = backend.submit(tmp, "prompt", "crust/test")
            self.assertEqual(submission["project_id"], "proj-123")
            result = backend.result("proj-123", {"property_name": PROP})
            intake = evidence_from_result(REQUEST, result)
            self.assertEqual(
                intake["kernel_check_evidence"]["outcome"], "kernel_checked")

    def test_cli_props_without_task_status_cannot_mint_evidence(self):
        backend = CliAristotleBackend(
            runner=lambda cmd: (0, "PROVED      consume_once\n", ""),
            environ={"CRUST_ARISTOTLE_LIVE": "1"})
        result = backend.result("proj-unknown", {"property_name": PROP})
        with self.assertRaises(NoVerdictError):
            evidence_from_result(REQUEST, result)


if __name__ == "__main__":
    unittest.main()
