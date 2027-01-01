#!/usr/bin/env python3
"""TEST ONLY: deterministic offline checker for the fixed-point helpers.

    python3 examples/fixed-point/check.py            # check and write results.json
    python3 examples/fixed-point/check.py --stdout   # check and print results.json only

For every fixture it runs the corresponding function of fixed_point.crust in
the Crust SDK sandbox (the evaluator behind `./crust eval`), runs the
independent exact-rational reference in reference.py, and compares BOTH against
the expected outcome that fixtures.json recorded by hand before the first run.
It also confirms `./crust check` accepts the model, confirms that the helper
bodies vendored into fixed_point_rules.crust still match the model exactly,
and confirms that every deliberately wrong control in controls/ is detected
(each must disagree with the recorded expectation on at least one fixture).

Everything is local: no network, wallets, keys, or live data. The output uses
repo-relative paths only and contains no timestamps, so two runs are
byte-identical. Exit code 0 means every check passed.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import reference  # noqa: E402

MODEL = HERE / "fixed_point.crust"
CRUST = ROOT / "crust"
CONTROLS = ["round_half_down", "scale_1e5", "bounds_ignored"]
SHA_TARGETS = ["fixed_point.crust", "fixed_point_rules.crust", "reference.py",
               "fixtures.json", "check.py"]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rel(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def crust_eval(fn, args):
    """Run one function in the Crust sandbox; return {'kind': ...} like fixtures."""
    proc = subprocess.run([str(CRUST), "eval", str(MODEL), fn, json.dumps(args)],
                          capture_output=True, text=True)
    try:
        receipt = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise SystemExit(f"{fn}{args}: crust eval produced no JSON receipt: "
                         f"{proc.stderr.strip() or proc.stdout.strip()}")
    outcome = receipt.get("outcome", {})
    if outcome.get("status") == "ok":
        return {"kind": "value", "value": str(outcome["value"]["value"])}
    return {"kind": "trap", "code": outcome.get("code", "UNKNOWN")}


def run_reference(fn, args):
    try:
        value = getattr(reference, fn)(*args)
    except Exception as exc:  # ReferenceTrap carries .code; anything else is a bug
        code = getattr(exc, "code", None)
        if code is None:
            raise
        return {"kind": "trap", "code": code}
    return {"kind": "value", "value": str(value)}


def run_python_impl(module, fn, args):
    try:
        value = getattr(module, fn)(*args)
    except Exception as exc:
        code = getattr(exc, "code", None)
        if code is None:
            raise
        return {"kind": "trap", "code": code}
    return {"kind": "value", "value": str(value)}


def load_control(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "fixed_point_control_" + name, HERE / "controls" / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fn_body(source, name):
    """Extract `fn name(...) { ... }` with brace matching, whitespace-normalized."""
    marker = "fn " + name + "("
    start = source.index(marker)
    open_brace = source.index("{", start)
    depth = 0
    for pos in range(open_brace, len(source)):
        if source[pos] == "{":
            depth += 1
        elif source[pos] == "}":
            depth -= 1
            if depth == 0:
                import re
                return re.sub(r"\s+", " ", source[start:pos + 1]).strip()
    raise SystemExit(f"unterminated function {name}")


def vendored_bodies_match():
    """The rules program vendors copies of the model helpers; they must not drift."""
    model_src = MODEL.read_text(encoding="utf-8")
    rules_src = (HERE / "fixed_point_rules.crust").read_text(encoding="utf-8")
    compared = ["to_base", "from_base_floor", "from_base_round",
                "bps_floor", "bps_remainder", "bps_round"]
    drifted = [name for name in compared
               if fn_body(model_src, name) != fn_body(rules_src, name)]
    return drifted


def main():
    fixtures = json.loads((HERE / "fixtures.json").read_text(encoding="utf-8"))
    cases = fixtures["cases"]

    # 1. The model must at least parse and type-check.
    chk = subprocess.run([str(CRUST), "check", str(MODEL)],
                         capture_output=True, text=True)
    if chk.returncode != 0 or "ok" not in chk.stdout:
        raise SystemExit(f"crust check failed: {chk.stdout.strip()} {chk.stderr.strip()}")
    check_status = "ok"

    # 1b. The rules program must vendor the model's helper bodies unchanged.
    drifted = vendored_bodies_match()
    bodies_status = "match" if not drifted else "DRIFT: " + ", ".join(drifted)

    # 2. Three-way comparison: recorded expectation vs Crust sandbox vs reference.
    rows = []
    failed = 0
    for case in cases:
        args = [int(a) for a in case["args"]]
        expected = case["expected"]
        from_crust = crust_eval(case["fn"], args)
        from_ref = run_reference(case["fn"], args)
        ok = from_crust == expected and from_ref == expected
        failed += 0 if ok else 1
        rows.append({
            "id": case["id"],
            "fn": case["fn"],
            "args": case["args"],
            "expected": expected,
            "crust": from_crust,
            "reference": from_ref,
            "pass": ok,
        })

    # 3. Every deliberately wrong control must be caught by the expectations.
    controls = []
    controls_ok = True
    for name in CONTROLS:
        module = load_control(name)
        disagreements = []
        for case in cases:
            args = [int(a) for a in case["args"]]
            got = run_python_impl(module, case["fn"], args)
            if got != case["expected"]:
                disagreements.append(case["id"])
        detected = len(disagreements) > 0
        controls_ok = controls_ok and detected
        controls.append({
            "name": name,
            "detected": detected,
            "disagreement_count": len(disagreements),
            "first_disagreement": disagreements[0] if disagreements else None,
        })

    results = {
        "schema": "crust/fixed-point-results/v1",
        "note": "TEST ONLY. Deterministic: no timestamps, repo-relative paths only.",
        "toolchain": {
            "crust": subprocess.run([str(CRUST), "--version"], capture_output=True,
                                    text=True).stdout.strip(),
            "python": sys.version.split()[0],
        },
        "checks": {
            "crust_check_model": check_status,
            "vendored_bodies": bodies_status,
            "fixture_cases": len(rows),
            "fixture_cases_passed": len(rows) - failed,
            "controls_detected": sum(1 for c in controls if c["detected"]),
            "controls_total": len(controls),
        },
        "cases": rows,
        "controls": controls,
        "sha256": {name: sha(HERE / name) for name in SHA_TARGETS
                   if (HERE / name).exists()},
    }

    ok = failed == 0 and controls_ok and check_status == "ok" and not drifted
    text = json.dumps(results, indent=2, sort_keys=True) + "\n"
    if "--stdout" not in sys.argv:
        (HERE / "results.json").write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)

    print(f"crust check: {check_status}")
    print(f"vendored bodies: {bodies_status}")
    print(f"fixtures: {len(rows) - failed}/{len(rows)} passed "
          f"({failed} failed)")
    for c in controls:
        print(f"control {c['name']}: "
              f"{'detected' if c['detected'] else 'NOT DETECTED'}"
              + (f" first disagreement at {c['first_disagreement']}"
                 if c["first_disagreement"] else ""))
    print(f"results.json written: {not ('--stdout' in sys.argv)}")
    if not ok:
        for row in rows:
            if not row["pass"]:
                print(f"FAIL {row['id']}: expected {row['expected']}, "
                      f"crust {row['crust']}, reference {row['reference']}")
        sys.exit(1)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
