"""Typed offline proof-carrying statements (R1 non-production reference model).

HONESTY NOTICE:
These statements produce deterministic reference-model receipts using domain-separated
SHA-256 commitments and crustDAS Merkle evidence. They are NOT zero-knowledge proofs.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any

# Reuse crustDAS evidence/verifier without duplicating ingestion.
_CRUST_DAS_ROOT = Path(__file__).resolve().parents[2] / "crust-das"
if str(_CRUST_DAS_ROOT) not in sys.path:
    sys.path.insert(0, str(_CRUST_DAS_ROOT))

from crust_das.verifier import TrustedCheckpointPolicy, verify_receipt as verify_das_receipt

from .schema import (
    MANDATORY_LIMITATIONS,
    POLICY_SCHEMA_VERSION,
    PROOF_SYSTEM_ID,
    RECEIPT_SCHEMA_VERSION,
    U64_MAX,
    assert_no_secret_fields,
    compute_verifier_digest,
    is_u64,
    sha256_domain,
    validate_identifier,
    validate_untrusted_text,
)
from .state import InMemoryPrivacyState


@dataclass(frozen=True)
class TrustedPolicySpec:
    """Independently supplied policy specification from the verified runtime."""

    policy_id: str
    policy_version: str
    allowed_subjects: frozenset[str]
    allowed_actions: frozenset[str]
    allowed_assets: frozenset[str]
    budget_limit: int
    max_ttl_seconds: int = 3600
    require_owner_approval: bool = True

    def __post_init__(self) -> None:
        validate_identifier(self.policy_id, "policy_id")
        validate_identifier(self.policy_version, "policy_version")
        if not is_u64(self.budget_limit):
            raise ValueError("budget_limit must be u64")
        if not isinstance(self.max_ttl_seconds, int) or self.max_ttl_seconds <= 0 or self.max_ttl_seconds > 86400:
            raise ValueError("max_ttl_seconds must be in [1, 86400]")

    def canonical_dict(self) -> dict[str, Any]:
        return {
            "schema_version": POLICY_SCHEMA_VERSION,
            "policy_id": self.policy_id,
            "policy_version": self.policy_version,
            "allowed_subjects": sorted(self.allowed_subjects),
            "allowed_actions": sorted(self.allowed_actions),
            "allowed_assets": sorted(self.allowed_assets),
            "budget_limit": self.budget_limit,
            "max_ttl_seconds": self.max_ttl_seconds,
            "require_owner_approval": self.require_owner_approval,
        }

    def policy_digest(self) -> str:
        return sha256_domain("crust-privacy/policy/v1", self.canonical_dict())


@dataclass(frozen=True)
class PrivateBalanceWitness:
    """LOCAL PRIVATE PLANE ONLY. Never serialize into public receipts, prompts, or logs."""

    account_id: str
    asset_id: str
    amount: int
    blinding_nonce: str

    def __post_init__(self) -> None:
        validate_identifier(self.account_id, "account_id")
        validate_identifier(self.asset_id, "asset_id")
        if not is_u64(self.amount):
            raise ValueError("witness amount must be u64")
        if not isinstance(self.blinding_nonce, str) or len(self.blinding_nonce) < 16:
            raise ValueError("blinding_nonce must be at least 16 chars")


def build_model_commitment(asset_id: str, account_id: str, amount: int, blinding_nonce: str) -> str:
    """Non-ZK SHA-256 domain-separated model commitment over fictional witness values."""
    if not is_u64(amount):
        raise ValueError("amount must be u64")
    return sha256_domain(
        "crust-privacy/model-commitment/v1",
        {
            "asset_id": asset_id,
            "account_id": account_id,
            "amount": amount,
            "blinding_nonce": blinding_nonce,
        },
    )


def _checkpoint_dict(cp: TrustedCheckpointPolicy, source_trust_level: str) -> dict[str, Any]:
    return {
        "genesis_hash": cp.genesis_hash,
        "cluster": cp.expected_cluster,
        "checkpoint_slot": cp.checkpoint_slot,
        "index_root": cp.index_root,
        "source_trust_level": source_trust_level,
    }


def _compute_reference_proof_bytes(
    *,
    statement_type: str,
    policy_digest: str,
    checkpoint: dict[str, Any],
    challenge: str,
    public_inputs: dict[str, Any],
    result: dict[str, Any],
    issued_at: int,
    expires_at: int,
    verifier_digest: str,
) -> str:
    """Deterministic reference-model proof binding (NOT a ZK proof)."""
    return sha256_domain(
        "crust-privacy/reference-proof/v1",
        {
            "proof_system": PROOF_SYSTEM_ID,
            "statement_type": statement_type,
            "policy_digest": policy_digest,
            "checkpoint": checkpoint,
            "challenge": challenge,
            "public_inputs": public_inputs,
            "result": result,
            "issued_at": issued_at,
            "expires_at": expires_at,
            "verifier_digest": verifier_digest,
        },
    )


def _finalize_receipt(
    *,
    statement_type: str,
    policy: TrustedPolicySpec,
    checkpoint: dict[str, Any],
    challenge: str,
    public_inputs: dict[str, Any],
    admitted: bool,
    code: str,
    reason: str,
    issued_at: int,
    expires_at: int,
) -> dict[str, Any]:
    verifier_digest = compute_verifier_digest()
    policy_digest = policy.policy_digest()
    result = {"admitted": admitted, "code": code, "reason": reason}
    proof_bytes_hex = _compute_reference_proof_bytes(
        statement_type=statement_type,
        policy_digest=policy_digest,
        checkpoint=checkpoint,
        challenge=challenge,
        public_inputs=public_inputs,
        result=result,
        issued_at=issued_at,
        expires_at=expires_at,
        verifier_digest=verifier_digest,
    )
    proof_id = sha256_domain(
        "crust-privacy/proof-id/v1",
        {"statement_type": statement_type, "challenge": challenge, "proof_bytes_hex": proof_bytes_hex},
    )[:32]

    body: dict[str, Any] = {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "statement_type": statement_type,
        "policy_id": policy.policy_id,
        "policy_version": policy.policy_version,
        "policy_digest": policy_digest,
        "checkpoint": checkpoint,
        "challenge": challenge,
        "proof_id": proof_id,
        "proof_system": PROOF_SYSTEM_ID,
        "proof_bytes_hex": proof_bytes_hex,
        "public_inputs": public_inputs,
        "result": result,
        "limitations": list(MANDATORY_LIMITATIONS),
        "verifier_digest": verifier_digest,
        "issued_at": issued_at,
        "expires_at": expires_at,
    }
    assert_no_secret_fields(body, context="public_receipt")
    body["receipt_digest"] = sha256_domain("crust-privacy/receipt/v1", body)
    return body


def prove_scoped_asset_membership(
    *,
    asset_id: str,
    das_receipt: dict[str, Any],
    das_result: dict[str, Any],
    trusted_checkpoint: TrustedCheckpointPolicy,
    policy: TrustedPolicySpec,
    challenge: str,
    now_ts: int,
    expires_at: int,
) -> dict[str, Any]:
    """Statement 1: Verified scoped asset membership reusing crustDAS evidence & completeness."""
    validate_identifier(asset_id, "asset_id")
    validate_identifier(challenge, "challenge")

    das_vr = verify_das_receipt(das_receipt, das_result, trusted_checkpoint)
    das_receipt_digest = sha256_domain("crust-privacy/das-receipt-ref/v1", das_receipt)

    # Check confidential Token-2022 balance fail-closed rule
    confidential_unsupported = False
    if isinstance(das_result, dict):
        ti = das_result.get("token_info") or {}
        if ti.get("confidential_balance_unsupported") is True or ti.get("balance") is None:
            # Check if confidential extension is flagged on a token account
            exts = das_result.get("token_extensions") or []
            if any("confidential" in str(e).lower() for e in exts) or ti.get("confidential_balance_unsupported") is True:
                confidential_unsupported = True

    asset_in_scope = asset_id in policy.allowed_assets
    time_valid = (
        isinstance(now_ts, int)
        and isinstance(expires_at, int)
        and now_ts <= expires_at
        and (expires_at - now_ts) <= policy.max_ttl_seconds
    )

    if not das_vr.ok:
        admitted, code, reason = False, "ERR_DAS_EVIDENCE", f"crustDAS evidence failed: {das_vr.reason}"
    elif confidential_unsupported:
        admitted, code, reason = False, "ERR_CONFIDENTIAL_UNSUPPORTED", "confidential Token-2022 balance unsupported; fail closed"
    elif not asset_in_scope:
        admitted, code, reason = False, "ERR_ASSET_OUT_OF_SCOPE", "asset not in policy allowed_assets"
    elif not time_valid:
        admitted, code, reason = False, "ERR_TIME_WINDOW", "invalid or expired time window"
    elif not isinstance(das_result, dict) or das_result.get("id") != asset_id:
        admitted, code, reason = False, "ERR_ASSET_MISMATCH", "crustDAS result id does not match requested asset_id"
    else:
        admitted, code, reason = True, "OK_ADMITTED", "scoped asset membership verified against crustDAS checkpoint"

    cp = _checkpoint_dict(trusted_checkpoint, str(das_receipt.get("source_trust_level", "fixture_replay")))
    public_inputs = {
        "asset_id": asset_id,
        "das_receipt_digest": das_receipt_digest,
        "das_method": str(das_receipt.get("method", "getAsset")),
        "complete_domain": bool((das_receipt.get("coverage") or {}).get("complete_domain", False)),
        "membership_verified": admitted,
    }
    return _finalize_receipt(
        statement_type="scoped_asset_membership",
        policy=policy,
        checkpoint=cp,
        challenge=challenge,
        public_inputs=public_inputs,
        admitted=admitted,
        code=code,
        reason=reason,
        issued_at=now_ts,
        expires_at=expires_at,
    )


def prove_bounded_balance_threshold(
    *,
    witness: PrivateBalanceWitness,
    min_threshold: int,
    max_bound: int,
    trusted_checkpoint: TrustedCheckpointPolicy,
    source_trust_level: str,
    policy: TrustedPolicySpec,
    challenge: str,
    now_ts: int,
    expires_at: int,
) -> dict[str, Any]:
    """Statement 2: Bounded balance threshold over a non-ZK model commitment.

    Public receipt discloses ONLY asset_id, commitment, min_threshold, max_bound,
    and predicate_satisfied — NEVER witness.amount, witness.account_id, or blinding_nonce.
    """
    validate_identifier(challenge, "challenge")
    commitment = build_model_commitment(
        witness.asset_id, witness.account_id, witness.amount, witness.blinding_nonce
    )
    time_valid = (
        isinstance(now_ts, int)
        and isinstance(expires_at, int)
        and now_ts <= expires_at
        and (expires_at - now_ts) <= policy.max_ttl_seconds
    )

    if not is_u64(min_threshold) or not is_u64(max_bound) or min_threshold > max_bound:
        admitted, code, reason = False, "ERR_BOUNDS", "invalid threshold bounds"
    elif witness.asset_id not in policy.allowed_assets:
        admitted, code, reason = False, "ERR_ASSET_OUT_OF_SCOPE", "asset not permitted by policy"
    elif not time_valid:
        admitted, code, reason = False, "ERR_TIME_WINDOW", "invalid or expired time window"
    elif witness.amount < min_threshold or witness.amount > max_bound:
        admitted, code, reason = False, "ERR_THRESHOLD_NOT_MET", "balance outside requested [min_threshold, max_bound]"
    else:
        admitted, code, reason = True, "OK_ADMITTED", "model commitment satisfies bounded balance threshold"

    cp = _checkpoint_dict(trusted_checkpoint, source_trust_level)
    public_inputs = {
        "asset_id": witness.asset_id,
        "commitment": commitment,
        "min_threshold": min_threshold,
        "max_bound": max_bound,
        "predicate_satisfied": admitted,
    }
    return _finalize_receipt(
        statement_type="bounded_balance_threshold",
        policy=policy,
        checkpoint=cp,
        challenge=challenge,
        public_inputs=public_inputs,
        admitted=admitted,
        code=code,
        reason=reason,
        issued_at=now_ts,
        expires_at=expires_at,
    )


def prove_policy_authorization(
    *,
    subject: str,
    action: str,
    asset_id: str,
    requested_amount: int,
    audience: str,
    purpose: str,
    trusted_checkpoint: TrustedCheckpointPolicy,
    source_trust_level: str,
    policy: TrustedPolicySpec,
    challenge: str,
    now_ts: int,
    expires_at: int,
    state: InMemoryPrivacyState | None = None,
    fictional_account: str | None = None,
) -> dict[str, Any]:
    """Statement 3: Authorization/policy-condition statement with subject, action, version, expiry."""
    validate_identifier(subject, "subject")
    validate_identifier(action, "action")
    validate_identifier(asset_id, "asset_id")
    validate_identifier(challenge, "challenge")
    validate_untrusted_text(audience, "audience", max_len=128)
    validate_untrusted_text(purpose, "purpose", max_len=256)

    authorized = (
        subject in policy.allowed_subjects
        and action in policy.allowed_actions
        and asset_id in policy.allowed_assets
    )
    not_expired = (
        isinstance(now_ts, int)
        and isinstance(expires_at, int)
        and now_ts <= expires_at
        and (expires_at - now_ts) <= policy.max_ttl_seconds
    )

    if state is not None:
        outcome = state.admit_or_refuse(
            policy_id=policy.policy_id,
            subject=subject,
            challenge=challenge,
            amount=requested_amount,
            budget_limit=policy.budget_limit,
            authorized=authorized,
            checkpoint_valid=True,
            not_expired=not_expired,
            fictional_account=fictional_account,
        )
        admitted, code, reason = outcome.admitted, outcome.code, outcome.reason
    else:
        if not is_u64(requested_amount) or requested_amount > policy.budget_limit:
            admitted, code, reason = False, "ERR_BUDGET", "requested_amount outside policy budget_limit"
        elif not not_expired:
            admitted, code, reason = False, "ERR_EXPIRED", "request expired or exceeds max_ttl_seconds"
        elif not authorized:
            admitted, code, reason = False, "ERR_UNAUTHORIZED", "subject/action/asset not authorized by policy"
        else:
            admitted, code, reason = True, "OK_ADMITTED", "policy authorization satisfied"

    cp = _checkpoint_dict(trusted_checkpoint, source_trust_level)
    public_inputs = {
        "subject": subject,
        "action": action,
        "asset_id": asset_id,
        "requested_amount": requested_amount,
        "audience": audience,
        "purpose": purpose,
        "authorized": admitted,
    }
    return _finalize_receipt(
        statement_type="policy_authorization",
        policy=policy,
        checkpoint=cp,
        challenge=challenge,
        public_inputs=public_inputs,
        admitted=admitted,
        code=code,
        reason=reason,
        issued_at=now_ts,
        expires_at=expires_at,
    )
