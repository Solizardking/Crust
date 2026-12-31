"""S1 unit, differential, and negative-control tests for research/epoch-stakes."""
from __future__ import annotations

from pathlib import Path
import struct
import sys
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
PKG_PARENT = Path(__file__).resolve().parents[1]
if str(PKG_PARENT) not in sys.path:
    sys.path.insert(0, str(PKG_PARENT))

from compiler.codegen_py import generate_python  # type: ignore  # noqa: E402
from compiler.interp import load_module  # type: ignore  # noqa: E402
from epoch_stakes import (  # noqa: E402
    CURRENT_PDA,
    HEADER_LEN,
    PREVIOUS_PDA,
    PROGRAM_ID,
    SCHEMA_VERSION,
    SnapshotCache,
    SnapshotContext,
    calculate_thresholds,
    compare_epoch_sets,
    decode_snapshot,
    encode_snapshot,
    preview_quorum,
    reference_verify_snapshot,
    verify_snapshot,
)
from epoch_stakes.adapter import build_vote_signing_preimage  # noqa: E402
from epoch_stakes.schema import U64_MAX, VOTE_MESSAGE_DOMAIN, pubkey_to_base58  # noqa: E402


def _make_key(seed_byte: int) -> bytes:
    return bytes([seed_byte]) + b"\x11" * 31


def _ctx(
    *,
    slot_kind: str = "current",
    expected_epoch: int | None = 800,
    owner: str = PROGRAM_ID,
    account: str | None = None,
    genesis: str = "synthetic-genesis-hash-0001",
    provenance: str = "synthetic",
    schema_version: str = SCHEMA_VERSION,
) -> SnapshotContext:
    addr = account if account is not None else (CURRENT_PDA if slot_kind == "current" else PREVIOUS_PDA)
    return SnapshotContext(
        cluster_genesis=genesis,
        slot_kind=slot_kind,
        expected_epoch=expected_epoch,
        observed_slot=350_000_000,
        account_address=addr,
        owner_program=owner,
        provenance_class=provenance,
        schema_version=schema_version,
    )


