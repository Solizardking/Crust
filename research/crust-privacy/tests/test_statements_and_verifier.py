"""R1 + R2 positive & differential tests for typed statements and standalone verifier."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
DAS_ROOT = ROOT.parent / "crust-das"
for p in (str(ROOT), str(DAS_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from crust_das.verifier import TrustedCheckpointPolicy

from crust_privacy.schema import MANDATORY_LIMITATIONS, PROOF_SYSTEM_ID, U64_MAX
from crust_privacy.state import InMemoryPrivacyState
from crust_privacy.statements import (
    PrivateBalanceWitness,
    TrustedPolicySpec,
    prove_bounded_balance_threshold,
    prove_policy_authorization,
)
from crust_privacy.verifier import verify_privacy_receipt


def load_vectors():
    fx = json.loads((ROOT / "fixtures" / "synthetic_vectors.json").read_text(encoding="utf-8"))
    cp_d = fx["trusted_checkpoint"]
    cp = TrustedCheckpointPolicy(**cp_d)
    pol_d = fx["trusted_policy"]
    pol = TrustedPolicySpec(
        policy_id=pol_d["policy_id"],
        policy_version=pol_d["policy_version"],
        allowed_subjects=frozenset(pol_d["allowed_subjects"]),
        allowed_actions=frozenset(pol_d["allowed_actions"]),
        allowed_assets=frozenset(pol_d["allowed_assets"]),
        budget_limit=pol_d["budget_limit"],
        max_ttl_seconds=pol_d["max_ttl_seconds"],
        require_owner_approval=pol_d["require_owner_approval"],
    )
    return fx, cp, pol


class TestStatementsAndVerifier(unittest.TestCase):
    def test_all_three_synthetic_receipts_verify_offline(self):
        fx, cp, pol = load_vectors()
        now_ts = fx["now_ts"]

        # 1. Scoped asset membership (reusing real crustDAS evidence)
        das_bundle = (fx["das_evidence_bundle"]["receipt"], fx["das_evidence_bundle"]["asset"])
        vr1 = verify_privacy_receipt(
            fx["receipts"]["scoped_asset_membership"],
            trusted_checkpoint=cp,
            trusted_policy=pol,
            now_ts=now_ts,
            expected_challenge="chal-synthetic-membership-001",
            das_evidence_bundle=das_bundle,
        )
        self.assertTrue(vr1.ok, vr1.reason)
        self.assertTrue(vr1.admitted)
        self.assertEqual(vr1.statement_type, "scoped_asset_membership")

        # 2. Bounded balance threshold
        r2 = fx["receipts"]["bounded_balance_threshold"]
        vr2 = verify_privacy_receipt(
            r2,
            trusted_checkpoint=cp,
            trusted_policy=pol,
            now_ts=now_ts,
            expected_challenge="chal-synthetic-threshold-002",
        )
        self.assertTrue(vr2.ok, vr2.reason)
        self.assertTrue(vr2.admitted)
        # Minimum disclosure check: exact witness amount & blinding nonce must NOT appear in receipt
        raw_r2 = json.dumps(r2)
        self.assertNotIn("2500000", raw_r2)
        self.assertNotIn("fictional-test-blinding-nonce", raw_r2)
        self.assertNotIn("FictionalAccountAlpha", raw_r2)

        # 3. Policy authorization
        vr3 = verify_privacy_receipt(
            fx["receipts"]["policy_authorization"],
            trusted_checkpoint=cp,
            trusted_policy=pol,
            now_ts=now_ts,
            expected_challenge="chal-synthetic-policy-003",
            expected_subject="agent.fictional.treasury",
            expected_action="preview_disbursement",
        )
        self.assertTrue(vr3.ok, vr3.reason)
        self.assertTrue(vr3.admitted)

    def test_receipt_binds_mandatory_limitations_and_non_zk_proof_system(self):
        fx, _, _ = load_vectors()
        for name, rec in fx["receipts"].items():
            self.assertEqual(rec["proof_system"], PROOF_SYSTEM_ID, name)
            for lim in MANDATORY_LIMITATIONS:
                self.assertIn(lim, rec["limitations"], f"{name} missing limitation")

    def test_differential_edge_cases_match_lean_model_invariants(self):
        """Independently check Python state engine against Lean Model.lean invariants on edge cases."""
        state = InMemoryPrivacyState(fictional_totals={"vaultA": 1000})
        # Exact boundary admission
        o1 = state.admit_or_refuse(
            policy_id="polA",
            subject="subj1",
            challenge="c1",
            amount=400,
            budget_limit=500,
            authorized=True,
            checkpoint_valid=True,
            not_expired=True,
            fictional_account="vaultA",
        )
        self.assertTrue(o1.admitted)
        self.assertEqual(o1.available_after + o1.reserved_after, 1000)

        # Refusal preserves state byte-for-byte (budget exceeded by 1)
        snap_before = state.snapshot()
        o2 = state.admit_or_refuse(
            policy_id="polA",
            subject="subj1",
            challenge="c2",
            amount=101,
            budget_limit=500,
            authorized=True,
            checkpoint_valid=True,
            not_expired=True,
            fictional_account="vaultA",
        )
        self.assertFalse(o2.admitted)
        self.assertEqual(o2.code, "ERR_BUDGET")
        self.assertEqual(state.snapshot(), snap_before)

        # Policy isolation: admitting under polB does not touch polA
        o3 = state.admit_or_refuse(
            policy_id="polB",
            subject="subj1",
            challenge="c1",  # same challenge allowed under distinct policy!
            amount=200,
            budget_limit=500,
            authorized=True,
            checkpoint_valid=True,
            not_expired=True,
            fictional_account="vaultA",
        )
        self.assertTrue(o3.admitted)
        self.assertEqual(state.get_spent("polA", "subj1"), 400)
        self.assertEqual(state.get_spent("polB", "subj1"), 200)
        self.assertEqual(o3.available_after + o3.reserved_after, 1000)

        # Zero amount boundary & u64 overflow refusal
        o4 = state.admit_or_refuse(
            policy_id="polA",
            subject="subj1",
            challenge="c-overflow",
            amount=U64_MAX,
            budget_limit=U64_MAX,
            authorized=True,
            checkpoint_valid=True,
            not_expired=True,
        )
        self.assertFalse(o4.admitted)
        self.assertEqual(o4.code, "ERR_BUDGET")

    def test_minimum_disclosure_non_interference(self):
        """Two distinct private witnesses satisfying the same threshold yield receipts that leak neither amount."""
        fx, cp, pol = load_vectors()
        w1 = PrivateBalanceWitness("FictionalAccountA11111111111111111111111111", "FictionalMintUSDC11111111111111111111111111", 1_500_000, "fictional-nonce-alpha-0001")
        w2 = PrivateBalanceWitness("FictionalAccountB11111111111111111111111111", "FictionalMintUSDC11111111111111111111111111", 8_999_999, "fictional-nonce-beta-0002")
        r1 = prove_bounded_balance_threshold(
            witness=w1, min_threshold=1_000_000, max_bound=10_000_000,
            trusted_checkpoint=cp, source_trust_level="fixture_replay", policy=pol,
            challenge="chal-ni-1", now_ts=fx["now_ts"], expires_at=fx["expires_at"],
        )
        r2 = prove_bounded_balance_threshold(
            witness=w2, min_threshold=1_000_000, max_bound=10_000_000,
            trusted_checkpoint=cp, source_trust_level="fixture_replay", policy=pol,
            challenge="chal-ni-2", now_ts=fx["now_ts"], expires_at=fx["expires_at"],
        )
        self.assertEqual(set(r1["public_inputs"].keys()), set(r2["public_inputs"].keys()))
        self.assertNotIn("1500000", json.dumps(r1))
        self.assertNotIn("8999999", json.dumps(r2))


if __name__ == "__main__":
    unittest.main()
