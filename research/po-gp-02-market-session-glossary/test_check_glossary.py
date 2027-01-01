#!/usr/bin/env python3
"""Tests for check_glossary.py, including negative controls.

Run: python3 -m unittest test_check_glossary -v
"""
import json
import os
import shutil
import tempfile
import unittest

import check_glossary

ROOT = os.path.dirname(os.path.abspath(__file__))
PACKAGE_FILES = ("glossary.json", "manifest.json", "inventory.json",
                 "README.md", "SOURCE-TRAIL.md")


class CheckGlossaryTest(unittest.TestCase):
    def copy_tree(self):
        tmp = tempfile.mkdtemp(prefix="po-gp-02-test-")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        for name in PACKAGE_FILES:
            shutil.copy(os.path.join(ROOT, name), os.path.join(tmp, name))
        shutil.copytree(os.path.join(ROOT, "sources"), os.path.join(tmp, "sources"))
        return tmp

    def edit_glossary(self, tmp, mutate):
        path = os.path.join(tmp, "glossary.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        mutate(data)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def test_real_tree_passes(self):
        errors, counts = check_glossary.check(ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(counts, {"terms": 17, "providers": 4, "entries": 68,
                                  "defined": 49, "not_defined": 19})

    def test_tampered_quote_fails(self):
        tmp = self.copy_tree()
        def mutate(data):
            for entry in data["entries"]:
                if entry["status"] == "defined":
                    entry["quote"] += " TAMPERED"
                    break
        self.edit_glossary(tmp, mutate)
        errors, _ = check_glossary.check(tmp)
        self.assertTrue(any("quote not in excerpt" in e for e in errors), errors)

    def test_tampered_excerpt_checksum_fails(self):
        tmp = self.copy_tree()
        with open(os.path.join(tmp, "sources", "alpaca-245.md"), "a",
                  encoding="utf-8") as f:
            f.write("\ntampered\n")
        errors, _ = check_glossary.check(tmp)
        self.assertTrue(any("checksum mismatch" in e for e in errors), errors)

    def test_duplicate_entry_fails(self):
        tmp = self.copy_tree()
        self.edit_glossary(tmp, lambda d: d["entries"].append(dict(d["entries"][0])))
        errors, _ = check_glossary.check(tmp)
        self.assertTrue(any("duplicate entry" in e for e in errors), errors)

    def test_missing_excerpt_fails(self):
        tmp = self.copy_tree()
        os.remove(os.path.join(tmp, "sources", "nyse-arca-memo.md"))
        errors, _ = check_glossary.check(tmp)
        self.assertTrue(any("missing excerpt" in e for e in errors), errors)

    def test_deleted_negative_cell_fails(self):
        tmp = self.copy_tree()
        def mutate(data):
            data["entries"] = [e for e in data["entries"]
                               if not (e["term"] == "forex"
                                       and e["provider"] == "NYSE Arca")]
        self.edit_glossary(tmp, mutate)
        errors, _ = check_glossary.check(tmp)
        self.assertTrue(any("missing entry: forex / NYSE Arca" in e
                            for e in errors), errors)

    def test_duplicate_pair_fails(self):
        tmp = self.copy_tree()
        def mutate(data):
            neg = next(e for e in data["entries"] if e["status"] == "not_defined")
            data["entries"].append(dict(neg))
        self.edit_glossary(tmp, mutate)
        errors, _ = check_glossary.check(tmp)
        self.assertTrue(any("duplicate entry" in e for e in errors), errors)

    def test_swapped_provider_fails(self):
        tmp = self.copy_tree()
        def mutate(data):
            for entry in data["entries"]:
                if entry["term"] == "overnight-session" and entry["provider"] == "Alpaca":
                    entry["provider"] = "Massive"
        self.edit_glossary(tmp, mutate)
        errors, _ = check_glossary.check(tmp)
        self.assertTrue(any("missing entry: overnight-session / Alpaca" in e
                            for e in errors), errors)
        self.assertTrue(any("duplicate entry: overnight-session / Massive" in e
                            for e in errors), errors)

    def test_changed_source_url_keeping_quote_fails(self):
        tmp = self.copy_tree()
        def mutate(data):
            for entry in data["entries"]:
                if entry["status"] == "defined":
                    entry["source_url"] = "https://example.invalid/other-page"
                    break
        self.edit_glossary(tmp, mutate)
        errors, _ = check_glossary.check(tmp)
        self.assertTrue(any("source_url" in e for e in errors), errors)

    def test_readme_table_only_edit_fails(self):
        tmp = self.copy_tree()
        path = os.path.join(tmp, "README.md")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        text = text.replace("8:00 PM-4:00 AM ET, on the evening before the trade date",
                            "7:00 PM-4:00 AM ET, on the evening before the trade date", 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        errors, _ = check_glossary.check(tmp)
        self.assertTrue(any("README table summary drift" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
