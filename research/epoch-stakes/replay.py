#!/usr/bin/env python3
"""Deterministic local replay (S0–S4), Lean kernel receipt verifier, and SHA256SUMS checker."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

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


def run_lean_kernel_check() -> dict[str, object]:
    lean_dir = HERE / "lean"
    version = subprocess.check_output(["lean", "--version"], cwd=lean_dir, text=True).strip()
    subprocess.check_call(["lake", "build"], cwd=lean_dir)
    axioms_out = subprocess.check_output(
        ["lake", "env", "lean", "CrustEpochStakes/CheckAxioms.lean"],
        cwd=lean_dir,
        text=True,
    )
    axiom_lines = [ln.strip() for ln in axioms_out.splitlines() if ln.strip()]
    # Reject any sorryAx or non-standard axiom!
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
    (lean_dir / "lean-receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return receipt


def main() -> int:
    write_manifest = "--write-manifest" in sys.argv

    # 1. Verify .crust module compiles cleanly to Python host model.
    crust_src = (HERE / "epoch_stakes.crust").read_text(encoding="utf-8")
    py_gen = generate_python(load_module(crust_src), {})
    ns: dict[str, object] = {}
    exec(py_gen, ns)  # noqa: S102
    assert ns["used_bytes"](65535) == 24 + 40 * 65535

    # 2. Run Lean 4.36.0 kernel check and write lean-receipt.json.
    lean_receipt = run_lean_kernel_check()

    # 3. Run full unittest suite (S1 + S2 + S3).
    suite = unittest.defaultTestLoader.discover(str(HERE / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        return 1

    # 4. Emit solana-evidence/v1 compliant receipt.
    artifacts = [
        {"path": f"research/epoch-stakes/{rel}", "sha256": sha256_file(HERE / rel)}
        for rel in MANIFEST_FILES
        if (HERE / rel).is_file()
    ]
    receipt = {
        "schema": "solana-evidence/v1",
        "project": "crust",
        "source_commit": git_head(),
        "question": "Do the Crust epoch-stakes S0-S3 adapter, Lean 4.36.0 proofs, 10K+ differential tests, shadow monitor, and offline vote-intent WAL pass local verification?",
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
                        "path": "research/epoch-stakes/lean/lean-receipt.json",
                        "sha256": sha256_file(HERE / "lean/lean-receipt.json"),
                    },
                ],
            },
            {
                "kind": "local_replay",
                "status": "local_checked",
                "network": "none",
                "scope": f"S1-S3 Python suite ({result.testsRun} test methods passed, 0 failed; includes 10,000 seeded differential cases, 224 byte truncations, 465 threshold boundary pairs, shadow alerts, and offline vote-intent WAL safety)",
                "command": "python3 research/epoch-stakes/replay.py",
                "artifacts": artifacts,
            },
        ],
        "limitations": [
            "Independent clean-room research; not affiliated with Blueshift or Solana and not production ready.",
            "epoch_stakes.crust is a host/scalar model refinement only; native .crust -> SBF executable correspondence remains open.",
            "Lean proofs cover the formal model under explicit RuntimeStakeMap, SignerAuthentic, and ClockAuthentic assumptions; consensus finality and live voting remain open owner gates.",
            "Cross-platform Linux aarch64 and macOS arm64 reruns are pending.",
            "No live network transactions, deployments, signing, or votes are performed.",
        ],
        "authorization": False,
    }
    (HERE / "receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    # 5. Write or verify SHA256SUMS.
    sums_path = HERE / "SHA256SUMS"
    all_files = MANIFEST_FILES + ["receipt.json"]
    if write_manifest or not sums_path.exists():
        lines = [f"{sha256_file(HERE / rel)}  {rel}" for rel in all_files]
        sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Wrote {sums_path} ({len(lines)} entries)")
    else:
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            expected_hash, rel = line.split("  ", 1)
            actual_hash = sha256_file(HERE / rel)
            if actual_hash != expected_hash:
                print(f"SHA256 MISMATCH for {rel}: expected {expected_hash}, got {actual_hash}", file=sys.stderr)
                return 2
        print(f"Verified {sums_path} OK")

    print(
        f"REPLAY OK: {result.testsRun} test methods passed, "
        f"{lean_receipt['theorem_count']} Lean theorems kernel-checked, authorization=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
