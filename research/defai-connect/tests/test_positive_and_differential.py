"""Positive-path, determinism, CLI, and independent differential tests for CONNECT C0/C1."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from defai_connect.adapters import TrustedConnectManifest
from defai_connect.journal import ConnectJournal
from defai_connect.pipeline import build_unsigned_action_preview
from defai_connect.reference import (
    RefStakeLedger,
    ref_apply_action,
    ref_check_positions_sum,
    ref_classify_stake_state,
    ref_reward_share,
)
from defai_connect.schema import sha256_domain
from defai_connect.verifier import verify_connect_envelope

FIX = ROOT / "fixtures"
AGAVE_FX_PATH = ROOT.parent / "crust-das" / "fixtures" / "local_agave_fixture.json"


def load_manifest() -> TrustedConnectManifest:
    d = json.loads((FIX / "trusted_manifest.json").read_text(encoding="utf-8"))
    return TrustedConnectManifest(
        manifest_id=d["manifest_id"],
        expected_cluster=d["expected_cluster"],
        genesis_hash=d["genesis_hash"],
        checkpoint_slot=int(d["checkpoint_slot"]),
        das_index_root=d["das_index_root"],
        das_min_trust_level=d["das_min_trust_level"],
        policy_id=d["policy_id"],
        policy_version=d["policy_version"],
        policy_digest=d["policy_digest"],
        allowed_programs=frozenset(d["allowed_programs"]),
        allowed_mints=frozenset(d["allowed_mints"]),
        allowed_owners=frozenset(d["allowed_owners"]),
        trusted_artifact_sha256=dict(d["trusted_artifact_sha256"]),
        allowed_oracle_sources=frozenset(d["allowed_oracle_sources"]),
        runtime_slot=int(d["runtime_slot"]),
        runtime_ts=int(d["runtime_ts"]),
        max_slot_drift=int(d["max_slot_drift"]),
        max_price_age_secs=int(d["max_price_age_secs"]),
        max_price_confidence_bps=int(d["max_price_confidence_bps"]),
        max_price_spread_bps=int(d["max_price_spread_bps"]),
        max_proof_bytes=int(d["max_proof_bytes"]),
        require_complete_coverage=bool(d["require_complete_coverage"]),
    )


class TestPositiveAndDifferential(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load_manifest()
        cls.das_fx = json.loads(AGAVE_FX_PATH.read_text(encoding="utf-8"))
        cls.req_delegate = json.loads((FIX / "sample_request_delegate.json").read_text(encoding="utf-8"))
        cls.native_delegate = json.loads((FIX / "native_stake_delegate.json").read_text(encoding="utf-8"))
        cls.native_deactivate = json.loads((FIX / "native_stake_deactivate.json").read_text(encoding="utf-8"))
        cls.native_withdraw = json.loads((FIX / "native_stake_withdraw.json").read_text(encoding="utf-8"))
        cls.price_fresh = json.loads((FIX / "percolator_m30_fresh.json").read_text(encoding="utf-8"))
        cls.priv_bundle = json.loads((FIX / "privacy_membership_bundle.json").read_text(encoding="utf-8"))

    def test_01_deterministic_delegate_with_price_and_privacy(self) -> None:
        env1 = build_unsigned_action_preview(
            request=self.req_delegate,
            manifest=self.manifest,
            das_fixture=self.das_fx,
            native_fixture=self.native_delegate,
            price_fixture=self.price_fresh,
            privacy_bundle=self.priv_bundle,
        )
        env2 = build_unsigned_action_preview(
            request=self.req_delegate,
            manifest=self.manifest,
            das_fixture=self.das_fx,
            native_fixture=self.native_delegate,
            price_fixture=self.price_fresh,
            privacy_bundle=self.priv_bundle,
        )
        self.assertEqual(env1["envelope_digest"], env2["envelope_digest"])
        self.assertEqual(env1["preview_digest"], env2["preview_digest"])
        self.assertFalse(env1["unsigned_preview"]["signed"])
        self.assertFalse(env1["unsigned_preview"]["broadcast"])
        self.assertFalse(env1["unsigned_preview"]["transactionBuilt"])
        self.assertFalse(env1["checkpoint"]["index_root_is_consensus_root"])
        self.assertEqual(env1["evidence"]["price_evidence"]["quality_label"], "REFERENCE_ONLY")
        self.assertFalse(env1["evidence"]["privacy_disclosure"]["is_zero_knowledge"])
        vr = verify_connect_envelope(env1, self.manifest)
        self.assertTrue(vr.ok, vr.reason)

    def test_02_all_four_actions_match_independent_reference(self) -> None:
        cases = [
            ("stake", self.native_delegate, self.native_delegate["stake_account"]["staker_authority"], 500_000_000),
            ("delegate", self.native_delegate, self.native_delegate["stake_account"]["staker_authority"], 1_000_000_000),
            ("deactivate", self.native_deactivate, self.native_deactivate["stake_account"]["staker_authority"], 1_000_000_000),
            ("withdraw", self.native_withdraw, self.native_withdraw["stake_account"]["withdrawer_authority"], 1_000_000_000),
        ]
        for action, native_fx, actor, amt in cases:
            req = copy.deepcopy(self.req_delegate)
            req["invocation_id"] = f"diff-{action}-001"
            req["action"] = action
            req["actor_authority"] = actor
            req["amount_lamports"] = amt
            env = build_unsigned_action_preview(
                request=req,
                manifest=self.manifest,
                das_fixture=self.das_fx,
                native_fixture=native_fx,
            )
            vr = verify_connect_envelope(env, self.manifest)
            self.assertTrue(vr.ok, f"{action}: {vr.reason}")

            # Independent clean-room reference check
            sa = native_fx["stake_account"]
            ok_lc, ref_lc = ref_classify_stake_state(
                sa["state_tag"],
                sa.get("activation_epoch"),
                sa.get("deactivation_epoch"),
                native_fx["current_epoch"],
            )
            self.assertTrue(ok_lc)
            self.assertEqual(env["evidence"]["native_stake"]["lifecycle_state"], ref_lc)

            led = native_fx["accounting_ledger"]
            ref_led = RefStakeLedger(**led)
            self.assertTrue(ref_check_positions_sum(
                native_fx["positions"],
                led["inactive_units"] + led["warmup_units"] + led["active_units"] + led["cooling_units"],
            ))
            ok_act, _, ref_post = ref_apply_action(ref_led, action, amt, native_fx["current_epoch"])
            self.assertTrue(ok_act)
            assert ref_post is not None
            post = env["evidence"]["accounting"]["post_ledger"]
            self.assertEqual(post["inactive_units"], ref_post.inactive_units)
            self.assertEqual(post["warmup_units"], ref_post.warmup_units)
            self.assertEqual(post["active_units"], ref_post.active_units)
            self.assertEqual(post["cooling_units"], ref_post.cooling_units)
            self.assertEqual(post["withdrawn_units"], ref_post.withdrawn_units)
            self.assertEqual(post["next_epoch"], ref_post.next_epoch)

            ok_rw, ref_share, ref_dust = ref_reward_share(
                req["fictional_reward_pool"],
                post["active_units"],
                req["fictional_total_weight"],
            )
            self.assertTrue(ok_rw)
            self.assertEqual(env["evidence"]["accounting"]["fictional_reward_preview"]["reward_share_base_units"], ref_share)
            self.assertEqual(env["evidence"]["accounting"]["fictional_reward_preview"]["dust_remainder_num"], ref_dust)

    def test_03_one_time_human_approval_and_journal_persistence(self) -> None:
        with tempfile.TemporaryDirectory(prefix="connect-j-") as tmp:
            db = Path(tmp) / "journal.sqlite"
            j = ConnectJournal(db)
            # First dry preview to compute exact preview_digest for human review
            dry = build_unsigned_action_preview(
                request=self.req_delegate,
                manifest=self.manifest,
                das_fixture=self.das_fx,
                native_fixture=self.native_delegate,
            )
            # Compute preview_digest with previewAcknowledged=True
            acked_preview = copy.deepcopy(dry["unsigned_preview"])
            acked_preview["previewAcknowledged"] = True
            acked_digest = sha256_domain("crust/defai-connect/preview/v1", acked_preview)

            j.register_approval("appr-001", acked_digest, self.manifest.policy_digest, self.manifest.runtime_ts + 300)
            req = copy.deepcopy(self.req_delegate)
            req["invocation_id"] = "approved-inv-001"
            req["approval_id"] = "appr-001"
            env = build_unsigned_action_preview(
                request=req,
                manifest=self.manifest,
                das_fixture=self.das_fx,
                native_fixture=self.native_delegate,
                journal=j,
            )
            self.assertEqual(env["approval_state"]["status"], "CONSUMED_ONE_TIME_PREVIEW_ONLY")
            self.assertIsNotNone(env["journal_chain_hash"])

            # Reopen fresh journal instance to verify restart durability
            j2 = ConnectJournal(db)
            ok_chain, count = j2.verify_chain()
            self.assertTrue(ok_chain)
            self.assertEqual(count, 1)

    def test_04_offline_cli_plan_and_verify(self) -> None:
        with tempfile.TemporaryDirectory(prefix="connect-cli-") as tmp:
            out_env = Path(tmp) / "envelope.json"
            p1 = subprocess.run(
                [
                    sys.executable, "-m", "defai_connect.cli", "plan",
                    "--manifest", str(FIX / "trusted_manifest.json"),
                    "--request", str(FIX / "sample_request_delegate.json"),
                    "--das-fixture", str(AGAVE_FX_PATH),
                    "--native-fixture", str(FIX / "native_stake_delegate.json"),
                    "--price-fixture", str(FIX / "percolator_m30_fresh.json"),
                    "--privacy-bundle", str(FIX / "privacy_membership_bundle.json"),
                    "--out", str(out_env),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(p1.returncode, 0, p1.stdout + p1.stderr)
            p2 = subprocess.run(
                [
                    sys.executable, "-m", "defai_connect.cli", "verify",
                    "--manifest", str(FIX / "trusted_manifest.json"),
                    "--envelope", str(out_env),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)
            ver = json.loads(p2.stdout)
            self.assertTrue(ver["ok"])


if __name__ == "__main__":
    unittest.main()
