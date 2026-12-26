"""Tests for the docs parity gate (tools/docs_parity_gate.py).

The gate checks the translated pages against docs/i18n-status.json:
existence parity (listed files exist, files under docs/i18n/ are
listed), structural parity (a translation's ATX heading-level
sequence, outside fenced code blocks, equals its English source's),
and marker parity (a translation carries the claims URL and the
license-scope link targets its English source carries — URLs and
file paths are not prose and must not drift in translation). Review
status is reported as debt, never gated. These tests pin those rules
on synthetic trees, plus checks on the committed manifest and tree.
"""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location(
    "docs_parity_gate", ROOT / "tools" / "docs_parity_gate.py")
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

EN = "# Title\n\n## One\n\nbody\n\n## Two\n\nbody\n"
JA = "# タイトル\n\n## 一\n\n本文\n\n## 二\n\n本文\n"


def manifest(documents):
    return {"schema": gate.MANIFEST_SCHEMA, "documents": documents}


def doc(source, *translations):
    return {"source": source, "translations": list(translations)}


def entry(locale, path, status):
    return {"locale": locale, "path": path, "status": status}


class TreeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs" / "i18n").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def base_tree(self, status="native-reviewed"):
        self.write("README.md", EN)
        self.write("docs/i18n/README.ja.md", JA)
        return manifest([doc("README.md", entry(
            "ja", "docs/i18n/README.ja.md", status))])


class CheckTest(TreeTest):
    def test_matching_structure_passes_with_no_debt(self):
        report = gate.check(self.root, self.base_tree())
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["review_debt"], [])

    def test_machine_status_is_debt_not_failure(self):
        report = gate.check(self.root, self.base_tree(status="machine"))
        self.assertTrue(report["ok"], report)
        self.assertEqual(len(report["review_debt"]), 1)
        self.assertIn("machine", report["review_debt"][0])

    def test_unreviewed_status_is_debt_not_failure(self):
        report = gate.check(self.root, self.base_tree(status="unreviewed"))
        self.assertTrue(report["ok"], report)
        self.assertEqual(len(report["review_debt"]), 1)

    def test_missing_translation_file_fails(self):
        m = self.base_tree()
        (self.root / "docs/i18n/README.ja.md").unlink()
        report = gate.check(self.root, m)
        self.assertFalse(report["ok"])
        self.assertTrue(any("missing from the tree" in f
                            for f in report["failures"]))

    def test_unlisted_i18n_file_fails(self):
        m = self.base_tree()
        self.write("docs/i18n/README.fr.md", JA)
        report = gate.check(self.root, m)
        self.assertFalse(report["ok"])
        self.assertTrue(any("not listed" in f for f in report["failures"]))

    def test_removed_section_fails(self):
        m = self.base_tree()
        self.write("docs/i18n/README.ja.md", "# タイトル\n\n## 一\n\n本文\n")
        report = gate.check(self.root, m)
        self.assertFalse(report["ok"])
        self.assertTrue(any("heading structure differs" in f
                            for f in report["failures"]))

    def test_heading_level_change_fails(self):
        m = self.base_tree()
        self.write("docs/i18n/README.ja.md",
                   "# タイトル\n\n### 一\n\n本文\n\n## 二\n\n本文\n")
        report = gate.check(self.root, m)
        self.assertFalse(report["ok"])

    def test_heading_inside_code_fence_is_ignored(self):
        m = self.base_tree()
        self.write("docs/i18n/README.ja.md",
                   JA + "\n```sh\n# not a heading\n## also not\n```\n")
        report = gate.check(self.root, m)
        self.assertTrue(report["ok"], report)

    def test_invalid_status_fails(self):
        report = gate.check(self.root, self.base_tree(status="final"))
        self.assertFalse(report["ok"])
        self.assertTrue(any("status" in f for f in report["failures"]))

    def test_missing_source_fails(self):
        m = self.base_tree()
        (self.root / "README.md").unlink()
        report = gate.check(self.root, m)
        self.assertFalse(report["ok"])
        self.assertTrue(any("English source" in f
                            for f in report["failures"]))

    def test_duplicate_path_fails(self):
        m = manifest([doc("README.md",
                          entry("ja", "docs/i18n/README.ja.md", "machine"),
                          entry("ja", "docs/i18n/README.ja.md", "machine"))])
        self.write("README.md", EN)
        self.write("docs/i18n/README.ja.md", JA)
        report = gate.check(self.root, m)
        self.assertFalse(report["ok"])
        self.assertTrue(any("twice" in f for f in report["failures"]))


