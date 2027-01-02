"""The receipts of M39, the page that tells about them, and the passport. Fast: nothing is proved again here. ``bytes_check.py``, ``vm.py`` and ``recheck.py`` do that."""
import hashlib
import json
import re
import subprocess
import unittest
from fractions import Fraction
from pathlib import Path

import bytes_check
import passport
import picture
import recheck
from reference import DIVISOR, as_signed, settle

HERE = Path(__file__).resolve().parent
PROOF, VM, AGAIN = (json.loads((HERE / f).read_text()) for f in ("bytes.json", "vm.json", "recheck-m38-linux.json"))
PAGE, LEAN = ((HERE / f).read_text() for f in ("README.md", "Wide.lean"))
IMAGE = (HERE / "settle_wide.so").read_bytes()
M38 = "cfd44f4648487f89440eb40b21bde66380361afc"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class M39(unittest.TestCase):
    def test_the_receipts_are_about_these_files(self):
        self.assertEqual((PROOF["program"]["sha256"], VM["elf_sha256"]), (sha(IMAGE), sha(IMAGE)))
        self.assertIn(sha(IMAGE), PAGE)
        self.assertEqual(PROOF["program"]["source_sha256"], sha((HERE / "settle_wide.crust").read_bytes()))
        for name, value in PROOF["sha256"].items():
            self.assertEqual(sha((HERE.parent / name).read_bytes()), value)
        for name, value in VM["sha256"].items():
            self.assertEqual(sha((HERE / name).read_bytes()), value)

    def test_the_bytes_in_lean_are_the_file(self):
        written = re.search(r"def elf : List UInt8 := \[(.*?)\]", LEAN, re.S)[1]
        self.assertEqual(bytes(int(x) for x in written.split(",")), IMAGE)

    def test_no_shortcut(self):
        for word in ("sorry", "admit", "axiom ", "native_decide", "unsafe", "implemented_by", "ofReduceBool", "maxHeartbeats"):
            self.assertIsNone(re.search(rf"\b{word}", LEAN.replace("#print axioms", "")), word)
        self.assertEqual(PROOF["checkers"]["lean"]["axioms"], ["Classical.choice", "Quot.sound", "propext"])
        self.assertTrue(all(c["status"] in ("accepted", "not_run") for c in PROOF["checkers"].values()))
        self.assertEqual(PROOF["crust's own checker"]["status"], "proved")

    def test_every_mistake_is_noticed(self):
        found = PROOF["mistakes, and where the proof fails"]
        self.assertEqual(list(found), [what for what, _, _ in bytes_check.BITS] + list(bytes_check.WORDS))
        self.assertTrue(all(found.values()))
        self.assertEqual(PROOF["accepted although wrong"], 0)
        self.assertIn(f"**{len(found)} of {len(found)}**", PAGE)

    def test_the_reference_is_the_largest_number_that_is_not_above(self):
        for size, x, y in ((0, 5, 9), (2**40, 10**10 + 1, 0), (2**64 - 1, 0, 2**64 - 1), (2**64 - 1, 2**64 - 1, 0), (10**21 // 10**3, 0, 1000), (10**18, 1000, 0)):
            exact, v = Fraction(size * (y - x), DIVISOR), settle(size, x, y)
            self.assertTrue(v <= exact < v + 1)
            self.assertEqual(as_signed(v % 2**64), v)

    def test_m38_is_as_it_was(self):
        """The baseline: what was checked again is the published commit, and its folder has not changed here."""
        self.assertEqual((AGAIN["files"]["commit"], AGAIN["proof"]["result"], AGAIN["replay"]["result"]), (M38, "THE SAME", "THE SAME"))
        self.assertEqual((AGAIN["counts as independent"], AGAIN["role, as claimed"]), ("no: the same author", "author"))
        calls = AGAIN["ordinary calls against reference.py"]
        self.assertEqual((calls["calls"], calls["equal to the reference"], sum(calls["compute units, and how often"].values())), (recheck.CALLS,) * 3)
        for name, value in AGAIN["sha256 of the tools used"].items():
            self.assertEqual(sha((HERE / name).read_bytes()), value)
        self.assertEqual(AGAIN["files"]["sha256 of SHA256SUMS"], sha((HERE.parent / "m38/SHA256SUMS").read_bytes()))
        for line in (HERE.parent / "m38/SHA256SUMS").read_text().splitlines():
            value, name = line.split(None, 1)
            self.assertEqual(sha((HERE.parent / "m38" / name.lstrip("*")).read_bytes()), value)

    def test_another_platform_is_no_difference(self):
        a, b = (f"Lean (version 4.36.0, {where}, commit 611c, Release)" for where in ("x86_64-unknown-linux-gnu", "arm64-apple-darwin24.6.0"))
        self.assertEqual(recheck.same_platform(a), recheck.same_platform(b))
        self.assertNotEqual(recheck.same_platform(a), recheck.same_platform(a.replace("4.36.0", "4.35.0")))

    def test_passports(self):
        schema = json.loads((HERE / "passport.schema.json").read_text())
        old = {"schema", "source_sha256", "elf_sha256", "elf_bytes", "receipt_sha256", "recorded_toolchain", "recorded_network", "independent_replay", "proof_verified_by_passport", "scope"}
        self.assertLess(old, set(schema["required"]))
        files = sorted(HERE.glob("passport-m*.json"))
        self.assertTrue(files)
        for file in files:
            data = file.read_bytes()
            card = json.loads(data)
            self.assertEqual(set(card), set(schema["required"]))
            self.assertEqual(set(schema["required"]), set(schema["properties"]))
            self.assertEqual((card["independent_replay"], card["proof_verified_by_passport"], card["recorded_network"]), ("not_run", False, "NOT RUN"))
            self.assertIn(sha(data), PAGE)
            commit, folder = card["source"]["commit"], card["source"]["folder"].rsplit("/", 1)[1]
            if subprocess.run(["git", "-C", str(HERE), "cat-file", "-e", f"{commit}^{{commit}}"], capture_output=True).returncode:
                continue                                # a shallow clone does not have it. passport.py check says how to get it
            self.assertEqual(passport.passport(commit, folder), card)

    def test_the_picture_is_drawn_from_the_receipts(self):
        self.assertEqual((HERE / "one-page.svg").read_text(), picture.main() + "\n")
        self.assertIn("NOT RUN", picture.main())

    def test_the_page_says_what_was_found(self):
        self.assertEqual((VM["different"], sum(VM["results"].values())), (0, VM["calls"]))
        self.assertIn(f"{VM['calls']:,} calls", PAGE)
        self.assertEqual(VM["compute units"]["how often"].keys(), {"27", "106", "120"})
        self.assertIn("a gain 106, a loss 120, size zero 27", PAGE)
        self.assertIn(f"{len(PROOF['theorems'])} theorems", PAGE)
        for tool in ("nanoda_bin", "con-ron"):
            self.assertIn(f"{PROOF['checkers'][tool]['declarations']:,}", PAGE)
        for name in PROOF["theorems"]:
            self.assertIn(f"`{name.rsplit('.', 1)[1]}`", PAGE)
        for words in ("It is not Percolator's program", "NOT RUN", "no certificate for Percolator", "NO-GO", "There is no claim about speed".replace("There", "there")):
            self.assertIn(words, PAGE)


if __name__ == "__main__":
    unittest.main()
