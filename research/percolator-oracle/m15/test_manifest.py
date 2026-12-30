"""Tests of the manifest checker, on made-up records in a temporary folder."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manifest as m  # noqa: E402


class Manifest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "m0").mkdir()
        (self.root / "m0/receipt.json").write_text(json.dumps({"cases": [3], "live": False}))
        self.good = {"files": m.files(self.root), "claims": [
            {"id": "a", "status": "reproduced", "how": "made up", "evidence": ["m0/receipt.json"],
             "values": [["m0/receipt.json", ["cases", 0], 3], ["m0/receipt.json", ["live"], False]]}]}

    def change(self, **claim):
        bad = copy.deepcopy(self.good)
        bad["claims"][0].update(claim)
        return m.problems(bad, self.root)

    def test_a_right_manifest_has_no_problems(self):
        self.assertEqual(m.problems(self.good, self.root), [])

    def test_each_wrong_claim_is_noticed(self):
        for claim in ({"status": "passed"}, {"how": ""}, {"evidence": []}, {"evidence": ["m0/other.json"]},
                      {"values": [["m0/receipt.json", ["cases", 0], 4]]}, {"values": [["m0/receipt.json", ["live"], 0]]},
                      {"values": [["m0/receipt.json", ["gone"], 1]]}, {"values": [["m0/gone.json", ["live"], False]]}):
            with self.subTest(claim):
                self.assertEqual(len(self.change(**claim)), 1)

    def test_changed_added_and_removed_files_are_noticed(self):
        (self.root / "new.md").write_text("new")
        self.assertEqual(m.problems(self.good, self.root), ["new.md: not in the manifest"])
        (self.root / "new.md").unlink()
        (self.root / "m0/receipt.json").write_text(json.dumps({"cases": [3], "live": False}) + "\n")
        self.assertEqual(m.problems(self.good, self.root), ["m0/receipt.json: other contents"])

    def test_a_claim_listed_twice_is_noticed(self):
        self.good["claims"] *= 2
        self.assertEqual(m.problems(self.good, self.root), ["a: listed twice"])

    def test_the_real_manifest_holds(self):
        self.assertEqual(m.problems(json.loads((m.HERE / "manifest.json").read_text(encoding="utf-8")), m.ORACLE), [])


if __name__ == "__main__":
    unittest.main()
