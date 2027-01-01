#!/usr/bin/env python3
"""Negative controls: each mutation must be rejected for the named reason."""
import copy
import json
import pathlib
import unittest

from check_crosswalk import PINS, check_receipt, load

HERE = pathlib.Path(__file__).resolve().parent
DICT = json.loads((HERE / "field-dictionary.json").read_text())


class NegativeControls(unittest.TestCase):
    def test_pinned_receipts_pass(self):
        for name in PINS:
            self.assertEqual(check_receipt(name, load(name), DICT), [])

    def test_unknown_schema_rejected(self):
        doc = copy.deepcopy(load("cv16"))
        doc["schema"] = "crust/cv16/receipt/v99"
        self.assertTrue(any("schema" in p for p in check_receipt("cv16", doc, DICT)))

    def test_missing_observed_field_rejected(self):
        doc = copy.deepcopy(load("cv15"))
        del doc["scope"]["voting"]
        self.assertTrue(any("missing field scope.voting" in p
                            for p in check_receipt("cv15", doc, DICT)))

    def test_unknown_field_rejected(self):
        doc = copy.deepcopy(load("cv16"))
        doc["surprise"] = True
        self.assertTrue(any("unknown field surprise" in p
                            for p in check_receipt("cv16", doc, DICT)))

    def test_type_mismatch_rejected(self):
        doc = copy.deepcopy(load("cv16"))
        doc["verifier"]["programs"] = "163718"
        self.assertTrue(any("type mismatch verifier.programs" in p
                            for p in check_receipt("cv16", doc, DICT)))

    def test_flipped_scope_flags_rejected(self):
        from check_crosswalk import scope_problems
        docs = {name: copy.deepcopy(load(name)) for name in PINS}
        self.assertEqual(scope_problems(docs), [])
        docs["cv16"]["inventory"]["full_runtime_execution"] = True
        docs["cv16"]["ordinary"]["voting"] = True
        problems = scope_problems(docs)
        self.assertTrue(any("inventory.full_runtime_execution" in p for p in problems))
        self.assertTrue(any("ordinary.voting" in p for p in problems))

    def test_cv15_receipt_against_cv16_dictionary_rejected(self):
        # Cross-version confusion must fail loudly, not silently merge.
        problems = check_receipt("cv16", load("cv15"), DICT)
        self.assertTrue(any("schema" in p for p in problems))
        self.assertTrue(any("missing field" in p for p in problems))


if __name__ == "__main__":
    unittest.main(verbosity=2)
