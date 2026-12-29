"""Regenerate the committed conformance fixtures deterministically.

Usage:  python3 -m conformance.generate_fixtures
Writes one JSON file per case under conformance/fixtures/. Running it
twice with unchanged core semantics produces byte-identical files.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from conformance.cases import build_cases

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"


def main():
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    for case in build_cases():
        path = FIXTURE_DIR / f"{case['case_id']}.json"
        path.write_text(json.dumps(case, indent=2, sort_keys=True) + "\n")
        print(f"wrote {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