EN_MARKED = (
    "# Title\n\n## One\n\nbody\n\n## Two\n\n"
    "Claims go through [https://crust.trade/claim]"
    "(https://crust.trade/claim), never by DM.\n\n"
    "Licensed under [Apache 2.0](LICENSES/Apache-2.0.txt). "
    "[LICENSING.md](LICENSING.md) explains the split.\n")
JA_MARKED = (
    "# タイトル\n\n## 一\n\n本文\n\n## 二\n\n"
    "請求は [https://crust.trade/claim](https://crust.trade/claim) "
    "経由でのみ行います。\n\n"
    "[Apache 2.0](../../LICENSES/Apache-2.0.txt) で提供されます。"
    "区分は [LICENSING.md](../../LICENSING.md) にあります。\n")


class MarkerTest(TreeTest):
    def marked_tree(self, translation):
        self.write("README.md", EN_MARKED)
        self.write("docs/i18n/README.ja.md", translation)
        return manifest([doc("README.md", entry(
            "ja", "docs/i18n/README.ja.md", "machine"))])

    def test_markers_carried_with_relative_prefix_passes(self):
        report = gate.check(self.root, self.marked_tree(JA_MARKED))
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["documents"][0]["claim_ok"])
        self.assertTrue(report["documents"][0]["license_ok"])

    def test_missing_claim_link_fails(self):
        ja = JA_MARKED.replace("https://crust.trade/claim",
                               "https://example.invalid/claim")
        report = gate.check(self.root, self.marked_tree(ja))
        self.assertFalse(report["ok"])
        self.assertTrue(any("claims link" in f
                            for f in report["failures"]))

    def test_superseded_claim_host_does_not_count(self):
        # The drift this check exists for: the translation still
        # points at the old bounty claim page instead of the
        # canonical claims URL the source carries.
        ja = JA_MARKED.replace("https://crust.trade/claim",
                               "https://bounty.crust.trade/claim")
        report = gate.check(self.root, self.marked_tree(ja))
        self.assertFalse(report["ok"])
        self.assertTrue(any("claims link" in f
                            for f in report["failures"]))

    def test_missing_license_link_fails(self):
        ja = JA_MARKED.replace("[LICENSING.md](../../LICENSING.md) ",
                               "")
        report = gate.check(self.root, self.marked_tree(ja))
        self.assertFalse(report["ok"])
        self.assertTrue(any("license-scope link" in f
                            for f in report["failures"]))

    def test_missing_license_text_link_fails(self):
        ja = JA_MARKED.replace(
            "[Apache 2.0](../../LICENSES/Apache-2.0.txt)", "Apache 2.0")
        report = gate.check(self.root, self.marked_tree(ja))
        self.assertFalse(report["ok"])
        self.assertTrue(any("LICENSES/Apache-2.0.txt" in f
                            for f in report["failures"]))

    def test_source_without_markers_requires_none(self):
        report = gate.check(self.root, self.base_tree())
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["documents"][0]["claim_ok"])
        self.assertTrue(report["documents"][0]["license_ok"])


class HeadingLevelsTest(unittest.TestCase):
    def test_levels_and_fences(self):
        text = "# A\n\n```\n# nope\n```\n\n## B\n\n~~~\n## nope\n~~~\n\n### C\n"
        self.assertEqual(gate.heading_levels(text), [1, 2, 3])

    def test_heading_needs_a_space(self):
        self.assertEqual(gate.heading_levels("#nope\n# Yes\n"), [1])


class CommittedManifestTest(unittest.TestCase):
    def test_committed_manifest_loads_and_its_files_exist(self):
        path = ROOT / "docs" / "i18n-status.json"
        committed = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(committed["schema"], gate.MANIFEST_SCHEMA)
        report = gate.check(ROOT, committed)
        missing = [f for f in report["failures"]
                   if "missing from the tree" in f or "not listed" in f]
        self.assertEqual(missing, [], report["failures"])
        # The manifest is the source of truth: the gate must account
        # for exactly the translations it registers — derived from the
        # manifest, never a literal count, so registering a new
        # translation cannot break this test.
        expected = {(doc["source"], entry["locale"], entry["path"])
                    for doc in committed["documents"]
                    for entry in doc["translations"]}
        seen = [(d["source"], d["locale"], d["path"])
                for d in report["documents"]]
        self.assertEqual(len(seen), len(expected))
        self.assertEqual(set(seen), expected)

    def test_committed_translations_carry_source_markers(self):
        path = ROOT / "docs" / "i18n-status.json"
        committed = json.loads(path.read_text(encoding="utf-8"))
        report = gate.check(ROOT, committed)
        marker_failures = [f for f in report["failures"]
                           if "claims link" in f
                           or "license-scope link" in f]
        self.assertEqual(marker_failures, [], report["failures"])


if __name__ == "__main__":
    unittest.main()
