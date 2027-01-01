#!/usr/bin/env python3
"""Offline checker for the CV-GP-01 receipt-schema crosswalk.

Validates the two pinned receipt copies shipped beside this script against
field-dictionary.json, and verifies the crosswalk arithmetic. No network,
no execution of the receipts' subject matter: documents only.
"""
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent

PINS = {
    "cv15": {
        "file": "cv15-frozen-baseline.json",
        "schema": "crust/cv15/frozen-baseline/v1",
        "source": "research/cv15/frozen-baseline.json",
        "commit": "f5a06ba4368aa49a00d510089b070dbb221f71d5",
        "pr": 1095,
    },
    "cv16": {
        "file": "cv16-receipt.json",
        "schema": "crust/cv16/receipt/v1",
        "source": "research/cv16/receipt.json",
        "commit": "27bd773fd7e5c0a59acfe9a7e8160765686114cd",
        "pr": 1100,
    },
}


def flatten(obj, prefix=""):
    """Yield (dotted_path, json_type) for every node, arrays by element type."""
    if isinstance(obj, dict):
        yield prefix or "$", "object"
        for key in sorted(obj):
            yield from flatten(obj[key], f"{prefix}.{key}" if prefix else key)
    elif isinstance(obj, list):
        yield prefix, "array"
        for item in obj:
            yield from flatten(item, prefix + "[]")
    elif isinstance(obj, bool):
        yield prefix, "boolean"
    elif isinstance(obj, (int, float)):
        yield prefix, "number"
    elif isinstance(obj, str):
        yield prefix, "string"
    elif obj is None:
        yield prefix, "null"


def field_map(obj):
    out = {}
    for path, typ in flatten(obj):
        if path == "$":
            continue
        out.setdefault(path, set()).add(typ)
    return {p: sorted(t) for p, t in sorted(out.items())}


def load(name):
    return json.loads((HERE / PINS[name]["file"]).read_text())


def check_receipt(name, doc, dictionary):
    """Return list of problems; empty means the receipt matches the dictionary."""
    problems = []
    if doc.get("schema") != PINS[name]["schema"]:
        problems.append(f"{name}: schema {doc.get('schema')!r} != pinned {PINS[name]['schema']!r}")
    expected = dictionary["receipts"][name]["fields"]
    actual = field_map(doc)
    for path in sorted(set(expected) - set(actual)):
        problems.append(f"{name}: missing field {path}")
    for path in sorted(set(actual) - set(expected)):
        problems.append(f"{name}: unknown field {path}")
    for path in sorted(set(actual) & set(expected)):
        if actual[path] != expected[path]["types"]:
            problems.append(f"{name}: type mismatch {path}: {actual[path]} != {expected[path]['types']}")
    return problems


def scope_problems(docs):
    """Negative claims must stay false in every section that carries them."""
    problems = []
    checks = [
        ("cv15", ("scope", "voting")),
        ("cv15", ("scope", "full_runtime_execution")),
        ("cv16", ("inventory", "voting")),
        ("cv16", ("inventory", "full_runtime_execution")),
        ("cv16", ("ordinary", "voting")),
        ("cv16", ("ordinary", "full_runtime_execution")),
    ]
    for name, keys in checks:
        cur = docs[name]
        for k in keys:
            cur = cur.get(k) if isinstance(cur, dict) else None
        if cur is not False:
            problems.append(f"{name} {'.'.join(keys)} is not false")
    return problems


def main():
    dictionary = json.loads((HERE / "field-dictionary.json").read_text())
    problems = []
    docs = {}
    for name in PINS:
        docs[name] = load(name)
        problems += check_receipt(name, docs[name], dictionary)
        digest = hashlib.sha256((HERE / PINS[name]["file"]).read_bytes()).hexdigest()
        recorded = dictionary["receipts"][name]["sha256"]
        if digest != recorded:
            problems.append(f"{name}: sha256 {digest} != dictionary {recorded}")
        print(f"{name}: {PINS[name]['schema']} fields={len(field_map(docs[name]))} sha256={digest}")

    # Crosswalk arithmetic: shared / only-in-one partition must be exact.
    a, b = set(field_map(docs["cv15"])), set(field_map(docs["cv16"]))
    cross = dictionary["crosswalk"]
    checks = [
        ("shared_paths", sorted(a & b)),
        ("cv15_only_paths", sorted(a - b)),
        ("cv16_only_paths", sorted(b - a)),
    ]
    for key, value in checks:
        if cross[key] != value:
            problems.append(f"crosswalk {key} does not match recomputation")
    print(f"crosswalk: shared={len(a & b)} cv15_only={len(a - b)} cv16_only={len(b - a)}")

    problems += scope_problems(docs)
    # Dictionary metadata must agree with the pins compiled into this checker.
    for name in PINS:
        meta = dictionary["receipts"][name]
        for key in ("file", "schema", "source", "commit", "pr"):
            if meta.get(key) != PINS[name][key]:
                problems.append(f"{name}: dictionary {key} {meta.get(key)!r} != pin {PINS[name][key]!r}")
        if meta.get("field_count") != len(field_map(docs[name])):
            problems.append(f"{name}: dictionary field_count != recomputed")

    if problems:
        print("FAIL")
        for p in problems:
            print(" -", p)
        return 1
    print("PASS: both pinned receipts match the field dictionary; crosswalk partition exact")
    return 0


if __name__ == "__main__":
    sys.exit(main())
