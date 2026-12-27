#!/usr/bin/env python3
"""GOV-01: independent offline replay of the Percolator governance advisory model.

Fetches the four files of Percolator x Crust PR #41 (pinned at
b52ebca693586ebba8f1c7ddb6f96cde0b59176f) into a fresh temporary directory,
checks their SHA-256 values, compiles Governance.lean and Review.lean with
Lean 4.36.0, replays Review with leanchecker, and compares the axiom lines and
the 162 fixture outcomes with the pinned README.

    python3 research/gov-01/replay.py --logs research/gov-01/logs --json research/gov-01/results.json
    python3 research/gov-01/replay.py --self-test
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "b52ebca693586ebba8f1c7ddb6f96cde0b59176f"
BASE = "https://raw.githubusercontent.com/Solizardking/percolator-crust/" + PIN + "/research/governance-lean/"
PINNED_SHA256 = {
    "Governance.lean": "35a0458538a1c00762b6b141ce6e737b3bf3de92da8f49ac9487da9ccd50c764",
    "Review.lean": "5d6650ee97a2a3e54375901dd6d15fe7fd4d38e0ffa8257715c2c10548628f6a",
    "README.md": "4c3c9955492aebfbf7ff208bc0d2e8f5b2f6820c9ce8a5fef0225d73cfa53eaa",
    "REPLAY.md": "a587e125f6792fd7aa40303bd69166d0cb0753b3c33f0d08aa67ae88a353a54f",
}
THEOREMS = {
    "CrustGovernance.yesCount_bounded": "does not depend on any axioms",
    "CrustGovernance.ready_requires_endorsement": "depends on axioms: [propext]",
    "CrustGovernance.ready_requires_review_window": "depends on axioms: [propext]",
    "CrustGovernance.withdrawn_not_ready": "depends on axioms: [propext]",
    "CrustGovernance.single_yes_not_endorsed": "depends on axioms: [propext, Quot.sound]",
    "CrustGovernance.ready_iff_display": "depends on axioms: [propext, Quot.sound]",
}
CASE_COUNT = 162
READY_COUNT = 14


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_pins(directory, expected=None):
    expected = expected or PINNED_SHA256
    bad = []
    for name, want in expected.items():
        got = sha256(Path(directory) / name)
        if got != want:
            bad.append((name, want, got))
    return bad


def find_lean(explicit=None):
    for cand in (explicit, os.environ.get("CRUST_LEAN"), shutil.which("lean"),
                 str(Path.home() / ".elan/bin/lean")):
        if cand and Path(cand).exists():
            return str(cand)
    raise SystemExit("Lean not found: pass --lean or set CRUST_LEAN")


def run(cmd, cwd, env):
    start = time.time()
    done = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)
    return {"cmd": " ".join(str(c) for c in cmd), "exit": done.returncode,
            "seconds": round(time.time() - start, 3), "output": (done.stdout + done.stderr).strip()}


def check_outputs(governance_log, review_log, checker_exit):
    checks = {}
    checks["governance_exit_0"] = governance_log["exit"] == 0
    checks["review_exit_0"] = review_log["exit"] == 0
    checks["leanchecker_exit_0"] = checker_exit == 0
    g_lines = [l.strip() for l in governance_log["output"].splitlines()]
    r_lines = [l.strip() for l in review_log["output"].splitlines()]
    for name, want in THEOREMS.items():
        line = f"'{name}' {want}"
        pool = g_lines if name in governance_log["output"] else r_lines
        checks["axiom:" + name.split(".")[-1]] = line in pool
        checks["named:" + name.split(".")[-1]] = ("theorem " + name.split(".")[-1]) in (governance_log["source"] + review_log["source"])
    checks["cases_162"] = str(CASE_COUNT) in r_lines
    checks["ready_14"] = str(READY_COUNT) in r_lines
    checks["allAgree_true"] = "true" in r_lines
    return checks


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        for name in PINNED_SHA256:
            (Path(tmp) / name).write_text("tampered\n", encoding="utf-8")
        bad = verify_pins(tmp)
        assert len(bad) == 4, bad
        print("ok negative control rejected: tampered files fail the SHA-256 pin check")
    good = {"exit": 0, "output": "'CrustGovernance.yesCount_bounded' does not depend on any axioms", "source": "theorem yesCount_bounded"}
    other = {"exit": 0, "output": "162\n14\ntrue\n'CrustGovernance.ready_iff_display' depends on axioms: [propext, Quot.sound]", "source": "theorem ready_iff_display"}
    checks = check_outputs(good, other, 0)
    assert all(checks[k] for k in ("governance_exit_0", "review_exit_0", "leanchecker_exit_0", "cases_162", "ready_14", "allAgree_true")), checks
    assert not checks["axiom:ready_requires_endorsement"], checks
    print("ok negative control rejected: a missing axiom line is reported as failed")
    print("ok self-test passed")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--lean", default=None, help="path to the Lean 4.36.0 binary")
    parser.add_argument("--source", default=None, help="use local copies of the four pinned files instead of fetching them")
    parser.add_argument("--logs", default=None, help="directory to write the complete command logs")
    parser.add_argument("--json", default=None, help="write the JSON result here")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    lean = find_lean(args.lean)
    results = {"pin": {"repo": "Solizardking/percolator-crust", "pull": 41, "commit": PIN,
                        "path": "research/governance-lean"},
               "files": {}, "commands": [], "checks": {}}
    version = subprocess.run([lean, "--version"], capture_output=True, text=True, encoding="utf-8")
    results["lean"] = version.stdout.strip()
    results["python"] = sys.version.split()[0]
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for name in PINNED_SHA256:
            if args.source:
                shutil.copyfile(Path(args.source) / name, tmp_path / name)
            else:
                with urllib.request.urlopen(BASE + name, timeout=60) as r:
                    (tmp_path / name).write_bytes(r.read())
        bad = verify_pins(tmp_path)
        results["checks"]["sha256_pins_match"] = not bad
        results["files"] = {name: sha256(tmp_path / name) for name in PINNED_SHA256}
        if bad:
            results["pin_mismatches"] = [list(x) for x in bad]
        env = dict(os.environ, LEAN_PATH=".", PATH=str(Path(lean).parent) + os.pathsep + os.environ.get("PATH", ""))
        gov = run([lean, "-o", "Governance.olean", "Governance.lean"], tmp_path, env)
        rev = run([lean, "-o", "Review.olean", "Review.lean"], tmp_path, env)
        chk = run([str(Path(lean).with_name("leanchecker")), "Review"], tmp_path, env)
        gov["source"] = (tmp_path / "Governance.lean").read_text(encoding="utf-8")
        rev["source"] = (tmp_path / "Review.lean").read_text(encoding="utf-8")
        checks = check_outputs(gov, rev, chk["exit"])
        results["checks"].update(checks)
        results["theorems"] = {k: checks["axiom:" + k.split(".")[-1]] and checks["named:" + k.split(".")[-1]] for k in THEOREMS}
        results["fixtures"] = {"cases": CASE_COUNT if checks["cases_162"] else None,
                              "readyForHumanReview": READY_COUNT if checks["ready_14"] else None,
                              "allAgree": True if checks["allAgree_true"] else None}
        results["commands"] = [{"cmd": c["cmd"], "exit": c["exit"], "seconds": c["seconds"]} for c in (gov, rev, chk)]
        if args.logs:
            logs = Path(args.logs)
            logs.mkdir(parents=True, exist_ok=True)
            (logs / "governance.log").write_text(gov["output"] + "\n", encoding="utf-8")
            (logs / "review.log").write_text(rev["output"] + "\n", encoding="utf-8")
            (logs / "leanchecker.log").write_text(chk["output"] + "\n", encoding="utf-8")
        ok = all(checks.values()) and not bad
        results["ok"] = ok
        if args.json:
            Path(args.json).write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(results, indent=2, sort_keys=True))
        print("PASS" if ok else "FAIL")
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
