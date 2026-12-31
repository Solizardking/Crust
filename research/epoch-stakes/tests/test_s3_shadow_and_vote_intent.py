"""S3 tests: Observer/Lean-client shadow integration + offline vote-intent & durable WAL safety."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

PKG_PARENT = Path(__file__).resolve().parents[1]
if str(PKG_PARENT) not in sys.path:
    sys.path.insert(0, str(PKG_PARENT))

from epoch_stakes import (  # noqa: E402
    CURRENT_PDA,
    PROGRAM_ID,
    SnapshotContext,
    encode_snapshot,
    verify_snapshot,
)
from epoch_stakes.shadow import (  # noqa: E402
    RpcObservation,
    ShadowMonitor,
    compute_read_only_backoff_ms,
    invoke_readonly_tool,
    mcp_tool_specs,
    render_shadow_preview_html,
)
from epoch_stakes.vote_intent import (  # noqa: E402
    OfflineVoteIntentEngine,
    WALCorruptionError,
)


def _key(b: int) -> bytes:
    return bytes([b]) + b"\x33" * 31


def _ctx(epoch: int, provenance: str = "independently_replayed") -> SnapshotContext:
    return SnapshotContext(
        cluster_genesis="shadow-genesis-0001",
        slot_kind="current",
        expected_epoch=epoch,
        observed_slot=epoch * 432_000 + 10,
        account_address=CURRENT_PDA,
        owner_program=PROGRAM_ID,
        provenance_class=provenance,
    )


class S3ShadowTests(unittest.TestCase):
    def test_shadow_match_rollover_skip_and_alerts(self) -> None:
        mon = ShadowMonitor(max_allowed_lag_slots=32)

        # Epoch 800: matched across 2 RPCs and local replay
        raw800 = encode_snapshot(epoch=800, entries=[(_key(1), 600), (_key(2), 400)])
        local800 = verify_snapshot(raw800, context=_ctx(800, "independently_replayed"))
        obs_a = RpcObservation(
            source_id="rpc-primary",
            raw_bytes=raw800,
            context=_ctx(800, "live_rpc_observed"),
            observed_slot=345_600_010,
            clock_epoch=800,
            feature_set="agave-4.5-epoch-stake-v1",
            sample_utc="2026-12-31T15:00:00Z",
            rpc_lag_slots=2,
        )
        obs_b = RpcObservation(
            source_id="rpc-secondary",
            raw_bytes=raw800,
            context=_ctx(800, "live_rpc_observed"),
            observed_slot=345_600_010,
            clock_epoch=800,
            feature_set="agave-4.5-epoch-stake-v1",
            sample_utc="2026-12-31T15:00:01Z",
            rpc_lag_slots=3,
        )
        rep = mon.evaluate(local_replay=local800, rpc_observations=[obs_a, obs_b])
        self.assertEqual(rep.status, "matched")
        self.assertFalse(rep.preview_paused)
        self.assertFalse(rep.consensus_finalized)
        self.assertFalse(rep.authorization)
        html_out = render_shadow_preview_html(rep)
        self.assertIn("authorization: false", html_out)
        self.assertIn("2026-12-31T15:00:01Z", html_out)

        # Conflicting RPCs -> disagreement_alert + paused preview
        raw800_alt = encode_snapshot(epoch=800, entries=[(_key(1), 599), (_key(2), 401)])
        obs_conflict = RpcObservation(
            source_id="rpc-secondary",
            raw_bytes=raw800_alt,
            context=_ctx(800, "live_rpc_observed"),
            observed_slot=345_600_012,
            clock_epoch=800,
            feature_set="agave-4.5-epoch-stake-v1",
            sample_utc="2026-12-31T15:00:05Z",
        )
        rep_conf = mon.evaluate(local_replay=local800, rpc_observations=[obs_a, obs_conflict])
        self.assertEqual(rep_conf.status, "disagreement_alert")
        self.assertTrue(rep_conf.preview_paused)
        self.assertTrue(any(a.code == "conflicting_rpc_samples" for a in rep_conf.alerts))
        self.assertEqual(mon.consecutive_failures, 1)
        self.assertEqual(compute_read_only_backoff_ms(mon.consecutive_failures), 2000)

        # Unsupported feature set & stalled RPC -> paused_unqualified
        obs_bad_feat = RpcObservation(
            source_id="rpc-primary",
            raw_bytes=raw800,
            context=_ctx(800, "live_rpc_observed"),
            observed_slot=345_600_012,
            clock_epoch=800,
            feature_set="alpenglow-unverified-v99",
            sample_utc="2026-12-31T15:00:10Z",
            stalled=True,
        )
        rep_pause = mon.evaluate(local_replay=local800, rpc_observations=[obs_bad_feat])
        self.assertEqual(rep_pause.status, "paused_unqualified")
        self.assertTrue(rep_pause.preview_paused)

        # Skipped epoch (800 -> 802) emits warning while matching bytes
        raw802 = encode_snapshot(epoch=802, entries=[(_key(1), 700), (_key(2), 300)])
        local802 = verify_snapshot(raw802, context=_ctx(802, "independently_replayed"))
        obs802 = RpcObservation(
            source_id="rpc-primary",
            raw_bytes=raw802,
            context=_ctx(802, "live_rpc_observed"),
            observed_slot=346_464_010,
            clock_epoch=802,
            feature_set="agave-4.5-epoch-stake-v1",
            sample_utc="2026-12-31T16:00:00Z",
        )
        rep802 = mon.evaluate(local_replay=local802, rpc_observations=[obs802])
        self.assertEqual(rep802.status, "matched")
        self.assertTrue(any(a.code == "skipped_epoch_detected" for a in rep802.alerts))

    def test_readonly_mcp_tools_and_write_refusal(self) -> None:
        specs = mcp_tool_specs()
        self.assertEqual(len(specs), 5)
        self.assertTrue(all(s["read_only"] and not s["authorization"] for s in specs))

        raw = encode_snapshot(epoch=800, entries=[(_key(1), 500), (_key(2), 500)])
        dec = invoke_readonly_tool("stake_decode_snapshot", {"raw_hex": raw.hex()})
        self.assertTrue(dec["ok"])
        self.assertFalse(dec["authorization"])

        # Any signing/write tool MUST be refused.
        refused = invoke_readonly_tool("stake_sign_and_send_vote", {})
        self.assertFalse(refused["ok"])
        self.assertFalse(refused["authorization"])


class S3OfflineVoteIntentTests(unittest.TestCase):
    def test_tower_lockouts_root_equivocation_and_wal_restart(self) -> None:
        raw800 = encode_snapshot(epoch=800, entries=[(_key(1), 600), (_key(2), 400)])
        env800 = verify_snapshot(raw800, context=_ctx(800))
        raw801 = encode_snapshot(epoch=801, entries=[(_key(1), 650), (_key(2), 350)])
        env801 = verify_snapshot(raw801, context=_ctx(801))

        with tempfile.TemporaryDirectory() as tmp:
            wal_path = Path(tmp) / "vote-intent.wal.jsonl"
            eng = OfflineVoteIntentEngine(cluster_genesis="shadow-genesis-0001", wal_path=wal_path)

            # Vote on 32 consecutive slots on the same linear chain -> root advances to slot 100.
            ancestors: set[int] = set()
            for s in range(100, 132):
                res = eng.propose_vote_intent(
                    snapshot_envelope=env800,
                    slot=s,
                    bank_hash=f"bank-{s}",
                    ancestors=set(ancestors),
                )
                self.assertTrue(res.ok, f"slot {s} failed: {res.errors}")
                self.assertTrue(res.unsigned_only)
                self.assertFalse(res.authorization)
                ancestors.add(s)

            self.assertEqual(eng.root_slot, 100)
            self.assertEqual(len(eng.tower), 31)

            # 1. Duplicate vote refused.
            dup = eng.propose_vote_intent(
                snapshot_envelope=env800, slot=131, bank_hash="bank-131", ancestors=ancestors
            )
            self.assertFalse(dup.ok)

            # 2. Equivocation at same slot with different bank_hash refused.
            eqv = eng.propose_vote_intent(
                snapshot_envelope=env800, slot=131, bank_hash="bank-131-FORK", ancestors=ancestors
            )
            self.assertFalse(eqv.ok)

            # 3. Fork missing root 100 refused.
            bad_fork = eng.propose_vote_intent(
                snapshot_envelope=env800, slot=132, bank_hash="bank-132-bad", ancestors={130, 131}
            )
            self.assertFalse(bad_fork.ok)

            # 4. Lockout violation: fork has root 100 but omits locked slot 131 (expires at 133).
            lock_viol = eng.propose_vote_intent(
                snapshot_envelope=env800,
                slot=132,
                bank_hash="bank-132-lockviol",
                ancestors=ancestors - {131},
            )
            self.assertFalse(lock_viol.ok)

            # 5. Epoch turnover to 801 succeeds; then stale epoch 800 is refused.
            turn = eng.propose_vote_intent(
                snapshot_envelope=env801, slot=132, bank_hash="bank-132", ancestors=ancestors
            )
            self.assertTrue(turn.ok)
            ancestors.add(132)
            stale = eng.propose_vote_intent(
                snapshot_envelope=env800, slot=133, bank_hash="bank-133", ancestors=ancestors
            )
            self.assertFalse(stale.ok)

            # 6. Clean restart from WAL recovers exact root, tower, and voted_slots.
            eng2 = OfflineVoteIntentEngine(cluster_genesis="shadow-genesis-0001", wal_path=wal_path)
            self.assertEqual(eng2.root_slot, eng.root_slot)
            self.assertEqual(len(eng2.tower), len(eng.tower))
            self.assertEqual(eng2.last_epoch, 801)
            # Duplicate after restart is still refused!
            self.assertFalse(
                eng2.propose_vote_intent(
                    snapshot_envelope=env801, slot=132, bank_hash="bank-132", ancestors=ancestors
                ).ok
            )

            # 7. Corrupt/tamper WAL -> fail-closed WALCorruptionError on restart!
            text = wal_path.read_text(encoding="utf-8")
            wal_path.write_text(text.replace("bank-132", "bank-999"), encoding="utf-8")
            with self.assertRaises(WALCorruptionError):
                OfflineVoteIntentEngine(cluster_genesis="shadow-genesis-0001", wal_path=wal_path)


if __name__ == "__main__":
    unittest.main()
