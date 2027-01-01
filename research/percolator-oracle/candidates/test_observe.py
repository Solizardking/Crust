import copy
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import observe  # noqa: E402

RAW = (HERE / "reading.json").read_bytes()
RECEIPT, CHART = (json.loads((HERE / name).read_text()) for name in ("receipt.json", "chart.json"))


def changed(change):
    reading = copy.deepcopy(json.loads(RAW))
    change(reading)
    return json.dumps(reading).encode()


class ObserveTest(unittest.TestCase):
    def test_the_same_results_again(self):
        self.assertEqual(json.loads(json.dumps(observe.receipt(RAW))), RECEIPT)
        self.assertEqual(json.loads(json.dumps(observe.chart(RAW))), CHART)

    def test_every_planned_read_counts(self):
        for source in RECEIPT["sources"].values():
            self.assertEqual(source["answered"] + source["missing"], RECEIPT["planned"])
        self.assertEqual(len(CHART["rows"]), RECEIPT["planned"])

    def test_a_missing_read_is_not_fresh(self):
        reading = json.loads(RAW)
        # A read that brought nothing new, so that the later ones still know what they are the same as.
        n = next(n for n, row in enumerate(CHART["rows"]) if row[1] and row[1][1] <= 30 and reading["rows"][n][3:] == ["same", "same"])
        found = observe.receipt(changed(lambda r: r["rows"].__setitem__(n, [n, None, "late"])))
        self.assertEqual(found["planned"], RECEIPT["planned"])
        self.assertEqual(found["sources"]["pyth"]["fresh"], RECEIPT["sources"]["pyth"]["fresh"] - 1)
        self.assertEqual(found["sources"]["pyth"]["missing"], RECEIPT["sources"]["pyth"]["missing"] + 1)

    def test_an_incomplete_timetable_is_refused(self):
        for change in (lambda r: r["rows"].pop(), lambda r: r["rows"].pop(7), lambda r: r.update(planned_reads=239), lambda r: r["rows"].reverse(), lambda r: r["accounts"].update(pyth="1" * 32), lambda r: r.update(schema="x")):
            with self.assertRaises(SystemExit):
                observe.receipt(changed(change))

    def test_other_accounts_give_no_price(self):
        first = lambda r: next(row for row in r["rows"] if row[1])
        for change, source in ((lambda r: first(r)[3].__setitem__(0, first(r)[4][0]), "pyth"), (lambda r: first(r)[4].__setitem__(1, first(r)[4][1][:-2]), "chainlink"), (lambda r: r.update(genesis="1" * 32), "pyth")):
            self.assertLess(observe.receipt(changed(change))["sources"][source]["answered"], RECEIPT["sources"][source]["answered"])

    def test_good_numbers_do_not_open_a_market(self):
        def perfect(r):
            row = next(row for row in r["rows"] if row[1])
            r["rows"] = [[n, *row[1:]] for n in range(r["planned_reads"])]
        found = observe.receipt(changed(perfect))
        self.assertEqual(found["sources"]["pyth"]["answered"], 240)
        self.assertFalse(found["market_would_be_open"])

    def test_the_limit_is_still_thirty_seconds(self):
        self.assertEqual((observe.MOST_AGE, RECEIPT["most_age_seconds"], observe.APART), (30, 30, 50))

    def test_the_page_says_what_the_receipt_says(self):
        page, (pyth, chainlink) = (HERE / "README.md").read_text(), RECEIPT["sources"].values()
        for text in (f"| {pyth['fresh']} of 240 | {chainlink['fresh']} of 240 |", f"{RECEIPT['both_fresh']} of 240", f"{RECEIPT['one_or_more_fresh']} of 240", RECEIPT["reading_sha256"], f"{RECEIPT['apart']['most_bps']} hundredths",
                     f"| {pyth['age']['half']} s | {chainlink['age']['half']} s |", f"| {pyth['age']['oldest']} s | {chainlink['age']['oldest']} s |"):
            self.assertIn(text, page)


if __name__ == "__main__":
    unittest.main()
