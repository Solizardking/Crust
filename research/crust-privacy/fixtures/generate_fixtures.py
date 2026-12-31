#!/usr/bin/env python3
"""Deterministic synthetic fixture generator for research/crust-privacy (R1-R3).

STRICT FIXTURE POLICY:
- Fictional wallets, fictional subjects, and fictional amounts ONLY.
- Zero real Solana addresses, zero Helius example keys, zero Helius example program IDs.
- Reuses research/crust-das/fixtures/synthetic_lifecycle.json for crustDAS evidence.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DAS_ROOT = ROOT.parent / "crust-das"
for p in (str(ROOT), str(DAS_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from crust_das.index_store import DasIndexStore
from crust_das.rpc_server import DasRpcHandler
from crust_das.schema import AccountChangeEvent, sha256_hex
from crust_das.verifier import TrustedCheckpointPolicy

from crust_privacy.statements import (
    PrivateBalanceWitness,
    TrustedPolicySpec,
    build_model_commitment,
    prove_bounded_balance_threshold,
    prove_policy_authorization,
    prove_scoped_asset_membership,
)


def generate() -> dict:
    das_fx_path = DAS_ROOT / "fixtures" / "synthetic_lifecycle.json"
    das_fx = json.loads(das_fx_path.read_text(encoding="utf-8"))
    genesis = das_fx["source"]["genesis_hash"]
    trust = das_fx["trust_level"]
    legacy_mint = das_fx["accounts"]["mint_legacy"]
    t22_mint = das_fx["accounts"]["mint_t22"]

    with tempfile.TemporaryDirectory(prefix="crust-privacy-fx-") as tmp:
        store = DasIndexStore(
            Path(tmp) / "index.sqlite",
            Path(tmp) / "events.jsonl",
            genesis_hash=genesis,
            cluster="localnet",
            trust_level=trust,
            complete_domain=True,
        )
        try:
            for ev in das_fx["events"]:
                store.ingest_event(AccountChangeEvent.from_dict(ev))
            cp = store.seal_checkpoint()
            handler = DasRpcHandler(store)
            das_ev_resp = handler.handle_single({"jsonrpc": "2.0", "id": 1, "method": "getCrustAssetEvidence", "params": {"method": "getAsset", "params": {"id": legacy_mint}}})
            das_result = das_ev_resp["result"]["result"]
            das_receipt = das_ev_resp["result"]["receipt"]
        finally:
            store.close()

    trusted_cp = TrustedCheckpointPolicy(
        genesis_hash=genesis,
        expected_cluster="localnet",
        checkpoint_slot=cp.slot,
        index_root=cp.index_root,
        min_trust_level=trust,
        max_slot_lag=100,
        current_reference_slot=cp.slot + 5,
        require_complete_coverage=True,
        checkpoint_trust_level=trust,
        checkpoint_complete=True,
    )

    policy = TrustedPolicySpec(
        policy_id="policy.synthetic.payroll-preview",
        policy_version="2026-12-31.v1",
        allowed_subjects=frozenset({"agent.fictional.auditor", "agent.fictional.treasury"}),
        allowed_actions=frozenset({"verify_membership", "prove_threshold", "preview_disbursement"}),
        allowed_assets=frozenset({legacy_mint, t22_mint, "FictionalMintUSDC11111111111111111111111111"}),
        budget_limit=5_000_000,
        max_ttl_seconds=3600,
        require_owner_approval=True,
    )

    now_ts = 1798725600  # 2026-12-31T14:00:00Z (fixed deterministic synthetic timestamp)
    expires_at = now_ts + 600

    # Statement 1: Scoped asset membership (reusing crustDAS evidence)
    r_membership = prove_scoped_asset_membership(
        asset_id=legacy_mint,
        das_receipt=das_receipt,
        das_result=das_result,
        trusted_checkpoint=trusted_cp,
        policy=policy,
        challenge="chal-synthetic-membership-001",
        now_ts=now_ts,
        expires_at=expires_at,
    )

    # Statement 2: Bounded balance threshold over a synthetic model commitment
    # NOTE: Witness is synthetic/fictional only and is NOT included in the public receipt.
    synthetic_witness = PrivateBalanceWitness(
        account_id="FictionalAccountAlpha1111111111111111111111",
        asset_id="FictionalMintUSDC11111111111111111111111111",
        amount=2_500_000,
        blinding_nonce="fictional-test-blinding-nonce-do-not-use-in-prod-001",
    )
    r_threshold = prove_bounded_balance_threshold(
        witness=synthetic_witness,
        min_threshold=1_000_000,
        max_bound=10_000_000,
        trusted_checkpoint=trusted_cp,
        source_trust_level=trust,
        policy=policy,
        challenge="chal-synthetic-threshold-002",
        now_ts=now_ts,
        expires_at=expires_at,
    )

    # Statement 3: Policy authorization statement
    r_policy = prove_policy_authorization(
        subject="agent.fictional.treasury",
        action="preview_disbursement",
        asset_id="FictionalMintUSDC11111111111111111111111111",
        requested_amount=750_000,
        audience="fictional.compliance.desk",
        purpose="Synthetic payroll reserve threshold preview",
        trusted_checkpoint=trusted_cp,
        source_trust_level=trust,
        policy=policy,
        challenge="chal-synthetic-policy-003",
        now_ts=now_ts,
        expires_at=expires_at,
    )

    vectors = {
        "schema_version": "crust/privacy-synthetic-vectors/v1",
        "fixture_policy": "SYNTHETIC_ONLY_FICTIONAL_WALLETS_AND_AMOUNTS",
        "das_fixture_source": "research/crust-das/fixtures/synthetic_lifecycle.json",
        "das_fixture_sha256": sha256_hex(das_fx_path.read_bytes()),
        "now_ts": now_ts,
        "expires_at": expires_at,
        "trusted_checkpoint": {
            "genesis_hash": trusted_cp.genesis_hash,
            "expected_cluster": trusted_cp.expected_cluster,
            "checkpoint_slot": trusted_cp.checkpoint_slot,
            "index_root": trusted_cp.index_root,
            "min_trust_level": trusted_cp.min_trust_level,
            "max_slot_lag": trusted_cp.max_slot_lag,
            "current_reference_slot": trusted_cp.current_reference_slot,
            "require_complete_coverage": trusted_cp.require_complete_coverage,
            "checkpoint_trust_level": trusted_cp.checkpoint_trust_level,
            "checkpoint_complete": trusted_cp.checkpoint_complete,
        },
        "trusted_policy": policy.canonical_dict(),
        "das_evidence_bundle": {
            "receipt": das_receipt,
            "asset": das_result,
        },
        "synthetic_commitment_check": {
            "note": "Public commitment only; synthetic witness values stay out of public receipts.",
            "asset_id": synthetic_witness.asset_id,
            "commitment": build_model_commitment(
                synthetic_witness.asset_id,
                synthetic_witness.account_id,
                synthetic_witness.amount,
                synthetic_witness.blinding_nonce,
            ),
        },
        "receipts": {
            "scoped_asset_membership": r_membership,
            "bounded_balance_threshold": r_threshold,
            "policy_authorization": r_policy,
        },
    }

    fdir = ROOT / "fixtures"
    vec_path = fdir / "synthetic_vectors.json"
    vec_bytes = (json.dumps(vectors, indent=2, sort_keys=True) + "\n").encode("utf-8")
    vec_path.write_bytes(vec_bytes)
    old_bytes = (fdir / "synthetic_vectors-das-v1.json").read_bytes()

    manifest = {
        "schema_version": "crust/privacy-fixture-manifest/v1",
        "policy": "Synthetic fictional vectors only. Zero real keys, zero Helius example keys/program IDs.",
        "files": {
            "synthetic_vectors.json": {
                "bytes": len(vec_bytes),
                "sha256": sha256_hex(vec_bytes),
            },
            # The first vectors, with a crustDAS v1 receipt. They are kept to show that v1 is now refused.
            "synthetic_vectors-das-v1.json": {
                "bytes": len(old_bytes),
                "sha256": sha256_hex(old_bytes),
            },
        },
    }
    (fdir / "FIXTURE-MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    m = generate()
    print(json.dumps(m, indent=2))
