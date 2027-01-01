"""The books of this milestone against the exact programs, and wrong books that must be caught.

Needs the two files of M27 in M27_V3_ELF and M27_V0_ELF, the upstream file of M24 in M24_V0_ELF, and ``lean`` on the path for the proof. What is missing is
skipped, and that is not a pass.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run                                                                                                          # noqa: E402
from economics import Different                                                                                     # noqa: E402

RECEIPT, LOAD = (json.loads((HERE / name).read_text()) for name in ("receipt.json", "keeper-load.json"))
PAGE = (HERE / "README.md").read_text()
# story, module, what is right, what is wrong
WRONG = {
    "a trade fee is rounded down": ("feed", "economics", "return up(cost(size, price) * self.fee, BPS)", "return cost(size, price) * self.fee // BPS"),
    "only the buyer pays the trade fee": ("feed", "economics", 'self.charge(who, "trade", self.trade_fee(size, price))', 'self.charge(who, "trade", self.trade_fee(size, price) * (change > 0))'),
    "the fee is taken before the loss is settled": ("feed", "economics", "            self.settle(who, price)\n            row = self.rows[who]\n", "            self.charge(who, \"trade\", 0 if self.rows[who][\"price\"] == price else 1)\n            self.settle(who, price)\n            row = self.rows[who]\n"),
    "an account fee is forgotten for the first slot": ("feed", "economics", "self.account_fee * (self.slot - row[\"since\"])", "self.account_fee * (self.slot - row[\"since\"] - 1)"),
    "an account fee starts again only after a trade": ("feed", "economics", "            row[\"since\"] = self.slot\n", "            row[\"since\"] = self.slot - 1\n"),
    "a feed market has no funding": ("feed", "economics", "self.book.segment((slots - 1) % STEP, self.rate(before), self.price)", "pass"),
    "a feed market has funding for every slot": ("feed", "economics", "(slots - 1) % STEP, self.rate(before)", "slots, self.rate(before)"),
    "shorts pay when the mark is above": ("mark", "economics", "* (1 if mark > self.price else -1)", "* (-1 if mark > self.price else 1)"),
    "the funding rate has no limit": ("mark", "economics", "min(abs(mark - self.price) * FUNDING // self.price, self.most_funding)", "abs(mark - self.price) * FUNDING // self.price"),
    "what is left of funding is lost": ("mark", "economics", "row[\"index\"] + up(funding * whole, size) if size else 0", "self.index[mine] if size else 0"),
    "who asks for everything gets it without the fee": ("feed", "economics", "self.book.rows[side][\"capital\"] if everything else amount", "amount"),
    "the price arrives at once": ("mark", "economics", "if room >= abs(self.mark - self.price):", "if True:"),
    "the rest of a price step is lost": ("mark", "economics", "self.price + (room if self.mark > self.price else -room), left", "self.price + (room if self.mark > self.price else -room), 0"),
    "the price step grows with the price": ("mark", "economics", "self.anchor * self.move", "self.price * self.move"),
    "anybody may grow while the price walks": ("mark", "economics", "life.trade(buyer, seller, amount, LOCKED)", "life.trade(buyer, seller, amount)"),
    "a liquidation closes one less": ("liquidation", "liquidation", "    return low\n", "    return max(1, low - 1)\n"),
    "a liquidation closes everything": ("liquidation", "liquidation", "    return low\n", "    return size\n"),
    "a liquidation forgets its own fee": ("liquidation", "liquidation", "money - min(money, up(cost(q, price) * fee, BPS)) >=", "money >="),
    "the other side does not shrink": ("liquidation", "liquidation", "abs(sizes[0]) * WHOLE // whole", "WHOLE"),
    "a position at the margin is closed": ("liquidation", "liquidation", "if money[0] >= needed(sizes[0], price):", "if money[0] >= needed(sizes[0], price, 2 * KEEP):"),
    "both instruments have one price": ("two", "two", "size * (self.prices[a] - row[\"prices\"][a])", "size * (self.prices[A] - row[\"prices\"][A])"),
    "both instruments have one funding index": ("two", "two", "(self.index[a][side] - row[\"index\"][a])", "(self.index[A][side] - row[\"index\"][a])"),
    "a fee is taken once for both sides": ("two", "two", "                self.fees += taken\n", "                self.fees += taken if change > 0 else 0\n"),
}


def setUpModule():
    paths = [os.environ.get(name) for name in ("M27_V3_ELF", "M27_V0_ELF", "M24_V0_ELF")]
    if all(paths):
        run.known(paths)


def programs():
    if not run.ELFS:
        raise unittest.SkipTest("a program file is not set")
    return run.ELFS


def wrong(module, right, other):
    """The module with one rule changed."""
    source = (HERE / f"{module}.py").read_text()
    if source.count(right) != 1:
        raise ValueError(f"{right!r} is {source.count(right)} times in {module}.py")
    scope = type(sys)(f"wrong_{module}")
    scope.__file__ = str(HERE / f"{module}.py")
    exec(compile(source.replace(right, other), "wrong", "exec"), scope.__dict__)
    return scope


class Economics(unittest.TestCase):
    def test_every_story_in_every_program(self):
        states = {}
        for story, program, _ in run.PLAN:
            elf = programs()[program]
            states[story, program] = [run.STORIES[story](elf, f"test:{story}:{n}")["states"] for n in range(6)]
        for story in ("feed", "liquidation"):
            self.assertEqual(states[story, "M27 v3"], states[story, "M27 v0"])

    def test_wrong_books_are_caught(self):
        passed = []
        for name, (story, module, right, other) in WRONG.items():
            scope = wrong(module, right, other)
            live = scope.live if module != "economics" else (lambda elf, seed: scope.live(elf, seed, story))
            elf = programs()["M27 v3" if story in ("feed", "liquidation") else "upstream v0"]
            for n in range(40):
                try:
                    live(elf, f"34:{story}:{n}")
                except (Exception,) as error:
                    if not isinstance(error, (AssertionError, scope.Different, Different)):
                        raise
                    break
            else:
                passed.append(name)
        self.assertEqual(passed, [])

    def test_the_patched_program_has_no_mark_market(self):
        """M27 refuses every trade whose price does not come from a fresh report."""
        with self.assertRaises(AssertionError) as caught:
            run.STORIES["mark"](programs()["M27 v3"], "34:mark:0")
        self.assertIn("('trade', 27, ", str(caught.exception))

    def test_the_receipt(self):
        self.assertEqual(RECEIPT["schema"], run.SCHEMA)
        self.assertEqual([(r["story"], r["program"], r["runs"]) for r in RECEIPT["rows"]], list(run.PLAN))
        for name, row in RECEIPT["programs"].items():
            self.assertTrue(row["sha256"] in run.m24.model.ELFS if name == "upstream v0" else row["sha256"] == run.m27.PATCHED[name.split()[1]]["sha256"])
        states = {(r["story"], r["program"]): r["states_sha256"] for r in RECEIPT["rows"]}
        for story in ("feed", "liquidation"):
            self.assertEqual(states[story, "M27 v3"], states[story, "M27 v0"])
        self.assertEqual((RECEIPT["totals"]["runs"], RECEIPT["totals"]["different stories"], RECEIPT["totals"]["runs that closed their market"]), (720, 480, 360))
        for row in RECEIPT["rows"]:
            self.assertEqual(row["markets closed"], row["steps by name and answer"].get("close the market", {}).get("done", 0) and row["runs"])
            self.assertEqual(row["steps"], sum(sum(answers.values()) for answers in row["steps by name and answer"].values()))
            self.assertGreaterEqual(row["least left by rounding"], 0)

    def test_the_page_says_what_the_receipts_say(self):
        rows = RECEIPT["rows"]
        for number in (*(v for k, v in RECEIPT["totals"].items() if k != "different"), sum(r["steps"] for r in rows), sum(r["comparisons"] for r in rows), *(r[k] for r in rows for k in ("steps", "comparisons", "most units in one step")),
                       *(r["lamports for one price change"] for r in LOAD["rows"]), *(r["units for one price change"] for r in LOAD["rows"])):
            self.assertIn(f"{number:,}", PAGE)
        self.assertIn(f"{len(WRONG)} wrong rules", PAGE)
        self.assertEqual(LOAD["elf_sha256"], RECEIPT["programs"]["M27 v3"]["sha256"])

    def test_the_proof(self):
        if not shutil.which("lean"):
            self.skipTest("lean is not here")
        done = subprocess.run(["lean", "Economics.lean"], cwd=HERE, capture_output=True, text=True, timeout=300)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        found = re.findall(r"depends on axioms: \[(.*?)\]", done.stdout)
        self.assertEqual(len(found), 6)
        self.assertLessEqual(set(", ".join(found).split(", ")), {"propext", "Classical.choice", "Quot.sound"})


if __name__ == "__main__":
    unittest.main()
