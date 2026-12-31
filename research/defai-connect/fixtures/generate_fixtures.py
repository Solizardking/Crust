#!/usr/bin/env python3
"""Deterministic fixture generator for Crust DeFAI CONNECT (C0/C1).

Reuses the real pinned local Agave fixture from research/crust-das (#1370)
and constructs deterministic synthetic/fictional native stake, Percolator M30
reference price, and trusted manifest fixtures. Zero networking, zero keys.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile

FIX_DIR = Path(__file__).resolve().parent
ROOT = FIX_DIR.parent
RESEARCH_ROOT = ROOT.parent
DAS_ROOT = RESEARCH_ROOT / "crust-das"
PRIV_ROOT = RESEARCH_ROOT / "crust-privacy"

for p in (str(ROOT), str(DAS_ROOT), str(PRIV_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from crust_das.index_store import DasIndexStore
from crust_das.rpc_server import DasRpcHandler
from crust_das.schema import AccountChangeEvent
from crust_das.sdk_client import CrustDasClient
from crust_das.verifier import TrustedCheckpointPolicy
from crust_privacy.statements import TrustedPolicySpec, prove_scoped_asset_membership

from defai_connect.adapters import NATIVE_STAKE_PROGRAM_ID, SYSTEM_PROGRAM_ID, UPSTREAM_PINS
from defai_connect.schema import SCHEMA_VERSION, U64_MAX, sha256_hex, sha256_json

SYNTHETIC_OWNER = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"
SYNTHETIC_STAKE_ACCT = "4vJ9JU1bJJE96FWSJKvHsmmFADCg4gpZQff4P3bkLKi"
SYNTHETIC_WITHDRAWER = "8qbHbw2BbbTHBW1sbeqakYXVKRQM8Ne7pLK7m6CVfeR"
RUNTIME_TS = 1798727700  # Fixed deterministic timestamp (2026-12-31T14:35:00Z)


def main() -> None:
    agave_src = DAS_ROOT / "fixtures" / "local_agave_fixture.json"
    agave_fx = json.loads(agave_src.read_text(encoding="utf-8"))
    genesis = agave_fx["source"]["genesis_hash"]
    cluster = agave_fx["source"].get("cluster", "localnet")
    trust = agave_fx["trust_level"]
    sample_mint = agave_fx["accounts"].get("legacy_mint") or agave_fx["accounts"].get("mint_legacy")

    # Replay the real pinned Agave fixture to get exact checkpoint_slot and index_root
    with tempfile.TemporaryDirectory(prefix="defai-connect-gen-") as tmp:
        store = DasIndexStore(
            Path(tmp) / "index.sqlite",
            Path(tmp) / "events.jsonl",
            genesis_hash=genesis,
            cluster=cluster,
            trust_level=trust,
            complete_domain=True,
        )
        try:
            for ev in agave_fx["events"]:
                store.ingest_event(AccountChangeEvent.from_dict(ev))
            cp = store.seal_checkpoint()
            handler = DasRpcHandler(store)
            client = CrustDasClient(handler=handler)
            das_policy = TrustedCheckpointPolicy(
                genesis_hash=genesis,
                expected_cluster=cluster,
                checkpoint_slot=cp.slot,
                index_root=cp.index_root,
                min_trust_level=trust,
                max_slot_lag=1000,
                current_reference_slot=cp.slot + 10,
                require_complete_coverage=True,
                checkpoint_trust_level=trust,
                checkpoint_complete=True,
            )
            das_resp = client.query_verified("getAsset", {"id": sample_mint}, das_policy)
            assert das_resp.verified, f"Agave fixture verification failed: {das_resp.verification_reason}"
            das_receipt = das_resp.receipt
            das_asset = das_resp.data
        finally:
            store.close()

    # Build synthetic native SOL + Stake account snapshots for all 4 lifecycle actions
    native_delegate = {
        "schema_version": "crust/native-stake-snapshot/v1",
        "cluster": cluster,
        "genesis_hash": genesis,
        "slot": cp.slot,
        "current_epoch": 120,
        "complete_holdings": True,
        "owner_wallet": SYNTHETIC_OWNER,
        "native_sol_lamports": 5_000_000_000,
        "stake_account": {
            "pubkey": SYNTHETIC_STAKE_ACCT,
            "program_id": NATIVE_STAKE_PROGRAM_ID,
            "state_tag": "initialized",
            "staker_authority": SYNTHETIC_OWNER,
            "withdrawer_authority": SYNTHETIC_WITHDRAWER,
            "lockup": {"unix_timestamp": 0, "epoch": 0, "custodian": SYSTEM_PROGRAM_ID},
        },
        "positions": [
            {"position_id": "pos-inactive-1", "bucket": "inactive", "amount": 2_000_000_000},
        ],
        "accounting_ledger": {
            "principal_deposited": 2_000_000_000,
            "total_rewards_credited": 0,
            "inactive_units": 2_000_000_000,
            "warmup_units": 0,
            "active_units": 0,
            "cooling_units": 0,
            "withdrawn_units": 0,
            "slashed_units": 0,
            "next_epoch": 120,
        },
    }

    native_deactivate = {
        "schema_version": "crust/native-stake-snapshot/v1",
        "cluster": cluster,
        "genesis_hash": genesis,
        "slot": cp.slot,
        "current_epoch": 125,
        "complete_holdings": True,
        "owner_wallet": SYNTHETIC_OWNER,
        "native_sol_lamports": 5_000_000_000,
        "stake_account": {
            "pubkey": SYNTHETIC_STAKE_ACCT,
            "program_id": NATIVE_STAKE_PROGRAM_ID,
            "state_tag": "stake",
            "activation_epoch": 121,
            "deactivation_epoch": U64_MAX,
            "staker_authority": SYNTHETIC_OWNER,
            "withdrawer_authority": SYNTHETIC_WITHDRAWER,
            "lockup": {"unix_timestamp": 0, "epoch": 0, "custodian": SYSTEM_PROGRAM_ID},
        },
        "positions": [
            {"position_id": "pos-active-1", "bucket": "active", "amount": 2_050_000_000},
        ],
        "accounting_ledger": {
            "principal_deposited": 2_000_000_000,
            "total_rewards_credited": 50_000_000,
            "inactive_units": 0,
            "warmup_units": 0,
            "active_units": 2_050_000_000,
            "cooling_units": 0,
            "withdrawn_units": 0,
            "slashed_units": 0,
            "next_epoch": 125,
        },
    }

    native_withdraw = {
        "schema_version": "crust/native-stake-snapshot/v1",
        "cluster": cluster,
        "genesis_hash": genesis,
        "slot": cp.slot,
        "current_epoch": 130,
        "complete_holdings": True,
        "owner_wallet": SYNTHETIC_OWNER,
        "native_sol_lamports": 5_000_000_000,
        "stake_account": {
            "pubkey": SYNTHETIC_STAKE_ACCT,
            "program_id": NATIVE_STAKE_PROGRAM_ID,
            "state_tag": "stake",
            "activation_epoch": 121,
            "deactivation_epoch": 126,
            "staker_authority": SYNTHETIC_OWNER,
            "withdrawer_authority": SYNTHETIC_WITHDRAWER,
            "lockup": {"unix_timestamp": 0, "epoch": 0, "custodian": SYSTEM_PROGRAM_ID},
        },
        "positions": [
            {"position_id": "pos-deact-1", "bucket": "inactive", "amount": 2_050_000_000},
        ],
        "accounting_ledger": {
            "principal_deposited": 2_000_000_000,
            "total_rewards_credited": 50_000_000,
            "inactive_units": 2_050_000_000,
            "warmup_units": 0,
            "active_units": 0,
            "cooling_units": 0,
            "withdrawn_units": 0,
            "slashed_units": 0,
            "next_epoch": 130,
        },
    }

    price_fresh = {
        "schema_version": "crust/percolator-m30-price/v1",
        "cluster": cluster,
        "genesis_hash": genesis,
        "pair": "SOL/USD",
        "quality_label": "REFERENCE_ONLY",
        "sources": [
            {
                "source_id": "pyth_devnet_reference",
                "published_ts": RUNTIME_TS - 5,
                "price_micro_usd": 145_000_000,
                "confidence_bps": 12,
            },
            {
                "source_id": "chainlink_devnet_reference",
                "published_ts": RUNTIME_TS - 8,
                "price_micro_usd": 145_400_000,
                "confidence_bps": 15,
            },
        ],
    }

    # Build a real PR #1371 crust-privacy scoped_asset_membership receipt bound to the Agave DAS receipt
    priv_policy_dict = {
        "policy_id": "defai-connect-c1-policy",
        "policy_version": "1.0.0",
        "allowed_subjects": [SYNTHETIC_OWNER],
        "allowed_actions": ["stake", "delegate", "deactivate", "withdraw"],
        "allowed_assets": [sample_mint],
        "budget_limit": 5_000_000_000,
        "max_ttl_seconds": 3600,
        "require_owner_approval": True,
    }
    priv_policy = TrustedPolicySpec(
        policy_id=priv_policy_dict["policy_id"],
        policy_version=priv_policy_dict["policy_version"],
        allowed_subjects=frozenset(priv_policy_dict["allowed_subjects"]),
        allowed_actions=frozenset(priv_policy_dict["allowed_actions"]),
        allowed_assets=frozenset(priv_policy_dict["allowed_assets"]),
        budget_limit=priv_policy_dict["budget_limit"],
        max_ttl_seconds=priv_policy_dict["max_ttl_seconds"],
        require_owner_approval=priv_policy_dict["require_owner_approval"],
    )
    priv_receipt = prove_scoped_asset_membership(
        asset_id=sample_mint,
        das_receipt=das_receipt,
        das_result=das_asset,
        trusted_checkpoint=das_policy,
        policy=priv_policy,
        challenge="connect-c1-deterministic-challenge-001",
        now_ts=RUNTIME_TS - 10,
        expires_at=RUNTIME_TS + 600,
    )
    privacy_bundle = {
        "trusted_policy": priv_policy_dict,
        "receipt": priv_receipt,
    }

    agave_sha = sha256_hex(agave_src.read_bytes())
    policy_digest = sha256_json(priv_policy_dict)

    trusted_manifest = {
        "manifest_id": "crust-defai-connect-c1-local-manifest-v1",
        "expected_cluster": cluster,
        "genesis_hash": genesis,
        "checkpoint_slot": cp.slot,
        "das_index_root": cp.index_root,
        "das_min_trust_level": trust,
        "policy_id": priv_policy_dict["policy_id"],
        "policy_version": priv_policy_dict["policy_version"],
        "policy_digest": policy_digest,
        "allowed_programs": [NATIVE_STAKE_PROGRAM_ID],
        "allowed_mints": [sample_mint],
        "allowed_owners": [SYNTHETIC_OWNER],
        "trusted_artifact_sha256": {
            "crust_das_agave_fixture": agave_sha,
        },
        "allowed_oracle_sources": ["pyth_devnet_reference", "chainlink_devnet_reference"],
        "runtime_slot": cp.slot + 10,
        "runtime_ts": RUNTIME_TS,
        "max_slot_drift": 1000,
        "max_price_age_secs": 30,
        "max_price_confidence_bps": 100,
        "max_price_spread_bps": 150,
        "max_proof_bytes": 65_536,
        "require_complete_coverage": True,
    }

    sample_request = {
        "schema_version": SCHEMA_VERSION,
        "invocation_id": "connect-c1-delegate-001",
        "action": "delegate",
        "asset_id": sample_mint,
        "actor_authority": SYNTHETIC_OWNER,
        "amount_lamports": 1_000_000_000,
        "fee_lamports": 5_000,
        "policy_digest": policy_digest,
        "artifact_hashes": {
            "crust_das_agave_fixture": agave_sha,
        },
        "fictional_reward_pool": 100_000_000,
        "fictional_total_weight": 10_000_000_000,
    }

    files_to_write = {
        "trusted_manifest.json": trusted_manifest,
        "sample_request_delegate.json": sample_request,
        "native_stake_delegate.json": native_delegate,
        "native_stake_deactivate.json": native_deactivate,
        "native_stake_withdraw.json": native_withdraw,
        "percolator_m30_fresh.json": price_fresh,
        "privacy_membership_bundle.json": privacy_bundle,
    }

    manifest_entries: dict[str, dict] = {}
    for fname, obj in sorted(files_to_write.items()):
        p = FIX_DIR / fname
        raw = (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8")
        p.write_bytes(raw)
        manifest_entries[fname] = {
            "bytes": len(raw),
            "sha256": sha256_hex(raw),
        }

    fx_manifest = {
        "schema_version": "crust/defai-connect-fixtures/v1",
        "upstream_pins": UPSTREAM_PINS,
        "referenced_agave_fixture": {
            "relative_path": "../crust-das/fixtures/local_agave_fixture.json",
            "sha256": agave_sha,
            "checkpoint_slot": cp.slot,
            "index_root": cp.index_root,
        },
        "files": manifest_entries,
    }
    (FIX_DIR / "FIXTURE-MANIFEST.json").write_text(
        json.dumps(fx_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"Generated {len(files_to_write)} fixtures + FIXTURE-MANIFEST.json (slot={cp.slot}, root={cp.index_root[:16]}...)")


if __name__ == "__main__":
    main()
