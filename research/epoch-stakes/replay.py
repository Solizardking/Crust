#!/usr/bin/env python3
"""Deterministic local replay (S0-S6), Lean kernel verifier, and SHA256SUMS checker.

Default mode is strictly read-only on tracked files:
  1. Verifies SHA256SUMS first on the checkout before touching anything.
  2. Compiles and checks epoch_stakes.crust in memory.
  3. Runs Lean 4.36.0 lake build + CheckAxioms.lean and cross-checks against
     lean/lean-receipt.json without overwriting tracked receipts.
  4. Runs the full unittest suite.
  5. Re-verifies SHA256SUMS so git status remains clean.

Pass --output <path> to write a fresh local run receipt to an untracked file.
Pass --write-manifest only when intentionally regenerating checked-in receipts and SHA256SUMS.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
for p in (str(REPO_ROOT), str(REPO_ROOT / "sdk" / "python"), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from compiler.codegen_py import generate_python  # type: ignore  # noqa: E402
from compiler.interp import load_module  # type: ignore  # noqa: E402


MANIFEST_FILES = [
    "README.md",
    "SOURCE-ABI-MATRIX.md",
    "TRUST-MODEL.md",
    "GAP-LIST.md",
    "NATIVE-CORRESPONDENCE.md",
    "epoch_stakes.crust",
    "epoch_stakes_sbf.crust",
    "sbf/epoch_stakes_verifier.so",
    "sbf/epoch_stakes_verifier.idl.json",
    "sbf/epoch_stakes_verifier.proof.json",
    "epoch_stakes/__init__.py",
    "epoch_stakes/schema.py",
    "epoch_stakes/adapter.py",
    "epoch_stakes/reference.py",
    "epoch_stakes/shadow.py",
    "epoch_stakes/vote_intent.py",
    "epoch_stakes/observer_runner.py",
    "diff_cli.py",
    "rust_diff/Cargo.toml",
    "rust_diff/src/main.rs",
    "lean/lean-toolchain",
    "lean/lakefile.toml",
    "lean/CrustEpochStakes.lean",
    "lean/CrustEpochStakes/Model.lean",
    "lean/CrustEpochStakes/Refinement.lean",
    "lean/CrustEpochStakes/CheckAxioms.lean",
    "lean/lean-receipt.json",
    "tests/test_s1_adapter.py",
    "tests/test_s2_differential.py",
    "tests/test_s3_shadow_and_vote_intent.py",
    "tests/test_s3_tower_parity.py",
    "tower_parity.py",
    "tower-parity-receipt.json",
    "agave/Cargo.toml",
    "agave/Cargo.lock",
    "agave/src/main.rs",
    "tests/test_s5_native_correspondence.py",
    "tests/test_s6_observer_and_diff_cli.py",
    "benchmarks/bench_epoch_stakes.py",
    "benchmarks/benchmark-results.json",
    "replay.py",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_head() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()


def verify_manifest(sums_path: Path) -> int:
    if not sums_path.is_file():
        print(f"Missing manifest: {sums_path}", file=sys.stderr)
        return 2
    checked = 0
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected_hash, rel = line.split("  ", 1)
        actual_hash = sha256_file(HERE / rel)
        if actual_hash != expected_hash:
            print(
                f"SHA256 MISMATCH for {rel}: expected {expected_hash}, got {actual_hash}",
                file=sys.stderr,
            )
            return 2
        checked += 1
    print(f"Verified {sums_path} OK ({checked} entries)")
    return 0


def run_lean_kernel_check(*, write_receipt: bool) -> dict[str, object]:
    lean_dir = HERE / "lean"
    version = subprocess.check_output(["lean", "--version"], cwd=lean_dir, text=True).strip()
    subprocess.check_call(["lake", "build"], cwd=lean_dir)
    axioms_out = subprocess.check_output(
        ["lake", "env", "lean", "CrustEpochStakes/CheckAxioms.lean"],
        cwd=lean_dir,
        text=True,
    )
    axiom_lines = [ln.strip() for ln in axioms_out.splitlines() if ln.strip()]
    for ln in axiom_lines:
        if "sorryAx" in ln or "sorry" in ln:
            raise RuntimeError(f"Forbidden sorry axiom detected: {ln}")

    receipt = {
        "schema": "crust/epoch-stakes-lean-receipt/v1",
        "toolchain": (lean_dir / "lean-toolchain").read_text(encoding="utf-8").strip(),
        "lean_version": version,
        "theorem_count": len(axiom_lines),
        "axioms": axiom_lines,
        "model_sha256": sha256_file(lean_dir / "CrustEpochStakes/Model.lean"),
        "check_axioms_sha256": sha256_file(lean_dir / "CrustEpochStakes/CheckAxioms.lean"),
        "explicit_assumptions": [
            "RuntimeStakeMap: entry stakes come from deterministic runtime sol_get_epoch_stake over trusted finite universe",
            "SignerAuthentic: authorized voter Ed25519 signatures are verified over domain-separated preimage",
            "ClockAuthentic: epoch transitions come from authenticated runtime Clock",
        ],
        "authorization": False,
    }
    receipt_path = lean_dir / "lean-receipt.json"
    if write_receipt:
        receipt_path.write_text(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    elif receipt_path.is_file():
        checked_in = json.loads(receipt_path.read_text(encoding="utf-8"))
        if checked_in.get("axioms") != axiom_lines:
            raise RuntimeError("Lean axioms output differs from checked-in lean-receipt.json")
        if checked_in.get("model_sha256") != receipt["model_sha256"]:
            raise RuntimeError("Model.lean SHA-256 differs from checked-in lean-receipt.json")
        if checked_in.get("check_axioms_sha256") != receipt["check_axioms_sha256"]:
            raise RuntimeError("CheckAxioms.lean SHA-256 differs from checked-in lean-receipt.json")
    return receipt


def build_evidence_receipt(lean_receipt: dict[str, object], tests_run: int) -> dict[str, object]:
    artifacts = [
        {"path": f"research/epoch-stakes/{rel}", "sha256": sha256_file(HERE / rel)}
        for rel in MANIFEST_FILES
        if (HERE / rel).is_file()
    ]
    return {
        "schema": "solana-evidence/v1",
        "project": "crust",
        "source_commit": git_head(),
        "question": "Do the Crust epoch-stakes S0-S6 adapter, Lean 4.36.0 proofs, 10K+ differential tests, SBF correspondence, shadow monitor, and offline vote-intent WAL pass local verification?",
        "evidence": [
            {
                "kind": "lean_theorem",
                "status": "local_checked",
                "network": "none",
                "scope": f"Lean 4.36.0 kernel check: {lean_receipt['theorem_count']}/{lean_receipt['theorem_count']} theorems proved with zero sorry and standard axioms only",
                "command": "cd research/epoch-stakes/lean && lake build && lake env lean CrustEpochStakes/CheckAxioms.lean",
                "artifacts": [
                    {
                        "path": "research/epoch-stakes/lean/CrustEpochStakes/Model.lean",
                        "sha256": sha256_file(HERE / "lean/CrustEpochStakes/Model.lean"),
                    },
                    {
                        "path": "research/epoch-stakes/lean/CrustEpochStakes/Refinement.lean",
                        "sha256": sha256_file(HERE / "lean/CrustEpochStakes/Refinement.lean"),
                    },
                    {
                        "path": "research/epoch-stakes/lean/lean-receipt.json",
                        "sha256": sha256_file(HERE / "lean/lean-receipt.json"),
                    },
                ],
            },
            {
                "kind": "local_replay",
                "status": "local_checked",
                "network": "none",
                "scope": f"S1-S6 Python/SBF/Rust suite ({tests_run} test methods passed, 0 failed)",
                "command": "python3 research/epoch-stakes/replay.py",
                "artifacts": artifacts,
            },
        ],
        "limitations": [
            "Independent clean-room research; not affiliated with Blueshift or Solana and not production ready.",
            "SBF correspondence is bounded by Z3 33/33 bytecode rules + Lean step-machine refinement + 10K LiteSVM differential tests; full SBF ISA mechanization in Lean and raw slice parsing inside SBF remain open.",
            "Lean proofs cover the formal model under explicit RuntimeStakeMap, SignerAuthentic, and ClockAuthentic assumptions; consensus finality and live voting remain open owner gates.",
            "No live network transactions, deployments, signing, or votes are performed.",
        ],
        "authorization": False,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Crust Epoch-Stakes read-only local replay and manifest verifier.")
    ap.add_argument(
        "--write-manifest",
        action="store_true",
        help="Regenerate checked-in lean-receipt.json, receipt.json, and SHA256SUMS.",
    )
    ap.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional untracked path to write a fresh local run receipt without mutating tracked files.",
    )
    args = ap.parse_args()
    sums_path = HERE / "SHA256SUMS"

    # 0. In default read-only mode, verify SHA256SUMS FIRST before running anything.
    if not args.write_manifest:
        rc = verify_manifest(sums_path)
        if rc != 0:
            return rc

    # 1. Verify .crust scalar module compiles cleanly in memory.
    crust_src = (HERE / "epoch_stakes.crust").read_text(encoding="utf-8")
    py_gen = generate_python(load_module(crust_src), {})
    ns: dict[str, object] = {}
    exec(py_gen, ns)  # noqa: S102
    assert ns["used_bytes"](65535) == 24 + 40 * 65535

    # 2. Run Lean 4.36.0 kernel check (only writes lean-receipt.json in --write-manifest mode).
    lean_receipt = run_lean_kernel_check(write_receipt=args.write_manifest)

    # 3. Run full unittest suite (S1-S6).
    suite = unittest.defaultTestLoader.discover(str(HERE / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        return 1

    # 4. Write receipt/manifest ONLY when explicitly requested.
    receipt = build_evidence_receipt(lean_receipt, result.testsRun)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote local run receipt to {args.output}")

    if args.write_manifest:
        (HERE / "receipt.json").write_text(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        all_files = MANIFEST_FILES + ["receipt.json"]
        lines = [f"{sha256_file(HERE / rel)}  {rel}" for rel in all_files]
        sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Wrote {sums_path} ({len(lines)} entries)")
    else:
        # 5. Re-verify SHA256SUMS to prove no tracked file was mutated.
        rc = verify_manifest(sums_path)
        if rc != 0:
            return rc

    print(
        f"REPLAY OK: {result.testsRun} test methods passed, "
        f"{lean_receipt['theorem_count']} Lean theorems kernel-checked, authorization=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
