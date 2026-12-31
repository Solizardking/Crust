"""Executable C0/C1 offline proof-oriented DeFAI CONNECT pipeline.

Flow:
  crustDAS asset evidence + native SOL/Stake reference adapter
  -> DEFAI-01/02 state understanding & checked integer accounting
  -> optional Percolator M30 REFERENCE_ONLY price evidence
  -> optional crust-privacy (#1371) selective-disclosure verification
  -> deterministic policy-checked unsigned action preview (DEFAI-05 compatible)
  -> atomic SQLite WAL journal commit + crust/defai-connect/v1 envelope.

No networking, no wallet credentials, no signing, no transaction bytes.
"""
from __future__ import annotations

from typing import Any

from .adapters import (
    TrustedConnectManifest,
    UPSTREAM_PINS,
    evaluate_percolator_price_evidence,
    evaluate_privacy_disclosure,
    evaluate_stake_action_accounting,
    replay_and_query_das_fixture,
    verify_native_stake_snapshot,
)
from .journal import ConnectJournal
from .schema import (
    MANDATORY_LIMITATIONS,
    MAX_REQUEST_BYTES,
    PLAN_COMPAT_SCHEMA,
    RefusalCode,
    RefusalError,
    SCHEMA_VERSION,
    VerificationDimensions,
    assert_no_secret_fields,
    check_size_bounds,
    sha256_domain,
    sha256_json,
    validate_b58,
    validate_id,
    validate_sha256,
)

READ_ONLY_CAPABILITY = "defai.connect.preview_only"


