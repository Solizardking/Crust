"""Guards for examples/build-template/, the BUILD-* example template.

The template's one load-bearing property is that it fails closed: an
uninstantiated copy must never produce a passing check. These tests pin
that property and the template's receipt skeleton, without running any
prover (the harness is stdlib-only and refuses before touching sources).
The instantiation path itself is exercised by hand when a template is
built or changed, and the run is reported in the PR — as with the
negative-tests harness, the end-to-end evidence is a reported run, not
a unit test.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "examples" / "build-template"


class BuildTemplateTest(unittest.TestCase):
    def test_pristine_template_fails_closed(self):
        run = subprocess.run(
            [sys.executable, str(TEMPLATE / "replay.py"), "--check"],
            capture_output=True, text=True, cwd=TEMPLATE)
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
        self.assertIn("TEMPLATE NOT INSTANTIATED", run.stdout)

    def test_pristine_template_pin_also_refused(self):
        run = subprocess.run(
            [sys.executable, str(TEMPLATE / "replay.py"), "--pin"],
            capture_output=True, text=True, cwd=TEMPLATE)
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)

    def test_template_package_shape(self):
        for rel in ("README.md", "RECEIPT.md", "program.crust", "replay.py",
                    "cases.json", "expected_results.json",
                    "negative-tests.fragment.json", "receipt.template.json",
                    "reference/reference.py"):
            self.assertTrue((TEMPLATE / rel).is_file(), rel)
        for stem in ("broken_01", "broken_02", "broken_03", "broken_04"):
            self.assertTrue((TEMPLATE / "broken" / f"{stem}.crust").is_file(), stem)
            self.assertTrue(
                (TEMPLATE / "broken" / f"{stem}.expected.json").is_file(), stem)

    def test_receipt_skeleton_is_marked_template(self):
        doc = json.loads((TEMPLATE / "receipt.template.json").read_text())
        self.assertIs(doc["template"], True)
        self.assertEqual(doc["verdict"], "template_not_run")

    def test_expected_results_placeholder_is_marked_template(self):
        doc = json.loads((TEMPLATE / "expected_results.json").read_text())
        self.assertIs(doc["template"], True)


if __name__ == "__main__":
    unittest.main()
