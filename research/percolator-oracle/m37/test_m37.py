"""The receipts of M37, and the pages that tell about them. Fast: nothing is proved or measured again here. ``upstream.py`` does that."""
import hashlib
import json
import re
import unittest
from pathlib import Path

import upstream

HERE = Path(__file__).resolve().parent
PROOF, WORK = (json.loads((HERE / f).read_text()) for f in ("upstream.json", "workloads.json"))
PAGE, REVIEW, LEAN = ((HERE / f).read_text() for f in ("README.md", "REVIEW.md", "Upstream.lean"))


class M37(unittest.TestCase):
    def test_the_receipt_is_about_these_files(self):
        for name, sha in PROOF["sha256"].items():
            self.assertEqual(hashlib.sha256((HERE.parent / name).read_bytes()).hexdigest(), sha)
        self.assertEqual((PROOF["upstream"]["commit"], PROOF["theorems"]), (upstream.COMMIT, upstream.NAMES))
        self.assertIn(upstream.COMMIT, PAGE)
        self.assertFalse(list(HERE.rglob("KFModel*")))

    def test_no_shortcut(self):
        for word in ("sorry", "admit", "axiom ", "native_decide", "unsafe", "implemented_by"):
            self.assertIsNone(re.search(rf"\b{word}", LEAN.replace("#print axioms", "")), word)
        self.assertEqual(PROOF["checkers"]["lean"]["axioms"], ["Classical.choice", "Quot.sound", "propext"])
        self.assertTrue(all(c["status"] in ("accepted", "not_run") for c in PROOF["checkers"].values()))

    def test_every_mistake_is_noticed_by_our_proof(self):
        found = PROOF["mistakes put into upstream's model, and where the proof fails"]
        self.assertEqual(list(found), list(upstream.MISTAKES))
        self.assertTrue(all(row["fails in"] == "Upstream" and row["theorem"] for row in found.values()))
        self.assertIn(f"**{len(found)} of {len(found)}**", PAGE)

    def test_workloads(self):
        self.assertEqual(len(WORK["markets"]), 9)
        for market in WORK["markets"]:
            rows = {row["settlements in one transaction"]: row for row in market["sizes"]}
            self.assertTrue(rows[1]["fits"] and rows[5]["fits"])
            self.assertGreaterEqual(rows[5]["room under the limit, percent"], 23.0)
            one = rows[1]["compute units of one transaction"]
            room = [f"{rows[n]['room under the limit, percent']}%" if rows[n]["fits"] else "fails" for n in (5, 6, 8, 10, 12)]
            self.assertIn(f"| {market['market']} | {market['settlements']} | {one['lowest']:,}, {one['half below']:,}, {one['highest']:,} | " + " | ".join(room) + " |", PAGE.replace("**23.0%**", "23.0%"))
            for row in rows.values():
                if row["fits"]:
                    self.assertLessEqual(row["compute units of one transaction"]["highest"], 1_400_000)
                    self.assertEqual(row["base fee for them, lamports"], 5_000 * row["transactions for ten price changes"])

    def test_the_pages_say_what_is_missing(self):
        for n in (PROOF["checkers"]["nanoda_bin"]["declarations"], PROOF["checkers"]["con-ron"]["declarations"]):
            self.assertIn(f"{n:,}", PAGE)
        for word in ("NOT RUN", "**Missing**", "NO-GO", "Not run by us", "not reviewed"):
            self.assertIn(word, PAGE)
        for name in upstream.NAMES:
            self.assertIn(name.rsplit(".", 1)[1], PAGE)
        self.assertIn("Not sent", REVIEW)
        start = REVIEW.index("def Keeps")
        self.assertIn(REVIEW[start:REVIEW.index("\n```", start)], LEAN)


if __name__ == "__main__":
    unittest.main()
