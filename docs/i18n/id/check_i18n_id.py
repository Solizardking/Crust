#!/usr/bin/env python3
"""Offline checker for the IMP-GP-03 Indonesian (id) deliverable.

Standard library only, no network. Run from the repository root:
    python3 docs/i18n/id/check_i18n_id.py
Checks: UI-string JSON validity, en/id key parity, placeholder parity,
required sections present, and glossary section/table-row counts.
Exits 0 and prints OK lines when everything passes.
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACEHOLDER = re.compile(r"\{[a-z_]+\}")
REQUIRED_SECTIONS = {"home", "receive", "send", "activity", "settings", "errors"}


def main() -> int:
    failures = []

    data = json.loads((HERE / "UI-STRINGS.id.json").read_text(encoding="utf-8"))
    strings = data["strings"]
    missing = REQUIRED_SECTIONS - set(strings)
    if missing:
        failures.append(f"missing UI sections: {sorted(missing)}")
    total = 0
    for section, entries in strings.items():
        for key, pair in entries.items():
            total += 1
            if set(pair) != {"en", "id"}:
                failures.append(f"{section}.{key}: keys {sorted(pair)} != en/id")
                continue
            if not pair["en"].strip() or not pair["id"].strip():
                failures.append(f"{section}.{key}: empty string")
            if sorted(PLACEHOLDER.findall(pair["en"])) != sorted(
                PLACEHOLDER.findall(pair["id"])
            ):
                failures.append(f"{section}.{key}: placeholder mismatch")
    print(f"OK ui-strings: {total} en/id pairs in {len(strings)} sections")

    glossary = (HERE / "GLOSSARY.en-id.md").read_text(encoding="utf-8")
    rows = [ln for ln in glossary.splitlines() if ln.startswith("| ") and "**" in ln]
    for heading in ("## 1. Wallet", "## 2. Chain", "## 3. Bounty", "## 4. Security"):
        if heading not in glossary:
            failures.append(f"glossary missing section: {heading}")
    if len(rows) < 60:
        failures.append(f"glossary too small: {len(rows)} term rows (< 60)")
    print(f"OK glossary: {len(rows)} term rows")

    for name in ("README.md", "TRANSLATION-AUDIT.md", "STYLE-GUIDE.id.md"):
        text = (HERE / name).read_text(encoding="utf-8")
        if "IMP-GP-03" not in text:
            failures.append(f"{name}: does not reference IMP-GP-03")
    print("OK docs: README, audit, style guide present and slot-referenced")

    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        return 1
    print("OK all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
