"""S2 differential & 10,000+ seed fuzz/mutation suite for research/epoch-stakes."""
from __future__ import annotations

from pathlib import Path
import random
import struct
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
PKG_PARENT = Path(__file__).resolve().parents[1]
if str(PKG_PARENT) not in sys.path:
    sys.path.insert(0, str(PKG_PARENT))

from epoch_stakes import (  # noqa: E402
    CURRENT_PDA,
    HEADER_LEN,
    PREVIOUS_PDA,
    PROGRAM_ID,
    SnapshotContext,
    calculate_thresholds,
    decode_snapshot,
    encode_snapshot,
    reference_verify_snapshot,
    verify_snapshot,
)
from epoch_stakes.schema import U64_MAX  # noqa: E402
from research.bs01.replay import CASES as BS01_CASES, encode as bs01_encode  # noqa: E402


def _ctx(slot_kind: str = "current", expected_epoch: int | None = None) -> SnapshotContext:
    return SnapshotContext(
        cluster_genesis="synthetic-s2-genesis-0001",
        slot_kind=slot_kind,
        expected_epoch=expected_epoch,
        observed_slot=400_000_000,
        account_address=CURRENT_PDA if slot_kind == "current" else PREVIOUS_PDA,
        owner_program=PROGRAM_ID,
        provenance_class="synthetic",
    )


