#!/usr/bin/env python3
"""Offline checker for the PO-GP-02 glossary.

Reconciles glossary.json, manifest.json, README.md tables, divergence
references, gap classifications and SOURCE-TRAIL.md against the separately
declared expected inventory in inventory.json (17 terms x 4 providers).
Fails (exit 1) on: missing/extra/duplicate term-provider pair (including
not-defined cells), count or category mismatch, quote not a substring of its
excerpt file, excerpt checksum mismatch, manifest/glossary field mismatch,
source URL not matching the excerpt header, README table drift, divergence
reference/classification drift, gap-class drift, or source-trail drift.
Standard library only, no network. Path-independent: the package root is
resolved from this script's location unless given as argv[1].
"""
import collections
import hashlib
import json
import os
import re
import sys

GAP_CLASSES = {"used-without-definition", "not-found-in-reviewed-pages",
               "outside-documented-scope"}
DIVERGENCE_CLASSES = {"naming difference", "scope difference",
                      "genuine conflict", "unresolved"}


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def check(root):
    errors = []
    glossary = load_json(os.path.join(root, "glossary.json"))
    manifest = load_json(os.path.join(root, "manifest.json"))
    inventory = load_json(os.path.join(root, "inventory.json"))
    readme = read_text(os.path.join(root, "README.md"))
    trail = read_text(os.path.join(root, "SOURCE-TRAIL.md"))
    entries = glossary["entries"]

    inv_terms = inventory["terms"]
    inv_providers = inventory["providers"]
    expected = inventory["expected"]
    term_category = {t["term"]: t["category"] for t in inv_terms}
    expected_pairs = {(t["term"], p) for t in inv_terms for p in inv_providers}

    if glossary.get("terms") != inv_terms:
        errors.append("glossary terms differ from inventory terms")
    if glossary.get("providers") != inv_providers:
        errors.append("glossary providers differ from inventory providers")

    # --- glossary entries vs expected inventory (every pair exactly once) ---
    seen = collections.Counter()
    by_pair = {}
    for e in entries:
        key = (e["term"], e["provider"])
        seen[key] += 1
        by_pair[key] = e
        if e.get("category") != term_category.get(e["term"]):
            errors.append(f"category mismatch: {key[0]} / {key[1]}")
    for key, n in seen.items():
        if n > 1:
            errors.append(f"duplicate entry: {key[0]} / {key[1]}")
    for key in sorted(expected_pairs - set(seen)):
        errors.append(f"missing entry: {key[0]} / {key[1]}")
    for key in sorted(set(seen) - expected_pairs):
        errors.append(f"unexpected entry: {key[0]} / {key[1]}")

    defined = [e for e in entries if e["status"] == "defined"]
    not_defined = [e for e in entries if e["status"] == "not_defined"]
    if len(entries) != expected["entries"]:
        errors.append(f"entry count {len(entries)} != expected {expected['entries']}")
    if len(defined) != expected["defined"]:
        errors.append(f"defined count {len(defined)} != expected {expected['defined']}")
    if len(not_defined) != expected["not_defined"]:
        errors.append(
            f"not-defined count {len(not_defined)} != expected {expected['not_defined']}")
    for p in inv_providers:
        n = sum(1 for e in defined if e["provider"] == p)
        if n != expected["per_provider_defined"][p]:
            errors.append(f"defined count for {p}: {n} != {expected['per_provider_defined'][p]}")
    cat_terms = collections.Counter(t["category"] for t in inv_terms)
    if dict(cat_terms) != expected["per_category_terms"]:
        errors.append(f"category term totals {dict(cat_terms)} != {expected['per_category_terms']}")
    for c, want in expected["per_category_defined"].items():
        n = sum(1 for e in defined if e["category"] == c)
        if n != want:
            errors.append(f"defined count for category {c}: {n} != {want}")

    # --- gap classification ---
    gap_counts = collections.Counter()
    for e in entries:
        key = f"{e['term']} / {e['provider']}"
        if e["status"] == "not_defined":
            if e.get("gap_class") not in GAP_CLASSES:
                errors.append(f"invalid gap_class for {key}: {e.get('gap_class')!r}")
            else:
                gap_counts[e["gap_class"]] += 1
            if not e.get("gap_aliases_checked"):
                errors.append(f"missing gap aliases checked: {key}")
            # README gap table must carry this pair + class
            if f"| `{e['term']}` | {e['provider']} | {e.get('gap_class')} |" not in readme:
                errors.append(f"README gap table missing/drifted: {key}")
        elif e.get("gap_class") is not None:
            errors.append(f"defined entry carries gap_class: {key}")
    if dict(gap_counts) != expected["gap_classes"]:
        errors.append(f"gap class totals {dict(gap_counts)} != {expected['gap_classes']}")

    # --- quotes, excerpt files, source URL vs excerpt header ---
    excerpt_text = {}
    for e in entries:
        key = (e["term"], e["provider"])
        path = os.path.join(root, e["excerpt_file"])
        if not os.path.isfile(path):
            errors.append(f"missing excerpt file: {e['excerpt_file']} ({key[0]} / {key[1]})")
            continue
        if e["excerpt_file"] not in excerpt_text:
            excerpt_text[e["excerpt_file"]] = read_text(path)
        text = excerpt_text[e["excerpt_file"]]
        if e["status"] == "defined":
            if not e.get("source_url"):
                errors.append(f"missing source_url: {key[0]} / {key[1]}")
            elif f"- Source URL: {e['source_url']}" not in text:
                errors.append(
                    f"source_url does not match excerpt header: {key[0]} / {key[1]}")
            if not e.get("quote"):
                errors.append(f"missing quote: {key[0]} / {key[1]}")
            elif e["quote"] not in text:
                errors.append(
                    f"quote not in excerpt file: {key[0]} / {key[1]} ({e['excerpt_file']})")

    # --- manifest vs glossary + inventory + checksums ---
    manifest_seen = collections.Counter()
    for m in manifest:
        key = (m["term"], m["provider"])
        manifest_seen[key] += 1
        e = by_pair.get(key)
        if e is None:
            errors.append(f"manifest entry not in glossary: {key[0]} / {key[1]}")
            continue
        for field in ("status", "source_url", "page_revision", "retrieved",
                      "gap_class", "excerpt_file"):
            if m.get(field) != e.get(field):
                errors.append(
                    f"manifest/glossary {field} mismatch: {key[0]} / {key[1]}")
        path = os.path.join(root, m["excerpt_file"])
        if not os.path.isfile(path):
            errors.append(f"manifest excerpt missing: {m['excerpt_file']} ({key[0]} / {key[1]})")
            continue
        with open(path, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        if digest != m["excerpt_sha256"]:
            errors.append(f"checksum mismatch: {m['excerpt_file']} ({key[0]} / {key[1]})")
    for key, n in manifest_seen.items():
        if n > 1:
            errors.append(f"duplicate manifest entry: {key[0]} / {key[1]}")
    for key in sorted(expected_pairs - set(manifest_seen)):
        errors.append(f"missing manifest entry: {key[0]} / {key[1]}")
    for key in sorted(set(manifest_seen) - expected_pairs):
        errors.append(f"unexpected manifest entry: {key[0]} / {key[1]}")

    # --- README glossary tables vs glossary.json ---
    readme_rows = {}
    current_term = None
    for line in readme.splitlines():
        heading = re.match(r"#### .*`([^`]+)`", line)
        if heading:
            current_term = heading.group(1)
            continue
        if re.match(r"#{1,3} ", line):
            current_term = None
            continue
        if current_term and line.startswith("| "):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and cells[0] in inv_providers:
                readme_rows.setdefault((current_term, cells[0]), []).append(line)
    for e in entries:
        key = (e["term"], e["provider"])
        rows = readme_rows.get(key, [])
        if len(rows) != 1:
            errors.append(
                f"README table row count for {key[0]} / {key[1]}: {len(rows)} != 1")
            continue
        row = rows[0]
        status_word = "defined" if e["status"] == "defined" else "not defined"
        if f"| {e['provider']} | {status_word}" not in row:
            errors.append(f"README table status drift: {key[0]} / {key[1]}")
        if e["status"] == "defined":
            if e["summary"] not in row:
                errors.append(f"README table summary drift: {key[0]} / {key[1]}")
            if e["quote"].replace("|", "\\|") not in row:
                errors.append(f"README table quote drift: {key[0]} / {key[1]}")
            if e["source_url"] not in row:
                errors.append(f"README table source drift: {key[0]} / {key[1]}")
        else:
            if "Not defined in the pages fetched for this provider." not in row:
                errors.append(f"README table summary drift: {key[0]} / {key[1]}")
            if e["excerpt_file"] not in row:
                errors.append(f"README table source drift: {key[0]} / {key[1]}")
    for key in sorted(set(readme_rows) - expected_pairs):
        errors.append(f"unexpected README table row: {key[0]} / {key[1]}")

    # --- divergences: references exist, README carries id + classification ---
    div_counts = collections.Counter()
    for d in inventory["divergences"]:
        if d["classification"] not in DIVERGENCE_CLASSES:
            errors.append(f"invalid divergence classification: {d['id']}")
        div_counts[d["classification"]] += 1
        for ref in d["refs"]:
            if (ref["term"], ref["provider"]) not in by_pair:
                errors.append(
                    f"divergence {d['id']} references unknown pair "
                    f"{ref['term']} / {ref['provider']}")
        if f"### {d['id']}." not in readme or d["classification"] not in readme:
            errors.append(f"README divergence section missing/drifted: {d['id']}")
        heading = re.search(rf"^### {d['id']}\..*$", readme, re.M)
        if heading and d["classification"] not in heading.group(0):
            errors.append(
                f"README divergence {d['id']} heading lacks classification "
                f"{d['classification']!r}")
    if dict(div_counts) != expected["divergence_classes"]:
        errors.append(
            f"divergence class totals {dict(div_counts)} != {expected['divergence_classes']}")

    # --- source trail vs inventory sources + file bytes ---
    for s in inventory["sources"]:
        path = os.path.join(root, s["excerpt_file"])
        if not os.path.isfile(path):
            errors.append(f"source trail excerpt missing: {s['excerpt_file']}")
            continue
        with open(path, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        if digest != s["excerpt_sha256"]:
            errors.append(f"source trail checksum mismatch: {s['excerpt_file']}")
        for needle in (s["excerpt_file"], s["locator"], s["excerpt_sha256"]):
            if needle not in trail:
                errors.append(f"SOURCE-TRAIL.md missing {needle!r} for {s['excerpt_file']}")
        if s["source_url"] and s["source_url"] not in trail:
            errors.append(f"SOURCE-TRAIL.md missing URL for {s['excerpt_file']}")
        text = excerpt_text.get(s["excerpt_file"]) or read_text(path)
        if f"- Section/locator: {s['locator']}" not in text:
            errors.append(f"excerpt header locator drift: {s['excerpt_file']}")
        if "Retrieval time: not recorded" not in text:
            errors.append(f"excerpt header retrieval-time note missing: {s['excerpt_file']}")

    return errors, {
        "terms": len(inv_terms),
        "providers": len(inv_providers),
        "entries": len(entries),
        "defined": len(defined),
        "not_defined": len(not_defined),
    }


def main(argv):
    root = argv[1] if len(argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    errors, counts = check(root)
    if errors:
        print("FAIL")
        for err in errors:
            print(f"- {err}")
        return 1
    print(
        "OK: {terms} terms, {providers} providers, {entries} entries "
        "({defined} defined, {not_defined} not defined); inventory, README "
        "tables, divergence references, gap classes and source trail "
        "reconciled; all quotes found in excerpt files; all checksums "
        "match".format(**counts)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
