#!/usr/bin/env python3
"""Deterministic generator and validator for site/amm-evidence.json.

Builds the pinned, fail-closed AMM preview evidence snapshot from exact
commit-pinned source records and SHA-256 digests. Keeps runtime, proof,
benchmark, validator, oracle, and compiler lanes strictly separated.

Usage:
    python3 scripts/generate_amm_evidence.py          # verify local pinned sources, write JSON
    python3 scripts/generate_amm_evidence.py --check  # verify committed file and browser pin
    python3 scripts/generate_amm_evidence.py --check --verify-sources  # also check local Git blobs
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "site" / "amm-evidence.json"
BROWSER_PATH = ROOT / "site" / "amm.js"

SCHEMA_ID = "crust/amm-preview-evidence/v1"
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
PINNED_URL_RE = re.compile(
    r"^https://github\.com/Solizardking/Crust/blob/[a-f0-9]{40}/[A-Za-z0-9_./-]+$"
)

ALLOWED_TOP_KEYS = frozenset({
    "schema",
    "status",
    "as_of",
    "deployed",
    "independent_review",
    "devnet_qualified",
    "mainnet_ready",
    "baseline",
    "candidate",
    "competitors",
    "tradeoffs",
    "linked",
    "proof",
    "runtime_lanes",
    "compiler_lane",
    "gates",
    "sources",
    "manifest_sha256",
})


def build_payload() -> dict:
    body = {
        "schema": SCHEMA_ID,
        "status": "author_reported_local_draft",
        "as_of": "2026-12-30",
        "deployed": False,
        "independent_review": False,
        "devnet_qualified": False,
        "mainnet_ready": False,
        "baseline": {
            "label": "Crust optimized (Arena #674, published)",
            "commit": "d03be5ccc471da7c0149c392cf87e4b7e533d8f5",
            "elf_sha256": "519adb22ae86b62f2479e4402e86918ecb4a19bdeba06787de82cdd7aeeeb381",
            "nolog": 95.5,
            "logged": 295.5,
            "init_cu": 247,
            "bytes": 3288,
            "runtime": "LiteSVM 0.18.4 (frozen 100 swaps + 5 setup + 19 fixtures)",
        },
        "candidate": {
            "label": "Crust fast AMM candidate (PR #1258 draft)",
            "commit": "4212cf3fc7e748c8502b67a126bdadfdae776685",
            "elf_sha256": "db49a71fdd74790b666ecf82c4edc00c2c794ffc94608cc2e38774e4426f8af0",
            "nolog": 67.5,
            "logged": 267.5,
            "init_cu": 248,
            "bytes": 4080,
            "runtime": "LiteSVM 0.18.4 (frozen 100 swaps + 5 setup + 19 fixtures)",
            "randomized_solders_029": 60000,
            "agave_vs_crust_bank_matches": 5105,
        },
        "competitors": [
            {
                "name": "Crust fast candidate (#1258 draft)",
                "nolog": 67.5,
                "logged": 267.5,
                "bytes": 4080,
                "abi_note": "Frozen Arena ABI; author-reported draft, unreviewed",
            },
            {
                "name": "Crust optimized (#674 baseline)",
                "nolog": 95.5,
                "logged": 295.5,
                "bytes": 3288,
                "abi_note": "Frozen Arena ABI; published baseline",
            },
            {
                "name": "Rattle (same-runtime #674)",
                "nolog": 311.82,
                "logged": 511.82,
                "bytes": 7480,
                "abi_note": "Frozen Arena ABI",
            },
            {
                "name": "Pinocchio (#674)",
                "nolog": 543.48,
                "logged": 743.48,
                "bytes": 12104,
                "abi_note": "Frozen Arena ABI",
            },
            {
                "name": "Native Rust (#674)",
                "nolog": 911.48,
                "logged": 1111.48,
                "bytes": 19344,
                "abi_note": "Frozen Arena ABI",
            },
            {
                "name": "Anchor (#674)",
                "nolog": 1799.98,
                "logged": 2099.98,
                "bytes": 102616,
                "abi_note": "Different ABI, extra log, two fixture differences",
            },
        ],
        "tradeoffs": [
            "Candidate binary is 24.1% larger (4,080 B vs 3,288 B baseline).",
            "Initialization costs +1 CU (248 vs 247 CU).",
            "Some refusal paths cost up to ~130 CU more; cold pools may see no improvement.",
            "Two required sol_log_64 syscalls consume 200 CU; non-log CU is never total transaction CU.",
            "Anchor rerun, macOS/Linux ARM64 reproduction, independent review, and hosted CI remain open.",
        ],
        "linked": {
            "pr": 1260,
            "commit": "c2275ee141ee0ea633840be76cd88945611f238b",
            "calls": 500,
            "private_market_calls": 12,
            "stale_price_limit_seconds": 30,
            "runtimes": ["agave-4.5.2", "crust-cv17", "litesvm-solders-0.29.0"],
            "receipt_sha256": "422f38fafd1287e8c04f04009fc61e6b425fda232515e12087bba408619dac3a",
            "canonical_identity": "47cd2ed3e9fcc106d7f11cf08a7ed00844928035cb4aeff65bc176a196e224f7",
            "altered_receipts_refused": 30,
            "local_lean_check": "Lean 4.36.0 check.py --lean passed locally (differences: [], path_theorems: proved); independent review still pending",
        },
        "proof": {
            "toolchain": "Lean 4.36.0",
            "checked": 79,
            "total": 96,
            "uncovered": 17,
            "uncovered_breakdown": "16 wide 128-bit division branches + 1 nonstandard account length (test-only)",
            "mutants_rejected_by_theorems": 9,
            "mutants_total": 10,
            "trust_boundary": "ELF path reader, instruction semantics/input layout, and Lean 4.36.0 kernel; not a proof of the compiler or whole runtime.",
        },
        "runtime_lanes": [
            {
                "id": "arena-litesvm",
                "title": "Frozen Arena (LiteSVM 0.18.4)",
                "scope": "100 benchmark swaps + 5 setup + 19 fixtures; no CPI settlement",
                "status": "author_draft",
                "summary": "95.50 -> 67.50 non-log CU (295.50 -> 267.50 logged CU); 4,080 B ELF",
            },
            {
                "id": "linked-receipt",
                "title": "Three-Runtime Linked Receipt (#1260)",
                "scope": "500 recorded AMM calls (Agave 4.5.2, Crust CV-17, LiteSVM) + 12 private market calls",
                "status": "local_checked",
                "summary": "0 differences across 3 runtimes; Lean 4.36.0 kernel check exited 0 locally; no live feed or consensus",
            },
            {
                "id": "cv17-replay",
                "title": "Crust CV-17 Validator Replay (#1262-#1268)",
                "scope": "168-tx local Agave 4.5.2 state replay corpus (not a voting validator)",
                "status": "author_draft",
                "summary": "167/168 matched, 0 different, 0 blocked, 1 unsupported (Memo sBPF v0); #1259 base reproduced on x86_64",
            },
            {
                "id": "percolator-m27",
                "title": "Percolator M27 Stale-Price Oracle (#1255)",
                "scope": "Private cluster rehearsal; separate from AMM curve quotes",
                "status": "no_go",
                "summary": "NO-GO as live oracle: 64/148 upstream fuzz cases still fail; stateful fuzz and ARM64 incomplete",
            },
        ],
        "compiler_lane": {
            "pr": 1263,
            "commit": "0940910406",
            "baseline_ms": 5433.4,
            "candidate_ms": 3045.9,
            "note": "Host wall-clock compile time only; produces byte-identical ELF. Never mixed with on-chain CU.",
        },
        "gates": [
            {"name": "Local integer model parity (JS vs Python Arena oracle)", "state": "local_passed"},
            {"name": "Lean 4.36.0 scoped path check (79/96 paths)", "state": "local_passed"},
            {"name": "Complete 96/96 path proof + ARM64 reproduction", "state": "pending"},
            {"name": "Independent external review (e.g. Webski101)", "state": "pending"},
            {"name": "Devnet test deployment qualification", "state": "not_qualified"},
            {"name": "Mainnet / live trading / real funds", "state": "no_go"},
        ],
        "sources": [
            {
                "label": "Published frozen baseline (Arena #674)",
                "url": "https://github.com/Solizardking/Crust/blob/d03be5ccc471da7c0149c392cf87e4b7e533d8f5/benchmarks/amm-arena/results/lanes/crust_optimized.json",
                "sha256": "e81e5f54e5d59a5071af710afb09aaf13fcda35bf44820e1e26909302a416f4d",
            },
            {
                "label": "Candidate frozen receipt (PR #1258)",
                "url": "https://github.com/Solizardking/Crust/blob/4212cf3fc7e748c8502b67a126bdadfdae776685/benchmarks/amm-arena/fast/results/litesvm-0.18.4.json",
                "sha256": "31420f4022b63d563e659dd6505bc40594764c2dacc0a8bdd4948d6b51553f4d",
            },
            {
                "label": "Three-runtime linked receipt (PR #1260)",
                "url": "https://github.com/Solizardking/Crust/blob/c2275ee141ee0ea633840be76cd88945611f238b/research/linked-receipt/receipt.json",
                "sha256": "422f38fafd1287e8c04f04009fc61e6b425fda232515e12087bba408619dac3a",
            },
            {
                "label": "Candidate proof & limitations (PR #1258)",
                "url": "https://github.com/Solizardking/Crust/blob/4212cf3fc7e748c8502b67a126bdadfdae776685/benchmarks/amm-arena/fast/README.md",
                "sha256": "8b4055f093e78523505afb94fd921d4116743b1a6e9e0943fe3acb36c7108215",
            },
        ],
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    body["manifest_sha256"] = hashlib.sha256(canonical).hexdigest()
    return body


def validate_payload(data: dict) -> None:
    if not isinstance(data, dict):
        raise ValueError("Evidence payload must be a JSON object.")
    extra = set(data.keys()) - ALLOWED_TOP_KEYS
    missing = ALLOWED_TOP_KEYS - set(data.keys())
    if extra:
        raise ValueError(f"Unknown top-level keys: {sorted(extra)}")
    if missing:
        raise ValueError(f"Missing required keys: {sorted(missing)}")
    if data["schema"] != SCHEMA_ID:
        raise ValueError(f"Unexpected schema: {data['schema']!r}")
    if data["status"] != "author_reported_local_draft":
        raise ValueError(f"Unexpected status: {data['status']!r}")
    for flag in ("deployed", "independent_review", "devnet_qualified", "mainnet_ready"):
        if data[flag] is not False:
            raise ValueError(f"{flag} must be false in preview evidence.")
    if not SHA256_RE.match(data["manifest_sha256"]):
        raise ValueError("Invalid manifest_sha256.")
    body_without_digest = {k: v for k, v in data.items() if k != "manifest_sha256"}
    expected_digest = hashlib.sha256(
        json.dumps(body_without_digest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if data["manifest_sha256"] != expected_digest:
        raise ValueError("manifest_sha256 mismatch.")
    for s in data["sources"]:
        if not PINNED_URL_RE.match(s.get("url", "")):
            raise ValueError(f"Unpinned source URL: {s.get('url')!r}")
        if not SHA256_RE.match(s.get("sha256", "")):
            raise ValueError(f"Invalid source SHA-256: {s.get('sha256')!r}")
    if data["proof"]["checked"] + data["proof"]["uncovered"] != data["proof"]["total"]:
        raise ValueError("Proof path counts do not sum to total.")
    if not (0 <= data["candidate"]["nolog"] <= data["baseline"]["nolog"]):
        raise ValueError("Invalid CU bounds.")


def render_json(data: dict) -> str:
    validate_payload(data)
    return json.dumps(data, indent=2) + "\n"


def validate_browser_pin(raw: bytes) -> None:
    """Never regenerate the browser trust anchor from an unchecked snapshot."""
    candidates = re.findall(
        r'^const EXPECTED_EVIDENCE_SHA256 = "([a-f0-9]{64})";$',
        BROWSER_PATH.read_text(encoding="utf-8"),
        flags=re.MULTILINE,
    )
    if len(candidates) != 1 or hashlib.sha256(raw).hexdigest() != candidates[0]:
        raise ValueError("Generated evidence does not match independently pinned browser SHA-256.")


def read_pinned_blob(revision: str, path: str) -> bytes:
    try:
        return subprocess.check_output(
            ["git", "show", f"{revision}:{path}"], cwd=ROOT, stderr=subprocess.PIPE,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError(f"Missing pinned source {revision}:{path}; fetch its reviewed ref first.") from exc


def verify_pinned_sources(data: dict) -> None:
    """Read immutable Git blobs from the local object database, without fetching."""
    validate_payload(data)
    blobs = []
    for source in data["sources"]:
        ref = source["url"].split("/blob/", 1)[1]
        revision, path = ref.split("/", 1)
        raw = read_pinned_blob(revision, path)
        if hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError(f"Pinned source digest mismatch: {revision}:{path}")
        blobs.append(raw)

    for source, measure in zip(blobs[:2], (data["baseline"], data["candidate"])):
        receipt = json.loads(source)
        for displayed, actual in (
            ("nolog", "swap_mean_nolog_cu"), ("logged", "swap_mean_cu"),
            ("bytes", "elf_bytes"), ("init_cu", "init_cu"),
        ):
            if measure[displayed] != receipt[actual]:
                raise ValueError(f"Displayed {displayed} does not match pinned receipt.")
    linked = json.loads(blobs[2])
    if (data["linked"]["calls"] != len(linked["amm"]["calls"])
            or data["linked"]["private_market_calls"] != len(linked["price"]["calls"])
            or data["linked"]["stale_price_limit_seconds"] != int(linked["price"]["limit_seconds"])):
        raise ValueError("Displayed linked counts or price limit do not match pinned receipt.")
    if (data["candidate"]["elf_sha256"]
            != linked["amm"]["files"]["benchmarks/amm-arena/fast/crust_fast_amm.so"]):
        raise ValueError("Candidate ELF digest does not match the pinned linked receipt.")
    baseline = data["baseline"]["commit"]
    candidate = data["candidate"]["commit"]
    for name, row in zip(("rattle_35110d3c", "pinocchio", "native_rust", "anchor"), data["competitors"][2:]):
        receipt = json.loads(read_pinned_blob(baseline, f"benchmarks/amm-arena/results/lanes/{name}.json"))
        for displayed, actual in (
            ("nolog", "swap_mean_nolog_cu"), ("logged", "swap_mean_cu"), ("bytes", "elf_bytes"),
        ):
            if row[displayed] != receipt[actual]:
                raise ValueError(f"Displayed {name} {displayed} does not match pinned receipt.")
    for revision, path, measure in (
        (baseline, "benchmarks/amm-arena/artifacts/crust_optimized_amm.so", data["baseline"]),
        (candidate, "benchmarks/amm-arena/fast/crust_fast_amm.so", data["candidate"]),
    ):
        raw = read_pinned_blob(revision, path)
        if len(raw) != measure["bytes"] or hashlib.sha256(raw).hexdigest() != measure["elf_sha256"]:
            raise ValueError(f"ELF identity mismatch: {revision}:{path}")
    print(f"OK: verified {len(blobs)} cited Git blob digests, four additional competitor receipt rows, "
          "two exact ELFs, and displayed baseline/candidate/linked fields.")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="Verify committed JSON matches generator.")
    parser.add_argument("--verify-sources", action="store_true", help="Verify immutable Git blobs from local objects, before generating/checking.")
    args = parser.parse_args()
    data = build_payload()
    expected = render_json(data)
    validate_browser_pin(expected.encode("utf-8"))
    if args.verify_sources or not args.check:
        verify_pinned_sources(data)
    if args.check:
        if not OUT_PATH.exists():
            print(f"MISSING: {OUT_PATH}", file=sys.stderr)
            return 1
        actual = OUT_PATH.read_bytes()
        validate_browser_pin(actual)
        validate_payload(json.loads(actual))
        if actual != expected.encode("utf-8"):
            print(f"DRIFT: {OUT_PATH} does not match scripts/generate_amm_evidence.py", file=sys.stderr)
            return 1
        print(f"OK: {OUT_PATH} matches deterministic generator (manifest {json.loads(actual)['manifest_sha256'][:16]}...)")
        return 0
    OUT_PATH.write_bytes(expected.encode("utf-8"))
    print(f"Wrote {OUT_PATH} (manifest {json.loads(expected)['manifest_sha256'][:16]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
