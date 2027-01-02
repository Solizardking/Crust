"""The receipts of M38, and the page that tells about them. Fast: nothing is proved again here. ``bytes_check.py`` and ``vm.py`` do that."""
import hashlib
import json
import re
import unittest
from pathlib import Path

import bytes_check

HERE = Path(__file__).resolve().parent
PROOF, VM = (json.loads((HERE / f).read_text()) for f in ("bytes.json", "vm.json"))
PAGE, LEAN = ((HERE / f).read_text() for f in ("README.md", "Bytes.lean"))
IMAGE = (HERE / "settle_price.so").read_bytes()


class M38(unittest.TestCase):
    def test_the_receipts_are_about_these_files(self):
        elf = hashlib.sha256(IMAGE).hexdigest()
        self.assertEqual((PROOF["program"]["sha256"], VM["elf_sha256"]), (elf, elf))
        self.assertIn(elf, PAGE)
        self.assertEqual(PROOF["program"]["source_sha256"], hashlib.sha256((HERE / "settle_price.crust").read_bytes()).hexdigest())
        for name, sha in PROOF["sha256"].items():
            self.assertEqual(hashlib.sha256((HERE.parent / name).read_bytes()).hexdigest(), sha)
        for name, sha in VM["sha256"].items():
            self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), sha)

    def test_the_bytes_in_lean_are_the_file(self):
        written = re.search(r"def elf : List UInt8 := \[(.*?)\]", LEAN, re.S)[1]
        self.assertEqual(bytes(int(x) for x in written.split(",")), IMAGE)

    def test_no_shortcut(self):
        for word in ("sorry", "admit", "axiom ", "native_decide", "unsafe", "implemented_by", "ofReduceBool"):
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

    def test_the_page_says_what_was_found(self):
        self.assertEqual((VM["different"], sum(VM["results"].values())), (0, VM["calls"]))
        self.assertIn(f"{VM['calls']:,} calls", PAGE)
        for tool in ("nanoda_bin", "con-ron"):
            self.assertIn(f"{PROOF['checkers'][tool]['declarations']:,}", PAGE)
        for name in PROOF["theorems"]:
            self.assertIn(f"`{name.rsplit('.', 1)[1]}`", PAGE)
        for words in ("It is not Percolator's program", "NOT RUN", "NOT CERTIFIED", "no certificate for Percolator", "NO-GO", "No answer yet"):
            self.assertIn(words, PAGE)


if __name__ == "__main__":
    unittest.main()
