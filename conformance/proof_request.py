"""Prover intake contract: proof requests, kernel-check evidence, anchors.

Three record types are kept strictly separate:

- fixture execution receipts (``crust/verification-receipt/v1``,
  produced by ``core.evaluate``) -- a local fixture transition result;
- kernel-check evidence (``crust/kernel-check-evidence/v1``) -- a
  record that a named checker, at a named version, exited with a named
  code over an exact artifact digest;
- chain anchors (``crust/chain-anchor/v1``) -- a record that a digest
  was anchored on a chain. No anchor is produced in this lane.

A proof REQUEST (``crust/proof-request/v1``) is none of these: it is
an intake record naming the theorem, model module, exact source and
artifact digests, checker and checker version. A request is not a
verdict. Nothing in this module marks anything verified from model text
or from a status/verdict flag supplied by a caller: kernel-check
evidence derives its outcome only from a checker exit code recorded at
intake time, and the deterministic stub below exists so tests can
exercise that derivation without invoking a real checker or any model.
"""
import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import digest

PROOF_REQUEST_SCHEMA = "crust/proof-request/v1"
KERNEL_EVIDENCE_SCHEMA = "crust/kernel-check-evidence/v1"
CHAIN_ANCHOR_SCHEMA = "crust/chain-anchor/v1"

_REQUEST_KEYS = {"schema", "request_id", "theorem", "model_module",
                 "source_sha256", "artifact_sha256", "checker",
                 "checker_version"}
_KERNEL_KEYS = {"schema", "proof_request_sha256", "theorem", "checker",
                "checker_version", "checker_exit_code", "outcome",
                "axioms", "log_sha256"}
_ANCHOR_KEYS = {"schema", "subject_sha256", "chain", "anchor_id"}

_HEX64 = re.compile(r"[0-9a-f]{64}")
_IDENT = re.compile(r"[a-zA-Z0-9_.:-]{1,96}")


class ProofRequestError(ValueError):
    """A proof-intake record is malformed, ambiguous or overclaiming."""


def _exact_keys(obj, expected, where):
    if type(obj) is not dict:
        raise ProofRequestError(f"{where}: expected a JSON object")
    unknown = sorted(set(obj) - expected)
    missing = sorted(expected - set(obj))
    if unknown:
        raise ProofRequestError(
            f"{where}: unknown field(s): {', '.join(unknown)} "
            "(a request carries no verdict/status field; supplied flags "
            "are never accepted as evidence)")
    if missing:
        raise ProofRequestError(f"{where}: missing field(s): {', '.join(missing)}")


def _ident(value, where):
    if type(value) is not str or not _IDENT.fullmatch(value):
        raise ProofRequestError(f"{where}: expected an identifier string")
    return value


def _hex64(value, where):
    if type(value) is not str or not _HEX64.fullmatch(value):
        raise ProofRequestError(f"{where}: expected a lowercase sha256 hex digest")
    return value


def validate_proof_request(obj):
    """Validate a proof-request record; return it unchanged if well-formed."""
    _exact_keys(obj, _REQUEST_KEYS, "proof_request")
    if obj["schema"] != PROOF_REQUEST_SCHEMA:
        raise ProofRequestError(
            f"proof_request.schema: expected {PROOF_REQUEST_SCHEMA!r}, "
            f"got {obj['schema']!r}")
    for field in ("request_id", "theorem", "model_module", "checker",
                  "checker_version"):
        _ident(obj[field], f"proof_request.{field}")
    _hex64(obj["source_sha256"], "proof_request.source_sha256")
    _hex64(obj["artifact_sha256"], "proof_request.artifact_sha256")
    return obj


def proof_request_digest(request):
    """Canonical digest of a validated proof request (core digest format)."""
    return digest(validate_proof_request(request))


def record_kernel_check(request, *, checker_exit_code, axioms, log_bytes):
    """Build kernel-check evidence from an actual checker run record.

    The outcome is derived ONLY from ``checker_exit_code``: 0 means the
    checker accepted the artifact (``kernel_checked``); anything else is
    ``kernel_rejected``. There is deliberately no parameter for a caller
    to assert success directly.
    """
    validate_proof_request(request)
    if type(checker_exit_code) is not int:
        raise ProofRequestError("checker_exit_code: expected an integer exit code")
    if type(axioms) is not list or any(type(a) is not str for a in axioms):
        raise ProofRequestError("axioms: expected a list of axiom names")
    if type(log_bytes) is not bytes:
        raise ProofRequestError("log_bytes: expected the raw checker log bytes")
    return {
        "schema": KERNEL_EVIDENCE_SCHEMA,
        "proof_request_sha256": proof_request_digest(request),
        "theorem": request["theorem"],
        "checker": request["checker"],
        "checker_version": request["checker_version"],
        "checker_exit_code": checker_exit_code,
        "outcome": "kernel_checked" if checker_exit_code == 0 else "kernel_rejected",
        "axioms": list(axioms),
        "log_sha256": hashlib.sha256(log_bytes).hexdigest(),
    }


def validate_kernel_check_evidence(obj):
    _exact_keys(obj, _KERNEL_KEYS, "kernel_check_evidence")
    if obj["schema"] != KERNEL_EVIDENCE_SCHEMA:
        raise ProofRequestError(
            f"kernel_check_evidence.schema: expected {KERNEL_EVIDENCE_SCHEMA!r}, "
            f"got {obj['schema']!r}")
    _hex64(obj["proof_request_sha256"], "kernel_check_evidence.proof_request_sha256")
    _hex64(obj["log_sha256"], "kernel_check_evidence.log_sha256")
    if type(obj["checker_exit_code"]) is not int:
        raise ProofRequestError("kernel_check_evidence.checker_exit_code: "
                                "expected an integer")
    expected = "kernel_checked" if obj["checker_exit_code"] == 0 else "kernel_rejected"
    if obj["outcome"] != expected:
        raise ProofRequestError(
            "kernel_check_evidence.outcome: inconsistent with "
            "checker_exit_code; outcomes are derived, never asserted")
    return obj


def validate_chain_anchor(obj):
    """Validate a chain-anchor record (a distinct type; none is minted here)."""
    _exact_keys(obj, _ANCHOR_KEYS, "chain_anchor")
    if obj["schema"] != CHAIN_ANCHOR_SCHEMA:
        raise ProofRequestError(
            f"chain_anchor.schema: expected {CHAIN_ANCHOR_SCHEMA!r}, "
            f"got {obj['schema']!r}")
    _hex64(obj["subject_sha256"], "chain_anchor.subject_sha256")
    _ident(obj["chain"], "chain_anchor.chain")
    _ident(obj["anchor_id"], "chain_anchor.anchor_id")
    return obj


@dataclass(frozen=True)
class StubChecker:
    """Deterministic checker stub for tests: no subprocess, no model calls.

    Stands in for an isolated pinned Lean invocation (see
    docs/receipt-conformance.md) so the intake derivation can be tested
    offline. Its evidence is test evidence only.
    """

    exit_code: int = 0
    axioms: tuple = ()
    log: bytes = b"stub checker log"

    def run(self, request):
        return record_kernel_check(request, checker_exit_code=self.exit_code,
                                   axioms=list(self.axioms), log_bytes=self.log)
