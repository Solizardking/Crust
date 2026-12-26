# SPDX-License-Identifier: Apache-2.0
"""Independent checker for the IMP-05 static paper-only evidence view.

Stdlib only. Imports nothing from this pack, so it can audit the committed
showcase without trusting the replay code that produced it. Paper-only:
reads fictional fixtures and committed evidence, makes no network calls,
and places no orders. This is independent research with no affiliation
or partnership with Imperial, and no personalized recommendations.

Usage (from the repository root, Python 3.10+):
    python3 research/imperial-crust/python/check_evidence.py
    python3 research/imperial-crust/python/check_evidence.py --root <pack-dir>

Exit 0 and prints a deterministic digest (latency excluded) on success.
Exit 1 and prints one FAIL line per problem otherwise.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

PACK = Path(__file__).resolve().parents[1]
ALLOWLIST = re.compile(r"\s*(?://|#|<!--)\s*pragma: allowlist secret\s*(?:-->)?")
MARKET_FIELDS = (
    "mark_price", "fill_price", "verification_price", "notional_usd",
    "funding_rate_pct_per_hour", "halted", "book_age_ms", "served_at_ms",
)
REQUIRED_HTML = (
    "No affiliation or partnership with Imperial",
    "No live quotes, orders, wallets, or trade recommendations",
    "Paper-only fictional fixtures",
)


def load_json(path: Path):
    return json.loads(ALLOWLIST.sub("", path.read_text(encoding="utf-8")))


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def field_state(record: dict, key: str) -> str:
    if key not in record:
        return "absent"
    return "null" if record[key] is None else "present"


def check(root: Path) -> tuple[list[str], dict]:
    problems: list[str] = []
    evidence = load_json(root / "showcase" / "evidence.json")
    html = (root / "showcase" / "index.html").read_text(encoding="utf-8")

    if evidence.get("schema") != "crust-imp-evidence/v1":
        problems.append("evidence schema tag mismatch")
    if evidence.get("affiliation") != "none":
        problems.append("evidence affiliation is not 'none'")
    if evidence.get("live_trading") is not False:
        problems.append("evidence live_trading is not false")
    for text in REQUIRED_HTML:
        if text not in html:
            problems.append(f"showcase missing statement: {text}")
    lanes = {lane["id"]: lane["result"] for lane in evidence.get("lanes", [])}
    if lanes != {f"IMP-0{i}": "pass" for i in range(1, 6)}:
        problems.append(f"lane results not all pass: {lanes}")

    for rel, pinned in sorted(evidence.get("source_pins", {}).items()):
        target = root / rel
        if not target.is_file() or digest(target) != pinned:
            problems.append(f"source pin mismatch: {rel}")
    if len(evidence.get("source_pins", {})) != 12:
        problems.append("expected 12 source pins")

    compiler = evidence.get("compiler", {})
    receipt_for = {
        ("normalize.crust", "ir_sha256"): "receipts/normalize.ir.json",
        ("normalize.crust", "python_sha256"): "receipts/normalize.compiled.py",
        ("costs.crust", "ir_sha256"): "receipts/costs.ir.json",
        ("costs.crust", "python_sha256"): "receipts/costs.compiled.py",
        ("wide_fee.crust", "elf_sha256"): "receipts/wide_fee.so",
    }
    for (name, key), rel in sorted(receipt_for.items()):
        if compiler.get(name, {}).get(key) != digest(root / rel):
            problems.append(f"compiler hash mismatch: {name} {key}")
    elf = root / "receipts" / "wide_fee.so"
    if compiler.get("wide_fee.crust", {}).get("elf_bytes") != elf.stat().st_size:
        problems.append("wide_fee elf_bytes mismatch")

    markets = {r["record_id"]: r for r in load_json(root / "fixtures" / "markets.json")["records"]}
    if [r["record_id"] for r in evidence.get("markets", [])] != list(markets):
        problems.append("market record order/ids differ from fixture")
    for row in evidence.get("markets", []):
        record = markets[row["record_id"]]
        states = [field_state(record, key) for key in MARKET_FIELDS]
        if row["complete_fields"] != states.count("present"):
            problems.append(f"{row['record_id']} complete_fields mismatch")
        if row["nullable_or_absent"] != len(states) - states.count("present"):
            problems.append(f"{row['record_id']} nullable_or_absent mismatch")
        if row["mismatches"]:
            problems.append(f"{row['record_id']} has mismatches {row['mismatches']}")
        if row["normalized_sha256"][:16] not in html:
            problems.append(f"{row['record_id']} hash prefix missing from showcase")

    costs = [r["record_id"] for r in load_json(root / "fixtures" / "costs.json")["records"]]
    if [r["record_id"] for r in evidence.get("costs", [])] != costs:
        problems.append("cost record order/ids differ from fixture")
    for row in evidence.get("costs", []):
        if row["mismatches"]:
            problems.append(f"{row['record_id']} has mismatches {row['mismatches']}")
        if row["display_sha256"][:16] not in html:
            problems.append(f"{row['record_id']} hash prefix missing from showcase")

    manifest = {}
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([0-9a-f]{64})\s+\./(\S+)", line)
        if match:
            manifest[match.group(2)] = match.group(1)
    for rel, pinned in sorted(manifest.items()):
        target = root / rel
        if not target.is_file() or digest(target) != pinned:
            problems.append(f"SHA256SUMS mismatch: {rel}")

    stable = json.loads(json.dumps(evidence))
    for row in stable.get("markets", []) + stable.get("costs", []):
        row.pop("latency_ns", None)
    summary = {
        "manifest_entries": len(manifest),
        "source_pins": len(evidence.get("source_pins", {})),
        "markets": len(evidence.get("markets", [])),
        "costs": len(evidence.get("costs", [])),
        "evidence_sha256": digest(root / "showcase" / "evidence.json"),
        "stable_digest": sha256(
            json.dumps(stable, sort_keys=True).encode("utf-8")).hexdigest(),
    }
    return problems, summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=PACK,
                        help="imperial-crust pack directory (default: this pack)")
    args = parser.parse_args()
    problems, summary = check(args.root)
    for problem in problems:
        print("FAIL", problem)
    if problems:
        return 1
    print("evidence check ok")
    for key in sorted(summary):
        print(key, summary[key])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
