"""Finite teaching-model tests; not a production authorization implementation."""
import itertools
import json
import hashlib
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from compiler.interp import load_module, call


def evidence():
    text = (HERE / "policy.crust").read_text(encoding="utf-8")
    module = load_module(text)
    rows = []
    profiles = [
        ("can_view_notes", 2),
        ("can_submit_draft", 3),
        ("can_display_award", 3),
    ]
    # Truth tables are deliberately small and fictional. All inputs must be true.
    for name, size in profiles:
        for args in itertools.product((False, True), repeat=size):
            expected = all(args)
            actual = call(module, name, *args)
            if actual != expected:
                raise AssertionError((name, args, expected, actual))
            rows.append({"model": name, "inputs": list(args), "expected": expected, "observed": actual})
    return {"schema": "crust-auth/teaching-model/v1",
            "source_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "cases": len(rows), "matched": len(rows), "rows": rows,
            "scope": "synthetic boolean truth tables; interpreter only; no real authentication or formal proof"}


class PolicyFixtureTests(unittest.TestCase):
    def test_all_rows_match(self):
        result = evidence()
        self.assertEqual(result["cases"], 20)
        self.assertEqual(result["matched"], 20)
        self.assertEqual(sum(row["observed"] for row in result["rows"]), 3)

    def test_receipt(self):
        self.assertEqual(evidence(), json.loads((HERE / "receipt.json").read_text(encoding="utf-8")))


if __name__ == "__main__":
    if sys.argv[1:] == ["--receipt"]:
        print(json.dumps(evidence(), sort_keys=True, indent=2))
    else:
        unittest.main()
