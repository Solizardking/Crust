"""Standalone offline verifier for crust/privacy-receipt/v1 public receipts.

CRITICAL TRUST RULES:
1. Checkpoint and policy MUST be independently supplied by the caller/runtime.
   A receipt can NEVER authorize its own checkpoint, policy, or clock.
2. Public verifier CANNOT accept or inspect secret witness material. Any secret
   field or unexpected field causes immediate fail-closed refusal.
3. Never claims zero-knowledge soundness: verifies only the non-production
   reference model binding and crustDAS evidence consistency.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any

_CRUST_DAS_ROOT = Path(__file__).resolve().parents[2] / "crust-das"
if str(_CRUST_DAS_ROOT) not in sys.path:
    sys.path.insert(0, str(_CRUST_DAS_ROOT))

from crust_das.schema import TRUST_RANK
from crust_das.verifier import TrustedCheckpointPolicy, verify_receipt as verify_das_receipt

from .schema import (
    MANDATORY_LIMITATIONS,
    PROOF_SYSTEM_ID,
    RECEIPT_SCHEMA_VERSION,
    VALID_STATEMENT_TYPES,
    assert_no_secret_fields,
    check_resource_bounds,
    compute_verifier_digest,
    forbid_extra_fields,
    is_u64,
    sha256_domain,
    validate_hex_bytes,
    validate_identifier,
    validate_sha256_hex,
    validate_untrusted_text,
)
from .statements import TrustedPolicySpec

_RECEIPT_FIELDS = frozenset({
    "schema_version",
    "statement_type",
    "policy_id",
    "policy_version",
    "policy_digest",
    "checkpoint",
    "challenge",
    "proof_id",
    "proof_system",
    "proof_bytes_hex",
    "public_inputs",
    "result",
    "limitations",
    "verifier_digest",
    "issued_at",
    "expires_at",
    "receipt_digest",
})

_CHECKPOINT_FIELDS = frozenset({
    "genesis_hash",
    "cluster",
    "checkpoint_slot",
    "index_root",
    "source_trust_level",
})

_RESULT_FIELDS = frozenset({"admitted", "code", "reason"})

_PUBLIC_INPUT_FIELDS = {
    "scoped_asset_membership": frozenset({
        "asset_id",
        "das_receipt_digest",
        "das_method",
        "complete_domain",
        "membership_verified",
    }),
    "bounded_balance_threshold": frozenset({
        "asset_id",
        "commitment",
        "min_threshold",
        "max_bound",
        "predicate_satisfied",
    }),
    "policy_authorization": frozenset({
        "subject",
        "action",
        "asset_id",
        "requested_amount",
        "audience",
        "purpose",
        "authorized",
    }),
}


@dataclass(frozen=True)
class PrivacyVerificationResult:
    ok: bool
    code: str
    reason: str
    statement_type: str | None = None
    admitted: bool = False
    verified_claims: dict[str, bool] | None = None


def verify_privacy_receipt(
    receipt: dict[str, Any],
    *,
    trusted_checkpoint: TrustedCheckpointPolicy,
    trusted_policy: TrustedPolicySpec,
    now_ts: int,
    expected_challenge: str | None = None,
    expected_subject: str | None = None,
    expected_action: str | None = None,
    das_evidence_bundle: tuple[dict[str, Any], dict[str, Any]] | None = None,
    expected_verifier_digest: str | None = None,
) -> PrivacyVerificationResult:
    """Independently verify a public crust/privacy-receipt/v1 receipt offline."""

    def fail(code: str, reason: str, st: str | None = None) -> PrivacyVerificationResult:
        return PrivacyVerificationResult(
            ok=False,
            code=code,
            reason=reason,
            statement_type=st,
            admitted=False,
            verified_claims={"verified": False},
        )

    if not isinstance(receipt, dict):
        return fail("ERR_SCHEMA", "receipt must be a JSON object")
    if not isinstance(now_ts, int) or isinstance(now_ts, bool) or now_ts < 0:
        return fail("ERR_CLOCK", "trusted runtime clock now_ts must be a non-negative integer")

    # 1. Resource bounds & secret-leakage fail-closed check
    try:
        check_resource_bounds(receipt)
        assert_no_secret_fields(receipt, context="receipt")
        forbid_extra_fields(receipt, _RECEIPT_FIELDS, "receipt")
    except ValueError as exc:
        return fail("ERR_SCHEMA_OR_SECRET", str(exc))

    missing = _RECEIPT_FIELDS - set(receipt.keys())
    if missing:
        return fail("ERR_SCHEMA", f"missing required receipt field(s): {sorted(missing)}")

    # 2. Schema, statement type, proof system, and mandatory honesty limitations
    if receipt["schema_version"] != RECEIPT_SCHEMA_VERSION:
        return fail("ERR_SCHEMA_VERSION", f"unsupported schema_version: {receipt['schema_version']!r}")

    st = receipt["statement_type"]
    if st not in VALID_STATEMENT_TYPES:
        return fail("ERR_STATEMENT_TYPE", f"unsupported statement_type: {st!r}")

    if receipt["proof_system"] != PROOF_SYSTEM_ID:
        return fail("ERR_PROOF_SYSTEM", f"unexpected proof_system: {receipt['proof_system']!r}")

    lims = receipt["limitations"]
    if not isinstance(lims, list) or any(req not in lims for req in MANDATORY_LIMITATIONS):
        return fail("ERR_LIMITATIONS", "receipt missing mandatory non-ZK / non-consensus limitations")

    # 3. Verifier digest binding
    actual_vd = expected_verifier_digest or compute_verifier_digest()
    if receipt["verifier_digest"] != actual_vd:
        return fail("ERR_VERIFIER_DIGEST", "verifier_digest mismatch", st)

    # 4. Independent policy binding
    if receipt["policy_id"] != trusted_policy.policy_id:
        return fail("ERR_POLICY_ID", "policy_id mismatch against independently supplied policy", st)
    if receipt["policy_version"] != trusted_policy.policy_version:
        return fail("ERR_POLICY_VERSION", "policy_version mismatch", st)
    if receipt["policy_digest"] != trusted_policy.policy_digest():
        return fail("ERR_POLICY_DIGEST", "policy_digest mismatch", st)

    # 5. Independent checkpoint binding (wrong-chain, stale, missing, trust level)
    cp = receipt["checkpoint"]
    if not isinstance(cp, dict):
        return fail("ERR_CHECKPOINT", "checkpoint must be an object", st)
    try:
        forbid_extra_fields(cp, _CHECKPOINT_FIELDS, "checkpoint")
    except ValueError as exc:
        return fail("ERR_CHECKPOINT", str(exc), st)
    if _CHECKPOINT_FIELDS - set(cp.keys()):
        return fail("ERR_CHECKPOINT", "checkpoint missing required fields", st)

    if cp["genesis_hash"] != trusted_checkpoint.genesis_hash:
        return fail("ERR_WRONG_CHAIN", "cross-cluster genesis_hash mismatch", st)
    if cp["cluster"] != trusted_checkpoint.expected_cluster:
        return fail("ERR_WRONG_CHAIN", "cluster mismatch", st)
    if not isinstance(cp["checkpoint_slot"], int) or isinstance(cp["checkpoint_slot"], bool):
        return fail("ERR_CHECKPOINT", "checkpoint_slot must be int", st)
    if cp["checkpoint_slot"] != trusted_checkpoint.checkpoint_slot:
        return fail("ERR_CHECKPOINT_SLOT", "checkpoint_slot mismatch", st)
    if trusted_checkpoint.current_reference_slot is not None:
        if trusted_checkpoint.current_reference_slot < cp["checkpoint_slot"]:
            return fail("ERR_CHECKPOINT_FUTURE", "checkpoint_slot ahead of reference slot", st)
        if (trusted_checkpoint.current_reference_slot - cp["checkpoint_slot"]) > trusted_checkpoint.max_slot_lag:
            return fail("ERR_CHECKPOINT_STALE", "stale checkpoint exceeds max_slot_lag", st)
    if cp["index_root"] != trusted_checkpoint.index_root:
        return fail("ERR_INDEX_ROOT", "index_root mismatch against trusted checkpoint", st)
    src_trust = cp["source_trust_level"]
    if src_trust not in TRUST_RANK or TRUST_RANK[src_trust] < TRUST_RANK[trusted_checkpoint.min_trust_level]:
        return fail("ERR_TRUST_LEVEL", f"source_trust_level {src_trust!r} below minimum", st)

    # 6. Trusted clock & expiry check
    issued_at = receipt["issued_at"]
    expires_at = receipt["expires_at"]
    if not is_u64(issued_at) or not is_u64(expires_at):
        return fail("ERR_TIME", "issued_at/expires_at must be u64", st)
    if issued_at > expires_at or (expires_at - issued_at) > trusted_policy.max_ttl_seconds:
        return fail("ERR_TTL", "receipt TTL invalid or exceeds policy max_ttl_seconds", st)
    if now_ts < issued_at:
        return fail("ERR_NOT_YET_VALID", "receipt issued_at is in the future relative to trusted clock", st)
    if now_ts > expires_at:
        return fail("ERR_EXPIRED", "receipt expired under trusted runtime clock", st)

    # 7. Challenge binding
    try:
        validate_identifier(receipt["challenge"], "challenge")
    except ValueError as exc:
        return fail("ERR_CHALLENGE", str(exc), st)
    if expected_challenge is not None and receipt["challenge"] != expected_challenge:
        return fail("ERR_CHALLENGE_MISMATCH", "challenge does not match expected invocation challenge", st)

    # 8. Result & public_inputs strict validation
    res = receipt["result"]
    if not isinstance(res, dict):
        return fail("ERR_RESULT", "result must be an object", st)
    try:
        forbid_extra_fields(res, _RESULT_FIELDS, "result")
    except ValueError as exc:
        return fail("ERR_RESULT", str(exc), st)
    if not isinstance(res.get("admitted"), bool) or not isinstance(res.get("code"), str) or not isinstance(res.get("reason"), str):
        return fail("ERR_RESULT", "malformed result fields", st)

    pi = receipt["public_inputs"]
    if not isinstance(pi, dict):
        return fail("ERR_PUBLIC_INPUTS", "public_inputs must be an object", st)
    try:
        forbid_extra_fields(pi, _PUBLIC_INPUT_FIELDS[st], f"public_inputs[{st}]")
    except ValueError as exc:
        return fail("ERR_PUBLIC_INPUTS", str(exc), st)
    if _PUBLIC_INPUT_FIELDS[st] - set(pi.keys()):
        return fail("ERR_PUBLIC_INPUTS", f"missing public_inputs fields for {st}", st)

    # 9. Statement-specific semantic checks
    if st == "scoped_asset_membership":
        asset_id = pi["asset_id"]
        if asset_id not in trusted_policy.allowed_assets and res["admitted"]:
            return fail("ERR_ASSET_SCOPE", "admitted asset outside trusted policy scope", st)
        if not isinstance(pi["complete_domain"], bool) or not isinstance(pi["membership_verified"], bool):
            return fail("ERR_PUBLIC_INPUTS", "malformed boolean in scoped_asset_membership", st)
        if res["admitted"] and (not pi["complete_domain"] or not pi["membership_verified"]):
            return fail("ERR_INCONSISTENT_CLAIM", "admitted membership requires complete_domain and membership_verified", st)
        if res["admitted"]:
            if das_evidence_bundle is None:
                return fail("ERR_MISSING_DAS_EVIDENCE", "scoped_asset_membership requires independently supplied crustDAS evidence bundle", st)
            das_receipt, das_result = das_evidence_bundle
            recomputed_ref = sha256_domain("crust-privacy/das-receipt-ref/v1", das_receipt)
            if recomputed_ref != pi["das_receipt_digest"]:
                return fail("ERR_DAS_DIGEST_MISMATCH", "crustDAS evidence digest does not match receipt", st)
            das_vr = verify_das_receipt(das_receipt, das_result, trusted_checkpoint)
            if not das_vr.ok:
                return fail("ERR_DAS_VERIFY_FAILED", f"crustDAS receipt failed offline verification: {das_vr.reason}", st)
            # A receipt can also prove that an asset is absent; its answer is then null.
            if not isinstance(das_result, dict) or das_result.get("id") != asset_id:
                return fail("ERR_ASSET_MISMATCH", "crustDAS result id does not match receipt asset_id", st)

    elif st == "bounded_balance_threshold":
        try:
            validate_sha256_hex(pi["commitment"], "commitment")
        except ValueError as exc:
            return fail("ERR_COMMITMENT", str(exc), st)
        if not is_u64(pi["min_threshold"]) or not is_u64(pi["max_bound"]) or pi["min_threshold"] > pi["max_bound"]:
            return fail("ERR_BOUNDS", "invalid threshold bounds in public_inputs", st)
        if not isinstance(pi["predicate_satisfied"], bool):
            return fail("ERR_PUBLIC_INPUTS", "predicate_satisfied must be bool", st)
        if res["admitted"] != pi["predicate_satisfied"]:
            return fail("ERR_INCONSISTENT_CLAIM", "admitted flag disagrees with predicate_satisfied", st)
        if res["admitted"] and pi["asset_id"] not in trusted_policy.allowed_assets:
            return fail("ERR_ASSET_SCOPE", "admitted asset outside policy scope", st)

    elif st == "policy_authorization":
        try:
            validate_identifier(pi["subject"], "subject")
            validate_identifier(pi["action"], "action")
            validate_identifier(pi["asset_id"], "asset_id")
            validate_untrusted_text(pi["audience"], "audience", max_len=128)
            validate_untrusted_text(pi["purpose"], "purpose", max_len=256)
        except ValueError as exc:
            return fail("ERR_PUBLIC_INPUTS", str(exc), st)
        if not is_u64(pi["requested_amount"]) or not isinstance(pi["authorized"], bool):
            return fail("ERR_PUBLIC_INPUTS", "invalid requested_amount or authorized flag", st)
        if expected_subject is not None and pi["subject"] != expected_subject:
            return fail("ERR_SUBJECT_SUBSTITUTION", "cross-agent/cross-account subject mismatch", st)
        if expected_action is not None and pi["action"] != expected_action:
            return fail("ERR_ACTION_SUBSTITUTION", "action mismatch", st)
        if res["admitted"] != pi["authorized"]:
            return fail("ERR_INCONSISTENT_CLAIM", "admitted flag disagrees with authorized", st)
        if res["admitted"]:
            if pi["subject"] not in trusted_policy.allowed_subjects:
                return fail("ERR_UNAUTHORIZED_SUBJECT", "subject not authorized by policy", st)
            if pi["action"] not in trusted_policy.allowed_actions:
                return fail("ERR_UNAUTHORIZED_ACTION", "action not authorized by policy", st)
            if pi["asset_id"] not in trusted_policy.allowed_assets:
                return fail("ERR_UNAUTHORIZED_ASSET", "asset not authorized by policy", st)
            if pi["requested_amount"] > trusted_policy.budget_limit:
                return fail("ERR_BUDGET_EXCEEDED", "requested_amount exceeds policy budget_limit", st)

    # 10. Proof bytes, proof_id, and receipt_digest integrity
    try:
        validate_hex_bytes(receipt["proof_bytes_hex"], "proof_bytes_hex", min_bytes=32, max_bytes=32)
    except ValueError as exc:
        return fail("ERR_MALFORMED_PROOF", str(exc), st)

    expected_proof = sha256_domain(
        "crust-privacy/reference-proof/v1",
        {
            "proof_system": PROOF_SYSTEM_ID,
            "statement_type": st,
            "policy_digest": receipt["policy_digest"],
            "checkpoint": cp,
            "challenge": receipt["challenge"],
            "public_inputs": pi,
            "result": res,
            "issued_at": issued_at,
            "expires_at": expires_at,
            "verifier_digest": actual_vd,
        },
    )
    if receipt["proof_bytes_hex"] != expected_proof:
        return fail("ERR_PROOF_TAMPERED", "proof_bytes_hex does not match canonical statement/claim binding", st)

    expected_proof_id = sha256_domain(
        "crust-privacy/proof-id/v1",
        {"statement_type": st, "challenge": receipt["challenge"], "proof_bytes_hex": expected_proof},
    )[:32]
    if receipt["proof_id"] != expected_proof_id:
        return fail("ERR_PROOF_ID", "proof_id mismatch", st)

    body_without_digest = {k: v for k, v in receipt.items() if k != "receipt_digest"}
    expected_receipt_digest = sha256_domain("crust-privacy/receipt/v1", body_without_digest)
    if receipt["receipt_digest"] != expected_receipt_digest:
        return fail("ERR_RECEIPT_DIGEST", "receipt_digest mismatch (tampered receipt)", st)

    return PrivacyVerificationResult(
        ok=True,
        code="OK_VERIFIED",
        reason="public receipt verified offline against independently supplied checkpoint and policy",
        statement_type=st,
        admitted=res["admitted"],
        verified_claims={
            "verified": True,
            "checkpoint_bound": True,
            "policy_bound": True,
            "time_valid": True,
            "no_secret_fields": True,
            "non_zk_reference_model": True,
        },
    )
