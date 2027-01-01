"""Tests for the DEFAI-07 evidence-matrix validator (offline, stdlib only)."""

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from validate_matrix import validate  # noqa: E402

MATRIX = json.loads(
    (Path(__file__).resolve().parent.parent / "matrix.json").read_text(encoding="utf-8")
)


class MatrixValidationTest(unittest.TestCase):
    def test_shipped_matrix_is_valid(self):
        self.assertEqual(validate(MATRIX), [])

    def test_supported_row_without_source_fails(self):
        broken = copy.deepcopy(MATRIX)
        broken["rows"][0]["status"] = "SUPPORTED"
        broken["rows"][0]["sources"] = []
        self.assertTrue(any("cites no source" in e for e in validate(broken)))

    def test_unknown_row_without_resolving_evidence_fails(self):
        broken = copy.deepcopy(MATRIX)
        for row in broken["rows"]:
            if row["status"] == "UNKNOWN":
                row["resolving_evidence"] = None
                break
        self.assertTrue(any("resolving_evidence" in e for e in validate(broken)))

    def test_unknown_source_citation_fails(self):
        broken = copy.deepcopy(MATRIX)
        broken["rows"][0]["sources"] = ["S99"]
        self.assertTrue(any("unknown source" in e for e in validate(broken)))

    def test_bad_source_hash_fails(self):
        broken = copy.deepcopy(MATRIX)
        broken["sources"][0]["sha256"] = "not-a-hash"
        self.assertTrue(any("sha256" in e for e in validate(broken)))

    def test_all_supported_matrix_fails(self):
        broken = copy.deepcopy(MATRIX)
        for row in broken["rows"]:
            row["status"] = "SUPPORTED"
            if not row["sources"]:
                row["sources"] = ["S1"]
        self.assertTrue(any("no UNKNOWN" in e for e in validate(broken)))

    def test_missing_required_area_fails(self):
        broken = copy.deepcopy(MATRIX)
        broken["rows"] = [r for r in broken["rows"] if r["area"] != "immutability"]
        self.assertTrue(any("missing required areas" in e for e in validate(broken)))


if __name__ == "__main__":
    unittest.main()
