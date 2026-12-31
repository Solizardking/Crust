#!/usr/bin/env python3
"""Deterministic offline replay, benchmark (p50/p95/p99), Lean axiom audit, and SHA256SUMS generator."""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import time
import tracemalloc

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from defai_connect.adapters import TrustedConnectManifest, UPSTREAM_PINS
from defai_connect.pipeline import build_unsigned_action_preview
from defai_connect.schema import RefusalError, canonical_json_bytes, sha256_hex
from defai_connect.verifier import verify_connect_envelope

FIX = ROOT / "fixtures"
AGAVE_FX_PATH = ROOT.parent / "crust-das" / "fixtures" / "local_agave_fixture.json"


def _percentile(samples_ms: list[float], q: float) -> float:
    s = sorted(samples_ms)
    idx = min(len(s) - 1, max(0, math.ceil((q / 100.0) * len(s)) - 1))
    return round(s[idx], 3)


def _stats(samples_ms: list[float]) -> dict[str, float]:
    return {
        "n": len(samples_ms),
        "p50_ms": _percentile(samples_ms, 50),
        "p95_ms": _percentile(samples_ms, 95),
        "p99_ms": _percentile(samples_ms, 99),
        "min_ms": round(min(samples_ms), 3),
        "max_ms": round(max(samples_ms), 3),
    }