class S1AdapterTests(unittest.TestCase):
    def test_crust_module_compiles_and_matches_host(self) -> None:
        source = (PKG_PARENT / "epoch_stakes.crust").read_text(encoding="utf-8")
        py_code = generate_python(load_module(source), {})
        ns: dict[str, object] = {}
        exec(py_code, ns)  # noqa: S102
        self.assertEqual(ns["header_len"](), 24)
        self.assertEqual(ns["entry_len"](), 40)
        self.assertEqual(ns["used_bytes"](0), 24)
        self.assertEqual(ns["used_bytes"](3), 144)
        self.assertEqual(ns["used_bytes"](65535), 24 + 40 * 65535)
        self.assertEqual(ns["stake_offset"](3, 2), 40)
        self.assertEqual(ns["address_offset"](3, 2), 24 + 24 + 64)
        self.assertEqual(ns["bitmap_bytes"](0), 0)
        self.assertEqual(ns["bitmap_bytes"](1), 1)
        self.assertEqual(ns["bitmap_bytes"](8), 1)
        self.assertEqual(ns["bitmap_bytes"](9), 2)
        # Threshold exact boundary checks in .crust scalar model:
        self.assertEqual(ns["ag_slow_met"](5, 10), 0)
        self.assertEqual(ns["ag_slow_met"](6, 10), 1)
        self.assertEqual(ns["supermajority_met"](2, 3), 0)
        self.assertEqual(ns["supermajority_met"](3, 3), 1)
        self.assertEqual(ns["supermajority_met"](6, 9), 0)
        self.assertEqual(ns["supermajority_met"](7, 9), 1)
        self.assertEqual(ns["ag_fast_met"](7, 10), 0)
        self.assertEqual(ns["ag_fast_met"](8, 10), 1)
        self.assertEqual(ns["canonical_step_ok"](10, 9, 0), 1)
        self.assertEqual(ns["canonical_step_ok"](10, 10, 1), 1)
        self.assertEqual(ns["canonical_step_ok"](10, 10, 0), 0)
        self.assertEqual(ns["canonical_step_ok"](10, 11, 1), 0)

    def test_valid_snapshot_roundtrip_and_reference_match(self) -> None:
        entries = [(_make_key(1), 500), (_make_key(2), 300), (_make_key(3), 200)]
        raw = encode_snapshot(epoch=800, entries=entries, padding_len=64)
        ctx = _ctx(expected_epoch=800)

        dec = decode_snapshot(raw)
        self.assertTrue(dec.ok)
        self.assertTrue(dec.unsafe_or_unverified)
        self.assertFalse(dec.authorization)

        env = verify_snapshot(raw, context=ctx)
        ref_ok, ref_tag = reference_verify_snapshot(raw, ctx)
        self.assertTrue(env.valid)
        self.assertTrue(ref_ok)
        self.assertEqual(ref_tag, "valid_canonical")
        self.assertEqual(env.validation_status, "valid_canonical")
        self.assertFalse(env.runtime_authenticated)
        self.assertTrue(env.unsafe_or_unverified)
        self.assertFalse(env.authorization)
        assert env.thresholds is not None
        self.assertEqual(env.thresholds.ag_slow_index, 1)  # 500 < 600, 800 >= 600
        self.assertEqual(env.thresholds.supermajority_index, 1)  # 800*3=2400 > 2000
        self.assertEqual(env.thresholds.ag_fast_index, 1)  # 800 >= 800

    def test_equal_weight_tie_order_and_rejection(self) -> None:
        k_low = _make_key(1)
        k_high = _make_key(2)
        valid_raw = encode_snapshot(epoch=800, entries=[(k_high, 500), (k_low, 500)])
        ctx = _ctx(expected_epoch=800)
        self.assertTrue(verify_snapshot(valid_raw, context=ctx).valid)
        self.assertTrue(reference_verify_snapshot(valid_raw, ctx)[0])

        # Swap addresses so raw bytes are descending instead of ascending on equal stake.
        bad = bytearray(valid_raw)
        base = HEADER_LEN + 16
        bad[base : base + 32] = k_high
        bad[base + 32 : base + 64] = k_low
        env = verify_snapshot(bytes(bad), context=ctx)
        self.assertFalse(env.valid)
        self.assertFalse(reference_verify_snapshot(bytes(bad), ctx)[0])

    def test_empty_previous_skipped_allowed_but_current_refused(self) -> None:
        empty_raw = b"\x00" * (HEADER_LEN + 80)
        prev_ctx = _ctx(slot_kind="previous", expected_epoch=None)
        prev_env = verify_snapshot(empty_raw, context=prev_ctx)
        self.assertTrue(prev_env.valid)
        self.assertEqual(prev_env.validation_status, "valid_empty_previous_skipped")
        self.assertTrue(prev_env.unsafe_or_unverified)
        self.assertEqual(reference_verify_snapshot(empty_raw, prev_ctx), (True, "valid_empty_previous_skipped"))

        # Empty current MUST be refused.
        curr_ctx = _ctx(slot_kind="current", expected_epoch=None)
        self.assertFalse(verify_snapshot(empty_raw, context=curr_ctx).valid)
        self.assertFalse(reference_verify_snapshot(empty_raw, curr_ctx)[0])

        # Empty previous with non-zero epoch or non-zero padding MUST be refused.
        bad_prev = bytearray(empty_raw)
        struct.pack_into("<Q", bad_prev, 0, 799)
        self.assertFalse(verify_snapshot(bytes(bad_prev), context=prev_ctx).valid)
        self.assertFalse(reference_verify_snapshot(bytes(bad_prev), prev_ctx)[0])

    def test_negative_controls_all_refused(self) -> None:
        entries = [(_make_key(1), 600), (_make_key(2), 250), (_make_key(3), 150)]
        valid_raw = encode_snapshot(epoch=800, entries=entries, padding_len=16)
        ctx = _ctx(expected_epoch=800)

        # 1. Truncated header and body
        for cut in (0, 23, 24, len(valid_raw) - 17):
            env = verify_snapshot(valid_raw[:cut], context=ctx)
            self.assertFalse(env.valid, f"expected refusal at cut={cut}")
            self.assertFalse(reference_verify_snapshot(valid_raw[:cut], ctx)[0])

        # 2. Non-zero padding
        bad_pad = bytearray(valid_raw)
        bad_pad[-1] = 1
        self.assertFalse(verify_snapshot(bytes(bad_pad), context=ctx).valid)
        self.assertFalse(reference_verify_snapshot(bytes(bad_pad), ctx)[0])

        # 3. Duplicate vote account key
        bad_dup = bytearray(valid_raw)
        base = HEADER_LEN + 24
        bad_dup[base + 32 : base + 64] = bad_dup[base : base + 32]
        self.assertFalse(verify_snapshot(bytes(bad_dup), context=ctx).valid)
        self.assertFalse(reference_verify_snapshot(bytes(bad_dup), ctx)[0])

        # 4. Zero stake entry (with matching total)
        bad_zero = bytearray(valid_raw)
        struct.pack_into("<Q", bad_zero, HEADER_LEN + 16, 0)
        struct.pack_into("<Q", bad_zero, 8, 850)
        self.assertFalse(verify_snapshot(bytes(bad_zero), context=ctx).valid)
        self.assertFalse(reference_verify_snapshot(bytes(bad_zero), ctx)[0])

        # 5. Wrong total_stake
        bad_total = bytearray(valid_raw)
        struct.pack_into("<Q", bad_total, 8, 1001)
        self.assertFalse(verify_snapshot(bytes(bad_total), context=ctx).valid)
        self.assertFalse(reference_verify_snapshot(bytes(bad_total), ctx)[0])

        # 6. u64 sum overflow
        ovf_buf = bytearray(HEADER_LEN + 2 * 40)
        struct.pack_into("<QQHHHH", ovf_buf, 0, 800, U64_MAX, 2, 0, 0, 0)
        struct.pack_into("<QQ", ovf_buf, HEADER_LEN, U64_MAX, 1)
        ovf_buf[HEADER_LEN + 16 : HEADER_LEN + 48] = _make_key(1)
        ovf_buf[HEADER_LEN + 48 : HEADER_LEN + 80] = _make_key(2)
        self.assertFalse(verify_snapshot(bytes(ovf_buf), context=ctx).valid)
        self.assertFalse(reference_verify_snapshot(bytes(ovf_buf), ctx)[0])

        # 7. Off-by-one threshold indices for each of the 3 thresholds
        for field_off in (18, 20, 22):
            bad_idx = bytearray(valid_raw)
            cur_val = struct.unpack_from("<H", bad_idx, field_off)[0]
            struct.pack_into("<H", bad_idx, field_off, cur_val + 1)
            self.assertFalse(verify_snapshot(bytes(bad_idx), context=ctx).valid)
            self.assertFalse(reference_verify_snapshot(bytes(bad_idx), ctx)[0])

        # 8. Wrong epoch, wrong owner, wrong PDA, unsupported version
        self.assertFalse(verify_snapshot(valid_raw, context=_ctx(expected_epoch=801)).valid)
        self.assertFalse(verify_snapshot(valid_raw, context=_ctx(owner=CURRENT_PDA)).valid)
        self.assertFalse(verify_snapshot(valid_raw, context=_ctx(account=PREVIOUS_PDA)).valid)
        self.assertFalse(verify_snapshot(valid_raw, context=_ctx(schema_version="crust/epoch-stakes/v99")).valid)

    def test_exact_threshold_boundaries_u64_max(self) -> None:
        # Test near u64::MAX without overflow using checked u128 products.
        s1 = (U64_MAX // 5) * 3  # ~60%
        s2 = U64_MAX - s1        # ~40%
        summary = calculate_thresholds([s1, s2], U64_MAX)
        self.assertEqual(summary.ag_slow_index, 1 if s1 * 5 < U64_MAX * 3 else 0)
        self.assertEqual(summary.supermajority_index, 1)
        self.assertEqual(summary.ag_fast_index, 1)

        # Strict supermajority boundary: 2/3 exact is NOT enough.
        t3 = calculate_thresholds([2, 1], 3)
        self.assertEqual(t3.ag_slow_index, 0)       # 2*5=10 >= 9
        self.assertEqual(t3.supermajority_index, 1) # 2*3=6 is NOT > 6; needs index 1
        self.assertEqual(t3.ag_fast_index, 1)       # 2*5=10 < 12; needs index 1

    def test_quorum_preview_with_real_ed25519_signatures_and_refusals(self) -> None:
        # Ephemeral synthetic test keys (never persisted, no real assets).
        sks = [Ed25519PrivateKey.generate() for _ in range(3)]
        vks = [sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw) for sk in sks]
        vote_accts = [_make_key(10), _make_key(20), _make_key(30)]
        entries = [(vote_accts[0], 500), (vote_accts[1], 300), (vote_accts[2], 200)]

        raw = encode_snapshot(epoch=800, entries=entries)
        ctx = _ctx(expected_epoch=800)
        env = verify_snapshot(raw, context=ctx)
        assert env.valid and env.digest is not None

        auth_voters = {
            pubkey_to_base58(vote_accts[i]): vks[i] for i in range(3)
        }
        msg = b"slot=350000001;bank_hash=synthetic-test-only"
        preimage = build_vote_signing_preimage(
            domain=VOTE_MESSAGE_DOMAIN,
            cluster_genesis=ctx.cluster_genesis,
            epoch=800,
            snapshot_digest=env.digest.digest_sha256,
            message=msg,
        )
        sigs = {
            pubkey_to_base58(vote_accts[0]): sks[0].sign(preimage),
            pubkey_to_base58(vote_accts[1]): sks[1].sign(preimage),
        }

        # Bitmap selecting indices 0 and 1 (bits 0 and 1 => 0b0000_0011 = 0x03) -> 800 / 1000
        qp = preview_quorum(
            env,
            bytes([0x03]),
            cluster_genesis=ctx.cluster_genesis,
            message=msg,
            authorized_voters=auth_voters,
            signatures=sigs,
        )
        self.assertTrue(qp.ok)
        self.assertEqual(qp.weighted_stake, 800)
        self.assertTrue(qp.ag_slow_met)
        self.assertTrue(qp.supermajority_met)
        self.assertTrue(qp.ag_fast_met)
        self.assertTrue(qp.signatures_verified)
        self.assertFalse(qp.consensus_finalized)
        self.assertFalse(qp.authorization)

        # Refusal 1: unused high bit set (bit 3 set when count == 3 => 0b0000_1011)
        bad_bm = preview_quorum(
            env,
            bytes([0x0B]),
            cluster_genesis=ctx.cluster_genesis,
            message=msg,
            authorized_voters=auth_voters,
            signatures=sigs,
        )
        self.assertFalse(bad_bm.ok)

        # Refusal 2: missing authorized_voters mapping
        no_auth = preview_quorum(
            env,
            bytes([0x03]),
            cluster_genesis=ctx.cluster_genesis,
            message=msg,
            authorized_voters=None,
            signatures=sigs,
        )
        self.assertFalse(no_auth.ok)

        # Refusal 3: wrong domain (cross-domain replay attempt)
        wrong_domain = preview_quorum(
            env,
            bytes([0x03]),
            cluster_genesis=ctx.cluster_genesis,
            message=msg,
            authorized_voters=auth_voters,
            signatures=sigs,
            domain=b"other/domain/v1",
        )
        self.assertFalse(wrong_domain.ok)

        # Refusal 4: tampered signature
        bad_sig = dict(sigs)
        first_k = pubkey_to_base58(vote_accts[0])
        bad_sig[first_k] = bytes([bad_sig[first_k][0] ^ 0xFF]) + bad_sig[first_k][1:]
        tampered = preview_quorum(
            env,
            bytes([0x03]),
            cluster_genesis=ctx.cluster_genesis,
            message=msg,
            authorized_voters=auth_voters,
            signatures=bad_sig,
        )
        self.assertFalse(tampered.ok)

    def test_compare_epoch_sets_and_cache_atomic_invalidation(self) -> None:
        raw_a = encode_snapshot(epoch=800, entries=[(_make_key(1), 600), (_make_key(2), 400)])
        raw_b = encode_snapshot(epoch=800, entries=[(_make_key(1), 601), (_make_key(3), 399)])
        env_a = verify_snapshot(raw_a, context=_ctx(expected_epoch=800))
        env_b = verify_snapshot(raw_b, context=_ctx(expected_epoch=800))
        assert env_a.snapshot and env_b.snapshot and env_a.digest

        same = compare_epoch_sets(env_a.snapshot, env_a.snapshot)
        self.assertTrue(same.match)
        diff = compare_epoch_sets(env_a.snapshot, env_b.snapshot)
        self.assertFalse(diff.match)
        self.assertEqual(len(diff.only_in_left), 1)
        self.assertEqual(len(diff.only_in_right), 1)
        self.assertEqual(len(diff.stake_mismatches), 1)

        # Cache atomic invalidation on epoch transition + previous isolation.
        cache = SnapshotCache()
        cache.put(env_a)
        self.assertIsNotNone(
            cache.get(
                cluster_genesis="synthetic-genesis-hash-0001",
                epoch=800,
                snapshot_digest=env_a.digest.digest_sha256,
            )
        )
        # Transition to epoch 801 -> epoch 800 current entry must be atomically evicted.
        raw_801 = encode_snapshot(epoch=801, entries=[(_make_key(1), 700), (_make_key(2), 300)])
        env_801 = verify_snapshot(raw_801, context=_ctx(expected_epoch=801))
        assert env_801.digest
        cache.put(env_801)
        self.assertIsNone(
            cache.get(
                cluster_genesis="synthetic-genesis-hash-0001",
                epoch=800,
                snapshot_digest=env_a.digest.digest_sha256,
            )
        )
        # Put previous (epoch 800) -> only visible when allow_previous=True.
        env_prev = verify_snapshot(raw_a, context=_ctx(slot_kind="previous", expected_epoch=800))
        assert env_prev.digest
        cache.put(env_prev)
        self.assertIsNone(
            cache.get(
                cluster_genesis="synthetic-genesis-hash-0001",
                epoch=800,
                snapshot_digest=env_prev.digest.digest_sha256,
                allow_previous=False,
            )
        )
        self.assertIsNotNone(
            cache.get(
                cluster_genesis="synthetic-genesis-hash-0001",
                epoch=800,
                snapshot_digest=env_prev.digest.digest_sha256,
                allow_previous=True,
            )
        )
        # Stale current epoch must be refused.
        with self.assertRaises(ValueError):
            cache.put(env_a)


if __name__ == "__main__":
    unittest.main()
