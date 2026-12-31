#!/usr/bin/env python3
"""Differential checker: Lean 4.36.0 (`cv17_lean_diff`) vs CV-17 Python decoders.

Runs all generated accounts from `research/cv17/vote_stake_cases.py` across
seeds 1, 2, and 3 (18,138 built accounts total, including the 46 named boundary
cases per seed) plus negative header cases (wrong owner, executable=True)
through both the Python decoders (`vote_state_inventory.decode`,
`stake_inventory.decode`) and the compiled Lean 4.36.0 binary
`research/cv17/lean/.lake/build/bin/cv17_lean_diff`.

Offline research check only. Does not perform stake authentication, effective
stake calculation, vote execution, consensus, or voting.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace


REPO_ROOT = Path(__file__).resolve().parents[3]
LEAN_DIR = Path(__file__).resolve().parent
DEFAULT_BIN = LEAN_DIR / ".lake" / "build" / "bin" / "cv17_lean_diff"


def _ensure_imports():
    """Add repo root and python SDK to sys.path; on Python 3.9, enable PEP 604
    union annotations via __future__.annotations for sibling research modules."""
    for p in (str(REPO_ROOT), str(REPO_ROOT / "sdk" / "python")):
        if p not in sys.path:
            sys.path.insert(0, p)

    if sys.version_info < (3, 10):
        import __future__
        import builtins
        import importlib.abc
        import importlib.machinery

        class _Py39AnnotationsLoader(importlib.machinery.SourceFileLoader):
            def get_code(self, fullname):
                source = self.get_source(fullname)
                if source is None:
                    return None
                return compile(
                    source,
                    self.get_filename(fullname),
                    "exec",
                    flags=__future__.annotations.compiler_flag,
                    dont_inherit=True,
                )

        class _Py39Finder(importlib.abc.MetaPathFinder):
            def find_spec(self, fullname, path, target=None):
                if not fullname.startswith(("research.", "crust_c.", "crust_sdk.")):
                    return None
                spec = importlib.machinery.PathFinder.find_spec(fullname, path, target)
                if spec and isinstance(spec.loader, importlib.machinery.SourceFileLoader):
                    spec.loader = _Py39AnnotationsLoader(spec.loader.name, spec.loader.path)
                return spec

        sys.meta_path.insert(0, _Py39Finder())

        _orig_zip = builtins.zip

        def _compat_zip(*iterables, strict=False):
            if not strict:
                return _orig_zip(*iterables)
            lists = [list(it) for it in iterables]
            if lists:
                n = len(lists[0])
                if any(len(lst) != n for lst in lists[1:]):
                    raise ValueError("zip() argument lengths differ")
            return _orig_zip(*lists)

        builtins.zip = _compat_zip


def _normalize_lean_state(kind: str, st: dict, address_fn) -> dict:
    """Convert Lean hex-encoded 32-byte keys into base58 strings matching Python."""
    if kind == "vote":
        return {
            "version": "V4",
            "node": address_fn(bytes.fromhex(st["node_hex"])),
            "withdrawer": address_fn(bytes.fromhex(st["withdrawer_hex"])),
            "inflation_rewards_collector": address_fn(
                bytes.fromhex(st["inflation_rewards_collector_hex"])
            ),
            "block_revenue_collector": address_fn(
                bytes.fromhex(st["block_revenue_collector_hex"])
            ),
            "inflation_commission_bps": st["inflation_commission_bps"],
            "block_commission_bps": st["block_commission_bps"],
            "pending_delegator_rewards": st["pending_delegator_rewards"],
            "bls_pubkey_compressed": st["bls_pubkey_compressed_hex"],
            "votes": st["votes"],
            "root": st["root"],
            "root_equals_first_vote": st["root_equals_first_vote"],
            "authorized_voters": [
                {
                    "epoch": v["epoch"],
                    "pubkey": address_fn(bytes.fromhex(v["pubkey_hex"])),
                }
                for v in st["authorized_voters"]
            ],
            "epoch_credits": st["epoch_credits"],
            "last_timestamp": st["last_timestamp"],
            "decoded_bytes": st["decoded_bytes"],
            "trailing_bytes": st["trailing_bytes"],
        }
    if kind == "stake":
        return {
            "version": "StakeStateV2::Stake",
            "stored_rent_reserve": st["stored_rent_reserve"],
            "staker": address_fn(bytes.fromhex(st["staker_hex"])),
            "withdrawer": address_fn(bytes.fromhex(st["withdrawer_hex"])),
            "lockup": {
                "unix_timestamp": st["lockup"]["unix_timestamp"],
                "epoch": st["lockup"]["epoch"],
                "custodian": address_fn(bytes.fromhex(st["lockup"]["custodian_hex"])),
            },
            "delegated_vote_account": address_fn(
                bytes.fromhex(st["delegated_vote_account_hex"])
            ),
            "delegated_lamports": st["delegated_lamports"],
            "activation_epoch": st["activation_epoch"],
            "deactivation_epoch": st["deactivation_epoch"],
            "bootstrap_epoch_marker": st["bootstrap_epoch_marker"],
            "not_deactivated_epoch_marker": st["not_deactivated_epoch_marker"],
            "reserved_hex": st["reserved_hex"],
            "credits_observed": st["credits_observed"],
            "flags": st["flags"],
            "decoded_bytes": st["decoded_bytes"],
            "trailing_bytes": st["trailing_bytes"],
        }
    raise ValueError(f"unknown kind: {kind}")


def run_batch(rows, binary: Path, decoders, address_fn, unsupported_exc):
    """Run a batch of `(name, kind, owner, executable, data)` rows through both
    the Python decoder and the compiled Lean binary."""
    stdin_lines = []
    for _, kind, owner, executable, data in rows:
        hex_str = data.hex() if data else "-"
        exec_flag = "1" if executable else "0"
        stdin_lines.append(f"{kind}\t{owner}\t{exec_flag}\t{hex_str}\n")
    raw_in = "".join(stdin_lines)

    proc = subprocess.run(
        [str(binary.resolve())],
        input=raw_in,
        text=True,
        capture_output=True,
        check=True,
        timeout=120,
    )
    out_lines = proc.stdout.splitlines()
    if len(out_lines) != len(rows):
        raise RuntimeError(
            f"Lean binary returned {len(out_lines)} lines for {len(rows)} inputs"
        )

    counts = {"vote": Counter(), "stake": Counter()}
    refusal_counts = {"vote": Counter(), "stake": Counter()}
    mismatch_count = 0
    mismatch_samples = []
    boundaries = {}

    for (name, kind, owner, executable, data), line in zip(rows, out_lines):
        lean_res = json.loads(line)
        decode_fn = decoders[kind][0]
        try:
            py_state = decode_fn(
                SimpleNamespace(owner=owner, executable=executable, data=data)
            )
            py_status = "accepted"
            py_reason = None
        except unsupported_exc as exc:
            py_state = None
            py_status = "refused"
            py_reason = str(exc)

        lean_status = lean_res.get("status")
        if py_status == "accepted" and lean_status == "accepted":
            lean_state = _normalize_lean_state(kind, lean_res["state"], address_fn)
            if py_state == lean_state:
                outcome = "accepted_match"
            else:
                outcome = "field_mismatch"
                mismatch_count += 1
                if len(mismatch_samples) < 10:
                    mismatch_samples.append(
                        {
                            "name": name,
                            "kind": kind,
                            "outcome": outcome,
                            "data_sha256": hashlib.sha256(data).hexdigest(),
                        }
                    )
        elif py_status == "refused" and lean_status == "refused":
            if py_reason == lean_res.get("reason"):
                outcome = "refused_match"
                refusal_counts[kind][py_reason] += 1
            else:
                outcome = "refusal_reason_mismatch"
                mismatch_count += 1
                if len(mismatch_samples) < 10:
                    mismatch_samples.append(
                        {
                            "name": name,
                            "kind": kind,
                            "outcome": outcome,
                            "python_reason": py_reason,
                            "lean_reason": lean_res.get("reason"),
                            "data_sha256": hashlib.sha256(data).hexdigest(),
                        }
                    )
        else:
            outcome = f"status_mismatch:py={py_status},lean={lean_status}"
            mismatch_count += 1
            if len(mismatch_samples) < 10:
                mismatch_samples.append(
                    {
                        "name": name,
                        "kind": kind,
                        "outcome": outcome,
                        "python_reason": py_reason,
                        "lean_reason": lean_res.get("reason"),
                        "data_sha256": hashlib.sha256(data).hexdigest(),
                    }
                )

        counts[kind][outcome] += 1
        if name not in ("random", "bytes changed"):
            boundaries[f"{kind}: {name}"] = (
                outcome if py_status == "accepted" else f"{outcome}: {py_reason}"
            )

    return counts, refusal_counts, boundaries, mismatch_count, mismatch_samples


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=DEFAULT_BIN)
    parser.add_argument("--count", type=int, default=3000)
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    _ensure_imports()
    from crust_sdk.app import address
    from research.cv17.vote_stake_cases import DECODERS, cases
    from research.cv17.vote_state_inventory import UnsupportedVoteState

    per_seed = []
    total_accounts = 0
    total_mismatches = 0
    aggregate = {"vote": Counter(), "stake": Counter()}
    boundary_summary = {}

    for seed in args.seeds:
        raw_rows = list(cases(args.count, seed))
        accounts_sha256 = hashlib.sha256(
            b"".join(kind.encode() + data for _, kind, data in raw_rows)
        ).hexdigest()
        batch_rows = [
            (name, kind, DECODERS[kind][1], False, data)
            for name, kind, data in raw_rows
        ]
        counts, refusal_counts, boundaries, seed_mismatch_count, seed_mismatch_samples = run_batch(
            batch_rows, args.binary, DECODERS, address, UnsupportedVoteState
        )
        total_accounts += len(raw_rows)
        total_mismatches += seed_mismatch_count
        for kind in ("vote", "stake"):
            aggregate[kind].update(counts[kind])
        if seed == args.seeds[0]:
            boundary_summary = boundaries
        per_seed.append(
            {
                "seed": seed,
                "accounts": len(raw_rows),
                "accounts_sha256": accounts_sha256,
                "results": {
                    k: dict(sorted(counts[k].items())) for k in ("stake", "vote")
                },
                "refusal_reasons": {
                    k: dict(sorted(refusal_counts[k].items()))
                    for k in ("stake", "vote")
                },
                "mismatch_count": seed_mismatch_count,
                "mismatches": seed_mismatch_samples,
            }
        )

    # Extra header guard checks (wrong owner, executable=True)
    header_rows = [
        ("wrong owner", "vote", "11111111111111111111111111111111", False, bytes(3762)),
        ("executable vote", "vote", DECODERS["vote"][1], True, bytes(3762)),
        ("wrong owner", "stake", "11111111111111111111111111111111", False, bytes(200)),
        ("executable stake", "stake", DECODERS["stake"][1], True, bytes(200)),
    ]
    hdr_counts, _, hdr_boundaries, hdr_mismatch_count, _ = run_batch(
        header_rows, args.binary, DECODERS, address, UnsupportedVoteState
    )
    total_mismatches += hdr_mismatch_count

    receipt = {
        "schema": "crust/cv17-lean-differential/v1",
        "lean_toolchain": (LEAN_DIR / "lean-toolchain").read_text().strip(),
        "seeds": args.seeds,
        "count_per_seed_arg": args.count,
        "total_built_accounts": total_accounts,
        "named_boundary_cases_per_seed": len(boundary_summary),
        "header_guard_cases": len(header_rows),
        "total_mismatches": total_mismatches,
        "aggregate_results": {
            k: dict(sorted(aggregate[k].items())) for k in ("stake", "vote")
        },
        "header_guard_results": hdr_boundaries,
        "per_seed": per_seed,
        "boundaries_seed_1": boundary_summary,
        "real_accounts": False,
        "effective_stake_computed": False,
        "stake_set_authenticated": False,
        "voting": False,
    }

    text = json.dumps(receipt, indent=2) + "\n"
    if args.output:
        args.output.write_text(text)
    print(text)
    return 1 if total_mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
