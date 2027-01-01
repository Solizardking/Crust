import json
from pathlib import Path
import tempfile
import unittest

import day
from day import observe

HERE = Path(__file__).resolve().parent


class Day(unittest.TestCase):
    """The recorded hour of observe.py, played through the day's tools."""

    def setUp(self):
        self.hour = json.loads((HERE.parent / "reading.json").read_text())          # each test has its own copy
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.rows = Path(folder.name) / "rows.jsonl"
        self.plan = {**day.planned(HERE / "plan.json"), "begins_unix": self.hour["began_unix"], "planned_reads": 240}
        self.write(self.hour["rows"])

    def write(self, rows, end=""):
        self.rows.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows) + end)

    def test_same_numbers_as_the_hour(self):
        self.assertEqual(json.loads(day.finish(self.plan, self.rows)), self.hour)
        got, hour = day.receipt(self.plan, self.rows), json.loads((HERE.parent / "receipt.json").read_text())
        for key in set(hour) - {"schema", "reading_sha256"}:
            self.assertEqual(got[key], hour[key], key)
        self.assertEqual((got["longest_without_seconds"]["two fresh prices"], got["each_hour"]), (345, [{"from": 0, "pyth": 132, "chainlink": 36, "both": 23}]))

    def test_a_read_that_was_not_made_is_not_fresh(self):
        keep = [r for r in self.hour["rows"] if r[0] not in range(100, 200)]
        at = next(i for i, r in enumerate(keep) if r[0] == 200)
        keep[at][3:] = [json.loads(json.dumps(next(r[i] for r in reversed(self.hour["rows"][:200]) if r[1] and r[i] != "same"))) if v == "same" else v for i, v in enumerate(keep[at][3:], 3)]
        self.write(keep, '[200,1,2,"cut o')
        got = day.receipt(self.plan, self.rows)
        self.assertEqual((got["planned"], got["reads_without_an_answer"]["not made"], got["sources"]["pyth"]["planned"]), (240, 100, 240))
        self.assertGreaterEqual(got["longest_without_seconds"]["two fresh prices"], 1500)
        self.assertLess(got["sources"]["pyth"]["fresh"], 132)

    def test_no_read_outside_the_plan(self):
        self.write([*self.hour["rows"], [240, None, "late"]])
        self.assertRaises(SystemExit, day.finish, self.plan, self.rows)

    def test_another_answer_is_noticed(self):
        other = self.rows.with_name("other.jsonl")
        first = json.loads(json.dumps(self.hour["rows"]))
        data = bytearray.fromhex(first[0][3][1])
        data[73] ^= 1                                                                # the lowest byte of the price
        first[0][3][1] = data.hex()
        other.write_text("".join(json.dumps(r) + "\n" for r in first))
        self.assertEqual(day.compare((self.plan, self.rows), (self.plan, self.rows))["pyth"]["different"], 0)
        self.assertEqual(day.compare((self.plan, self.rows), (self.plan, other))["pyth"]["different"], 1)

    def test_the_plan_is_the_published_one(self):
        plan = day.planned(HERE / "plan.json")
        self.assertEqual((plan["planned_reads"] * plan["every_seconds"], plan["begins_unix"], observe.MOST_AGE), (86400, 1798819200, plan["most_age_seconds"]))


if __name__ == "__main__":
    unittest.main()
