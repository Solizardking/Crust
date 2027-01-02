import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release/matrix"))
import matrix  # noqa: E402
import validator_view  # noqa: E402

DATA = json.loads((matrix.HERE / "matrix.json").read_text())


class Matrix(unittest.TestCase):
    def setUp(self):
        self.data = copy.deepcopy(DATA)
        self.row = self.data["tracks"][0]

    def found(self, read=lambda commit, file: b""):
        return [f for f in matrix.faults(self.data, read) if "another sha256" not in f]

    def test_the_page_is_made_from_the_data(self):
        self.assertEqual((matrix.HERE / "README.md").read_text(), matrix.page(DATA))

    def test_every_field_is_there(self):
        self.assertEqual(self.found(), [])
        self.row["blocker"] = ""
        self.assertEqual(len(self.found()), 1)

    def test_nothing_is_ready_for_real_use(self):
        self.assertNotIn("GO", {r["real"] for r in DATA["tracks"]})
        self.row["real"] = "GO"
        self.assertIn("outside review", self.found()[0])
        self.row["real"] = "READY"
        self.assertEqual(len(self.found()), 1)

    def test_a_changed_or_missing_receipt_is_noticed(self):
        one = {"numbers": {}, "tracks": [{**self.row, "pins": self.row["pins"][:1]}]}
        self.assertIn("another sha256", matrix.faults(one, lambda *_: b"changed")[0])
        self.assertIn("is not in", matrix.faults(one, lambda *_: None)[0])

    def test_a_number_that_the_receipt_does_not_say_is_noticed(self):
        pin = {**self.row["pins"][0], "file": "r.json", "sha256": matrix.hashlib.sha256(b'{"a": [{"b": 2}]}').hexdigest()}
        one = {"tracks": [{**self.row, "pins": [pin]}], "numbers": {"r.json": {"a.0.b": 2}}}
        read = lambda *_: b'{"a": [{"b": 2}]}'
        self.assertEqual(matrix.faults(one, read), [])
        for path in ("a.0.b", "a.1.b", "c"):
            one["numbers"] = {"r.json": {path: 3}}
            self.assertEqual(len(matrix.faults(one, read)), 1, path)

    def test_a_draft_that_moved_on_is_named(self):
        pin = {**self.row["pins"][0], "commit": "a" * 40, "sha256": matrix.hashlib.sha256(b"old").hexdigest()}
        one = {"tracks": [{**self.row, "pins": [pin]}]}
        for now, data, word, old in (("a" * 40, b"old", "same commit", False), ("b" * 40, b"old", "newer commits, same file", False), ("b" * 40, b"new", "changed", True), ("b" * 40, None, "gone", True), ("", b"old", "no answer", True)):
            lines, found = matrix.heads(one, lambda ref: now, lambda *_: data)
            self.assertEqual((lines[0][:25].strip(), found), (word, old))

    def test_the_view_of_the_validator_receipts(self):
        saved = json.loads((matrix.HERE / "validator.json").read_text())
        pins = {p["file"]: p for r in DATA["tracks"] for p in r["pins"]}
        self.assertEqual({r["file"] for r in saved["receipts"]}, set(validator_view.WHERE))
        for row in saved["receipts"]:
            self.assertEqual({k: row[k] for k in ("commit", "sha256", "pull_request")}, {k: pins[row["file"]][k] for k in ("commit", "sha256", "pull_request")})
            self.assertEqual((row["by_somebody_else"], row["public_network"], row["votes"]), ("NOT RUN", False, False))
            for field in validator_view.FIELDS:
                self.assertEqual(row[field] is None, field not in validator_view.WHERE[row["file"]][1], field)
        self.assertEqual(saved["public_voting"], "DISABLED")

    def test_the_merge_order_names_what_a_row_rests_on(self):
        text = (matrix.HERE / "merge-order.md").read_text()
        for pin in (p for r in DATA["tracks"] for p in r["pins"] if p["pull_request"] and p["pull_request"] >= 1422):
            self.assertIn(f"/pull/{pin['pull_request']})", text)
        self.assertIn("Nothing was merged", text)

    def test_the_validator_page_shows_the_numbers_that_are_checked(self):
        text = (matrix.HERE / "validator.md").read_text()
        for file, numbers in DATA["numbers"].items():
            for path, right in numbers.items() if file.startswith("research/cv17/") else ():
                if right and right is not True:
                    self.assertIn(f"{right:,}", text, f"{file} {path}")


if __name__ == "__main__":
    unittest.main()
