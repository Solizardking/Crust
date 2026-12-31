"""Comprehensive negative-control tests covering every C0/C1 acceptance criterion."""
from __future__ import annotations

import copy
from dataclasses import replace
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from defai_connect.adapters import TrustedConnectManifest
from defai_connect.journal import ConnectJournal
from defai_connect.pipeline import build_unsigned_action_preview
from defai_connect.schema import RefusalCode, RefusalError, U64_MAX, sha256_domain
from defai_connect.verifier import verify_connect_envelope
from test_positive_and_differential import AGAVE_FX_PATH, FIX, load_manifest


class TestNegativeControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load_manifest()
        cls.das_fx = json.loads(AGAVE_FX_PATH.read_text(encoding="utf-8"))
        cls.req = json.loads((FIX / "sample_request_delegate.json").read_text(encoding="utf-8"))
        cls.native_del = json.loads((FIX / "native_stake_delegate.json").read_text(encoding="utf-8"))
        cls.native_wd = json.loads((FIX / "native_stake_withdraw.json").read_text(encoding="utf-8"))
        cls.price_fresh = json.loads((FIX / "percolator_m30_fresh.json").read_text(encoding="utf-8"))
        cls.priv_bundle = json.loads((FIX / "privacy_membership_bundle.json").read_text(encoding="utf-8"))
        cls.valid_env = build_unsigned_action_preview(
            request=cls.req,
            manifest=cls.manifest,
            das_fixture=cls.das_fx,
            native_fixture=cls.native_del,
            price_fixture=cls.price_fresh,
            privacy_bundle=cls.priv_bundle,
        )

    def _expect_refusal(self, code: str, fn) -> None:
        with self.assertRaises(RefusalError) as ctx:
            fn()
        self.assertEqual(ctx.exception.code, code, f"expected {code}, got {ctx.exception}")

    def test_01_schema_substitution_request_and_envelope(self) -> None:
        bad_req = copy.deepcopy(self.req)
        bad_req["schema_version"] = "crust/other-schema/v9"
        self._expect_refusal(
            RefusalCode.SCHEMA_MISMATCH,
            lambda: build_unsigned_action_preview(
                request=bad_req, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del
            ),
        )
        bad_env = copy.deepcopy(self.valid_env)
        bad_env["schema_version"] = "crust/other/v1"
        vr = verify_connect_envelope(bad_env, self.manifest)
        self.assertFalse(vr.ok)
        self.assertEqual(vr.refusal_code, RefusalCode.SCHEMA_MISMATCH)

    def test_02_stale_checkpoint_and_stale_price(self) -> None:
        stale_manifest = replace(self.manifest, runtime_slot=self.manifest.checkpoint_slot + 5000)
        self._expect_refusal(
            RefusalCode.PROOF_OR_HASH_MISMATCH,
            lambda: build_unsigned_action_preview(
                request=self.req, manifest=stale_manifest, das_fixture=self.das_fx, native_fixture=self.native_del
            ),
        )
        stale_price = copy.deepcopy(self.price_fresh)
        stale_price["sources"][0]["published_ts"] = self.manifest.runtime_ts - 31
        self._expect_refusal(
            RefusalCode.STALE_OR_UNAVAILABLE_PRICE,
            lambda: build_unsigned_action_preview(
                request=self.req,
                manifest=self.manifest,
                das_fixture=self.das_fx,
                native_fixture=self.native_del,
                price_fixture=stale_price,
            ),
        )

    def test_03_incomplete_coverage_and_completeness_substitution(self) -> None:
        bad_das = copy.deepcopy(self.das_fx)
        bad_das["source"]["complete_domain"] = False
        self._expect_refusal(
            RefusalCode.INCOMPLETE_COVERAGE,
            lambda: build_unsigned_action_preview(
                request=self.req, manifest=self.manifest, das_fixture=bad_das, native_fixture=self.native_del
            ),
        )
        bad_native = copy.deepcopy(self.native_del)
        bad_native["complete_holdings"] = False
        self._expect_refusal(
            RefusalCode.INCOMPLETE_COVERAGE,
            lambda: build_unsigned_action_preview(
                request=self.req, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=bad_native
            ),
        )

    def test_04_tampered_envelope_and_membership_substitution(self) -> None:
        tampered = copy.deepcopy(self.valid_env)
        tampered["unsigned_preview"]["action"]["amountBaseUnits"] = 999
        vr = verify_connect_envelope(tampered, self.manifest)
        self.assertFalse(vr.ok)
        self.assertEqual(vr.refusal_code, RefusalCode.PROOF_OR_HASH_MISMATCH)

        # Membership substitution: swap asset id inside embedded DAS asset and re-sign outer digest
        sub = copy.deepcopy(self.valid_env)
        sub["evidence"]["das_asset"]["asset"]["id"] = "11111111111111111111111111111111"
        body = {k: v for k, v in sub.items() if k != "envelope_digest"}
        sub["envelope_digest"] = sha256_domain("crust/defai-connect/envelope/v1", body)
        vr2 = verify_connect_envelope(sub, self.manifest)
        self.assertFalse(vr2.ok)
        self.assertEqual(vr2.refusal_code, RefusalCode.PROOF_OR_HASH_MISMATCH)

    def test_05_mixed_genesis_and_cross_cluster(self) -> None:
        bad_native = copy.deepcopy(self.native_del)
        bad_native["cluster"] = "devnet"
        self._expect_refusal(
            RefusalCode.MIXED_GENESIS_OR_CLUSTER,
            lambda: build_unsigned_action_preview(
                request=self.req, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=bad_native
            ),
        )
        other_manifest = replace(self.manifest, expected_cluster="devnet")
        vr = verify_connect_envelope(self.valid_env, other_manifest)
        self.assertFalse(vr.ok)
        self.assertEqual(vr.refusal_code, RefusalCode.MIXED_GENESIS_OR_CLUSTER)

    def test_06_wrong_authority_and_lockup_active(self) -> None:
        # Staker trying to withdraw (requires withdrawer_authority)
        bad_wd = copy.deepcopy(self.req)
        bad_wd["action"] = "withdraw"
        bad_wd["actor_authority"] = self.native_wd["stake_account"]["staker_authority"]
        self._expect_refusal(
            RefusalCode.WRONG_AUTHORITY,
            lambda: build_unsigned_action_preview(
                request=bad_wd, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_wd
            ),
        )
        # Withdrawer with active lockup
        locked = copy.deepcopy(self.native_wd)
        locked["stake_account"]["lockup"]["unix_timestamp"] = self.manifest.runtime_ts + 3600
        wd_req = copy.deepcopy(self.req)
        wd_req["action"] = "withdraw"
        wd_req["actor_authority"] = self.native_wd["stake_account"]["withdrawer_authority"]
        self._expect_refusal(
            RefusalCode.LOCKUP_ACTIVE,
            lambda: build_unsigned_action_preview(
                request=wd_req, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=locked
            ),
        )

    def test_07_wrong_asset_and_untrusted_program(self) -> None:
        bad_req = copy.deepcopy(self.req)
        bad_req["asset_id"] = "So11111111111111111111111111111111111111112"
        self._expect_refusal(
            RefusalCode.WRONG_ASSET_OR_PROGRAM,
            lambda: build_unsigned_action_preview(
                request=bad_req, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del
            ),
        )
        bad_prog = copy.deepcopy(self.native_del)
        bad_prog["stake_account"]["program_id"] = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
        self._expect_refusal(
            RefusalCode.WRONG_ASSET_OR_PROGRAM,
            lambda: build_unsigned_action_preview(
                request=self.req, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=bad_prog
            ),
        )

    def test_08_insufficient_balance_zero_and_overflow(self) -> None:
        for amt, expected in [(0, RefusalCode.INVALID_AMOUNT), (U64_MAX + 1, RefusalCode.INVALID_AMOUNT), (9_999_999_999, RefusalCode.INSUFFICIENT_BALANCE)]:
            bad_req = copy.deepcopy(self.req)
            bad_req["amount_lamports"] = amt
            self._expect_refusal(
                expected,
                lambda r=bad_req: build_unsigned_action_preview(
                    request=r, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del
                ),
            )

    def test_09_unsupported_stake_state_and_input(self) -> None:
        rp = copy.deepcopy(self.native_del)
        rp["stake_account"]["state_tag"] = "rewards_pool"
        self._expect_refusal(
            RefusalCode.UNSUPPORTED_STAKE_STATE,
            lambda: build_unsigned_action_preview(
                request=self.req, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=rp
            ),
        )
        bad_act = copy.deepcopy(self.req)
        bad_act["action"] = "auto_trade_leverage"
        self._expect_refusal(
            RefusalCode.UNSUPPORTED_INPUT,
            lambda: build_unsigned_action_preview(
                request=bad_act, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del
            ),
        )

    def test_10_clock_spoof_and_duplicate_oracle_identity(self) -> None:
        spoof_clk = copy.deepcopy(self.price_fresh)
        spoof_clk["caller_clock_ts"] = self.manifest.runtime_ts
        self._expect_refusal(
            RefusalCode.CLOCK_OR_IDENTITY_SPOOF,
            lambda: build_unsigned_action_preview(
                request=self.req,
                manifest=self.manifest,
                das_fixture=self.das_fx,
                native_fixture=self.native_del,
                price_fixture=spoof_clk,
            ),
        )
        dup_src = copy.deepcopy(self.price_fresh)
        dup_src["sources"][1]["source_id"] = dup_src["sources"][0]["source_id"]
        self._expect_refusal(
            RefusalCode.CLOCK_OR_IDENTITY_SPOOF,
            lambda: build_unsigned_action_preview(
                request=self.req,
                manifest=self.manifest,
                das_fixture=self.das_fx,
                native_fixture=self.native_del,
                price_fixture=dup_src,
            ),
        )

    def test_11_fork_or_slot_gap(self) -> None:
        fork_das = copy.deepcopy(self.das_fx)
        fork_das["events"][1]["slot_gap"] = 2
        self._expect_refusal(
            RefusalCode.FORK_OR_SLOT_GAP,
            lambda: build_unsigned_action_preview(
                request=self.req, manifest=self.manifest, das_fixture=fork_das, native_fixture=self.native_del
            ),
        )

    def test_12_unlisted_or_missing_artifact(self) -> None:
        missing = copy.deepcopy(self.req)
        missing["artifact_hashes"] = {}
        self._expect_refusal(
            RefusalCode.UNLISTED_OR_MISSING_ARTIFACT,
            lambda: build_unsigned_action_preview(
                request=missing, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del
            ),
        )
        unlisted = copy.deepcopy(self.req)
        unlisted["artifact_hashes"]["extra_unlisted"] = "a" * 64
        self._expect_refusal(
            RefusalCode.UNLISTED_OR_MISSING_ARTIFACT,
            lambda: build_unsigned_action_preview(
                request=unlisted, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del
            ),
        )

    def test_13_backend_unavailable_fails_closed(self) -> None:
        req = copy.deepcopy(self.req)
        req["require_price_evidence"] = True
        self._expect_refusal(
            RefusalCode.BACKEND_UNAVAILABLE,
            lambda: build_unsigned_action_preview(
                request=req, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del, price_fixture=None
            ),
        )

    def test_14_position_sum_mismatch(self) -> None:
        bad_pos = copy.deepcopy(self.native_del)
        bad_pos["positions"][0]["amount"] = 1_999_999_999
        self._expect_refusal(
            RefusalCode.POSITION_SUM_MISMATCH,
            lambda: build_unsigned_action_preview(
                request=self.req, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=bad_pos
            ),
        )

    def test_15_replay_duplicate_claim_crash_and_refused_state_unchanged(self) -> None:
        with tempfile.TemporaryDirectory(prefix="connect-neg-j-") as tmp:
            j = ConnectJournal(Path(tmp) / "j.sqlite")
            req1 = copy.deepcopy(self.req)
            req1["invocation_id"] = "inv-1"
            req1["claim_id"] = "claim-1"
            build_unsigned_action_preview(
                request=req1, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del, journal=j
            )
            root_after_1 = j.state_root()

            # Replay same invocation_id -> refused, state_root unchanged
            self._expect_refusal(
                RefusalCode.REPLAYED_INVOCATION,
                lambda: build_unsigned_action_preview(
                    request=req1, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del, journal=j
                ),
            )
            self.assertEqual(j.state_root(), root_after_1)

            # Duplicate claim_id under new invocation_id -> refused, state_root unchanged
            req2 = copy.deepcopy(self.req)
            req2["invocation_id"] = "inv-2"
            req2["claim_id"] = "claim-1"
            self._expect_refusal(
                RefusalCode.DUPLICATE_CLAIM,
                lambda: build_unsigned_action_preview(
                    request=req2, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del, journal=j
                ),
            )
            self.assertEqual(j.state_root(), root_after_1)

            # Simulated crash before SQLite COMMIT -> rolled back cleanly, state_root unchanged
            req3 = copy.deepcopy(self.req)
            req3["invocation_id"] = "inv-3-crash"
            with self.assertRaises(RuntimeError):
                build_unsigned_action_preview(
                    request=req3,
                    manifest=self.manifest,
                    das_fixture=self.das_fx,
                    native_fixture=self.native_del,
                    journal=j,
                    simulate_crash_before_commit=True,
                )
            self.assertEqual(j.state_root(), root_after_1)
            ok_chain, cnt = j.verify_chain()
            self.assertTrue(ok_chain)
            self.assertEqual(cnt, 1)

    def test_16_mismatched_preview_and_changed_policy_invalidate_approval(self) -> None:
        with tempfile.TemporaryDirectory(prefix="connect-appr-") as tmp:
            j = ConnectJournal(Path(tmp) / "j.sqlite")
            j.register_approval("appr-bad-prev", "f" * 64, self.manifest.policy_digest, self.manifest.runtime_ts + 300)
            req = copy.deepcopy(self.req)
            req["invocation_id"] = "inv-bad-prev"
            req["approval_id"] = "appr-bad-prev"
            self._expect_refusal(
                RefusalCode.PREVIEW_OR_POLICY_MISMATCH,
                lambda: build_unsigned_action_preview(
                    request=req, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del, journal=j
                ),
            )
            # Changed policy digest in request
            req_pol = copy.deepcopy(self.req)
            req_pol["policy_digest"] = "0" * 64
            self._expect_refusal(
                RefusalCode.PREVIEW_OR_POLICY_MISMATCH,
                lambda: build_unsigned_action_preview(
                    request=req_pol, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del
                ),
            )

    def test_17_no_secret_leakage(self) -> None:
        leaky = copy.deepcopy(self.req)
        leaky["private_key"] = "5Kd3NBUAdUnhyzenEwVLy9pBKxSwXvE9FMPyR4UKZvpe6E3AgLr"
        self._expect_refusal(
            RefusalCode.SECRET_LEAKAGE_BLOCKED,
            lambda: build_unsigned_action_preview(
                request=leaky, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del
            ),
        )
        leaky_val = copy.deepcopy(self.req)
        leaky_val["note"] = "gho_1234567890abcdefghijklmnop"
        self._expect_refusal(
            RefusalCode.SECRET_LEAKAGE_BLOCKED,
            lambda: build_unsigned_action_preview(
                request=leaky_val, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del
            ),
        )

    def test_18_proof_scope_and_runtime_mismatch_and_capability(self) -> None:
        overclaim = copy.deepcopy(self.req)
        overclaim["claimed_guarantees"] = {"consensus_authenticated": True}
        self._expect_refusal(
            RefusalCode.SCOPE_OR_RUNTIME_MISMATCH,
            lambda: build_unsigned_action_preview(
                request=overclaim, manifest=self.manifest, das_fixture=self.das_fx, native_fixture=self.native_del
            ),
        )
        # Non-ZK privacy receipt overclaiming ZK soundness
        zk_lie = copy.deepcopy(self.priv_bundle)
        zk_lie["receipt"]["zk_soundness"] = True
        self._expect_refusal(
            RefusalCode.SCOPE_OR_RUNTIME_MISMATCH,
            lambda: build_unsigned_action_preview(
                request=self.req,
                manifest=self.manifest,
                das_fixture=self.das_fx,
                native_fixture=self.native_del,
                privacy_bundle=zk_lie,
            ),
        )
        # Missing read-only capability
        self._expect_refusal(
            RefusalCode.CAPABILITY_DENIED,
            lambda: build_unsigned_action_preview(
                request=self.req,
                manifest=self.manifest,
                das_fixture=self.das_fx,
                native_fixture=self.native_del,
                granted_capabilities=frozenset(),
            ),
        )


if __name__ == "__main__":
    unittest.main()
