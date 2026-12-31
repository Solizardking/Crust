"""R3 local-only read and verify agent tools.

Constitutional rules enforced deterministically in code (not merely suggested):
- Local-only, read-only, zero network calls, zero signing, zero fund movement.
- Model proposes; deterministic policy code checks; owner retains approval authority.
- No key material or private witnesses in any tool output or log.
- Strict resource bounds, prompt-injection rejection, and replay awareness.
"""
from __future__ import annotations

from typing import Any

from .schema import (
    MANDATORY_LIMITATIONS,
    PROOF_SYSTEM_ID,
    RECEIPT_SCHEMA_VERSION,
    VALID_STATEMENT_TYPES,
    assert_no_secret_fields,
    check_resource_bounds,
    compute_verifier_digest,
    is_u64,
    validate_identifier,
    validate_untrusted_text,
)
from .state import DurablePrivacyJournal
from .statements import TrustedPolicySpec
from .verifier import TrustedCheckpointPolicy, verify_privacy_receipt


class PrivacyAgentTools:
    """Local-only read/verify tool surface for Crust Agent Kit integration."""

    CAPABILITY_READ_ONLY = "privacy.read_only"
    CAPABILITY_VERIFY = "privacy.verify_receipt"
    CAPABILITY_PREVIEW_DISCLOSURE = "privacy.preview_disclosure"
    CAPABILITY_PREVIEW_ACTION = "privacy.preview_policy_action"

    def __init__(self, granted_capabilities: frozenset[str] | None = None) -> None:
        self.granted_capabilities = granted_capabilities if granted_capabilities is not None else frozenset({
            self.CAPABILITY_READ_ONLY,
            self.CAPABILITY_VERIFY,
            self.CAPABILITY_PREVIEW_DISCLOSURE,
            self.CAPABILITY_PREVIEW_ACTION,
        })

    def _require_cap(self, cap: str) -> None:
        if cap not in self.granted_capabilities:
            raise PermissionError(f"missing required least-privilege capability: {cap}")

    def list_proof_types(self) -> dict[str, Any]:
        """Tool 1: List permitted proof types, trust requirements, and explicit limitations."""
        self._require_cap(self.CAPABILITY_READ_ONLY)
        out = {
            "schema_version": RECEIPT_SCHEMA_VERSION,
            "proof_system": PROOF_SYSTEM_ID,
            "verifier_digest": compute_verifier_digest(),
            "local_only": True,
            "signing_capable": False,
            "limitations": list(MANDATORY_LIMITATIONS),
            "proof_types": [
                {
                    "statement_type": "scoped_asset_membership",
                    "description": "Proves a scoped SPL/Token-2022 asset exists in a complete crustDAS checkpoint.",
                    "trust_requirements": [
                        "Independently supplied TrustedCheckpointPolicy",
                        "Complete crustDAS domain coverage (gap_count == 0)",
                        "Refuses unsupported confidential Token-2022 balances",
                    ],
                    "discloses": ["asset_id", "das_receipt_digest", "das_method", "complete_domain", "membership_verified"],
                    "withholds": ["unrelated_assets", "private_keys", "viewing_keys"],
                },
                {
                    "statement_type": "bounded_balance_threshold",
                    "description": "Proves a fictional balance meets [min_threshold, max_bound] over a non-ZK model commitment.",
                    "trust_requirements": [
                        "Independently supplied TrustedCheckpointPolicy and TrustedPolicySpec",
                        "Explicit non-ZK assumption (SHA-256 commitment is not hiding)",
                    ],
                    "discloses": ["asset_id", "commitment", "min_threshold", "max_bound", "predicate_satisfied"],
                    "withholds": ["amount", "account_id", "blinding_nonce"],
                },
                {
                    "statement_type": "policy_authorization",
                    "description": "Proves subject/action/asset/amount/expiry satisfy a pinned policy version.",
                    "trust_requirements": [
                        "Independently supplied TrustedPolicySpec and trusted runtime clock",
                        "Replay protection via per-(policy_id, subject) challenge tracking",
                    ],
                    "discloses": ["subject", "action", "asset_id", "requested_amount", "audience", "purpose", "authorized"],
                    "withholds": ["private_keys", "full_holdings", "unrelated_policies"],
                },
            ],
        }
        assert_no_secret_fields(out, context="list_proof_types")
        return out

    def preview_disclosure(
        self,
        *,
        statement_type: str,
        audience: str,
        purpose: str,
        proposed_public_inputs: dict[str, Any],
        withheld_fields: list[str],
    ) -> dict[str, Any]:
        """Tool 2: Preview requested disclosure for explicit owner approval before release."""
        self._require_cap(self.CAPABILITY_PREVIEW_DISCLOSURE)
        if statement_type not in VALID_STATEMENT_TYPES:
            raise ValueError(f"unsupported statement_type: {statement_type!r}")
        validate_untrusted_text(audience, "audience", max_len=128)
        validate_untrusted_text(purpose, "purpose", max_len=256)
        check_resource_bounds(proposed_public_inputs)
        assert_no_secret_fields(proposed_public_inputs, context="proposed_public_inputs")

        if not isinstance(withheld_fields, list) or any(not isinstance(f, str) for f in withheld_fields):
            raise ValueError("withheld_fields must be a list of strings")

        out = {
            "tool": "preview_disclosure",
            "statement_type": statement_type,
            "audience": audience,
            "purpose": purpose,
            "fields_disclosed": sorted(proposed_public_inputs.keys()),
            "fields_withheld": sorted(set(withheld_fields)),
            "data_summary": {
                "public_field_count": len(proposed_public_inputs),
                "contains_secret_fields": False,
                "proof_system": PROOF_SYSTEM_ID,
            },
            "requires_owner_approval": True,
            "approval_granted": False,
            "disclosed": False,
            "signing_performed": False,
            "limitations": list(MANDATORY_LIMITATIONS),
        }
        assert_no_secret_fields(out, context="preview_disclosure")
        return out

    def verify_receipt(
        self,
        *,
        receipt: dict[str, Any],
        trusted_checkpoint: TrustedCheckpointPolicy,
        trusted_policy: TrustedPolicySpec,
        now_ts: int,
        expected_challenge: str | None = None,
        expected_subject: str | None = None,
        expected_action: str | None = None,
        das_evidence_bundle: tuple[dict[str, Any], dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Tool 3: Verify a supplied public receipt against an independently trusted checkpoint."""
        self._require_cap(self.CAPABILITY_VERIFY)
        vr = verify_privacy_receipt(
            receipt,
            trusted_checkpoint=trusted_checkpoint,
            trusted_policy=trusted_policy,
            now_ts=now_ts,
            expected_challenge=expected_challenge,
            expected_subject=expected_subject,
            expected_action=expected_action,
            das_evidence_bundle=das_evidence_bundle,
        )
        out = {
            "tool": "verify_receipt",
            "verified": vr.ok,
            "code": vr.code,
            "reason": vr.reason,
            "statement_type": vr.statement_type,
            "admitted": vr.admitted,
            "verified_claims": vr.verified_claims or {"verified": False},
            "signing_performed": False,
        }
        assert_no_secret_fields(out, context="verify_receipt")
        return out

    def preview_policy_action(
        self,
        *,
        subject: str,
        action: str,
        asset_id: str,
        requested_amount: int,
        audience: str,
        purpose: str,
        challenge: str,
        expires_at: int,
        trusted_policy: TrustedPolicySpec,
        trusted_checkpoint: TrustedCheckpointPolicy,
        now_ts: int,
        journal: DurablePrivacyJournal | None = None,
    ) -> dict[str, Any]:
        """Tool 4: Dry-run preview of a policy-bound action without signing, moving funds, or mutating state."""
        self._require_cap(self.CAPABILITY_PREVIEW_ACTION)
        validate_identifier(subject, "subject")
        validate_identifier(action, "action")
        validate_identifier(asset_id, "asset_id")
        validate_identifier(challenge, "challenge")
        validate_untrusted_text(audience, "audience", max_len=128)
        validate_untrusted_text(purpose, "purpose", max_len=256)

        spent = journal.get_spent(trusted_policy.policy_id, subject) if journal else 0
        replayed = journal.is_challenge_consumed(trusted_policy.policy_id, subject, challenge) if journal else False

        reasons: list[str] = []
        if not is_u64(requested_amount):
            reasons.append("ERR_BOUNDS: requested_amount outside u64")
        if not isinstance(now_ts, int) or not isinstance(expires_at, int) or now_ts > expires_at:
            reasons.append("ERR_EXPIRED: request expired under trusted runtime clock")
        elif (expires_at - now_ts) > trusted_policy.max_ttl_seconds:
            reasons.append("ERR_TTL: ttl exceeds policy max_ttl_seconds")
        if subject not in trusted_policy.allowed_subjects:
            reasons.append("ERR_UNAUTHORIZED_SUBJECT")
        if action not in trusted_policy.allowed_actions:
            reasons.append("ERR_UNAUTHORIZED_ACTION")
        if asset_id not in trusted_policy.allowed_assets:
            reasons.append("ERR_UNAUTHORIZED_ASSET")
        if replayed:
            reasons.append("ERR_REPLAY: challenge already consumed")
        if is_u64(requested_amount) and (spent + requested_amount > trusted_policy.budget_limit):
            reasons.append("ERR_BUDGET: requested_amount exceeds remaining policy budget")

        would_admit = len(reasons) == 0
        remaining_before = max(0, trusted_policy.budget_limit - spent)
        remaining_after = remaining_before - requested_amount if would_admit else remaining_before

        out = {
            "tool": "preview_policy_action",
            "would_admit": would_admit,
            "refusal_reasons": reasons,
            "policy_id": trusted_policy.policy_id,
            "policy_version": trusted_policy.policy_version,
            "policy_digest": trusted_policy.policy_digest(),
            "checkpoint_slot": trusted_checkpoint.checkpoint_slot,
            "checkpoint_index_root": trusted_checkpoint.index_root,
            "subject": subject,
            "action": action,
            "asset_id": asset_id,
            "requested_amount": requested_amount,
            "audience": audience,
            "purpose": purpose,
            "budget_remaining_before": remaining_before,
            "budget_remaining_after": remaining_after,
            "requires_owner_approval": trusted_policy.require_owner_approval,
            "approval_granted": False,
            "signing_performed": False,
            "state_mutated": False,
        }
        assert_no_secret_fields(out, context="preview_policy_action")
        return out
