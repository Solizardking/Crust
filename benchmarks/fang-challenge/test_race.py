"""Tests of the race's bookkeeping. They need no engine and no corpus. See RACE.md."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]), str(HERE.parents[1] / "sdk/python")]

import race
import race_receipt

GOOD = ("BOOKS 57850 accounts hold exactly what the list says: x\nRIGHT 60 bank hashes and the compute units of every block are those of the window; "
        "1050000 transactions, 0 of them failed; it has no receipts to compare\n")


def said(units=852864580, text=GOOD, **programs):
    of = {"units_own": 5, "units_agave": 0, "units_interpreter": 0, **programs}
    return "RESULT " + json.dumps({"ms": 2000, "blocks": 60, "transactions": 1050000, "compute_units": units, "ms_until_all_is_cleaned": 2100, "processor_ms": 9000,
                                   "ms_per_block": {}, "engine_report": {"later": of}}) + "\n" + text


def rows(**change):
    made = [{"name": f"race-{n}-{e}", "engine": e, "setting": {}, "seconds": s + n / 10, "right": True, "exit": 0, "seconds_from_start_to_exit": s, "peak_mb": 1}
            for n in (1, 2, 3) for e, s in (("crust", 5.0), ("fang", 10.0), ("agave", 30.0))]
    made[4].update(change)
    return made


class Race(unittest.TestCase):
    def test_a_run_is_right_only_with_all_its_work(self):
        self.assertTrue(race.read(None, "fang", said())["right"])
        for text in (said(units=1), said(text=""), said() + "WRONG x\n", said(units_agave=1), said(units_interpreter=1), said(units_own=0), "", said() + said()):
            self.assertFalse(race.read(None, "fang", text)["right"])

    def test_ratios_are_taken_within_rounds(self):
        engines, ratios = race_receipt.compare(rows())
        self.assertEqual((engines["fang"]["median_seconds"], engines["fang"]["rounds"]), (10.2, 3))
        self.assertEqual(ratios["fang / crust"], {"median": 1.96, "least": 1.94, "most": 1.98})

    def test_no_round_is_left_out(self):
        for change in ({"right": False}, {"exit": 1}, {"name": "race-9-fang"}, {"setting": {"threads": 2}}):
            with self.assertRaises(ValueError):
                race_receipt.compare(rows(**change))

    def test_the_setting_with_the_lowest_right_median_goes_into_the_race(self):
        with tempfile.TemporaryDirectory() as folder:
            tried = [(e, t, s, True) for e in race.TRIED for t, s in ((3, 5), (4, 4), (3, 5), (4, 4))] + [("fang", 9, 1, False)]
            Path(folder, "runs.jsonl").write_text("".join(json.dumps({"kind": "tune", "engine": e, "setting": {"threads": t}, "seconds": s, "right": r}) + "\n" for e, t, s, r in tried))
            self.assertEqual({e: s["threads"] for e, s in race.best(SimpleNamespace(logs=Path(folder), one_by_one=False)).items()}, dict.fromkeys(race.TRIED, 4))

    def test_the_receipt_says_what_its_runs_say(self):
        found = json.loads((HERE / "receipts/race-small-x86_64.json").read_text("utf-8"))
        engines, ratios = race_receipt.compare(found["all_runs"]["race"])
        self.assertEqual((engines, ratios), (found["engines"], found["ratios_within_rounds"]))
        self.assertGreaterEqual(min(e["rounds"] for e in engines.values()), 5)
        self.assertFalse(found["comparable"])
        self.assertEqual({len(m) for m in found["refused_mistakes"].values()}, {7})

    def test_the_second_receipt_says_what_its_runs_say_in_both_lanes(self):
        found = json.loads((HERE / "receipts/race-one-by-one-small-x86_64.json").read_text("utf-8"))
        self.assertFalse(found["comparable"])
        self.assertEqual(set(found["lanes"]), {"all blocks at hand", "one block at a time"})
        for lane in found["lanes"].values():
            self.assertEqual(race_receipt.compare(lane["all_runs"]["race"]), (lane["engines"], lane["ratios_within_rounds"]))
            self.assertGreaterEqual(min(e["rounds"] for e in lane["engines"].values()), 5)
            self.assertEqual({e: len(m) for e, m in lane["refused_mistakes"].items()}, {"crust": 2, "fang": 9, "agave": 9})
        self.assertTrue(all(r["name"].startswith("alone-") for r in found["lanes"]["one block at a time"]["all_runs"]["race"]))

    def test_no_engine_looks_ahead_in_the_second_lane(self):
        o = SimpleNamespace(bin=Path("b"), crust=Path("c"), files=Path("f"), one_by_one=True)
        for engine in race.TRIED:
            argv, env = race.command(o, engine, race.TRIED[engine][0], Path("x"))
            self.assertEqual(("--one-by-one" in argv, env.get("ONE_BY_ONE")), (True, None) if engine == "crust" else (False, "1"))
        o.one_by_one = False
        self.assertFalse(any("ONE_BY_ONE" in race.command(o, e, race.TRIED[e][0], Path("x"))[1] for e in race.TRIED))


if __name__ == "__main__":
    unittest.main()
