"""Standalone independent offline verifier for crust/defai-connect/v1 envelopes.

CRITICAL TRUST RULE:
The verifier consumes an independently supplied TrustedConnectManifest — NEVER
trusting self-issued roots, genesis hashes, policy digests, or artifact hashes
inside the envelope alone.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .adapters import TrustedConnectManifest, verify_das_receipt
from .schema import (
    PLAN_COMPAT_SCHEMA,
    RefusalCode,
    RefusalError,
    SCHEMA_VERSION,
    VALID_SOURCE_TRUST_LEVELS,
    assert_no_secret_fields,
    check_size_bounds,
    sha256_domain,
    sha256_json,
)


@dataclass(frozen=True)
class ConnectVerificationResult:
    ok: bool
    refusal_code: str | None
    reason: str
    dimensions: dict[str, bool]


def verify_connect_envelope(
    envelope: dict[str, Any],
    manifest: TrustedConnectManifest,
) -> ConnectVerificationResult:
    """Verify a crust/defai-connect/v1 envelope against an independently supplied manifest."""
    def fail(code: str, msg: str, dims: dict[str, bool] | None = None) -> ConnectVerificationResult:
        return ConnectVerificationResult(
            ok=False,
            refusal_code=code,
            reason=msg,
            dimensions=dims or {
                "proof_verified": False,
                "exact_bytes_verified": False,
                "state_correspondence_verified": False,
                "complete_query_verified": False,
                "authorization_verified": False,
                "freshness_verified": False,
                "no_unsupported_fields": False,
                "scope_claims_honest": False,
            },
        )

    if not isinstance(envelope, dict):
        return fail(RefusalCode.SCHEMA_MISMATCH, "envelope must be a JSON object")

    try:
        assert_no_secret_fields(envelope)
    except RefusalError as exc:
        return fail(exc.code, exc.message)

    if envelope.get("schema_version") != SCHEMA_VERSION:
        return fail(
            RefusalCode.SCHEMA_MISMATCH,
            f"unsupported envelope schema_version: {envelope.get('schema_version')!r}",
        )

    # 1. Verify envelope self-digest (detect tampering).
    claimed_digest = envelope.get("envelope_digest")
    body = {k: v for k, v in envelope.items() if k != "envelope_digest"}
    recomputed_digest = sha256_domain("crust/defai-connect/envelope/v1", body)
    if claimed_digest != recomputed_digest:
        return fail(RefusalCode.PROOF_OR_HASH_MISMATCH, "envelope_digest mismatch (tampered envelope)")

    # 2. Verify trusted manifest policy & checkpoint bindings.
    if envelope.get("policy_digest") != manifest.policy_digest:
        return fail(RefusalCode.PREVIEW_OR_POLICY_MISMATCH, "policy_digest mismatch against trusted manifest")

    cp = envelope.get("checkpoint") or {}
    if cp.get("genesis_hash") != manifest.genesis_hash or cp.get("cluster") != manifest.expected_cluster:
        return fail(RefusalCode.MIXED_GENESIS_OR_CLUSTER, "checkpoint genesis/cluster mismatch")
    if cp.get("das_index_root") != manifest.das_index_root or cp.get("checkpoint_slot") != manifest.checkpoint_slot:
        return fail(RefusalCode.PROOF_OR_HASH_MISMATCH, "checkpoint index_root/slot mismatch against trusted manifest")
    if cp.get("index_root_is_consensus_root") is not False:
        return fail(
            RefusalCode.SCOPE_OR_RUNTIME_MISMATCH,
            "crustDAS index_root falsely claimed as consensus root",
        )
    if manifest.runtime_slot - int(cp.get("checkpoint_slot", 0)) > manifest.max_slot_drift:
        return fail(RefusalCode.STALE_CHECKPOINT, "checkpoint slot lag exceeds max_slot_drift")

    # 3. Verify source_trust honesty (cannot claim consensus_authenticated in C1).
    src_trust = envelope.get("source_trust")
    if src_trust not in VALID_SOURCE_TRUST_LEVELS or src_trust == "consensus_authenticated":
        return fail(
            RefusalCode.SCOPE_OR_RUNTIME_MISMATCH,
            f"invalid or overclaimed source_trust: {src_trust!r}",
        )

    # 4. Verify artifact hashes against trusted allowlist.
    art_hashes = envelope.get("artifact_hashes") or {}
    if set(art_hashes.keys()) != set(manifest.trusted_artifact_sha256.keys()):
        return fail(RefusalCode.UNLISTED_OR_MISSING_ARTIFACT, "artifact set mismatch with trusted manifest")
    for k, exp in manifest.trusted_artifact_sha256.items():
        if art_hashes.get(k) != exp:
            return fail(RefusalCode.UNLISTED_OR_MISSING_ARTIFACT, f"artifact {k} sha256 mismatch")

    # 5. Independently re-verify embedded crustDAS receipt against TrustedCheckpointPolicy.
    ev = envelope.get("evidence") or {}
    das_ev = ev.get("das_asset") or {}
    das_receipt = das_ev.get("receipt")
    das_asset = das_ev.get("asset")
    if not isinstance(das_receipt, dict) or not isinstance(das_asset, dict):
        return fail(RefusalCode.SCHEMA_MISMATCH, "missing embedded crustDAS receipt or asset")
    try:
        check_size_bounds(das_receipt, manifest.max_proof_bytes, "embedded crustDAS receipt")
    except RefusalError as exc:
        return fail(exc.code, exc.message)
    if sha256_json(das_receipt) != das_ev.get("receipt_digest"):
        return fail(RefusalCode.PROOF_OR_HASH_MISMATCH, "embedded crustDAS receipt_digest mismatch")
    if manifest.require_complete_coverage and (das_ev.get("complete_domain") is not True or das_ev.get("gap_count", 0) != 0):
        return fail(RefusalCode.INCOMPLETE_COVERAGE, "embedded crustDAS completeness check failed")

    das_vr = verify_das_receipt(das_receipt, das_asset, manifest.to_das_policy())
    if not das_vr.ok:
        return fail(RefusalCode.PROOF_OR_HASH_MISMATCH, f"independent crustDAS verify_receipt failed: {das_vr.reason}")

    # 6. Verify accounting conservation independently.
    acct = ev.get("accounting") or {}
    post = acct.get("post_ledger") or {}
    req_k = ("principal_deposited", "total_rewards_credited", "inactive_units", "warmup_units", "active_units", "cooling_units", "withdrawn_units", "slashed_units")
    if not all(isinstance(post.get(k), int) for k in req_k):
        return fail(RefusalCode.SCHEMA_MISMATCH, "malformed accounting post_ledger")
    if (
        post["inactive_units"]
        + post["warmup_units"]
        + post["active_units"]
        + post["cooling_units"]
        + post["withdrawn_units"]
        + post["slashed_units"]
        != post["principal_deposited"] + post["total_rewards_credited"]
    ):
        return fail(RefusalCode.POSITION_SUM_MISMATCH, "independent post_ledger conservation check failed")

    # 7. Verify unsigned preview digest & non-signing invariant.
    preview = envelope.get("unsigned_preview") or {}
    if preview.get("schema") != PLAN_COMPAT_SCHEMA:
        return fail(RefusalCode.SCHEMA_MISMATCH, "unsigned_preview schema mismatch")
    if preview.get("signed") is not False or preview.get("broadcast") is not False or preview.get("transactionBuilt") is not False:
        return fail(RefusalCode.SCOPE_OR_RUNTIME_MISMATCH, "C1 preview must remain unsigned and unbuilt")
    recomputed_preview_digest = sha256_domain("crust/defai-connect/preview/v1", preview)
    if envelope.get("preview_digest") != recomputed_preview_digest:
        return fail(RefusalCode.PREVIEW_OR_POLICY_MISMATCH, "preview_digest mismatch (tampered preview)")

    # 8. Check privacy receipt scope honesty if present.
    priv_ev = ev.get("privacy_disclosure")
    if priv_ev is not None and priv_ev.get("is_zero_knowledge") is not False:
        return fail(
            RefusalCode.SCOPE_OR_RUNTIME_MISMATCH,
            "privacy_disclosure must explicitly set is_zero_knowledge=false for PR #1371 reference model",
        )

    dims = (envelope.get("verification") or {}).get("dimensions") or {}
    if dims.get("exact_bytes_verified") is True or dims.get("state_correspondence_verified") is True:
        return fail(
            RefusalCode.SCOPE_OR_RUNTIME_MISMATCH,
            "envelope overclaims exact_bytes_verified or state_correspondence_verified in offline C1 mode",
        )

    return ConnectVerificationResult(
        ok=True,
        refusal_code=None,
        reason="verified offline against independently supplied TrustedConnectManifest",
        dimensions=dict(dims),
    )
