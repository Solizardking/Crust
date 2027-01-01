"""The program catalog: compiled again, and no green word without something behind it."""
import json
from pathlib import Path
import sys
import unittest
from importlib.util import find_spec

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "examples/catalog")]
import catalog  # noqa: E402
import lives  # noqa: E402

SAVED = json.loads((catalog.HERE / "catalog.json").read_text())


class Catalog(unittest.TestCase):
    def test_compiled_again_it_is_the_same(self):
        self.assertEqual(catalog.main("check"), 0)

    def test_every_program_of_the_folder_is_in_it(self):
        listed = {r["file"] for r in SAVED["programs"]}
        for pattern in ("examples/programs/*.crust", "stdlib/*.crust", "chains/demos/*.crust"):
            self.assertLessEqual({str(p.relative_to(ROOT)) for p in ROOT.glob(pattern)}, listed)

    def test_a_program_without_a_proof_says_so(self):
        rows = json.loads(json.dumps(SAVED["programs"]))
        rows[0]["proof"]["plain"]["status"] = "not proved"
        self.assertIn("**not proved**", catalog.page(rows).split("## Programs")[1].splitlines()[4])

    def test_only_a_recorded_repeat_is_shown(self):
        self.assertEqual((SAVED["security_review"], SAVED["on_a_network"]), ("none", "not checked here"))
        replays = json.loads((ROOT / "evidence/passports/replays.json").read_text())["replays"]
        shown = {(x["by"], x["review"]) for r in SAVED["programs"] for x in r.get("repeated", [])}
        self.assertLessEqual(shown, {(r["by"], r["review_url"]) for r in replays if not r["withdrawn"]})
        self.assertEqual([r["name"] for r in SAVED["programs"] if r.get("repeated")], ["agent_budget"])


@unittest.skipUnless(find_spec("solders"), "needs the test VM")
class Lives(unittest.TestCase):
    def test_the_receipt_is_of_these_programs(self):
        for p in json.loads((lives.HERE / "lives.json").read_text())["programs"]:
            made = lives.program(p["program"], p["optimized"])
            self.assertEqual((lives.hashlib.sha256(made.elf).hexdigest(), p["different"]), (p["elf_sha256"], []))

    def test_a_short_repeat(self):
        for p in lives.receipt(lives=6)["programs"]:
            self.assertEqual(p["different"], [], p["program"])

    def test_a_book_with_one_wrong_rule_is_noticed(self):
        class NoAgent(lives.Budget):
            def call(self, name, signer, amount):
                return super().call(name, self.agent if name == "spend" else signer, amount)

        class OneMore(lives.Budget):
            def call(self, name, signer, amount):
                if name == "spend" and signer == self.agent and self.spent + amount == self.limit + 1:
                    self.spent += amount
                    return None
                return super().call(name, signer, amount)

        class Forgets(lives.Tickets):
            def call(self, name, signer, amount):
                held, why = self.book.held, super().call(name, signer, amount)
                self.book.held = held if name == "confirm" else self.book.held
                return why
        for name, book in (("agent_budget", NoAgent), ("agent_budget", OneMore), ("ticket_reservation", Forgets)):
            made = lives.program(name, False)
            self.assertTrue(any(lives.live(made, book, seed, {}, {})[2] for seed in range(25)), book.__name__)


if __name__ == "__main__":
    unittest.main()
