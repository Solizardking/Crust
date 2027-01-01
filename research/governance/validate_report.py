#!/usr/bin/env python3
"""Validate a GOV-02 governance evidence report against the portable schema.

Standard library only. Documentation-only: reads local JSON, never a chain.

Usage:
    python3 research/governance/validate_report.py research/governance/example-report.json
    python3 research/governance/validate_report.py --self-test
    python3 research/governance/validate_report.py --verify-local research/governance/example-report.json
"""
from __future__ import annotations

import json
import copy
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
SHA = re.compile(r"^[0-9a-f]{64}$")
SID = re.compile(r"^S-[0-9]{2}$")
CID = re.compile(r"^C-[0-9]{2}$")
RID = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
CATS = {"CLAIM", "SCOPED_PROOF", "UNVERIFIED_ASSERTION", "UNKNOWN"}
KINDS = {"repository-file", "documentation-page"}
EVIDENCE = {"document", "local-run", "theorem", "none"}
CHECKERS = {"document-quote", "local-script", "lean", "z3", "none"}
STATUS = {"passed", "failed", "not_run"}
TOP = {"schema_version", "report_id", "subject", "fictional", "sources", "entries", "limitations", "notes"}
SRC = {"id", "kind", "locator", "revision", "accessed", "sha256"}
ENTRY = {"claim_id", "claim", "category", "source_refs", "evidence_kind", "checker", "status", "does_not_establish", "notes"}


def fail(msg: str) -> None:
    raise ValueError(msg)


def check_report(r: dict) -> None:
    if not isinstance(r, dict):
        fail("report must be an object")
    missing = {"schema_version", "report_id", "subject", "fictional", "sources", "entries", "limitations"} - set(r)
    if missing:
        fail(f"missing top-level fields: {sorted(missing)}")
    extra = set(r) - TOP
    if extra:
        fail(f"unknown top-level fields: {sorted(extra)}")
    if r["schema_version"] != "gov-evidence-report/1":
        fail("schema_version must be gov-evidence-report/1")
    if not RID.match(str(r["report_id"])):
        fail("report_id: lowercase letters, digits and dashes (3-64)")
    if not isinstance(r["subject"], str) or len(r["subject"]) < 4:
        fail("subject must be a string of at least 4 characters")
    if r["fictional"] is not True:
        fail("fictional must be true (this lane is fictional only)")
    if not isinstance(r["sources"], list) or not r["sources"]:
        fail("sources must be a non-empty array")
    if not isinstance(r["entries"], list) or not r["entries"]:
        fail("entries must be a non-empty array")
    if not isinstance(r["limitations"], list) or not r["limitations"]:
        fail("limitations must be a non-empty array")
    for lim in r["limitations"]:
        if not isinstance(lim, str) or len(lim) < 8:
            fail("every limitation must be a string of at least 8 characters")

    ids: set[str] = set()
    for s in r["sources"]:
        if not isinstance(s, dict):
            fail("source must be an object")
        missing = {"id", "kind", "locator", "revision", "sha256"} - set(s)
        if missing:
            fail(f"source missing fields: {sorted(missing)}")
        if set(s) - SRC:
            fail(f"source has unknown fields: {sorted(set(s) - SRC)}")
        if not SID.match(str(s["id"])):
            fail(f"source id {s.get('id')!r} must look like S-01")
        if s["id"] in ids:
            fail(f"duplicate source id {s['id']}")
        ids.add(s["id"])
        if s["kind"] not in KINDS:
            fail(f"source {s['id']}: kind must be one of {sorted(KINDS)}")
        if not isinstance(s["locator"], str) or len(s["locator"]) < 4:
            fail(f"source {s['id']}: locator too short")
        if not isinstance(s["revision"], str) or len(s["revision"]) < 4:
            fail(f"source {s['id']}: revision too short")
        if "accessed" in s and not DATE.match(str(s["accessed"])):
            fail(f"source {s['id']}: accessed must be YYYY-MM-DD")
        if not SHA.match(str(s["sha256"])):
            fail(f"source {s['id']}: sha256 must be 64 lowercase hex digits")

    seen: set[str] = set()
    for e in r["entries"]:
        if not isinstance(e, dict):
            fail("entry must be an object")
        missing = {"claim_id", "claim", "category", "source_refs", "evidence_kind", "checker", "status", "does_not_establish"} - set(e)
        if missing:
            fail(f"entry missing fields: {sorted(missing)}")
        if set(e) - ENTRY:
            fail(f"entry has unknown fields: {sorted(set(e) - ENTRY)}")
        if not CID.match(str(e["claim_id"])):
            fail(f"claim_id {e.get('claim_id')!r} must look like C-01")
        if e["claim_id"] in seen:
            fail(f"duplicate claim_id {e['claim_id']}")
        seen.add(e["claim_id"])
        if not isinstance(e["claim"], str) or len(e["claim"]) < 8:
            fail(f"{e['claim_id']}: claim too short")
        if e["category"] not in CATS:
            fail(f"{e['claim_id']}: category must be one of {sorted(CATS)}")
        if e["evidence_kind"] not in EVIDENCE:
            fail(f"{e['claim_id']}: evidence_kind must be one of {sorted(EVIDENCE)}")
        if e["checker"] not in CHECKERS:
            fail(f"{e['claim_id']}: checker must be one of {sorted(CHECKERS)}")
        if e["status"] not in STATUS:
            fail(f"{e['claim_id']}: status must be one of {sorted(STATUS)}")
        if not isinstance(e["does_not_establish"], str) or len(e["does_not_establish"]) < 8:
            fail(f"{e['claim_id']}: does_not_establish too short")
        refs = e["source_refs"]
        if not isinstance(refs, list) or len(set(refs)) != len(refs):
            fail(f"{e['claim_id']}: source_refs must be a list of unique source ids")
        for ref in refs:
            if ref not in ids:
                fail(f"{e['claim_id']}: source_refs points at unknown source {ref}")
        cat = e["category"]
        if cat == "CLAIM":
            if not refs or e["checker"] != "document-quote" or e["evidence_kind"] != "document":
                fail(f"{e['claim_id']}: CLAIM needs >=1 source, evidence_kind=document, checker=document-quote")
        if cat == "SCOPED_PROOF":
            if not refs or e["checker"] not in {"lean", "z3", "local-script"} or e["evidence_kind"] == "none":
                fail(f"{e['claim_id']}: SCOPED_PROOF needs >=1 source, a real checker and evidence_kind != none")
        if cat in {"UNVERIFIED_ASSERTION", "UNKNOWN"}:
            if refs or e["checker"] != "none" or e["evidence_kind"] != "none":
                fail(f"{e['claim_id']}: {cat} must have empty source_refs, checker=none, evidence_kind=none")


