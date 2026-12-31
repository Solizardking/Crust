#!/usr/bin/env python3
"""S6 Rust/Python differential CLI against mainnet.json-format stake fixtures.

Zero upstream code or fixtures are committed here: pass --fixture <path> to
exercise upstream's mainnet.json (or any compatible JSON fixture) across:
  1. Python strict adapter (epoch_stakes.adapter.verify_snapshot)
  2. Python naive reference (epoch_stakes.reference.reference_verify_snapshot)
  3. Clean-room Rust verifier (research/epoch-stakes/rust_diff)
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
for p in (str(REPO_ROOT), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from epoch_stakes import (  # noqa: E402
    CURRENT_PDA,
    HEADER_LEN,
    PROGRAM_ID,
    SnapshotContext,
    encode_snapshot,
    reference_verify_snapshot,
    verify_snapshot,
)


def build_rust_diff_binary() -> Path:
    rust_dir = HERE / "rust_diff"
    subprocess.check_call(
        ["cargo", "build", "--release", "--quiet"],
        cwd=rust_dir,
    )
    bin_path = rust_dir / "target" / "release" / "crust-epoch-stakes-diff"
    if not bin_path.is_file():
        raise RuntimeError(f"Rust differential binary missing at {bin_path}")
    return bin_path


def run_rust_verifier(bin_path: Path, raw: bytes, slot_kind: str = "current") -> dict[str, Any]:
    with tempfile.NamedTemporaryFile(suffix=".bin", delete=True) as tmp:
        tmp.write(raw)
        tmp.flush()
        out = subprocess.check_output([str(bin_path), tmp.name, slot_kind], text=True).strip()
    return json.loads(out)


def run_differential_fixture(fixture_path: Path, *, use_rust: bool = True) -> dict[str, Any]:
    data = json.loads(fixture_path.read_text(encoding="utf-8"))
    epoch = int(data["epoch"])
    staked = [(str(k), int(v)) for k, v in data["staked"] if int(v) > 0]
    raw_valid = encode_snapshot(epoch=epoch, entries=staked, padding_len=16)

    # Build canonical + 6 adversarial mutations on the exact fixture distribution.
    cases: list[tuple[str, bytes, bool]] = [("canonical_valid", raw_valid, True)]

    bad_pad = bytearray(raw_valid)
    bad_pad[-1] = 0x01
    cases.append(("corrupt_padding", bytes(bad_pad), False))

    bad_tot = bytearray(raw_valid)
    cur_tot = struct.unpack_from("<Q", bad_tot, 8)[0]
    struct.pack_into("<Q", bad_tot, 8, cur_tot + 1)
    cases.append(("wrong_total_stake", bytes(bad_tot), False))

    bad_thr = bytearray(raw_valid)
    cur_sup = struct.unpack_from("<H", bad_thr, 18)[0]
    struct.pack_into("<H", bad_thr, 18, cur_sup + 1)
    cases.append(("off_by_one_supermajority", bytes(bad_thr), False))

    if len(staked) >= 2:
        n = len(staked)
        bad_ord = bytearray(raw_valid)
        s0, s1 = struct.unpack_from("<QQ", bad_ord, HEADER_LEN)
        struct.pack_into("<QQ", bad_ord, HEADER_LEN, s1, s0)
        base = HEADER_LEN + 8 * n
        a0 = bytes(bad_ord[base : base + 32])
        a1 = bytes(bad_ord[base + 32 : base + 64])
        bad_ord[base : base + 32] = a1
        bad_ord[base + 32 : base + 64] = a0
        cases.append(("swapped_top_order", bytes(bad_ord), False))

        bad_dup = bytearray(raw_valid)
        bad_dup[base + 32 : base + 64] = bad_dup[base : base + 32]
        cases.append(("duplicate_key", bytes(bad_dup), False))

    cases.append(("truncated_body", raw_valid[: HEADER_LEN + 20], False))

    rust_bin = build_rust_diff_binary() if use_rust else None
    ctx = SnapshotContext(
        cluster_genesis="fixture-differential-genesis",
        slot_kind="current",
        expected_epoch=epoch,
        account_address=CURRENT_PDA,
        owner_program=PROGRAM_ID,
        provenance_class="synthetic",
    )

    results: list[dict[str, Any]] = []
    disagreements = 0
    for name, buf, expected_valid in cases:
        py_env = verify_snapshot(buf, context=ctx)
        ref_ok, ref_tag = reference_verify_snapshot(buf, ctx)
        rust_res = run_rust_verifier(rust_bin, buf, "current") if rust_bin else None

        rust_ok = rust_res["valid"] if rust_res is not None else py_env.valid
        agreed = (py_env.valid == ref_ok == rust_ok == expected_valid)
        if py_env.valid and rust_res is not None and py_env.thresholds is not None:
            agreed = agreed and (
                rust_res["total_stake"] == py_env.thresholds.total_stake
                and rust_res["ag_slow_index"] == py_env.thresholds.ag_slow_index
                and rust_res["supermajority_index"] == py_env.thresholds.supermajority_index
                and rust_res["ag_fast_index"] == py_env.thresholds.ag_fast_index
            )
        if not agreed:
            disagreements += 1
        results.append(
            {
                "case": name,
                "expected_valid": expected_valid,
                "python_adapter_valid": py_env.valid,
                "python_reference_valid": ref_ok,
                "rust_valid": rust_res["valid"] if rust_res is not None else None,
                "agreed": agreed,
                "thresholds": py_env.thresholds.to_dict() if py_env.thresholds else None,
            }
        )

    return {
        "schema": "crust/epoch-stakes-diff-cli/v1",
        "fixture_path": str(fixture_path),
        "fixture_sha256": hashlib.sha256(fixture_path.read_bytes()).hexdigest(),
        "source_label": data.get("source", "unknown"),
        "epoch": epoch,
        "staked_count": len(staked),
        "rust_checked": use_rust,
        "cases_executed": len(results),
        "disagreements": disagreements,
        "results": results,
        "authorization": False,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Rust/Python differential CLI for Crust Epoch-Stakes.")
    ap.add_argument("--fixture", required=True, help="Path to mainnet.json-format stake fixture")
    ap.add_argument("--no-rust", action="store_true", help="Skip Rust binary comparison")
    args = ap.parse_args()

    report = run_differential_fixture(Path(args.fixture), use_rust=not args.no_rust)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["disagreements"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
