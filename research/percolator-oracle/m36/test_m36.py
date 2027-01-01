"""The receipts of M36, and the page that tells about them. Fast: nothing is proved or measured again, except a short look at Lean if it is there."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
WIDTHS, KERNELS, SIZES = (json.loads((HERE / f).read_text()) for f in ("widths.json", "kernels.json", "batch-sizes.json"))
PAGE, LEAN = (HERE / "README.md").read_text(), (HERE / "Widths.lean").read_text()


class M36(unittest.TestCase):
    def test_receipts_are_about_these_files(self):
        mine = hashlib.sha256(LEAN.encode()).hexdigest()
        self.assertEqual(WIDTHS["sha256"]["Widths.lean"], mine)
        self.assertEqual(KERNELS["sha256"]["m36/Widths.lean"], mine)
        self.assertEqual(KERNELS["sha256"]["m35/Schedules.lean"], hashlib.sha256((HERE.parent / "m35/Schedules.lean").read_bytes()).hexdigest())

    def test_no_shortcut(self):
        for word in ("sorry", "admit", "axiom ", "native_decide", "unsafe", "implemented_by"):
            self.assertIsNone(re.search(rf"\b{word}", LEAN.replace("#print axioms", "")), word)
        self.assertEqual(KERNELS["checkers"]["lean"]["axioms"], ["Classical.choice", "Quot.sound", "propext"])
        self.assertTrue(all(c["status"] in ("accepted", "not_run") for c in KERNELS["checkers"].values()))

    def test_comparison(self):
        self.assertEqual(WIDTHS["different"], 0)
        self.assertEqual(WIDTHS["within the limits of fixed_answers"]["refused"], 0)
        self.assertEqual(WIDTHS["answered"] + WIDTHS["an error"] + WIDTHS["a panic"], WIDTHS["cases"])
        self.assertTrue(all(n > 0 for n in WIDTHS["mistakes, and how many cases notice"].values()))

    def test_sizes(self):
        for row in SIZES["sizes"]:
            self.assertTrue(row["the same bytes in all accounts as one by one"])
            self.assertEqual(len(row["every time"]), SIZES["turns"] * SIZES["price changes"])
            self.assertLessEqual(row["most compute units in one transaction"], 1_400_000)
            self.assertIn(f"{row['most compute units in one transaction']:,} | {row['room under the limit, percent']}%", PAGE)

    def test_the_page_says_what_the_receipts_say(self):
        numbers = [WIDTHS[k] for k in ("cases", "answered", "an error", "a panic")] + [WIDTHS["within the limits of fixed_answers"]["cases"], *WIDTHS["mistakes, and how many cases notice"].values(), KERNELS["checkers"]["nanoda_bin"]["declarations"], KERNELS["checkers"]["con-ron"]["declarations"]]
        for n in numbers:
            self.assertIn(f"{n:,}", PAGE)
        for word in ("NOT RUN", "Missing", "NO-GO", "Tested, not proved", "not reviewed"):
            self.assertIn(word, PAGE)
        for name in KERNELS["theorems"][:5]:
            self.assertIn(name.rsplit(".", 1)[1], PAGE)

    @unittest.skipUnless(shutil.which("lean"), "Lean is not installed")
    def test_lean_accepts_it(self):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["lean", "-DwarningAsError=true", "-o", f"{folder}/Schedules.olean", "Schedules.lean"], cwd=HERE.parent / "m35", check=True, capture_output=True)
            subprocess.run(["lean", "-DwarningAsError=true", "Widths.lean"], cwd=HERE, env={**os.environ, "LEAN_PATH": folder}, check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