def verify_local(r: dict) -> list[str]:
    """Check every repository-file source against the checkout this file sits in."""
    problems = []
    for s in r["sources"]:
        if s["kind"] != "repository-file":
            continue
        rel = s["locator"].split(" ", 1)[1] if " " in s["locator"] else s["locator"]
        p = REPO / rel
        if not p.exists():
            problems.append(f"{s['id']}: {rel} not found in this checkout")
            continue
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if digest != s["sha256"]:
            problems.append(f"{s['id']}: {rel} sha256 {digest} != {s['sha256']}")
    return problems


def self_test() -> int:
    base = json.loads((HERE / "example-report.json").read_text(encoding="utf-8"))
    check_report(base)
    print("ok   example-report.json")

    # negative control 1: an unverified assertion relabelled as a scoped proof
    bad = copy.deepcopy(base)
    for e in bad["entries"]:
        if e["category"] == "UNVERIFIED_ASSERTION":
            e["category"] = "SCOPED_PROOF"
    try:
        check_report(bad)
        print("FAIL negative control 1 passed unexpectedly")
        return 1
    except ValueError as exc:
        print(f"ok   negative control 1 rejected: {exc}")

    # negative control 2: dangling source reference
    bad2 = copy.deepcopy(base)
    bad2["entries"][0]["source_refs"] = ["S-99"]
    try:
        check_report(bad2)
        print("FAIL negative control 2 passed unexpectedly")
        return 1
    except ValueError as exc:
        print(f"ok   negative control 2 rejected: {exc}")

    # negative control 3: missing does_not_establish
    bad3 = copy.deepcopy(base)
    del bad3["entries"][0]["does_not_establish"]
    try:
        check_report(bad3)
        print("FAIL negative control 3 passed unexpectedly")
        return 1
    except ValueError as exc:
        print(f"ok   negative control 3 rejected: {exc}")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    args = [a for a in argv if not a.startswith("--")]
    verify = "--verify-local" in argv
    if len(args) != 1:
        print(__doc__)
        return 2
    report = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    check_report(report)
    print(f"ok   {args[0]}: {len(report['entries'])} entries, {len(report['sources'])} sources")
    if verify:
        problems = verify_local(report)
        for p in problems:
            print(f"WARN {p}")
        if problems:
            return 1
        print("ok   local repository-file hashes match")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
