#!/usr/bin/env python3
"""GOV-04: independent arithmetic/table comparison across local research tools.

Reads the 162 fictional cases of the pinned governance model
(Percolator x Crust PR #41, Governance.lean + Review.lean) from
`governance_cases.csv`, re-derives the decision in Python (sum and pairwise),
in the Crust reference interpreter (`decision.crust`), and in the checked-u64
Lean translation of that Crust module, and reports matched and unmatched rows.

    python3 research/gov-04/table.py            # full comparison (needs Lean 4.36.0)
    python3 research/gov-04/table.py --self-test
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

CASES = HERE / "governance_cases.csv"
SOURCE = HERE / "decision.crust"
VOTES = ("a", "b", "c")
NAMESPACE = "Crust.Gov04"
GOVERNANCE_SHA256 = {
    "Governance.lean": "35a0458538a1c00762b6b141ce6e737b3bf3de92da8f49ac9487da9ccd50c764",
    "Review.lean": "5d6650ee97a2a3e54375901dd6d15fe7fd4d38e0ffa8257715c2c10548628f6a",
}


def load_cases(path=CASES):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if len(rows) != 162:
        raise ValueError(f"expected 162 fictional cases, found {len(rows)}")
    keys = {(r["a"], r["b"], r["c"], r["withdrawn"], r["now"]) for r in rows}
    if len(keys) != 162:
        raise ValueError("cases are not 162 distinct vote/withdrawal/time rows")
    return rows


def sum_model(row):
    yes = sum(1 for k in VOTES if row[k] == "yes")
    return yes >= 2 and row["withdrawn"] == "false" and int(row["now"]) >= int(row["reviewAfter"])


def pairwise_model(row):
    a, b, c = (row[k] == "yes" for k in VOTES)
    approved = (a and b) or (a and c) or (b and c)
    return approved and row["withdrawn"] == "false" and int(row["now"]) >= int(row["reviewAfter"])


def display_status(row):
    a, b, c = (row[k] == "yes" for k in VOTES)
    if row["withdrawn"] == "true":
        return "withdrawn"
    if not ((a and b) or (a and c) or (b and c)):
        return "pendingEndorsement"
    if int(row["now"]) < int(row["reviewAfter"]):
        return "pendingReviewWindow"
    return "readyForHumanReview"


def crust_args(row):
    bits = [1 if row[k] == "yes" else 0 for k in VOTES]
    withdrawn = 1 if row["withdrawn"] == "true" else 0
    window_open = 1 if int(row["now"]) >= int(row["reviewAfter"]) else 0
    return tuple(bits) + (withdrawn, window_open)


def find_lean(explicit=None):
    for cand in (explicit, os.environ.get("CRUST_LEAN"), shutil.which("lean"),
                 str(Path.home() / ".elan/bin/lean")):
        if cand and Path(cand).exists():
            return str(cand)
    raise SystemExit("Lean not found: pass --lean or set CRUST_LEAN")


def lean_version(lean):
    done = subprocess.run([lean, "--version"], capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip()


def crust_interpreter(rows):
    from compiler.interp import CrustTrap, load_module
    from compiler import interp
    module = load_module(SOURCE.read_text(encoding="utf-8"))
    out, traps = [], []
    for row in rows:
        try:
            out.append(bool(interp.call(module, "review_ready", *crust_args(row))))
        except CrustTrap:
            traps.append(row)
            out.append(None)
    return out, traps


def generated_lean_check(rows, lean):
    from compiler.codegen_lean import generate_checked_module
    from compiler.interp import load_module
    module = load_module(SOURCE.read_text(encoding="utf-8"))
    text = "import Std\n" + generate_checked_module(module, NAMESPACE)
    size = 40
    parts = []
    for start in range(0, len(rows), size):
        pairs = []
        for i in range(start, min(start + size, len(rows))):
            want = "true" if rows[i]["reviewReady"] == "true" else "false"
            args = " ".join(str(x) for x in crust_args(rows[i]))
            pairs.append(f"({i}, {NAMESPACE}.review_ready {args} == some {want})")
        block = "([\n " + ",\n ".join(pairs) + "\n] : List (Nat × Bool))"
        parts.append(f'#eval IO.println s!"mismatch={{{block}.filter (fun r => !r.2) |>.map (·.1)}}"')
    trues = ",\n ".join(
        f"({NAMESPACE}.review_ready {' '.join(str(x) for x in crust_args(r))} == some true)" for r in rows)
    src = text + "\n" + "\n".join(parts) + "\n" + (
        f'#eval IO.println s!"ready_true={{([{trues}] : List Bool).countP (fun b => b)}}"\n')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "Gov04.lean"
        path.write_text(src, encoding="utf-8")
        done = subprocess.run([lean, str(path)], capture_output=True, text=True, encoding="utf-8", timeout=280)
    if done.returncode != 0:
        raise SystemExit("generated Lean failed:\n" + (done.stdout + done.stderr)[-2000:])
    mismatches = []
    for line in done.stdout.splitlines():
        m = re.fullmatch(r"mismatch=\[([\d,\s]*)\]", line.strip())
        if m:
            mismatches += [int(x) for x in re.findall(r"\d+", m.group(1))]
    count = re.search(r"ready_true=(\d+)", done.stdout)
    if count is None:
        raise SystemExit("could not read generated Lean count:\n" + done.stdout[-1000:])
    return sorted(set(mismatches)), int(count.group(1))


def compare(rows):
    result = {"cases": len(rows)}
    checks = {}
    for name, model, key in (
            ("python_sum_vs_lean_reviewReady", sum_model, "reviewReady"),
            ("python_pairwise_vs_lean_oracle", pairwise_model, "oracle")):
        bad = [i for i, r in enumerate(rows) if model(r) != (r[key] == "true")]
        checks[name] = {"matched": len(rows) - len(bad), "unmatched": len(bad), "unmatched_rows": bad[:10]}
    bad = [i for i, r in enumerate(rows) if display_status(r) != r["status"]]
    checks["python_status_vs_lean_status"] = {"matched": len(rows) - len(bad), "unmatched": len(bad), "unmatched_rows": bad[:10]}
    result["python"] = checks
    result["lean_ready_true"] = sum(1 for r in rows if r["reviewReady"] == "true")
    result["python_ready_true"] = sum(1 for r in rows if sum_model(r))
    return result


def self_test(rows):
    base = compare(rows)
    assert all(v["unmatched"] == 0 for v in base["python"].values()), base
    mutated = [dict(r) for r in rows]
    mutated[0]["reviewReady"] = "false" if mutated[0]["reviewReady"] == "true" else "true"
    bad = [i for i, r in enumerate(mutated) if sum_model(r) != (r["reviewReady"] == "true")]
    assert bad == [0], bad
    print("ok negative control rejected: one flipped reviewReady row is detected (row 0)")
    unanimous = [r for r in rows if sum(1 for k in VOTES if r[k] == "yes") == 3 and r["withdrawn"] == "false" and int(r["now"]) >= int(r["reviewAfter"])]
    assert len(unanimous) < base["python_ready_true"], "planted stricter model should differ"
    print(f"ok negative control rejected: stricter 3-of-3 model differs on {base['python_ready_true'] - len(unanimous)} rows")
    print("ok self-test passed")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--lean", default=None, help="path to the Lean 4.36.0 binary")
    parser.add_argument("--json", default=None, help="write the JSON result here")
    parser.add_argument("--governance-dir", default=None,
                        help="optional directory with the pinned Governance.lean and Review.lean to hash-check")
    args = parser.parse_args(argv)
    rows = load_cases()
    if args.self_test:
        return self_test(rows)
    import hashlib
    lean = find_lean(args.lean)
    result = compare(rows)
    result["lean"] = lean_version(lean)
    result["pins"] = {}
    for p in (SOURCE, CASES, HERE / "emit_lean_cases.lean"):
        result["pins"][p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
    if args.governance_dir:
        for name, want in GOVERNANCE_SHA256.items():
            got = hashlib.sha256((Path(args.governance_dir) / name).read_bytes()).hexdigest()
            result["pins"]["PR41:" + name] = got
            if got != want:
                raise SystemExit(f"{name} sha256 mismatch: {got} != {want}")
    interp_out, traps = crust_interpreter(rows)
    bad = [i for i, (o, r) in enumerate(zip(interp_out, rows)) if o != (r["reviewReady"] == "true")]
    result["crust_interpreter"] = {"matched": len(rows) - len(bad), "unmatched": len(bad),
                                   "unmatched_rows": bad[:10], "traps": len(traps),
                                   "ready_true": sum(1 for o in interp_out if o)}
    mism, count = generated_lean_check(rows, lean)
    result["crust_generated_lean"] = {"matched": len(rows) - len(mism), "unmatched": len(mism),
                                      "unmatched_rows": mism[:10], "ready_true": count}
    result["antt"] = {"status": "not_run", "reason": "no AnTT binary or dependency in the pinned Crust tree (docs/crust-toolchain.md: Crust is not Rattle/AnTT)"}
    ok = (all(v["unmatched"] == 0 for v in result["python"].values())
          and result["crust_interpreter"]["unmatched"] == 0
          and result["crust_generated_lean"]["unmatched"] == 0
          and result["crust_interpreter"]["traps"] == 0
          and result["lean_ready_true"] == result["python_ready_true"] == result["crust_interpreter"]["ready_true"] == result["crust_generated_lean"]["ready_true"])
    print(json.dumps(result, indent=2, sort_keys=True))
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
