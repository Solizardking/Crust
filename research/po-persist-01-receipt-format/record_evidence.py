"""Run the offline validator over every fixture and record the result.

    python3 record_evidence.py            # write results.json and print a summary

The output is a single deterministic JSON file: same bytes in, same file out.
Every figure quoted in README.md, RESULTS.md and the pull request body comes from
this file, never from a hand count.
"""

from __future__ import annotations

import json
import pathlib
import platform
import sys

import receipt_core as core

HERE = pathlib.Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
RESULTS = HERE / "results.json"
MODULES = tuple(sorted(path.name for path in HERE.glob("*.py")))


def stdlib_only() -> bool:
    import ast

    local = {path.stem for path in HERE.glob("*.py")}
    allowed = set(sys.stdlib_module_names) | local
    for module in MODULES:
        tree = ast.parse((HERE / module).read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] not in allowed:
                        return False
            elif isinstance(node, ast.ImportFrom):
                if node.module and node.module.split(".")[0] not in allowed:
                    return False
    return True


def main() -> int:
    expected = json.loads((FIXTURES / "expected.json").read_text())
    by_name = {entry["name"]: entry for entry in expected["fixtures"]}

    fixtures = []
    per_check = {check_id: {"pass": 0, "fail": 0, "not_run": 0} for check_id in core.CHECK_IDS}
    totals = {"checks": 0, "pass": 0, "fail": 0, "not_run": 0, "accepted": 0, "rejected": 0}
    mismatched = []

    for directory in sorted(p for p in FIXTURES.iterdir() if p.is_dir()):
        body = (directory / "receipt.json").read_bytes()
        receipt = json.loads(body.decode("utf-8"))
        verdict = core.validate(directory, receipt)
        expectation = by_name.get(directory.name)
        matched = bool(expectation) and (
            verdict["verdict"] == expectation["expected_verdict"]
            and sorted(verdict["failed_checks"]) == expectation["expected_failed_checks"]
            and core.sha256_hex(body) == expectation["receipt_sha256"]
        )
        if not matched:
            mismatched.append(directory.name)
        if verdict["verdict"] == "accept":
            totals["accepted"] += 1
        else:
            totals["rejected"] += 1
        for key in ("checks", "pass", "fail", "not_run"):
            totals[key] += verdict["counts"][key]
        for check in verdict["checks"]:
            per_check[check["id"]][check["status"]] += 1
        fixtures.append(
            {
                "name": directory.name,
                "receipt_id": verdict["receipt_id"],
                "evidence_class": verdict["evidence_class"],
                "receipt_sha256": core.sha256_hex(body),
                "verdict": verdict["verdict"],
                "counts": verdict["counts"],
                "failed_checks": verdict["failed_checks"],
                "not_run_checks": verdict["not_run_checks"],
                "expected_verdict": expectation["expected_verdict"] if expectation else None,
                "expected_failed_checks": expectation["expected_failed_checks"] if expectation else None,
                "matched_expectation": matched,
            }
        )

    results = {
        "schema": core.SCHEMA,
        "recorded_by": "record_evidence.py",
        "checks_per_receipt": len(core.CHECK_IDS),
        "fixtures": fixtures,
        "per_check": per_check,
        "totals": {
            "fixtures": len(fixtures),
            "accepted": totals["accepted"],
            "rejected": totals["rejected"],
            "checks": totals["checks"],
            "pass": totals["pass"],
            "fail": totals["fail"],
            "not_run": totals["not_run"],
            "expectations_matched": len(fixtures) - len(mismatched),
            "expectations_mismatched": len(mismatched),
        },
        "environment": {
            "python": platform.python_version(),
            "stdlib_only": stdlib_only(),
            "network_used": False,
            "subprocess_used": False,
            "runtime_execution": False,
        },
    }
    RESULTS.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    print(json.dumps(results["totals"], indent=2, sort_keys=True))
    if mismatched:
        print("expectation mismatches: %s" % ", ".join(mismatched))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
