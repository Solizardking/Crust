"""R2 defensive negative-control test suite.

Covers every negative control required by the brief:
- invalid / missing / stale / wrong-chain roots
- tampered claims, statements, challenge, policy, expiry, verifier digest
- cross-account / cross-agent substitution
- repeated / cross-context replay requests
- malformed proof bytes and unexpected fields
- integer bounds, quota exhaustion, interruption and restart (SQLite WAL)
- denied disclosures & log/caching leakage
- unsupported confidential Token-2022 balances
- public verifier cannot inspect secret material & fail-closed on uncertainty
"""
from __future__ import annotations

import copy
import dataclasses
import io
import json
import logging
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DAS_ROOT = ROOT.parent / "crust-das"
for p in (str(ROOT), str(DAS_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from crust_das.index_store import DasIndexStore
from crust_das.rpc_server import DasRpcHandler
from crust_das.schema import AccountChangeEvent
from crust_das.verifier import TrustedCheckpointPolicy, verify_receipt as verify_das_receipt

from crust_privacy.schema import U64_MAX
from crust_privacy import statements
from crust_privacy.state import DurablePrivacyJournal, InMemoryPrivacyState
from crust_privacy.statements import (
    PrivateBalanceWitness,
    TrustedPolicySpec,
    prove_bounded_balance_threshold,
    prove_policy_authorization,
    prove_scoped_asset_membership,
)
from crust_privacy.verifier import verify_privacy_receipt
from test_statements_and_verifier import load_vectors


class TestNegativeControls(unittest.TestCase):
    def test_invalid_missing_stale_and_wrong_chain_roots_refused(self):
        fx, cp, pol = load_vectors()
        rec = copy.deepcopy(fx["receipts"]["policy_authorization"])
        now_ts = fx["now_ts"]

        # Wrong index_root
        bad_root_cp = TrustedCheckpointPolicy(
            genesis_hash=cp.genesis_hash, expected_cluster=cp.expected_cluster,
            checkpoint_slot=cp.checkpoint_slot, index_root="0" * 64,
            min_trust_level=cp.min_trust_level,
        )
        self.assertEqual(verify_privacy_receipt(rec, trusted_checkpoint=bad_root_cp, trusted_policy=pol, now_ts=now_ts).code, "ERR_INDEX_ROOT")

        # Wrong-chain genesis_hash
        wrong_chain_cp = TrustedCheckpointPolicy(
            genesis_hash="5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d",
            expected_cluster=cp.expected_cluster,
            checkpoint_slot=cp.checkpoint_slot, index_root=cp.index_root,
            min_trust_level=cp.min_trust_level,
        )
        self.assertEqual(verify_privacy_receipt(rec, trusted_checkpoint=wrong_chain_cp, trusted_policy=pol, now_ts=now_ts).code, "ERR_WRONG_CHAIN")

        # Stale checkpoint (exceeds max_slot_lag)
        stale_cp = TrustedCheckpointPolicy(
            genesis_hash=cp.genesis_hash, expected_cluster=cp.expected_cluster,
            checkpoint_slot=cp.checkpoint_slot, index_root=cp.index_root,
            min_trust_level=cp.min_trust_level,
            max_slot_lag=10, current_reference_slot=cp.checkpoint_slot + 50,
        )
        self.assertEqual(verify_privacy_receipt(rec, trusted_checkpoint=stale_cp, trusted_policy=pol, now_ts=now_ts).code, "ERR_CHECKPOINT_STALE")

        # Missing checkpoint field
        no_cp = copy.deepcopy(rec)
        del no_cp["checkpoint"]
        self.assertFalse(verify_privacy_receipt(no_cp, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts).ok)

    def test_tampered_claims_statements_challenge_policy_expiry_and_verifier_digest(self):
        fx, cp, pol = load_vectors()
        base = fx["receipts"]["policy_authorization"]
        now_ts = fx["now_ts"]

        # Tampered claim (amount)
        t_amt = copy.deepcopy(base)
        t_amt["public_inputs"]["requested_amount"] = 1
        self.assertEqual(verify_privacy_receipt(t_amt, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts).code, "ERR_PROOF_TAMPERED")

        # Tampered statement_type
        t_st = copy.deepcopy(base)
        t_st["statement_type"] = "bounded_balance_threshold"
        self.assertFalse(verify_privacy_receipt(t_st, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts).ok)

        # Tampered challenge / wrong expected_challenge
        self.assertEqual(
            verify_privacy_receipt(base, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts, expected_challenge="chal-other").code,
            "ERR_CHALLENGE_MISMATCH",
        )

        # Tampered policy (independently supplied policy has different budget)
        other_pol = TrustedPolicySpec(
            policy_id=pol.policy_id, policy_version=pol.policy_version,
            allowed_subjects=pol.allowed_subjects, allowed_actions=pol.allowed_actions,
            allowed_assets=pol.allowed_assets, budget_limit=pol.budget_limit - 1,
        )
        self.assertEqual(verify_privacy_receipt(base, trusted_checkpoint=cp, trusted_policy=other_pol, now_ts=now_ts).code, "ERR_POLICY_DIGEST")

        # Expired under trusted runtime clock
        self.assertEqual(verify_privacy_receipt(base, trusted_checkpoint=cp, trusted_policy=pol, now_ts=fx["expires_at"] + 1).code, "ERR_EXPIRED")

        # Tampered verifier_digest
        t_vd = copy.deepcopy(base)
        t_vd["verifier_digest"] = "a" * 64
        self.assertEqual(verify_privacy_receipt(t_vd, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts).code, "ERR_VERIFIER_DIGEST")

    def test_cross_account_and_cross_agent_substitution_refused(self):
        fx, cp, pol = load_vectors()
        base = fx["receipts"]["policy_authorization"]
        now_ts = fx["now_ts"]

        vr_subj = verify_privacy_receipt(
            base, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts,
            expected_subject="agent.fictional.auditor",
        )
        self.assertEqual(vr_subj.code, "ERR_SUBJECT_SUBSTITUTION")

        vr_act = verify_privacy_receipt(
            base, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts,
            expected_action="verify_membership",
        )
        self.assertEqual(vr_act.code, "ERR_ACTION_SUBSTITUTION")

    def test_malformed_proof_bytes_and_unexpected_fields_refused(self):
        fx, cp, pol = load_vectors()
        base = fx["receipts"]["bounded_balance_threshold"]
        now_ts = fx["now_ts"]

        # Malformed proof bytes (non-hex / wrong length)
        bad_proof = copy.deepcopy(base)
        bad_proof["proof_bytes_hex"] = "zz-not-hex!"
        self.assertEqual(verify_privacy_receipt(bad_proof, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts).code, "ERR_MALFORMED_PROOF")

        short_proof = copy.deepcopy(base)
        short_proof["proof_bytes_hex"] = "abcd"
        self.assertEqual(verify_privacy_receipt(short_proof, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts).code, "ERR_MALFORMED_PROOF")

        # Unexpected top-level field
        extra_top = copy.deepcopy(base)
        extra_top["unexpected_backdoor"] = True
        self.assertEqual(verify_privacy_receipt(extra_top, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts).code, "ERR_SCHEMA_OR_SECRET")

        # Unexpected nested field in public_inputs
        extra_pi = copy.deepcopy(base)
        extra_pi["public_inputs"]["extra_leak"] = 123
        self.assertEqual(verify_privacy_receipt(extra_pi, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts).code, "ERR_PUBLIC_INPUTS")

    def test_public_verifier_cannot_inspect_secret_material(self):
        fx, cp, pol = load_vectors()
        now_ts = fx["now_ts"]
        for secret_key in ("private_key", "viewing_key", "blinding_nonce", "seed_phrase", "private_witness"):
            tainted = copy.deepcopy(fx["receipts"]["bounded_balance_threshold"])
            tainted["public_inputs"][secret_key] = "SHOULD_NEVER_BE_ACCEPTED"
            vr = verify_privacy_receipt(tainted, trusted_checkpoint=cp, trusted_policy=pol, now_ts=now_ts)
            self.assertFalse(vr.ok)
            self.assertEqual(vr.code, "ERR_SCHEMA_OR_SECRET")

    def test_replay_quota_exhaustion_integer_bounds_and_wal_interruption_restart(self):
        with tempfile.TemporaryDirectory(prefix="crust-privacy-wal-") as tmp:
            db = Path(tmp) / "journal.sqlite"
            j = DurablePrivacyJournal(db)
            try:
                # 1. Admit first request
                o1 = j.commit_admission(
                    policy_id="pol1", subject="agentA", challenge="chal-1",
                    amount=300, budget_limit=500, receipt_digest="a" * 64, now_ts=100,
                )
                self.assertTrue(o1.admitted)
                self.assertEqual(o1.spent_after, 300)

                # 2. Repeated request (replay) refused
                o_rep = j.commit_admission(
                    policy_id="pol1", subject="agentA", challenge="chal-1",
                    amount=100, budget_limit=500, receipt_digest="b" * 64, now_ts=101,
                )
                self.assertFalse(o_rep.admitted)
                self.assertEqual(o_rep.code, "ERR_REPLAY")
                self.assertEqual(j.get_spent("pol1", "agentA"), 300)

                # 3. Quota exhaustion refused
                o_quota = j.commit_admission(
                    policy_id="pol1", subject="agentA", challenge="chal-2",
                    amount=201, budget_limit=500, receipt_digest="c" * 64, now_ts=102,
                )
                self.assertFalse(o_quota.admitted)
                self.assertEqual(o_quota.code, "ERR_BUDGET")
                self.assertEqual(j.get_spent("pol1", "agentA"), 300)

                # 4. Integer bounds (-1 and U64_MAX+1) refused
                for bad_amt in (-1, U64_MAX + 1):
                    o_b = j.commit_admission(
                        policy_id="pol1", subject="agentA", challenge=f"chal-bad-{bad_amt}",
                        amount=bad_amt, budget_limit=500, receipt_digest="d" * 64, now_ts=103,
                    )
                    self.assertFalse(o_b.admitted)
                    self.assertEqual(o_b.code, "ERR_BOUNDS")

                # 5. Simulated crash / interruption before SQLite commit leaves state untouched
                with self.assertRaises(RuntimeError):
                    j.commit_admission(
                        policy_id="pol1", subject="agentA", challenge="chal-crash",
                        amount=150, budget_limit=500, receipt_digest="e" * 64, now_ts=104,
                        simulate_crash_before_commit=True,
                    )
            finally:
                j.close()

            # 6. Restart from disk: chal-1 is STILL consumed, chal-crash was rolled back cleanly
            j2 = DurablePrivacyJournal(db)
            try:
                self.assertEqual(j2.get_spent("pol1", "agentA"), 300)
                self.assertTrue(j2.is_challenge_consumed("pol1", "agentA", "chal-1"))
                self.assertFalse(j2.is_challenge_consumed("pol1", "agentA", "chal-crash"))
            finally:
                j2.close()

    def test_unsupported_confidential_token2022_balance_fails_closed(self):
        fx, cp, pol = load_vectors()
        das_rec = copy.deepcopy(fx["das_evidence_bundle"]["receipt"])
        das_asset = copy.deepcopy(fx["das_evidence_bundle"]["asset"])
        das_asset["token_info"] = {"balance": None, "confidential_balance_unsupported": True}

        rec = prove_scoped_asset_membership(
            asset_id=das_asset["id"],
            das_receipt=das_rec,
            das_result=das_asset,
            trusted_checkpoint=cp,
            policy=pol,
            challenge="chal-conf-failclosed",
            now_ts=fx["now_ts"],
            expires_at=fx["expires_at"],
        )
        self.assertFalse(rec["result"]["admitted"])
        self.assertIn(rec["result"]["code"], ("ERR_CONFIDENTIAL_UNSUPPORTED", "ERR_DAS_EVIDENCE"))

    def test_denied_disclosure_and_no_log_leakage(self):
        fx, cp, pol = load_vectors()
        buf = io.StringIO()
        handler = logging.StreamHandler(buf)
        logger = logging.getLogger("crust_privacy")
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        try:
            secret_nonce = "super-secret-synthetic-blinding-nonce-9999"
            w = PrivateBalanceWitness(
                account_id="FictionalSecretAcct111111111111111111111111",
                asset_id="FictionalMintUSDC11111111111111111111111111",
                amount=500,  # below min_threshold -> denied disclosure!
                blinding_nonce=secret_nonce,
            )
            rec = prove_bounded_balance_threshold(
                witness=w,
                min_threshold=1000,
                max_bound=5000,
                trusted_checkpoint=cp,
                source_trust_level="fixture_replay",
                policy=pol,
                challenge="chal-denied-threshold",
                now_ts=fx["now_ts"],
                expires_at=fx["expires_at"],
            )
            self.assertFalse(rec["result"]["admitted"])
            self.assertEqual(rec["result"]["code"], "ERR_THRESHOLD_NOT_MET")
            serialized = json.dumps(rec) + buf.getvalue()
            self.assertNotIn(secret_nonce, serialized)
            self.assertNotIn("FictionalSecretAcct", serialized)
        finally:
            logger.removeHandler(handler)

    def test_fail_closed_when_das_evidence_missing_for_membership(self):
        fx, cp, pol = load_vectors()
        vr = verify_privacy_receipt(
            fx["receipts"]["scoped_asset_membership"],
            trusted_checkpoint=cp,
            trusted_policy=pol,
            now_ts=fx["now_ts"],
            das_evidence_bundle=None,
        )
        self.assertFalse(vr.ok)
        self.assertEqual(vr.code, "ERR_MISSING_DAS_EVIDENCE")

    def test_a_crust_das_v1_receipt_is_refused(self):
        _fx, cp, pol = load_vectors()
        old = json.loads((ROOT / "fixtures" / "synthetic_vectors-das-v1.json").read_text(encoding="utf-8"))
        vr = verify_privacy_receipt(
            old["receipts"]["scoped_asset_membership"],
            trusted_checkpoint=cp,
            trusted_policy=pol,
            now_ts=old["now_ts"],
            das_evidence_bundle=(old["das_evidence_bundle"]["receipt"], old["das_evidence_bundle"]["asset"]),
        )
        self.assertFalse(vr.ok)

    def test_a_proof_of_absence_is_no_membership(self):
        fx, _cp, pol = load_vectors()
        das_fx = json.loads((DAS_ROOT / "fixtures" / "synthetic_lifecycle.json").read_text(encoding="utf-8"))
        missing = "FictionaLMintNowhere111111111111111111111111"
        with tempfile.TemporaryDirectory() as tmp:
            store = DasIndexStore(Path(tmp) / "i", Path(tmp) / "j", genesis_hash=das_fx["source"]["genesis_hash"],
                                  cluster="localnet", trust_level="fixture_replay", complete_domain=True)
            for event in das_fx["events"]:
                store.ingest_event(AccountChangeEvent.from_dict(event))
            sealed = store.seal_checkpoint()
            ask = {"method": "getAsset", "params": {"id": missing}}
            answer = DasRpcHandler(store).handle_single(
                {"jsonrpc": "2.0", "id": 1, "method": "getCrustAssetEvidence", "params": ask})["result"]
            store.close()
        cp = TrustedCheckpointPolicy.for_checkpoint(sealed, "localnet", require_complete_coverage=True)
        self.assertIsNone(answer["result"])
        self.assertTrue(verify_das_receipt(answer["receipt"], None, cp).ok)
        scoped = dataclasses.replace(pol, allowed_assets=frozenset({missing}))
        made = prove_scoped_asset_membership(
            asset_id=missing, das_receipt=answer["receipt"], das_result=None, trusted_checkpoint=cp,
            policy=scoped,
            challenge="chal-synthetic-absent-001", now_ts=fx["now_ts"], expires_at=fx["expires_at"])
        self.assertFalse(made["result"]["admitted"])
        # Nor does a receipt that claims it anyway, with every digest right.
        claimed = statements._finalize_receipt(
            statement_type="scoped_asset_membership", policy=scoped,
            checkpoint={k: v for k, v in made["checkpoint"].items()}, challenge=made["challenge"],
            public_inputs={**made["public_inputs"], "membership_verified": True}, admitted=True, code="OK_ADMITTED",
            reason="claimed", issued_at=fx["now_ts"], expires_at=fx["expires_at"])
        vr = verify_privacy_receipt(claimed, trusted_checkpoint=cp, trusted_policy=scoped, now_ts=fx["now_ts"],
                                    das_evidence_bundle=(answer["receipt"], None))
        self.assertEqual(vr.code, "ERR_ASSET_MISMATCH", vr.reason)


if __name__ == "__main__":
    unittest.main()
