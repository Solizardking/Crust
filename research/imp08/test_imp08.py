import copy
import json
import unittest
from pathlib import Path

from .bot import main
from .catalog import DATA, card, generated, native, render_card, search, validate
from .replay import report


class Imp08Tests(unittest.TestCase):
    def test_receipt(self):
        expected = Path(__file__).with_name("receipt.json").read_text(encoding="utf-8")
        self.assertEqual(report(), json.loads(expected))

    def test_search_deterministic(self):
        self.assertEqual([p["label"] for p in search("alpha")],
                         ["ALPHA/BETA", "ALPHA/GAMMA", "DELTA/ALPHA", "EPSILON/ALPHA"])
        self.assertEqual([p["label"] for p in search("", venue="fictional-dlmm")],
                         ["DELTA/ALPHA", "EPSILON/GAMMA"])
        self.assertEqual(search("no-such-pair"), [])
        self.assertEqual(len(search()), 8)

    def test_cards_match_variants_and_carry_disclaimer(self):
        backend = generated()
        for pair in DATA["pairs"]:
            self.assertEqual(card(pair["label"], native), card(pair["label"], backend))
            self.assertIn("Not a live market", render_card(pair["label"]))
        with self.assertRaises(ValueError):
            card("NOPE/NOPE")

    def test_validation_and_bot(self):
        broken = copy.deepcopy(DATA)
        broken["pairs"].append(dict(broken["pairs"][0]))
        with self.assertRaises(ValueError):
            validate(broken)
        self.assertEqual(main(["list"]), 0)
        self.assertEqual(main(["search", "alpha"]), 0)
        self.assertEqual(main(["card", "ALPHA/BETA"]), 0)
        self.assertEqual(main(["card", "NOPE/NOPE"]), 2)
        self.assertEqual(main(["trade"]), 2)


if __name__ == "__main__":
    unittest.main()
