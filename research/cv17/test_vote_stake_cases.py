"""The comparison itself, without the reference: which outcomes pass and which fail."""
import json
import stat
import sys
import tempfile
import unittest
from pathlib import Path

from research.cv17 import vote_stake_cases as cases


class VoteStakeCases(unittest.TestCase):
    def test_the_accounts_are_the_same_every_time(self):
        self.assertEqual(list(cases.cases(20, 7)), list(cases.cases(20, 7)))
        self.assertNotEqual(list(cases.cases(20, 7)), list(cases.cases(20, 8)))

    def test_crust_reads_every_random_account_that_was_not_changed(self):
        rows = [(kind, data) for name, kind, data in cases.cases(300, 3) if name == "random"]
        self.assertEqual({kind for kind, _ in rows}, {"vote", "stake"})
        for kind, data in rows:
            self.assertEqual(len(data), cases.DECODERS[kind][2])
            self.assertIsNone(cases.crust(kind, data)[1])

    def test_only_two_outcomes_fail(self):
        state = {"root": 1}
        self.assertEqual(cases.judge(state, None, {"ok": True, "state": {"root": 1}}), "same")
        self.assertEqual(cases.judge(None, "no", {"ok": False}), "refused by both")
        self.assertEqual(cases.judge(None, "no", {"ok": True, "state": state}), "read by Agave only: no")
        self.assertEqual(cases.judge(state, None, {"ok": True, "state": {"root": 2}}), cases.DIFFERENT)
        self.assertEqual(cases.judge(state, None, {"ok": True, "state": {"root": 1, "more": 0}}), cases.DIFFERENT)
        self.assertEqual(cases.judge(state, None, {"ok": False}), cases.ONLY_CRUST)
        self.assertEqual(cases.judge(state, None, {}), cases.ONLY_CRUST)

    def fake(self, body):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "reference"
        path.write_text(f"#!{sys.executable}\nimport json, sys\nfor line in sys.stdin:\n    {body}\n")
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return path

    def test_a_wrong_reference_is_found_and_a_short_answer_stops(self):
        rows = [("random", "stake", next(data for name, kind, data in cases.cases(20, 1) if (name, kind) == ("random", "stake")))]
        state = cases.crust(*rows[0][1:])[0]
        for wrong, result in ((state, "same"), ({**state, "delegated_lamports": state["delegated_lamports"] ^ 1}, cases.DIFFERENT)):
            answer = json.dumps(json.dumps({"ok": True, "state": wrong}))
            results, bad, _ = cases.compare(rows, self.fake(f"print({answer})"))
            self.assertEqual((dict(results["stake"]), len(bad)), ({result: 1}, result != "same"))
        with self.assertRaises(RuntimeError):
            cases.compare(rows, self.fake("pass"))

    def test_the_reference_never_gets_what_crust_expects(self):
        rows = list(cases.cases(3, 1))
        with self.assertRaises(RuntimeError):                                   # it answers nothing if a request has another field
            cases.compare(rows, self.fake("set(json.loads(line)) == {'kind', 'key', 'data_hex'} or print(1)"))


if __name__ == "__main__":
    unittest.main()
