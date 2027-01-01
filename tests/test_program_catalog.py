"""The program catalog: compiled again, and no green word without something behind it."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import unittest
from importlib.util import find_spec

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "examples/catalog")]
import catalog  # noqa: E402
import guards  # noqa: E402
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
        line = next(x for x in catalog.page(rows).splitlines() if x.startswith(f"| [{rows[0]['name']}]"))
        self.assertIn("**not proved**", line)

    def test_the_guard_receipt_is_of_these_sources(self):
        saved = json.loads((guards.HERE / "guards.json").read_text())["programs"]
        self.assertEqual(set(saved), set(guards.files()))
        for name, path in guards.files().items():
            text = path.read_text(encoding="utf-8")
            if "not_run" not in saved[name]:
                self.assertEqual(saved[name]["source_sha256"], guards.hashlib.sha256(text.encode()).hexdigest(), name)
                self.assertEqual((saved[name]["whole"], saved[name]["checks"]), ("proved", len(list(guards.without(text)))), name)

    def test_a_check_is_taken_out_and_nothing_else(self):
        text = "// require a == b;\n  require a == b;\n  require c >= 1 // why; here\n    && c <= 3;\n  x = 1;\n"
        found = list(guards.without(text))
        self.assertEqual([check for check, _ in found], ["require a == b;", "require c >= 1 // why; here && c <= 3;"])
        self.assertEqual(found[0][1], text.replace("\n  require a == b;", "\n" + " " * 17))
        self.assertTrue(all(left.count("\n") == text.count("\n") and "x = 1;" in left for _, left in found))

    def test_find(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual((catalog.find("lab_quota"), catalog.find("no such thing")), (0, 1))
        self.assertIn("examples/programs/lab_quota.crust", out.getvalue())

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
