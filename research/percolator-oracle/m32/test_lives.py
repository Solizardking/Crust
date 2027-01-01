"""The book of ``lives.py`` against the exact programs, and wrong books that must be caught.

Needs the two files of M27 in M27_V3_ELF and M27_V0_ELF, and ``lean`` on the path for the proof. What is missing is skipped, and that is not a pass.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest

import lives

HERE = Path(__file__).resolve().parent
RECEIPT = json.loads((HERE / "receipt.json").read_text())
SOURCE = (HERE / "lives.py").read_text()

WRONG = {
    "a change is rounded up": ("* (price - row[\"price\"]) // ONE  ", "* (price - row[\"price\"]) // ONE + 1  "),
    "a loss is rounded toward nothing": ("        row[\"price\"] = price\n", "        change += change < 0 and row[\"position\"] * (price - row[\"price\"]) % ONE > 0\n        row[\"price\"] = price\n"),
    "a loss always comes from the money": ("used = min(loss, row[\"gains\"][-mine])", "used = 0"),
    "a gain that is not paid for covers a loss": ("self.paid[mine] >= self.owed(mine)", "True"),
    "a gain never covers a loss of its own side": ("self.paid[mine] >= self.owed(mine)", "False"),
    "what a gain covers stays with the other side": ("        self.paid[mine] += used\n", "        self.paid[-mine] += used\n"),
    "a gain belongs to the winner's side": ("row[\"gains\"][-mine] += change", "row[\"gains\"][mine] += change"),
    "a loser pays one less": ("        self.paid[mine] += loss\n", "        self.paid[mine] += loss - 1\n"),
    "the seller is not settled": ("            self.settle(who, price)\n", "            if change > 0:\n                self.settle(who, price)\n"),
    "a trade costs something": ("            self.rows[who][\"position\"] += change\n", "            self.rows[who][\"position\"] += change\n            self.rows[who][\"capital\"] -= 1\n"),
    "a gain is taken but stays in the pot": ("            self.paid[side] -= row[\"gains\"][side]\n", ""),
    "a payment is not written down": ("        self.paid_out += amount\n", ""),
    "others may be late": ("None if smaller else LOCKED", "None"),
    "nobody trades while others are late": ("None if smaller else LOCKED", "LOCKED"),
    "an old look is good enough": ("if not self.current(side):", "if False:"),
    "one more than the money allows": ("most + 1, LIMIT)", "most + 1, None)"),
}


def elf(name):
    path = os.environ.get(f"M27_{name.upper()}_ELF")
    if not path:
        raise unittest.SkipTest(f"M27_{name.upper()}_ELF is not set")
    return lives.m27.known(path, name)


class Lives(unittest.TestCase):
    def test_a_few_lives_in_both_programs(self):
        self.assertEqual(*(lives.many(elf(name), 20, "test")["all_account_states_sha256"] for name in ("v3", "v0")))

    def test_wrong_books_are_caught(self):
        program, passed = elf("v3"), []
        for name, (right, wrong) in WRONG.items():
            self.assertEqual(SOURCE.count(right), 1, name)
            scope = {"__name__": "wrong", "__file__": str(HERE / "lives.py")}
            exec(compile(SOURCE.replace(right, wrong), "wrong", "exec"), scope)
            try:
                scope["many"](program, 60, "test")
                passed.append(name)
            except SystemExit:
                pass
        self.assertEqual(passed, [])

    def test_the_money_a_position_needs_is_rounded_up(self):
        program, size, price = elf("v3"), 1_234_567, lives.m27.PRICE // 100
        need = lives.cost(size, price)
        self.assertNotEqual(need, size * price // lives.ONE)
        for deposit, expect in ((need, None), (need - 1, lives.LIMIT)):
            for buyer, seller in ((0, 1), (1, 0)):
                lives.Life(program, [deposit, 10**9, 10**6, 10**6]).trade(buyer, seller, size, expect)

    def test_the_receipt(self):
        self.assertEqual(RECEIPT["schema"], lives.SCHEMA)
        self.assertTrue(RECEIPT["same_account_states_in_both_programs"])
        for name, row in RECEIPT["programs"].items():
            self.assertEqual((row["sha256"], row["bytes"]), (lives.m27.PATCHED[name]["sha256"], lives.m27.PATCHED[name]["bytes"]))
            self.assertEqual(row["different"], 0)
            self.assertEqual(row["count"]["markets closed"], row["lives"])

    def test_the_page_says_what_the_receipt_says(self):
        page, row = (HERE / "README.md").read_text(), RECEIPT["programs"]["v3"]
        for number in (row["lives"], row["count"]["steps"], row["count"]["checks"], row["left_over_by_rounding"]["most"], row["most_compute_units"],
                       *(row["count"][k] for k in ("trades", "sides turned", "price changes", "settled", "gains taken", "withdrawals"))):
            self.assertIn(f"{number:,}", page)
        self.assertIn(f"{len(WRONG)} wrong books", page)

    def test_the_proof(self):
        if not shutil.which("lean"):
            self.skipTest("lean is not here")
        run = subprocess.run(["lean", "Rounding.lean"], cwd=HERE, capture_output=True, text=True, timeout=300)
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        self.assertEqual(run.stdout.count("depend"), 5)
        self.assertLessEqual(set(re.findall(r"[\w.]+(?=[,\]])", run.stdout)), {"propext", "Classical.choice", "Quot.sound"})


if __name__ == "__main__":
    unittest.main()
