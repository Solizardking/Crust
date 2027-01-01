"""python3 -B -m unittest discover -s release/triage"""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import triage  # noqa: E402

LAST = Path(__file__).resolve().parent / "2027-01-01"


def pull(n, who="ann", title="BUILD-99: a thing", state="open", at=None):
    return {"number": n, "title": title, "body": "", "state": state, "user": {"login": who}, "html_url": f"https://x/{n}", "pull_request": {"merged_at": at}}


def slot(**more):
    return {"slot_id": "BUILD-99", "issue": 9, "issue_url": "https://github.com/a/b/issues/9", "title": "t", "contributor": "Ann", "status": "active", "stage": "activated_pr_pending", "reward_sol": .25, "deadline": "2027-01-06", **more}


def table(name):
    with (LAST / f"{name}.csv").open(newline="") as f:
        return list(csv.DictReader(f))


class Triage(unittest.TestCase):
    def verdict(self, *pulls, at="2027-01-01T00:00Z", related=None, **more):
        return triage.bounties({"repo": "a/b", "slots": [slot(**more)]}, {p["number"]: p for p in pulls}, related or {}, at)[0]

    def test_bounty_rows(self):
        self.assertEqual(self.verdict(pull(1))["verdict"], "DELIVERED, WAITS FOR REVIEW")
        self.assertEqual(self.verdict(pull(1, state="closed", at="2026-12-30"))["verdict"], "MERGED, WAITS FOR A DECISION")
        self.assertEqual(self.verdict(pull(1, state="closed"))["verdict"], "CLOSED WITHOUT MERGE")
        self.assertEqual(self.verdict(pull(1, title="for issue #9"))["verdict"], "DELIVERED, WAITS FOR REVIEW")
        self.assertEqual(self.verdict(status="open", stage="open_for_activation", contributor=None)["verdict"], "OPEN")

    def test_someone_elses_work_or_another_row_does_not_count(self):
        for other in (pull(1, who="bob"), pull(1, title="BUILD-991: a thing"), pull(1, title="XBUILD-99"), pull(1, title="for #99")):
            self.assertEqual(self.verdict(other)["verdict"], "NO PULL REQUEST FOUND")

    def test_another_repository_needs_the_name_of_the_row(self):
        self.assertEqual(self.verdict(related={"a/c": {1: pull(1, title="for #9")}})["verdict"], "NO PULL REQUEST FOUND")
        self.assertEqual(self.verdict(related={"a/c": {1: pull(1)}})["verdict"], "DELIVERED, WAITS FOR REVIEW")

    def test_a_deadline_that_is_over_goes_to_the_owner(self):
        self.assertEqual((self.verdict()["approval"], self.verdict(at="2027-01-07T00:00Z")["approval"]), ("contributor", "owner: extend or release"))

    def test_accepted_is_never_paid_without_a_payment(self):
        row = self.verdict(status="accepted", stage="accepted_awaiting_address", acceptance_comment_url="https://x/c")
        self.assertEqual(row["verdict"], "ACCEPTED, NOT PAID")
        self.assertEqual(self.verdict(status="accepted", stage="accepted_awaiting_address")["verdict"], "ACCEPTED, EVIDENCE LINK MISSING")

    def test_a_cell_is_never_a_formula(self):
        with tempfile.TemporaryDirectory() as t:
            triage.write(Path(t) / "x.csv", [{"a": "=1+1", "b": "", "c": 3}])
            self.assertEqual((Path(t) / "x.csv").read_text(), "a,b,c\n'=1+1,,3\n")

    def test_the_saved_tables_fit_the_ledger_and_hold_no_address(self):
        rows = table("bounties")
        self.assertEqual((len(rows), len({r["slot"] for r in rows}), sum(r["verdict"] == "PAID" for r in rows)), (212, 212, 0))
        self.assertEqual(sum(float(r["reward_sol"]) for r in rows), 53)
        for file in LAST.iterdir():
            self.assertNotRegex(file.read_text(), r"(?<![\w/])[1-9A-HJ-NP-Za-km-z]{43,44}(?![\w/])")
        for r in table("pull-requests"):
            self.assertIn(r["verdict"], ("READY FOR REVIEW", "NEEDS CORRECTION", "BLOCKED", "DUPLICATE/SUPERSEDED", "HOLD"))
            if r["verdict"] == "DUPLICATE/SUPERSEDED":
                self.assertEqual(r["files"], r["files_same_as_main"])

    def test_the_notes_name_rows_of_the_ledger(self):
        slots = {r["slot"] for r in table("bounties")}
        self.assertLessEqual(set(triage.NOTES), slots)
        self.assertTrue(all(n["links"] for n in json.loads(json.dumps(triage.NOTES)).values()))


if __name__ == "__main__":
    unittest.main()
