#!/usr/bin/env python3
"""Fail-closed checker for the Perps x Imperial evidence index.

Verifies docs/perps-imperial-progress.md's machine-readable index block
(marker: perps-evidence-index:v1) against:

  * bounties/ledger.json  -- every lane's status/stage/contributor must match
                             the ledger EXACTLY, and the index must cover
                             exactly the ledger's PERPS-*/IMP-* lanes for
                             issues 759-768;
  * the repository tree   -- a lane marked "present" must name an artifact
                             path that exists and an artifact_commit that
                             resolves to a commit in this repo AND is the
                             most recent commit touching that path;
  * honesty invariants    -- a lane marked "evidence-missing" must claim no
                             artifact path and no commit SHA.

Stdlib only. Exits 0 when every check passes; exits 1 and names each failure
otherwise. Nothing is written by this script.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

MARKER = "perps-evidence-index:v1"
EXPECTED_ISSUES = list(range(759, 769))
SHA_RE = re.compile(r"^[0-9a-f]{40}$")

failures = []
passes = []


def fail(scope, msg):
    failures.append(f"FAIL {scope}: {msg}")


def ok(scope, msg):
    passes.append(f"PASS {scope}: {msg}")


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, check=False,
    )


def last_touch_commit(repo, relpath):
    r = git(repo, "log", "-1", "--format=%H", "--", relpath)
    if r.returncode != 0:
        return None
    return r.stdout.strip() or None


def commit_resolves(repo, sha):
    r = git(repo, "cat-file", "-t", sha)
    return r.returncode == 0 and r.stdout.strip() == "commit"


def check_artifact(repo, scope, entry):
    path = entry.get("artifact_path")
    sha = entry.get("artifact_commit")
    if not path or not sha:
        fail(scope, "evidence is 'present' but artifact_path/artifact_commit is missing")
        return
    if not SHA_RE.match(sha):
        fail(scope, f"artifact_commit {sha!r} is not a full 40-hex SHA")
        return
    if not (repo / path).is_file():
        fail(scope, f"artifact path does not exist in tree: {path}")
        return
    if not commit_resolves(repo, sha):
        fail(scope, f"artifact_commit {sha} does not resolve to a commit in this repo")
        return
    actual = last_touch_commit(repo, path)
    if actual != sha:
        fail(scope, f"stale pin for {path}: index records {sha}, "
                    f"most recent commit touching it is {actual}")
        return
    ok(scope, f"artifact {path} present, pin {sha[:8]} is the latest commit touching it")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    here = Path(__file__).resolve()
    ap.add_argument("--repo-root", default=str(here.parent.parent),
                    help="repository root (default: parent of scripts/)")
    ap.add_argument("--doc", default=None,
                    help="index document (default: <root>/docs/perps-imperial-progress.md)")
    ap.add_argument("--ledger", default=None,
                    help="ledger JSON (default: <root>/bounties/ledger.json)")
    args = ap.parse_args()

    repo = Path(args.repo_root).resolve()
    doc_path = Path(args.doc) if args.doc else repo / "docs" / "perps-imperial-progress.md"
    ledger_path = Path(args.ledger) if args.ledger else repo / "bounties" / "ledger.json"

    if not doc_path.is_file():
        fail("index", f"document not found: {doc_path}")
        return report()
    if not ledger_path.is_file():
        fail("ledger", f"ledger not found: {ledger_path}")
        return report()

    text = doc_path.read_text(encoding="utf-8")
    if MARKER not in text:
        fail("index", f"marker {MARKER!r} not found in {doc_path.name}")
        return report()
    blocks = re.findall(r"```json\s*\n(.*?)```", text, re.DOTALL)
    index = None
    for b in blocks:
        try:
            candidate = json.loads(b)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and candidate.get("schema") == "perps-evidence-index/v1":
            index = candidate
            break
    if index is None:
        fail("index", "no parseable perps-evidence-index/v1 JSON block found")
        return report()

    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    ledger_lanes = {}
    for slot in ledger.get("slots", []):
        sid = slot.get("slot_id", "")
        if (sid.startswith("PERPS-") or sid.startswith("IMP-")) and slot.get("issue") in EXPECTED_ISSUES:
            ledger_lanes[sid] = slot
    if len(ledger_lanes) != 10:
        fail("ledger", f"expected 10 PERPS/IMP lanes for issues 759-768, found {len(ledger_lanes)}")
        return report()

    entries = index.get("lanes")
    if not isinstance(entries, list):
        fail("index", "'lanes' is not a list")
        return report()

    seen = set()
    for entry in entries:
        lane = entry.get("lane", "<unnamed>")
        seen.add(lane)
        slot = ledger_lanes.get(lane)
        if slot is None:
            fail(lane, "lane is not one of the ledger's ten PERPS/IMP lanes")
            continue
        for field in ("issue", "status", "stage", "contributor"):
            if entry.get(field) != slot.get(field):
                fail(lane, f"{field} mismatch: index records {entry.get(field)!r}, "
                           f"ledger records {slot.get(field)!r}")
            else:
                ok(lane, f"{field} matches ledger ({slot.get(field)!r})")
        evidence = entry.get("evidence")
        if evidence == "present":
            check_artifact(repo, lane, entry)
        elif evidence == "evidence-missing":
            if entry.get("artifact_path") is not None or entry.get("artifact_commit") is not None:
                fail(lane, "marked evidence-missing but claims an artifact path or commit SHA")
            else:
                ok(lane, "evidence-missing, honestly unclaimed (no path, no SHA)")
        else:
            fail(lane, f"unknown evidence value {evidence!r} (expected 'present' or 'evidence-missing')")

    missing = sorted(set(ledger_lanes) - seen)
    extra = sorted(seen - set(ledger_lanes))
    if missing:
        fail("coverage", f"index omits ledger lanes: {', '.join(missing)}")
    if extra:
        fail("coverage", f"index lists non-ledger lanes: {', '.join(extra)}")
    if not missing and not extra:
        ok("coverage", "index covers exactly the ten ledger lanes")

    for shared in index.get("shared", []):
        check_artifact(repo, f"shared:{shared.get('name', '?')}", shared)

    return report()


def report():
    for line in passes:
        print(line)
    for line in failures:
        print(line)
    print(f"---\n{len(passes)} passed, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
