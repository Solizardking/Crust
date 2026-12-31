"""Offline verifier for PO-LIFE-01 expected state records and SHA-256 checksums."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from lifecycle_model import build_expected_records, canonical_json

ROOT = Path(__file__).resolve().parent
RECORDS_PATH = ROOT / "expected_state_records.json"
CHECKSUMS_PATH = ROOT / "checksums.sha256"


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_records() -> None:
    """Verify deterministic generation parity with expected_state_records.json."""
    expected = build_expected_records()
    recorded = json.loads(RECORDS_PATH.read_text(encoding="utf-8"))
    if canonical_json(expected) != canonical_json(recorded):
        raise SystemExit("ERROR: expected_state_records.json does not match lifecycle_model.py output")
    if len(recorded["stages"]) != 7:
        raise SystemExit(f"ERROR: expected 7 stages, got {len(recorded['stages'])}")
    if len(recorded["negative_controls"]) != 7 or not all(
        n["refused"] for n in recorded["negative_controls"]
    ):
        raise SystemExit("ERROR: negative controls did not all refuse as expected")


def verify_checksums() -> None:
    """Verify every entry in checksums.sha256 matches on-disk bytes."""
    lines = [
        line.strip()
        for line in CHECKSUMS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not lines:
        raise SystemExit("ERROR: checksums.sha256 is empty")
    for line in lines:
        digest, rel = line.split("  ", 1)
        target = ROOT / rel
        if not target.exists():
            raise SystemExit(f"ERROR: missing checksum target {rel}")
        actual = sha256_file(target)
        if actual != digest:
            raise SystemExit(f"ERROR: checksum mismatch for {rel}: {actual} != {digest}")


def main() -> None:
    verify_records()
    verify_checksums()
    print("PO-LIFE-01 VERIFY OK: 7 stages, 7 negative controls, checksums matched.")


if __name__ == "__main__":
    main()
