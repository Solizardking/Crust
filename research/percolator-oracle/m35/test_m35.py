"""The stories of this milestone against the exact programs, the proof, and rules that must be caught.

Needs the two files of M27 in M27_V3_ELF and M27_V0_ELF, the upstream file of M24 in M24_V0_ELF, and ``lean`` on the path. What is missing is skipped, and
that is not a pass.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import schedules                                                                                                    # noqa: E402

RECEIPT, BATCH = (json.loads((HERE / name).read_text()) for name in ("receipt.json", "batch.json"))
PAGE = (HERE / "README.md").read_text()
STANDARD = {"propext", "Classical.choice", "Quot.sound"}


def programs():
    paths = [os.environ.get(name) for name in ("M27_V3_ELF", "M27_V0_ELF", "M24_V0_ELF")]
    if not all(paths):
        raise unittest.SkipTest("a program file is not set")
    import run
    run.known(paths)
    schedules.ELFS.update(run.ELFS)


class Proof(unittest.TestCase):
    def test_lean_accepts_it_with_the_usual_axioms_only(self):
        if not shutil.which("lean"):
            self.skipTest("lean is not here")
        row = {"side": 1, "size": 2, "d": 3, "k": 0, "f": 0, "moments": [(0, 2), (0, 3)]}
        answers, axioms = schedules.lean([row, {**row, "moments": [(0, 3)]}])
        self.assertEqual(answers, [(1, 0, 2), (2, 0, 3)])
        self.assertEqual(axioms, RECEIPT["lean"]["axioms"])
        self.assertLessEqual({a for line in axioms for a in re.findall(r"[\w.]+", line.partition("axioms: ")[2])}, STANDARD)

    def test_no_shortcut_in_the_file(self):
        text = (HERE / "Schedules.lean").read_text()
        self.assertNotRegex(text, r"\b(sorry|admit|axiom|native_decide|unsafe|opaque)\b")
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), RECEIPT["lean"]["source_sha256"])


class Programs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        programs()

    def test_new_runs_agree_with_lean_and_keep_the_bounds(self):
        if not shutil.which("lean"):
            self.skipTest("lean is not here")
        done = [schedules.work((kind, program, story)) for kind, program in schedules.PLAN for story in (1000, 1001)]
        found = schedules.receipt(done)
        self.assertEqual(found["lean"]["different"], 0)
        for what, times in found["wrong rules, and for how many accounts they differ"].items():
            self.assertGreater(times["money or indexes"], 0, what)
        # One account that got one atom too much is noticed.
        done[0][3][0]["rows"][0]["got"] += 1
        self.assertEqual(schedules.receipt(done)["lean"]["different"], 1)

    def test_a_result_beyond_the_theorem_is_noticed(self):
        kind, program, story, ways = schedules.work(("feed", "M27 v3", 1002))
        rest = [schedules.work((k, p, 1002)) for k, p in schedules.PLAN[1:]]
        rows = ways[0]["rows"]
        rows[0]["got"] += 100
        with self.assertRaises(schedules.Different):
            schedules.receipt([(kind, program, story, ways), *rest])

    def test_twelve_together_leave_the_same_bytes(self):
        import batch
        elf = schedules.ELFS["M27 v3"]
        batch.ROUNDS = 2
        self.assertEqual(batch.measure(elf, 1)[1], batch.measure(elf, batch.TOGETHER)[1])


class Receipts(unittest.TestCase):
    def test_receipt(self):
        self.assertEqual((RECEIPT["lean"]["accounts computed"], RECEIPT["lean"]["different"]), (sum(r["accounts"] for r in RECEIPT["rows"]), 0))
        for row in RECEIPT["rows"]:
            self.assertEqual(row["times played"], row["stories"] * len(RECEIPT["ways"]))
            self.assertLessEqual(row["all traders together, atoms"]["most"], 0)
        v3, v0, _ = RECEIPT["rows"]
        self.assertEqual(v3["results_sha256"], v0["results_sha256"])

    def test_batch(self):
        self.assertTrue(BATCH["the same bytes in all accounts after every price change"])
        self.assertEqual((len(BATCH["before"]), len(BATCH["after"])), (3, 3))
        self.assertLessEqual(max(r["most compute units in one transaction"] for r in BATCH["after"]), 1_400_000)

    def test_the_page_says_what_the_receipts_say(self):
        before, after = BATCH["before"][0], BATCH["after"][0]
        for number in (*(r["settlements"] for r in RECEIPT["rows"]), sum(r["accounts"] for r in RECEIPT["rows"]), sum(r["times played"] for r in RECEIPT["rows"]), sum(r["two ways compared"] for r in RECEIPT["rows"]),
                       before["lamports for one price change"], after["lamports for one price change"], after["most compute units in one transaction"], before["compute units for one price change"][1], after["compute units for one price change"][1]):
            self.assertIn(f"{number:,}", PAGE)
        for what, times in RECEIPT["wrong rules, and for how many accounts they differ"].items():
            self.assertIn(f"| {what[0].upper() + what[1:]} | {times['money']:,} | {times['money or indexes']:,} |", PAGE)
        for program in RECEIPT["programs"].values():
            self.assertIn(program["sha256"], PAGE)
        for word in ("NOT RUN", "not proved"):
            self.assertIn(word, PAGE)


if __name__ == "__main__":
    unittest.main()
