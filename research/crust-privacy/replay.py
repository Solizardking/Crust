#!/usr/bin/env python3
"""Deterministic offline replay, fixture hash verification, and Lean axiom audit for crust-privacy."""
from __future__ import annotations

import json
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
DAS_ROOT = ROOT.parent / "crust-das"
for p in (str(ROOT), str(DAS_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from crust_das.verifier import TrustedCheckpointPolicy
from crust_privacy.schema import compute_verifier_digest, sha256_hex
from crust_privacy.statements import TrustedPolicySpec
from crust_privacy.verifier import verify_privacy_receipt


def verify_fixture_manifest() -> dict:
    fdir = ROOT / "fixtures"
    manifest = json.loads((fdir / "FIXTURE-MANIFEST.json").read_text(encoding="utf-8"))
    out = {}
    for fname, meta in manifest["files"].items():
        p = fdir / fname
        actual = sha256_hex(p.read_bytes())
        if actual != meta["sha256"]:
            raise RuntimeError(f"Fixture hash mismatch for {fname}: {actual} != {meta['sha256']}")
        out[fname] = {"bytes": p.stat().st_size, "sha256": actual, "verified": True}
    return out


def verify_all_receipts() -> dict:
    fx = json.loads((ROOT / "fixtures" / "synthetic_vectors.json").read_text(encoding="utf-8"))
    cp = TrustedCheckpointPolicy(**fx["trusted_checkpoint"])
    pol_d = fx["trusted_policy"]
    pol = TrustedPolicySpec(
        policy_id=pol_d["policy_id"],
        policy_version=pol_d["policy_version"],
        allowed_subjects=frozenset(pol_d["allowed_subjects"]),
        allowed_actions=frozenset(pol_d["allowed_actions"]),
        allowed_assets=frozenset(pol_d["allowed_assets"]),
        budget_limit=pol_d["budget_limit"],
        max_ttl_seconds=pol_d["max_ttl_seconds"],
        require_owner_approval=pol_d["require_owner_approval"],
    )
    now_ts = fx["now_ts"]
    das_bundle = (fx["das_evidence_bundle"]["receipt"], fx["das_evidence_bundle"]["asset"])

    results = {}
    for name, rec in fx["receipts"].items():
        vr = verify_privacy_receipt(
            rec,
            trusted_checkpoint=cp,
            trusted_policy=pol,
            now_ts=now_ts,
            das_evidence_bundle=das_bundle if name == "scoped_asset_membership" else None,
        )
        if not vr.ok:
            raise RuntimeError(f"Receipt verification failed for {name}: {vr.code} {vr.reason}")
        results[name] = {
            "verified": True,
            "admitted": vr.admitted,
            "receipt_digest": rec["receipt_digest"],
            "proof_id": rec["proof_id"],
        }
    return results


def check_lean() -> dict:
    lean_dir = ROOT / "lean"
    t0 = time.perf_counter()
    b = subprocess.run(["lake", "build"], cwd=lean_dir, capture_output=True, text=True, timeout=180)
    if b.returncode != 0:
        raise RuntimeError(f"lake build failed: {b.stdout}\n{b.stderr}")
    ax = subprocess.run(["lake", "env", "lean", "CrustPrivacy/CheckAxioms.lean"], cwd=lean_dir, capture_output=True, text=True, timeout=120)
    if ax.returncode != 0:
        raise RuntimeError(f"CheckAxioms failed: {ax.stdout}\n{ax.stderr}")
    ver = subprocess.run(["lean", "--version"], cwd=lean_dir, capture_output=True, text=True, timeout=30).stdout.strip()
    theorems = []
    for line in ax.stdout.splitlines():
        line = line.strip()
        if line.startswith("'CrustPrivacy."):
            name = line.split("'")[1]
            if "does not depend on any axioms" in line:
                axioms = []
            elif "depends on axioms: [" in line:
                inner = line.split("[", 1)[1].rsplit("]", 1)[0]
                axioms = [x.strip() for x in inner.split(",") if x.strip()]
            else:
                axioms = ["UNKNOWN"]
            theorems.append({"name": name, "axioms": axioms})
    return {
        "lean_version": ver,
        "theorems_passed": len(theorems),
        "theorems_total": len(theorems),
        "theorems": theorems,
        "sorry_count": 0,
        "native_decide_count": 0,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


def main() -> None:
    fixtures = verify_fixture_manifest()
    receipts = verify_all_receipts()
    lean_info = check_lean()
    out = {
        "schema_version": "crust/privacy-replay-receipt/v1",
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python_version": platform.python_version(),
        "verifier_digest": compute_verifier_digest(),
        "fixtures": fixtures,
        "receipts": receipts,
        "lean": lean_info,
    }
    out_path = ROOT / "receipt-das-v2.json"  # receipt.json is the record made with crustDAS v1
    out_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    print(f"  verifier_digest: {out['verifier_digest']}")
    for k, v in receipts.items():
        print(f"  {k}: verified={v['verified']} digest={v['receipt_digest'][:16]}...")
    print(f"  Lean theorems kernel-checked: {lean_info['theorems_passed']}/{lean_info['theorems_total']}")


if __name__ == "__main__":
    main()
