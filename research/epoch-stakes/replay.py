#!/usr/bin/env python3
"""Deterministic local replay, evidence receipt generator, and SHA256SUMS verifier."""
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
    "epoch_stakes.crust",
    "epoch_stakes/__init__.py",
    "epoch_stakes/schema.py",
    "epoch_stakes/adapter.py",
    "epoch_stakes/reference.py",
    "tests/test_s1_adapter.py",
    "replay.py",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_head() -> str:
    out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()
    return out


def main() -> int:
    write_manifest = "--write-manifest" in sys.argv

    # 1. Verify .crust module compiles cleanly to Python host model.
    crust_src = (HERE / "epoch_stakes.crust").read_text(encoding="utf-8")
    py_gen = generate_python(load_module(crust_src), {})
    ns: dict[str, object] = {}
    exec(py_gen, ns)  # noqa: S102
    assert ns["used_bytes"](65535) == 24 + 40 * 65535

    # 2. Run unittest suite.
    suite = unittest.defaultTestLoader.discover(str(HERE / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        return 1

    # 3. Emit solana-evidence/v1 compliant receipt (authorization is always false).
    artifacts = []
    for rel in MANIFEST_FILES:
        p = HERE / rel
        if p.is_file():
            artifacts.append(
                {"path": f"research/epoch-stakes/{rel}", "sha256": sha256_file(p)}
            )

    receipt = {
        "schema": "solana-evidence/v1",
        "project": "crust",
        "source_commit": git_head(),
        "question": "Does the independent Crust epoch-stakes S0/S1 read-only adapter pass structural, semantic, differential, and negative-control checks?",
        "evidence": [
            {
                "kind": "local_replay",
                "status": "local_checked",
                "network": "none",
                "scope": f"S0/S1 read-only adapter + .crust scalar model ({result.testsRun} test methods passed, 0 failed; upstream 2db3670bda2de58e4b90d52e513186f20f2ecadd 93/93 tests checked in isolated lab)",
                "command": "python3 research/epoch-stakes/replay.py",
                "artifacts": artifacts,
            }
        ],
        "limitations": [
            "Independent clean-room research; not affiliated with Blueshift or Solana and not production ready.",
            "epoch_stakes.crust is a host/scalar model refinement only, not native SBF executable correspondence.",
            "Canonical validation does not establish Solana runtime Clock/epoch, sol_get_epoch_stake, or consensus finality.",
            "No live network transactions, deployments, signing, or votes are performed.",
        ],
        "authorization": False,
    }
    receipt_path = HERE / "receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # 4. Write or verify SHA256SUMS.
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

    print(f"REPLAY OK: {result.testsRun} tests passed, authorization=False")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