def build_unsigned_action_preview(
    *,
    request: dict[str, Any],
    manifest: TrustedConnectManifest,
    das_fixture: dict[str, Any],
    native_fixture: dict[str, Any],
    price_fixture: dict[str, Any] | None = None,
    privacy_bundle: dict[str, Any] | None = None,
    journal: ConnectJournal | None = None,
    granted_capabilities: frozenset[str] = frozenset({READ_ONLY_CAPABILITY}),
    simulate_crash_before_commit: bool = False,
) -> dict[str, Any]:
    """Run the full C0/C1 offline integration and emit a deterministic crust/defai-connect/v1 envelope."""
    # 0. Secret guard & resource bounds on all inputs.
    assert_no_secret_fields(request)
    check_size_bounds(request, MAX_REQUEST_BYTES, "connect request")

    if READ_ONLY_CAPABILITY not in granted_capabilities:
        raise RefusalError(
            RefusalCode.CAPABILITY_DENIED,
            f"missing required least-privilege capability: {READ_ONLY_CAPABILITY}",
        )
    if request.get("schema_version") != SCHEMA_VERSION:
        raise RefusalError(
            RefusalCode.SCHEMA_MISMATCH,
            f"unsupported request schema_version: {request.get('schema_version')!r}",
        )

    invocation_id = validate_id(request.get("invocation_id"), "invocation_id")
    action = request.get("action")
    asset_id = validate_b58(request.get("asset_id"), "asset_id")
    actor_authority = validate_b58(request.get("actor_authority"), "actor_authority")
    amount_lamports = request.get("amount_lamports")
    fee_lamports = request.get("fee_lamports", 5_000)
    claim_id = request.get("claim_id")
    approval_id = request.get("approval_id")
    requested_policy_digest = request.get("policy_digest")

    if requested_policy_digest is not None and requested_policy_digest != manifest.policy_digest:
        raise RefusalError(
            RefusalCode.PREVIEW_OR_POLICY_MISMATCH,
            "request policy_digest does not match trusted manifest policy_digest",
        )
    if asset_id not in manifest.allowed_mints:
        raise RefusalError(
            RefusalCode.WRONG_ASSET_OR_PROGRAM,
            f"asset_id {asset_id} not in trusted allowed_mints",
        )

    # Verify required artifact hashes against trusted manifest allowlist.
    artifact_hashes = request.get("artifact_hashes") or {}
    if not isinstance(artifact_hashes, dict):
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "artifact_hashes must be an object")
    for art_name, expected_sha in manifest.trusted_artifact_sha256.items():
        got = artifact_hashes.get(art_name)
        if got is None or got != expected_sha:
            raise RefusalError(
                RefusalCode.UNLISTED_OR_MISSING_ARTIFACT,
                f"artifact {art_name!r} missing or hash mismatch against trusted manifest",
                {"artifact": art_name},
            )
    for art_name, got_sha in artifact_hashes.items():
        validate_sha256(got_sha, f"artifact_hashes.{art_name}")
        if art_name not in manifest.trusted_artifact_sha256:
            raise RefusalError(
                RefusalCode.UNLISTED_OR_MISSING_ARTIFACT,
                f"unlisted artifact {art_name!r} rejected by fail-closed manifest",
                {"artifact": art_name},
            )

    # Check scope claims if caller attempted to overclaim consensus/ZK/ELF refinement.
    requested_claims = request.get("claimed_guarantees") or {}
    if (
        requested_claims.get("consensus_authenticated") is True
        or requested_claims.get("compiled_elf_refinement") is True
        or requested_claims.get("zero_knowledge") is True
    ):
        raise RefusalError(
            RefusalCode.SCOPE_OR_RUNTIME_MISMATCH,
            "requested guarantee exceeds C1 offline modeled scope",
        )

    # 1. Evidence-backed SPL/Token-2022 discovery via crustDAS (#1370).
    das_ev = replay_and_query_das_fixture(das_fixture, asset_id, manifest)

    # 2. Native SOL & Stake account state via explicit native reference adapter (DEFAI-01/02).
    native_state = verify_native_stake_snapshot(native_fixture, manifest)

    # 3. Checked integer accounting & eligibility (DEFAI-01/02).
    accounting = evaluate_stake_action_accounting(
        native_state=native_state,
        action=action,
        amount_lamports=amount_lamports,
        actor_authority=actor_authority,
        runtime_ts=manifest.runtime_ts,
        fee_lamports=fee_lamports,
        reward_pool=int(request.get("fictional_reward_pool", 0)),
        total_pool_weight=int(request.get("fictional_total_weight", max(1, native_state["ledger"]["active_units"]))),
    )

    # 4. Optional Percolator M30 REFERENCE_ONLY price evidence (#1351).
    price_ev = evaluate_percolator_price_evidence(
        price_fixture,
        manifest,
        require_price=bool(request.get("require_price_evidence", False)),
    )

    # 5. Optional selective-disclosure privacy ring receipt (#1371).
    privacy_ev = evaluate_privacy_disclosure(privacy_bundle, manifest, das_ev)

    # 6. Build DEFAI-05 compatible human-controlled unsigned action preview.
    unsigned_preview = {
        "schema": PLAN_COMPAT_SCHEMA,
        "status": "UNSIGNED_PREVIEW_ONLY",
        "clusterLock": {
            "cluster": manifest.expected_cluster,
            "genesisHash": manifest.genesis_hash,
            "checkpointSlot": manifest.checkpoint_slot,
        },
        "wallet": {
            "ownerWallet": native_state["owner_wallet"],
            "actorAuthority": actor_authority,
            "syntheticBoundary": True,
            "credentialsPresent": False,
        },
        "action": {
            "kind": action,
            "stakeAccount": native_state["stake_pubkey"],
            "programId": native_state["program_id"],
            "amountBaseUnits": amount_lamports,
            "feeBaseUnits": fee_lamports,
            "feeSource": native_state["owner_wallet"],
            "epochAssumption": native_state["current_epoch"],
            "humanIntent": (
                f"Preview-only {action} of {amount_lamports} lamports on stake account "
                f"{native_state['stake_pubkey']} (cluster={manifest.expected_cluster}, no signing)."
            ),
        },
        "limits": {
            "maxSlotDrift": manifest.max_slot_drift,
            "maxPriceAgeSecs": manifest.max_price_age_secs,
            "maxFeeLamports": fee_lamports,
        },
        "previewAcknowledged": approval_id is not None,
        "transactionBuilt": False,
        "signed": False,
        "broadcast": False,
    }
    preview_digest = sha256_domain("crust/defai-connect/preview/v1", unsigned_preview)
    request_digest = sha256_domain("crust/defai-connect/request/v1", request)

    # 7. Atomic journal commit (if journal supplied).
    journal_chain_hash: str | None = None
    if journal is not None:
        journal_chain_hash = journal.commit_preview(
            invocation_id=invocation_id,
            request_digest=request_digest,
            preview_digest=preview_digest,
            policy_digest=manifest.policy_digest,
            runtime_ts=manifest.runtime_ts,
            claim_id=claim_id,
            claim_amount=amount_lamports if claim_id is not None else 0,
            approval_id=approval_id,
            simulate_crash_before_commit=simulate_crash_before_commit,
        )

    dims = VerificationDimensions(
        proof_verified=True,
        exact_bytes_verified=False,  # Differential / model scope only in C1; no compiled ELF bytes executed here.
        state_correspondence_verified=False,  # Index commitment & fixture replay, not live Solana consensus state.
        complete_query_verified=True,
        authorization_verified=True,
        freshness_verified=True,
        no_unsupported_fields=True,
        scope_claims_honest=True,
    )

    # Qualified value estimate kept strictly separate from integer base-unit amounts.
    qualified_value_estimate: dict[str, Any] | None = None
    if price_ev["available"]:
        est_micro_usd = (amount_lamports * price_ev["reference_price_micro_usd"]) // 1_000_000_000
        qualified_value_estimate = {
            "estimated_micro_usd": est_micro_usd,
            "quality_label": "REFERENCE_ONLY",
            "separate_from_base_units": True,
            "sources": price_ev["source_ids"],
        }

    envelope: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "invocation_id": invocation_id,
        "request_digest": request_digest,
        "policy_id": manifest.policy_id,
        "policy_version": manifest.policy_version,
        "policy_digest": manifest.policy_digest,
        "checkpoint": {
            "cluster": manifest.expected_cluster,
            "genesis_hash": manifest.genesis_hash,
            "checkpoint_slot": manifest.checkpoint_slot,
            "runtime_slot": manifest.runtime_slot,
            "runtime_ts": manifest.runtime_ts,
            "das_index_root": das_ev["index_root"],
            "index_root_is_consensus_root": False,
        },
        "source_trust": "independently_replayed_modeled_scope",
        "upstream_pins": UPSTREAM_PINS,
        "artifact_hashes": dict(sorted(artifact_hashes.items())),
        "evidence": {
            "das_asset": {
                "adapter": das_ev["adapter"],
                "asset_id": das_ev["asset_id"],
                "checkpoint_slot": das_ev["checkpoint_slot"],
                "index_root": das_ev["index_root"],
                "complete_domain": das_ev["complete_domain"],
                "gap_count": das_ev["gap_count"],
                "receipt_digest": das_ev["receipt_digest"],
                "receipt": das_ev["receipt"],
                "asset": das_ev["asset"],
            },
            "native_stake": {
                "adapter": native_state["adapter"],
                "owner_wallet": native_state["owner_wallet"],
                "stake_pubkey": native_state["stake_pubkey"],
                "program_id": native_state["program_id"],
                "slot": native_state["slot"],
                "current_epoch": native_state["current_epoch"],
                "lifecycle_state": native_state["lifecycle_state"],
                "snapshot_digest": native_state["snapshot_digest"],
            },
            "accounting": accounting,
            "price_evidence": price_ev,
            "qualified_value_estimate": qualified_value_estimate,
            "privacy_disclosure": privacy_ev,
        },
        "unsigned_preview": unsigned_preview,
        "preview_digest": preview_digest,
        "approval_state": {
            "approval_id": approval_id,
            "status": "CONSUMED_ONE_TIME_PREVIEW_ONLY" if approval_id else "AWAITING_HUMAN_APPROVAL",
            "signing_performed": False,
        },
        "journal_chain_hash": journal_chain_hash,
        "verification": {
            "dimensions": dims.to_dict(),
            "c1_required_verified": dims.all_required_for_c1(),
        },
        "limitations": list(MANDATORY_LIMITATIONS),
    }

    envelope["envelope_digest"] = sha256_domain("crust/defai-connect/envelope/v1", envelope)
    # Final output secret check before returning.
    assert_no_secret_fields(envelope)
    return envelope