def verify_fixtures() -> dict[str, dict]:
    manifest = json.loads((FIX / "FIXTURE-MANIFEST.json").read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for fname, meta in sorted(manifest["files"].items()):
        p = FIX / fname
        actual = sha256_hex(p.read_bytes())
        if actual != meta["sha256"]:
            raise RuntimeError(f"Fixture hash mismatch: {fname}")
        out[fname] = {"bytes": p.stat().st_size, "sha256": actual, "verified": True}
    return out


def run_benchmarks() -> dict:
    d = json.loads((FIX / "trusted_manifest.json").read_text(encoding="utf-8"))
    manifest = TrustedConnectManifest(
        manifest_id=d["manifest_id"],
        expected_cluster=d["expected_cluster"],
        genesis_hash=d["genesis_hash"],
        checkpoint_slot=int(d["checkpoint_slot"]),
        das_index_root=d["das_index_root"],
        das_min_trust_level=d["das_min_trust_level"],
        policy_id=d["policy_id"],
        policy_version=d["policy_version"],
        policy_digest=d["policy_digest"],
        allowed_programs=frozenset(d["allowed_programs"]),
        allowed_mints=frozenset(d["allowed_mints"]),
        allowed_owners=frozenset(d["allowed_owners"]),
        trusted_artifact_sha256=dict(d["trusted_artifact_sha256"]),
        allowed_oracle_sources=frozenset(d["allowed_oracle_sources"]),
        runtime_slot=int(d["runtime_slot"]),
        runtime_ts=int(d["runtime_ts"]),
    )
    das_fx = json.loads(AGAVE_FX_PATH.read_text(encoding="utf-8"))
    req = json.loads((FIX / "sample_request_delegate.json").read_text(encoding="utf-8"))
    native_del = json.loads((FIX / "native_stake_delegate.json").read_text(encoding="utf-8"))
    price_fresh = json.loads((FIX / "percolator_m30_fresh.json").read_text(encoding="utf-8"))
    priv_bundle = json.loads((FIX / "privacy_membership_bundle.json").read_text(encoding="utf-8"))

    # Accepted plan generation (25 runs — includes full SQLite DAS index replay)
    tracemalloc.start()
    plan_accept_ms: list[float] = []
    env = None
    for i in range(25):
        r = copy.deepcopy(req)
        r["invocation_id"] = f"bench-acc-{i:03d}"
        t0 = time.perf_counter()
        env = build_unsigned_action_preview(
            request=r,
            manifest=manifest,
            das_fixture=das_fx,
            native_fixture=native_del,
            price_fixture=price_fresh,
            privacy_bundle=priv_bundle,
        )
        plan_accept_ms.append((time.perf_counter() - t0) * 1000.0)
    assert env is not None

    # Refused plan generation (50 runs — stale price)
    stale_price = copy.deepcopy(price_fresh)
    stale_price["sources"][0]["published_ts"] = manifest.runtime_ts - 60
    plan_refuse_ms: list[float] = []
    for i in range(25):
        r = copy.deepcopy(req)
        r["invocation_id"] = f"bench-ref-{i:03d}"
        t0 = time.perf_counter()
        try:
            build_unsigned_action_preview(
                request=r,
                manifest=manifest,
                das_fixture=das_fx,
                native_fixture=native_del,
                price_fixture=stale_price,
            )
            raise RuntimeError("expected stale price refusal")
        except RefusalError:
            pass
        plan_refuse_ms.append((time.perf_counter() - t0) * 1000.0)

    # Receipt/envelope validation (200 runs accepted, 200 runs refused tampered)
    verify_accept_ms: list[float] = []
    for _ in range(200):
        t0 = time.perf_counter()
        vr = verify_connect_envelope(env, manifest)
        assert vr.ok
        verify_accept_ms.append((time.perf_counter() - t0) * 1000.0)

    tampered = copy.deepcopy(env)
    tampered["unsigned_preview"]["action"]["amountBaseUnits"] = 1
    verify_refuse_ms: list[float] = []
    for _ in range(200):
        t0 = time.perf_counter()
        vr = verify_connect_envelope(tampered, manifest)
        assert not vr.ok
        verify_refuse_ms.append((time.perf_counter() - t0) * 1000.0)

    _, peak_mem_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return {
        "sample_envelope_digest": env["envelope_digest"],
        "sample_preview_digest": env["preview_digest"],
        "sample_envelope_bytes": len(canonical_json_bytes(env)),
        "peak_python_traced_memory_bytes": peak_mem_bytes,
        "plan_generation_accepted": _stats(plan_accept_ms),
        "plan_generation_refused_stale_price": _stats(plan_refuse_ms),
        "envelope_verification_accepted": _stats(verify_accept_ms),
        "envelope_verification_refused_tampered": _stats(verify_refuse_ms),
    }


def check_lean() -> dict:
    lean_dir = ROOT / "lean"
    t0 = time.perf_counter()
    b = subprocess.run(["lake", "build"], cwd=lean_dir, capture_output=True, text=True, timeout=180)
    if b.returncode != 0:
        raise RuntimeError(f"lake build failed:\n{b.stdout}\n{b.stderr}")
    build_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    t1 = time.perf_counter()
    ax = subprocess.run(["lake", "env", "lean", "DefaiConnect/CheckAxioms.lean"], cwd=lean_dir, capture_output=True, text=True, timeout=120)
    if ax.returncode != 0:
        raise RuntimeError(f"CheckAxioms failed:\n{ax.stdout}\n{ax.stderr}")
    check_ms = round((time.perf_counter() - t1) * 1000.0, 2)

    ver = subprocess.run(["lean", "--version"], cwd=lean_dir, capture_output=True, text=True, timeout=30).stdout.strip()
    theorems = []
    for line in ax.stdout.splitlines():
        line = line.strip()
        if line.startswith("'DefaiConnect."):
            name = line.split("'")[1]
            if "does not depend on any axioms" in line:
                axioms: list[str] = []
            elif "depends on axioms:" in line:
                axioms = [a.strip() for a in line.split("[", 1)[1].rstrip("]").split(",") if a.strip()]
            else:
                axioms = ["unknown"]
            theorems.append({"theorem": name, "axioms": axioms})

    return {
        "lean_version": ver,
        "build_ms": build_ms,
        "axiom_check_ms": check_ms,
        "theorem_count": len(theorems),
        "theorems": theorems,
    }


def write_sha256sums() -> int:
    files: list[Path] = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel == "SHA256SUMS" or "/.lake/" in f"/{rel}" or "/__pycache__/" in f"/{rel}" or rel.startswith(".lake/"):
            continue
        files.append(p)
    lines = [f"{sha256_hex(p.read_bytes())}  {p.relative_to(ROOT).as_posix()}" for p in files]
    (ROOT / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(lines)


def main() -> None:
    fixtures = verify_fixtures()
    benchmarks = run_benchmarks()
    lean_info = check_lean()

    receipt = {
        "schema_version": "crust/defai-connect-replay-receipt/v1",
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python_version": platform.python_version(),
        "upstream_pins": UPSTREAM_PINS,
        "fixtures": fixtures,
        "benchmarks": benchmarks,
        "lean": lean_info,
        "not_run_on_this_host": [
            "Mac ARM64 Agave 4.5.2 local validator capture & replay (owner-only)",
            "Devnet live rehearsal / wallet signing / transaction broadcast (requires separate owner approval)",
            "Mainnet execution / custody / production oracle licensing",
        ],
    }
    (ROOT / "receipt-das-v2.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    n_files = write_sha256sums()
    print(f"Replay OK: {lean_info['theorem_count']} Lean theorems, {n_files} files hashed in SHA256SUMS")
    print(json.dumps(benchmarks, indent=2))


if __name__ == "__main__":
    main()
