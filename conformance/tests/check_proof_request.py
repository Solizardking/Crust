"""Conformance suite: prover intake contract.

Run from the repository root:

    python3 -m unittest discover -s conformance/tests -p "check_*.py" -v
"""
import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from conformance.proof_request import (
    ProofRequestError, StubChecker, proof_request_digest,
    record_kernel_check, validate_chain_anchor,
    validate_kernel_check_evidence, validate_proof_request)

SOURCE = (ROOT / "Transition.lean").read_bytes()
ARTIFACT = b"synthetic-artifact-bytes-for-intake-tests"

REQUEST = {
    "schema": "crust/proof-request/v1",
    "request_id": "synthetic:proof-request:1",
    "theorem": "Crust.P1.consume_once",
    "model_module": "Transition.lean",
    "source_sha256": hashlib.sha256(SOURCE).hexdigest(),
    "artifact_sha256": hashlib.sha256(ARTIFACT).hexdigest(),
    "checker": "lean",
    "checker_version": "4.36.0",
}


class ProofRequestTests(unittest.TestCase):
    def test_valid_request_and_deterministic_digest(self):
        self.assertEqual(validate_proof_request(REQUEST), REQUEST)
        self.assertEqual(proof_request_digest(REQUEST), proof_request_digest(dict(REQUEST)))
        self.assertEqual(len(proof_request_digest(REQUEST)), 64)

    def test_request_is_not_a_verdict(self):
        for extra in ("verdict", "status", "verified", "outcome"):
            with self.subTest(extra=extra):
                with self.assertRaises(ProofRequestError):
                    validate_proof_request(dict(REQUEST, **{extra: "verified"}))

    def test_bad_digests_and_versions_rejected(self):
        for field, value in (("source_sha256", "xyz"),
                             ("artifact_sha256", "A" * 64),
                             ("checker_version", ""),
                             ("schema", "crust/proof-request/v2")):
            with self.subTest(field=field):
                with self.assertRaises(ProofRequestError):
                    validate_proof_request(dict(REQUEST, **{field: value}))

    def test_stub_checker_evidence_derives_outcome_from_exit_code(self):
        ok = StubChecker(exit_code=0, axioms=("propext", "Classical.choice",
                                             "Quot.sound")).run(REQUEST)
        validate_kernel_check_evidence(ok)
        self.assertEqual(ok["outcome"], "kernel_checked")
        self.assertEqual(ok["proof_request_sha256"], proof_request_digest(REQUEST))
        bad = StubChecker(exit_code=1).run(REQUEST)
        validate_kernel_check_evidence(bad)
        self.assertEqual(bad["outcome"], "kernel_rejected")

    def test_asserted_outcome_inconsistent_with_exit_code_rejected(self):
        evidence = record_kernel_check(REQUEST, checker_exit_code=1,
                                       axioms=[], log_bytes=b"log")
        forged = dict(evidence, outcome="kernel_checked")
        with self.assertRaises(ProofRequestError):
            validate_kernel_check_evidence(forged)

    def test_record_types_are_separate(self):
        evidence = StubChecker().run(REQUEST)
        # A kernel-evidence record is not a proof request, and vice versa.
        with self.assertRaises(ProofRequestError):
            validate_proof_request(evidence)
        with self.assertRaises(ProofRequestError):
            validate_kernel_check_evidence(REQUEST)
        # A fixture receipt is neither kernel evidence nor a chain anchor.
        receipt = {"schema": "crust/verification-receipt/v1", "mode": "fixture"}
        with self.assertRaises(ProofRequestError):
            validate_kernel_check_evidence(receipt)
        with self.assertRaises(ProofRequestError):
            validate_chain_anchor(receipt)
        anchor = {"schema": "crust/chain-anchor/v1",
                  "subject_sha256": "0" * 64, "chain": "synthetic-chain",
                  "anchor_id": "synthetic:anchor:1"}
        self.assertEqual(validate_chain_anchor(anchor), anchor)
        with self.assertRaises(ProofRequestError):
            validate_kernel_check_evidence(anchor)


if __name__ == "__main__":
    unittest.main()
