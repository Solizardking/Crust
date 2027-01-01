#!/usr/bin/env python3
"""Validate a DEFAI-07 reBase evidence matrix (stdlib only, offline)."""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHA = re.compile(r"^[0-9a-f]{64}$")
SID = re.compile(r"^S-[0-9]{2}$")
RID = re.compile(r"^M-[0-9]{2}$")
CLASSES = {"DOCUMENTED", "MODEL_PROOF", "DEPLOYMENT_RECORD", "UNKNOWN"}


def check(m: dict) -> None:
    if not isinstance(m, dict):
        raise ValueError("matrix must be an object")
    for key in ("schema_version", "subject", "reviewed_at", "sources", "rows", "limitations"):
        if key not in m:
            raise ValueError(f"missing {key}")
    if m["schema_version"] != "rebase-evidence-matrix/1":
        raise ValueError("schema_version must be rebase-evidence-matrix/1")
    if not isinstance(m["sources"], list) or not m["sources"]:
        raise ValueError("sources must be non-empty")
    ids = set()
    for s in m["sources"]:
        for key in ("id", "path", "revision", "sha256"):
            if key not in s:
                raise ValueError(f"source missing {key}")
        if not SID.match(str(s["id"])) or s["id"] in ids:
            raise ValueError(f"bad or duplicate source id {s.get('id')!r}")
        ids.add(s["id"])
        if not SHA.match(str(s["sha256"])):
            raise ValueError(f"{s['id']}: sha256 must be 64 lowercase hex digits")
    if not isinstance(m["rows"], list) or not m["rows"]:
        raise ValueError("rows must be non-empty")
    seen = set()
    for r in m["rows"]:
        for key in ("id", "claim", "source_refs", "class", "does_not_establish"):
            if key not in r:
                raise ValueError(f"row missing {key}")
        if not RID.match(str(r["id"])) or r["id"] in seen:
            raise ValueError(f"bad or duplicate row id {r.get('id')!r}")
        seen.add(r["id"])
        if r["class"] not in CLASSES:
            raise ValueError(f"{r['id']}: class must be one of {sorted(CLASSES)}")
        refs = r["source_refs"]
        if not isinstance(refs, list):
            raise ValueError(f"{r['id']}: source_refs must be a list")
        for ref in refs:
            if ref not in ids:
                raise ValueError(f"{r['id']}: unknown source ref {ref}")
        if r["class"] != "UNKNOWN" and not refs:
            raise ValueError(f"{r['id']}: a {r['class']} row needs at least one source")
        if not isinstance(r["does_not_establish"], str) or len(r["does_not_establish"]) < 8:
            raise ValueError(f"{r['id']}: does_not_establish too short")


def self_test() -> int:
    base = json.loads((HERE / "evidence-matrix.json").read_text(encoding="utf-8"))
    check(base)
    print("ok   evidence-matrix.json")
    bad = copy.deepcopy(base)
    bad["rows"][0]["source_refs"] = []
    try:
        check(bad)
        print("FAIL: a DOCUMENTED row with no source was accepted")
        return 1
    except ValueError as exc:
        print(f"ok   negative control rejected: {exc}")
    bad2 = copy.deepcopy(base)
    bad2["rows"][0]["class"] = "MAYBE"
    try:
        check(bad2)
        print("FAIL: unknown class accepted")
        return 1
    except ValueError as exc:
        print(f"ok   negative control rejected: {exc}")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    m = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    check(m)
    print(f"ok   {args[0]}: {len(m['rows'])} rows, {len(m['sources'])} sources")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