class S2DifferentialTests(unittest.TestCase):
    def test_bs01_historical_replay_cases(self) -> None:
        # All 5 BS-01 historical cases (skipped, single, descending, tied, padded)
        for name, snap in BS01_CASES.items():
            raw = bs01_encode(snap)
            slot_kind = "previous" if name == "skipped" else "current"
            ctx = _ctx(slot_kind=slot_kind, expected_epoch=None if name == "skipped" else snap.epoch)
            env = verify_snapshot(raw, context=ctx)
            ref_ok, ref_tag = reference_verify_snapshot(raw, ctx)
            self.assertTrue(env.valid, f"BS-01 case {name} unexpectedly refused: {env.errors}")
            self.assertTrue(ref_ok)
            self.assertEqual(env.validation_status, ref_tag)

    def test_all_byte_truncations_of_representative_buffer(self) -> None:
        entries = [(bytes([i]) + b"\x22" * 31, 1000 - i * 100) for i in range(1, 6)]
        raw = encode_snapshot(epoch=900, entries=entries, padding_len=12)
        used_len = HEADER_LEN + 5 * 40
        ctx = _ctx("current", expected_epoch=900)
        # Every single truncation 0..used_len-1 MUST be refused by both adapter and reference.
        for cut in range(used_len):
            env = verify_snapshot(raw[:cut], context=ctx)
            ref_ok, _ = reference_verify_snapshot(raw[:cut], ctx)
            self.assertFalse(env.valid, f"truncation at {cut} was not refused")
            self.assertFalse(ref_ok, f"reference did not refuse truncation at {cut}")
        # At used_len..len(raw), all valid (canonical zero padding).
        for cut in range(used_len, len(raw) + 1):
            env = verify_snapshot(raw[:cut], context=ctx)
            ref_ok, _ = reference_verify_snapshot(raw[:cut], ctx)
            self.assertTrue(env.valid)
            self.assertTrue(ref_ok)

    def test_threshold_boundary_sweep(self) -> None:
        # Exact boundary +/-1 sweep for small totals 1..30 and near u64::MAX
        for total in range(1, 31):
            for c in range(1, total + 1):
                stakes = [c] if c == total else ([c, total - c] if c >= total - c else [total - c, c])
                summary = calculate_thresholds(stakes, total)
                self.assertLessEqual(summary.ag_slow_index, summary.supermajority_index)
                self.assertLessEqual(summary.supermajority_index, summary.ag_fast_index)
                self.assertLess(summary.ag_fast_index, len(stakes))
                # Verify exact integer predicates at crossing and minimality before crossing
                for idx, pred in (
                    (summary.ag_slow_index, lambda x, t: 5 * x >= 3 * t),
                    (summary.supermajority_index, lambda x, t: 3 * x > 2 * t),
                    (summary.ag_fast_index, lambda x, t: 5 * x >= 4 * t),
                ):
                    cum_at = sum(stakes[: idx + 1])
                    self.assertTrue(pred(cum_at, total))
                    if idx > 0:
                        cum_prev = sum(stakes[:idx])
                        self.assertFalse(pred(cum_prev, total))

        # Near u64::MAX single & split entries
        s_max = calculate_thresholds([U64_MAX], U64_MAX)
        self.assertEqual((s_max.ag_slow_index, s_max.supermajority_index, s_max.ag_fast_index), (0, 0, 0))

    def test_10000_seeded_differential_cases(self) -> None:
        rng = random.Random(20261231)
        unique_inputs: set[bytes] = set()
        executed = 0
        passed_valid = 0
        refused_invalid = 0

        for seed in range(10_000):
            n = rng.randint(1, 6)
            epoch = rng.randint(1, 50_000)
            # Generate distinct keys and positive stakes (sometimes with ties).
            keys = set()
            while len(keys) < n:
                keys.add(rng.randbytes(32))
            key_list = list(keys)
            if seed % 5 == 0 and n >= 2:
                # Force equal-weight ties.
                base_stake = rng.randint(1, 10_000)
                stakes = [base_stake] * n
            else:
                stakes = [rng.randint(1, 100_000) for _ in range(n)]
            pad_len = rng.choice([0, 0, 8, 16])
            raw = encode_snapshot(epoch=epoch, entries=list(zip(key_list, stakes)), padding_len=pad_len)

            # Mutate half of the cases deterministically to exercise every refusal class.
            mut = seed % 12
            buf = bytearray(raw)
            ctx = _ctx("current", expected_epoch=epoch)
            if mut == 1:
                # Non-zero padding
                buf.append(0x42)
            elif mut == 2:
                # Wrong total_stake
                cur_t = struct.unpack_from("<Q", buf, 8)[0]
                struct.pack_into("<Q", buf, 8, cur_t + 1)
            elif mut == 3:
                # Off-by-one threshold index
                off = rng.choice([18, 20, 22])
                cur_i = struct.unpack_from("<H", buf, off)[0]
                struct.pack_into("<H", buf, off, (cur_i + 1) & 0xFFFF)
            elif mut == 4 and n >= 2:
                # Duplicate key
                base = HEADER_LEN + 8 * n
                buf[base + 32 : base + 64] = buf[base : base + 32]
            elif mut == 5 and n >= 2:
                # Swap order of entries 0 and 1
                s0, s1 = struct.unpack_from("<QQ", buf, HEADER_LEN)
                struct.pack_into("<QQ", buf, HEADER_LEN, s1, s0)
                base = HEADER_LEN + 8 * n
                a0 = bytes(buf[base : base + 32])
                a1 = bytes(buf[base + 32 : base + 64])
                buf[base : base + 32] = a1
                buf[base + 32 : base + 64] = a0
            elif mut == 6:
                # Zero stake
                struct.pack_into("<Q", buf, HEADER_LEN + 8 * (n - 1), 0)
            elif mut == 7:
                # Truncated buffer
                buf = buf[: max(0, len(buf) - rng.randint(1, 20))]
            elif mut == 8:
                # Wrong expected epoch
                ctx = _ctx("current", expected_epoch=epoch + 1)

            raw_case = bytes(buf)
            unique_inputs.add(raw_case)
            env = verify_snapshot(raw_case, context=ctx)
            ref_ok, ref_tag = reference_verify_snapshot(raw_case, ctx)

            self.assertEqual(
                env.valid,
                ref_ok,
                f"differential mismatch at seed={seed}, mut={mut}: adapter={env.validation_status} ({env.errors}) vs ref={ref_tag}",
            )
            executed += 1
            if env.valid:
                passed_valid += 1
            else:
                refused_invalid += 1

        self.assertEqual(executed, 10_000)
        self.assertGreater(len(unique_inputs), 9_500)
        self.assertGreater(passed_valid, 3_000)
        self.assertGreater(refused_invalid, 5_000)

    def test_structural_decode_vs_strict_verify_separation(self) -> None:
        # Upstream EpochStakes::decode only checks length & count > 0.
        # Demonstrate that Layer 1 (decode_snapshot) parses a non-canonical padded buffer
        # while Layer 2 (verify_snapshot) strictly refuses it.
        raw = bytearray(encode_snapshot(epoch=800, entries=[(b"\x01" * 32, 100)], padding_len=8))
        raw[-1] = 0xFF  # corrupt padding
        dec = decode_snapshot(bytes(raw))
        self.assertTrue(dec.ok)
        self.assertTrue(dec.unsafe_or_unverified)
        env = verify_snapshot(bytes(raw), context=_ctx("current", expected_epoch=800))
        self.assertFalse(env.valid)


if __name__ == "__main__":
    unittest.main()
