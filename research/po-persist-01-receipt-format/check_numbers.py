"""Check that the figures published in the prose match results.json.

    python3 check_numbers.py

A count that drifts from the artifact is the kind of defect a reviewer should
never have to find. This script reads every number the documents claim about the
recorded run and compares it with the artifact that owns it.
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent

# (file, pattern, keys from results.json, in capture order)
CLAIMS = (
    ("README.md", r"\| Fixtures \| (\d+) \((\d+) accepted, (\d+) rejected\) \|", ("fixtures", "accepted", "rejected")),
    ("README.md", r"\| Checks \| (\d+), with (\d+) passing, (\d+) failing, (\d+) not run", ("checks", "pass", "fail", "not_run")),
    ("README.md", r"\| Fixtures matching their recorded expectation \| (\d+) of (\d+) \|", ("expectations_matched", "fixtures")),
    ("README.md", r"\| Third-party imports \| none \|", ()),
    ("README.md", r"(\d+) checks per receipt, in a fixed order", ("checks_per_receipt",)),
    ("SPEC.md", r"accepted only when all (\d+) checks pass", ("checks_per_receipt",)),
)


def unit_test_count() -> int:
    loader = unittest.TestLoader()
    suite = loader.discover(str(HERE), pattern="test_receipt.py")
    return loader.errors and -1 or suite.countTestCases()


def main() -> int:
    results = json.loads((HERE / "results.json").read_text())
    totals = dict(results["totals"])
    totals["checks_per_receipt"] = results["checks_per_receipt"]

    failures = []
    checked = 0
    for filename, pattern, keys in CLAIMS:
        text = (HERE / filename).read_text()
        match = re.search(pattern, text)
        if not match:
            failures.append("%s: claim not found: %s" % (filename, pattern))
            continue
        for index, key in enumerate(keys):
            checked += 1
            claimed = int(match.group(index + 1))
            actual = int(totals[key])
            if claimed != actual:
                failures.append(
                    "%s: claims %s=%d, results.json says %d" % (filename, key, claimed, actual)
                )

    readme = (HERE / "README.md").read_text()
    match = re.search(r"\| Unit tests \| (\d+), all passing \|", readme)
    checked += 1
    if not match:
        failures.append("README.md: unit test count claim not found")
    else:
        claimed = int(match.group(1))
        actual = unit_test_count()
        if claimed != actual:
            failures.append("README.md: claims %d unit tests, the suite has %d" % (claimed, actual))

    per_check_fail = [key for key, counts in results["per_check"].items() if counts["fail"] == 0]
    checked += 1
    if per_check_fail != ["receipt.parse"]:
        failures.append(
            "results.json: expected only receipt.parse to lack a failing control, found %s"
            % ", ".join(per_check_fail)
        )

    for failure in failures:
        print("MISMATCH %s" % failure)
    print("%d claims checked, %d mismatched" % (checked, len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
