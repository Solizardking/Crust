"""Standalone offline verifier for crust/das-query/v1 receipts.

CRITICAL TRUST RULE:
The verifier MUST receive its trusted checkpoint (genesis_hash, slot, index_root)
and trust policy from an INDEPENDENTLY SUPPLIED source — NEVER trusting the root
inside the receipt alone.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

from .merkle import (
    compute_checkpoint_root,
    verify_membership,
    verify_nonmembership,
    verify_prefix_range,
)
from .schema import (
    RECEIPT_SCHEMA_VERSION,
    SCHEMA_VERSION,
    TRUST_RANK,
    VALID_TRUST_LEVELS,
    canonical_json_bytes,
    sha256_hex,
    validate_hash_b58,
    validate_sha256_hex,
)


@dataclass(frozen=True)
class TrustedCheckpointPolicy:
    """Independently supplied checkpoint and trust policy for offline receipt verification."""

    genesis_hash: str
    expected_cluster: str
    checkpoint_slot: int
    index_root: str
    min_trust_level: str = "fixture_replay"
    max_slot_lag: int = 1000
    current_reference_slot: int | None = None
    require_complete_coverage: bool = True

    def __post_init__(self) -> None:
        validate_hash_b58(self.genesis_hash, "genesis_hash")
        validate_sha256_hex(self.index_root, "index_root")
        if self.min_trust_level not in VALID_TRUST_LEVELS:
            raise ValueError(f"invalid min_trust_level: {self.min_trust_level!r}")


@dataclass(frozen=True)
class VerificationResult:
    ok: bool
    reason: str
    verified_claims: dict[str, bool]


def verify_receipt(
    receipt: dict[str, Any],
    result_payload: Any,
    policy: TrustedCheckpointPolicy,
) -> VerificationResult:
    """Verify a crust/das-query/v1 receipt offline against an independently supplied policy."""
    def fail(msg: str) -> VerificationResult:
        return VerificationResult(ok=False, reason=msg, verified_claims={"verified": False})

    if not isinstance(receipt, dict):
        return fail("receipt must be a JSON object")
    if receipt.get("schema_version") != RECEIPT_SCHEMA_VERSION:
        return fail(f"unsupported receipt schema_version: {receipt.get('schema_version')!r}")

    # 1. Cluster and genesis check
    if receipt.get("genesis_hash") != policy.genesis_hash:
        return fail(
            f"cross-cluster genesis_hash mismatch: receipt {receipt.get('genesis_hash')} != policy {policy.genesis_hash}"
        )
    if receipt.get("cluster") != policy.expected_cluster:
        return fail(f"cluster mismatch: receipt {receipt.get('cluster')} != policy {policy.expected_cluster}")

    # 2. Trust level policy check
    src_trust = receipt.get("source_trust_level")
    if src_trust not in TRUST_RANK:
        return fail(f"unknown source_trust_level: {src_trust!r}")
    if TRUST_RANK[src_trust] < TRUST_RANK[policy.min_trust_level]:
        return fail(f"source_trust_level {src_trust} below required {policy.min_trust_level}")

    # 3. Checkpoint slot & freshness check
    cp_slot = receipt.get("checkpoint_slot")
    if not isinstance(cp_slot, int) or cp_slot != policy.checkpoint_slot:
        return fail(f"checkpoint_slot mismatch: receipt {cp_slot} != policy {policy.checkpoint_slot}")
    if policy.current_reference_slot is not None:
        if policy.current_reference_slot < cp_slot:
            return fail("receipt checkpoint_slot is ahead of reference slot")
        if (policy.current_reference_slot - cp_slot) > policy.max_slot_lag:
            return fail(
                f"stale checkpoint: lag {policy.current_reference_slot - cp_slot} > max {policy.max_slot_lag}"
            )

    # 4. Coverage / gap fail-closed check
    cov = receipt.get("coverage")
    if not isinstance(cov, dict):
        return fail("missing coverage object")
    gap_count = cov.get("gap_count")
    complete_domain = cov.get("complete_domain")
    if not isinstance(gap_count, int) or not isinstance(complete_domain, bool):
        return fail("malformed coverage fields")
    if policy.require_complete_coverage and (gap_count > 0 or not complete_domain):
        return fail(f"incomplete coverage refused: complete_domain={complete_domain}, gap_count={gap_count}")

    # 5. Independently recompute checkpoint index_root and match against policy.index_root
    try:
        recomputed_index_root = compute_checkpoint_root(
            genesis_hash=receipt["genesis_hash"],
            schema_version=SCHEMA_VERSION,
            slot=cp_slot,
            primary_root=receipt["primary_root"],
            owner_index_root=receipt["owner_index_root"],
            mint_index_root=receipt["mint_index_root"],
            prev_checkpoint_root=receipt["prev_checkpoint_root"],
        )
    except Exception as exc:
        return fail(f"malformed checkpoint root fields: {exc}")

    if receipt.get("index_root") != recomputed_index_root:
        return fail("receipt index_root does not match recomputed checkpoint commitment")
    if recomputed_index_root != policy.index_root:
        return fail(
            f"receipt index_root {recomputed_index_root} does not match independently trusted root {policy.index_root}"
        )

    # 6. Verify request_hash binding to (method, normalized_params, cursor)
    method = receipt.get("method")
    norm_params = receipt.get("normalized_params")
    cursor = receipt.get("cursor")
    if not isinstance(method, str) or not isinstance(norm_params, dict):
        return fail("missing method or normalized_params")
    expected_req_hash = sha256_hex(
        canonical_json_bytes({"method": method, "params": norm_params, "cursor": cursor})
    )
    if receipt.get("request_hash") != expected_req_hash:
        return fail("request_hash mismatch (tampered method, filter, params, or cursor)")

    # 7. Verify result_digest binding to actual returned DAS result
    actual_result_digest = sha256_hex(canonical_json_bytes(result_payload))
    if receipt.get("result_digest") != actual_result_digest:
        return fail("result_digest mismatch (returned result does not match receipt)")

    # 8. Verify method-specific Merkle proof against committed root
    proof_type = receipt.get("proof_type")
    proof = receipt.get("proof")
    if not isinstance(proof, dict):
        return fail("missing proof object")

    primary_root = receipt["primary_root"]
    owner_root = receipt["owner_index_root"]
    mint_root = receipt["mint_index_root"]

    if method == "getAsset":
        asset_id = norm_params.get("id")
        if not isinstance(asset_id, str):
            return fail("getAsset missing id in normalized_params")
        key = asset_id.encode("utf-8")
        if proof_type == "primary_membership":
            ok, msg = verify_membership(proof, primary_root, key)
            if not ok:
                return fail(f"primary membership proof failed: {msg}")
            if not isinstance(result_payload, dict) or result_payload.get("id") != asset_id:
                return fail("getAsset result id does not match proved key")
        elif proof_type == "primary_nonmembership":
            ok, msg = verify_nonmembership(proof, primary_root, key)
            if not ok:
                return fail(f"primary nonmembership proof failed: {msg}")
            if result_payload is not None:
                return fail("getAsset nonmembership proof requires null result")
        else:
            return fail(f"unexpected proof_type for getAsset: {proof_type!r}")

    elif method in ("getAssets", "getAssetBatch"):
        ids = norm_params.get("ids")
        if not isinstance(ids, list) or not isinstance(result_payload, list) or len(ids) != len(result_payload):
            return fail("getAssets ids/result length mismatch")
        if proof_type != "primary_batch":
            return fail(f"unexpected proof_type for getAssets: {proof_type!r}")
        item_proofs = proof.get("items")
        if not isinstance(item_proofs, list) or len(item_proofs) != len(ids):
            return fail("getAssets batch proof count mismatch")
        for idx, (aid, res_item, ip) in enumerate(zip(ids, result_payload, item_proofs)):
            key = aid.encode("utf-8")
            if ip.get("kind") == "membership":
                ok, msg = verify_membership(ip, primary_root, key)
                if not ok:
                    return fail(f"getAssets[{idx}] membership failed: {msg}")
                if res_item is not None and res_item.get("id") != aid:
                    return fail(f"getAssets[{idx}] result id mismatch")
            elif ip.get("kind") == "nonmembership":
                ok, msg = verify_nonmembership(ip, primary_root, key)
                if not ok:
                    return fail(f"getAssets[{idx}] nonmembership failed: {msg}")
                if res_item is not None:
                    return fail(f"getAssets[{idx}] nonmembership must have null result")
            else:
                return fail(f"getAssets[{idx}] invalid proof kind")

    elif method == "getAssetsByOwner":
        owner = norm_params.get("ownerAddress")
        limit = norm_params.get("limit")
        offset = norm_params.get("offset", 0)
        if not isinstance(owner, str) or not isinstance(limit, int) or not isinstance(offset, int):
            return fail("malformed getAssetsByOwner params")
        if proof_type != "owner_prefix_range":
            return fail(f"unexpected proof_type for getAssetsByOwner: {proof_type!r}")
        prefix = (owner + "\x00").encode("utf-8")
        ok, msg = verify_prefix_range(proof, owner_root, prefix, offset, limit)
        if not ok:
            return fail(f"owner prefix range proof failed: {msg}")
        items = result_payload.get("items") if isinstance(result_payload, dict) else None
        if not isinstance(items, list) or len(items) != len(proof["inclusions"]):
            return fail("getAssetsByOwner returned item count does not match proved inclusions")
        if result_payload.get("total") != proof["total_matching"]:
            return fail("getAssetsByOwner total does not match proved total_matching")
        for res_item, inc in zip(items, proof["inclusions"]):
            entry = json.loads(bytes.fromhex(inc["value_hex"]).decode("utf-8"))
            if res_item.get("id") != entry["address"]:
                return fail("getAssetsByOwner item id does not match proved secondary index entry")

    elif method == "getTokenAccounts":
        owner = norm_params.get("ownerAddress")
        mint = norm_params.get("mintAddress")
        limit = norm_params.get("limit")
        offset = norm_params.get("offset", 0)
        if not isinstance(limit, int) or not isinstance(offset, int):
            return fail("malformed getTokenAccounts pagination params")
        if proof_type == "owner_prefix_range":
            if not isinstance(owner, str):
                return fail("owner_prefix_range requires ownerAddress")
            prefix = (owner + "\x00").encode("utf-8")
            ok, msg = verify_prefix_range(proof, owner_root, prefix, offset, limit)
        elif proof_type == "mint_prefix_range":
            if not isinstance(mint, str):
                return fail("mint_prefix_range requires mintAddress")
            prefix = (mint + "\x00").encode("utf-8")
            ok, msg = verify_prefix_range(proof, mint_root, prefix, offset, limit)
        else:
            return fail(f"unexpected proof_type for getTokenAccounts: {proof_type!r}")
        if not ok:
            return fail(f"getTokenAccounts range proof failed: {msg}")
        accts = result_payload.get("token_accounts") if isinstance(result_payload, dict) else None
        if not isinstance(accts, list) or len(accts) != len(proof["inclusions"]):
            return fail("getTokenAccounts count does not match proved inclusions")
        if result_payload.get("total") != proof["total_matching"]:
            return fail("getTokenAccounts total does not match proved total_matching")
        for res_acct, inc in zip(accts, proof["inclusions"]):
            entry = json.loads(bytes.fromhex(inc["value_hex"]).decode("utf-8"))
            if res_acct.get("address") != entry["address"] or res_acct.get("mint") != entry["mint"]:
                return fail("getTokenAccounts entry does not match proved leaf")
            if res_acct.get("owner") != entry["owner"]:
                return fail("getTokenAccounts owner does not match proved leaf")
    else:
        return fail(f"unsupported receipt method: {method!r}")

    return VerificationResult(
        ok=True,
        reason="ok",
        verified_claims={
            "verified": True,
            "index_inclusion_verified": True,
            "query_completeness_verified": bool(complete_domain and gap_count == 0),
            "consensus_finality_verified": False,
        },
    )
