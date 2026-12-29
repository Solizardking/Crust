#!/usr/bin/env python3
"""Offline checker for the IMP-GP-03 fictional Imperial catalog glossary.

Stdlib only, no network. Run from the repository root:
    python3 docs/i18n/id/check_imperial_catalog_glossary.py
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent


def main() -> int:
    data = json.loads((HERE / "catalog-glossary.en-id.json").read_text(encoding="utf-8"))
    glossary = (HERE / "IMPERIAL-CATALOG-GLOSSARY.en-id.md").read_text(encoding="utf-8")
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    pins = (HERE / "SOURCES-AND-PINS.md").read_text(encoding="utf-8")

    assert data["slot"] == "IMP-GP-03" and data["issue"] == 1133
    cats, terms = data["categories"], data["terms"]
    assert len(cats) >= 10, f"categories: {len(cats)}"
    assert len(terms) >= 40, f"terms: {len(terms)}"
    for pair in cats + terms:
        assert pair["en"] and pair["id"], pair
        assert pair["en"] in glossary, f"missing in glossary: {pair['en']}"
        assert pair["id"] in glossary, f"missing rendering: {pair['id']}"
    print(f"OK catalog-glossary: {len(cats)} categories, {len(terms)} terms, en/id parity")

    for token in ("IMP-GP-03", "#1133", "native", "Limitations", "AI disclosure"):
        assert token.lower() in readme.lower(), f"README missing: {token}"
    for token in ("2e68fcc7974eddd6193d73e80f40e5626185c5c5", "bounties/ledger.json", "issues/1133", "pull/1150"):
        assert token in pins, f"SOURCES-AND-PINS missing: {token}"
    print("OK docs: README + pins present, slot-referenced, disclosures included")

    # Scope guard: the removed general wallet/UI pack must not creep back.
    for name in ("UI-STRINGS.id.json", "TRANSLATION-AUDIT.md", "STYLE-GUIDE.id.md",
                 "GLOSSARY.en-id.md", "check_i18n_id.py"):
        assert not (HERE / name).exists(), f"out-of-scope file present: {name}"
    print("OK scope: no general wallet/UI localization files")
    print("OK all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
