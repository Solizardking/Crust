"""Offline verifier for PO-LIFE-01 expected state records and SHA-256 checksums."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from lifecycle_model import build_expected_records, canonical_json

ROOT = Path(__file__).resolve().parent
RECORDS_PATH = ROOT / "expected_state_records.json"
CHECKSUMS_PATH = ROOT / "checksums.sha256"
EXPECTED_MANIFEST_FILES = (
    "CHECKLIST.md",
    "README.md",
    "expected_state_records.json",
    "lifecycle_model.py",
    "test_lifecycle.py",
    "verify_lifecycle.py",
)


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


def verify_checksums(checksums_path: Path = CHECKSUMS_PATH, base_dir: Path = ROOT) -> None:
    """Enforce exactly six unique manifest files and verify every SHA-256 digest."""
    lines = [
        line.strip()
        for line in checksums_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not lines:
        raise SystemExit("ERROR: checksums.sha256 is empty")

    seen: set[str] = set()
    for line in lines:
        if "  " not in line:
            raise SystemExit(f"ERROR: malformed checksum line: {line}")
        digest, rel = line.split("  ", 1)
        if rel in seen:
            raise SystemExit(f"ERROR: duplicate manifest entry: {rel}")
        seen.add(rel)
        if rel not in EXPECTED_MANIFEST_FILES:
            raise SystemExit(f"ERROR: unexpected manifest entry: {rel}")
        target = base_dir / rel
        if not target.exists():
            raise SystemExit(f"ERROR: missing checksum target {rel}")
        actual = sha256_file(target)
        if actual != digest:
            raise SystemExit(f"ERROR: checksum mismatch for {rel}: {actual} != {digest}")

    missing = sorted(set(EXPECTED_MANIFEST_FILES) - seen)
    if missing:
        raise SystemExit(f"ERROR: omitted manifest entries: {missing}")
    if len(seen) != 6:
        raise SystemExit(f"ERROR: expected exactly 6 unique manifest files, got {len(seen)}")


def main() -> None:
    verify_records()
    verify_checksums()
    print(
        f"PO-LIFE-01 VERIFY OK: 7 stages, 7 negative controls, "
        f"{len(EXPECTED_MANIFEST_FILES)} unique manifest files matched."
    )


if __name__ == "__main__":
    main()
