#!/usr/bin/env python3
"""Assemble crust_receipt.json and SHA256SUMS from the deterministic artifacts."""
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
ARTIFACTS = [
    "oracle_freshness.crust",
    "oracle_freshness.compact.crust",
    "oracle_freshness.compiled.py",
    "oracle_freshness.ir.json",
    "make_fixtures.py",
    "fixtures.json",
    "check_pl01.py",
    "results.json",
    "check.log",
    "compile_py.log",
    "compile_ir.log",
    "fixtures.log",
    "verify.log",
    "REPORT.md",
    "run.sh",
    "build_receipt.py",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sh(cmd, cwd=ROOT):
    return subprocess.check_output(cmd, cwd=cwd, text=True).strip()


hashes = {name: sha256(HERE / name) for name in ARTIFACTS if (HERE / name).exists()}
(HERE / "SHA256SUMS").write_text(
    "".join(f"{digest}  {name}\n" for name, digest in sorted(hashes.items())))

receipt = {
    "slot": "PL-01",
    "issue": "https://github.com/Solizardking/Crust/issues/471",
    "activation": "https://github.com/Solizardking/Crust/issues/471#issuecomment-8067973784",
    "claim_confirmation": "https://github.com/Solizardking/Crust/issues/471#issuecomment-8078103194",
    "contributor": "caballian",
    "pinned_crust_revision": "b1708207fa6317869c295c56e04ddb57e74175e1",
    "pinned_upstream_revision": "8504f03c9fceba94c1f2bf6dcb0d2b74b3236329",
    "pinned_upstream_source": {
        "path": "Percolator/Oracles/Audit/PriceFromTheFeed.lean",
        "git_blob_sha": "768d224410c8e0728172a2d45382032a108b712c",
    },
    "commands": [
        "python3 -m crustcli check oracle_freshness.crust",
        "python3 -m crustcli compact oracle_freshness.crust",
        "python3 -m crustcli compile --target python oracle_freshness.crust --out oracle_freshness.compiled.py",
        "python3 -m crustcli compile --target ir-json oracle_freshness.crust --out oracle_freshness.ir.json",
        "python3 make_fixtures.py",
        "python3 check_pl01.py --crust-module oracle_freshness.compiled.py",
    ],
    "tool_versions": {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "lean": sh(["lean", "--version"]).splitlines()[-1],
        "crustcli_check": (HERE / "check.log").read_text().strip(),
    },
    "results": {
        "cases_passed": json.loads((HERE / "results.json").read_text())["passed"],
        "cases_total": json.loads((HERE / "results.json").read_text())["case_count"],
        "lemma_failures": len(json.loads((HERE / "results.json").read_text())["lemma_checks"]["failures"]),
        "negative_controls_detected": json.loads((HERE / "results.json").read_text())["negative_controls_detected"],
    },
    "artifact_sha256": hashes,
}
(HERE / "crust_receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
print("receipt written;", len(hashes), "artifact hashes")
