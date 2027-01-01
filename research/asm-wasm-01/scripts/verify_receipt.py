"""Standalone verification of the deterministic receipt's file hashes."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
receipt = json.loads((ROOT / "results/deterministic-receipt.json").read_text())
errors = []
for rel, expected in receipt["artifacts"].items():
    path = ROOT / rel
    if not path.is_file():
        errors.append(f"missing: {rel}")
        continue
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected:
        errors.append(f"hash mismatch: {rel}")
if errors:
    raise SystemExit("\n".join(errors))
print(f"receipt verified: {len(receipt['artifacts'])} file hashes match")
