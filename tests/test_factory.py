"""The factory: a record never says more than its evidence, and the recorded 25 fit their sources."""
import copy
import importlib.util
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("factory", ROOT / "tools/factory.py")
factory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(factory)
COUNTER = json.loads((ROOT / "site/factory-runs/counter.json").read_text())
INDEX = json.loads((ROOT / "site/factory.json").read_text())
READY = all(importlib.util.find_spec(m) for m in ("z3", "solders"))


class Factory(unittest.TestCase):
    def test_the_recorded_ones_fit_their_sources(self):
        found = factory.verify()
        self.assertEqual(len(found), 25)
        self.assertEqual(sum(m["stations"]["replay"]["fact"] == "not_run" for m in found.values()), 6)
        for m in found.values():
            self.assertEqual(m["stations"]["review"], {"process": "not_started", "fact": "not_run", "why": "nobody else has repeated these exact bytes and sent a result yet", "receipts": []})

    def refused(self, change):
        m = copy.deepcopy(COUNTER)
        change(m)
        with self.assertRaises(ValueError):
            factory.complain(m)

    def test_big_words_without_evidence_are_refused(self):
        factory.complain(copy.deepcopy(COUNTER))
        s = lambda m, n: m["stations"][n]                                                                               # noqa: E731
        mine = {"by": "someone", "where": "Linux", "elf_sha256": s(COUNTER, "build")["elf_sha256"], "url": "https://example.org", "accepted_by": "a third"}
        review = {"process": "completed", "fact": "repeated_by_someone_else"}
        good = copy.deepcopy(COUNTER)
        good["stations"]["review"] = {**review, "receipts": [mine]}
        factory.complain(good)
        for change in (
            lambda m: s(m, "build").update(fact="verified"),
            lambda m: s(m, "build").update(process="running"),
            lambda m: s(m, "build").update(fact="repeated_by_someone_else"),
            lambda m: s(m, "verification").update(proved=13),
            lambda m: m["inputs"]["properties"].pop(),
            lambda m: m["inputs"]["properties"][0].update(result="unknown"),
            lambda m: s(m, "replay").update(different=1),
            lambda m: s(m, "replay").update(calls=0, taken=0, refused=0),
            lambda m: s(m, "verification").update(process="not_started", fact="not_run", why="no Z3"),
            lambda m: s(m, "passport").update(passport_sha256="0" * 64),
            lambda m: m["inputs"]["source"].update(sha256="0" * 64),
            lambda m: m.update(not_covered=[]),
            lambda m: m.update(label="LOCAL"),
            lambda m: m.update(verified=True),
            lambda m: m["stations"].pop("review"),
            lambda m: s(m, "review").update(review),
            lambda m: m["stations"].update(review={**review, "receipts": [{**mine, "by": "solizardking"}]}),
            lambda m: m["stations"].update(review={**review, "receipts": [{**mine, "accepted_by": "Someone"}]}),
            lambda m: m["stations"].update(review={**review, "receipts": [{**mine, "elf_sha256": "0" * 64}]}),
        ):
            self.refused(change)

    def test_every_line_says_what_is_missing_and_links_to_something(self):
        self.assertEqual(len(INDEX["lines"]), 7)
        for line in INDEX["lines"]:
            self.assertTrue(line["evidence"] and line["not_yet"], line["id"])
            self.assertNotRegex(line["state"], "(?i)verified|safe|audited|live")
            for _, url in line["evidence"]:
                self.assertTrue(url.startswith(("https://github.com/Solizardking/Crust/", "/", "#")), url)

    def test_the_page(self):
        page, script = (ROOT / "site/factory.html").read_text(), (ROOT / "site/factory.js").read_text()
        self.assertIn('content="noindex"', page)
        self.assertIn("Everything here was recorded earlier", page)
        self.assertNotRegex(script, r"innerHTML|insertAdjacentHTML|eval\(|window\.solana|https?://(?!github\.com/Solizardking/Crust)")
        done = subprocess.run(["node", "--input-type=module", "-e", f"""
import {{fact, find, say, STATIONS}} from {json.dumps((ROOT / 'site/factory.js').as_uri())};
import fs from 'node:fs';
const all = JSON.parse(fs.readFileSync({json.dumps(str(ROOT / 'site/factory.json'))})).programs;
const m = JSON.parse(fs.readFileSync({json.dumps(str(ROOT / 'site/factory-runs/counter.json'))}));
console.log(JSON.stringify([fact('verified'), fact('__proto__'), fact('checked_by_author')[1], find(all, '', '').length, find(all, 'COUNTER', '').length, find(all, '', 'Scores and games').length, Object.keys(STATIONS).map((s) => say(s, m.stations[s]))]));
"""], capture_output=True, text=True, check=True)
        got = json.loads(done.stdout)
        self.assertEqual(got[:3], [["Unknown", ""], ["Unknown", ""], "ours"])
        self.assertEqual(got[3], 25)
        self.assertTrue(got[4] >= 1 and 1 <= got[5] < 25)
        self.assertEqual(got[6][1:3], ["All 14 rules hold for every input, on the compiled bytes.", "6,000 calls beside a separate model. None came out different."])

    @unittest.skipUnless(READY, "needs z3-solver and solders")
    def test_a_repeat_of_another_version_is_named_and_not_counted(self):
        from compiler.program_sbpf import compile_program
        for row in factory.OTHER_VERSIONS:
            elf = compile_program((ROOT / f"examples/programs/{row['program']}.crust").read_text(), "both", False).elf
            self.assertEqual((factory.sha(elf), len(elf)), (row["elf_sha256"], row["elf_bytes"]))
            self.assertIn(row["by"], (ROOT / "docs/factory-coverage.md").read_text())

    def test_the_pictures_are_what_the_script_draws(self):
        folder = ROOT / "marketing/factory"
        spec = importlib.util.spec_from_file_location("factory_pictures", folder / "make.py")
        draw = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(draw)
        listed = {row["file"]: row for row in json.loads((folder / "manifest.json").read_text())["files"]}
        for name, svg, alt in [draw.poster(), draw.banner(), draw.square(), draw.mobile(), draw.pipeline(), draw.receipt(), *draw.six()]:
            row = listed.pop(name + ".svg")
            self.assertEqual((folder / row["file"]).read_text(), svg, name)
            self.assertEqual(row["alt"], alt)
            self.assertTrue((folder / row["also"]).is_file())
        self.assertEqual(listed, {})

    def test_a_line_runs_from_the_source_to_the_passport(self):
        files = factory.line("piggy_bank")
        made, kept = json.loads(files["manifest.json"]), json.loads((ROOT / "site/factory-runs/piggy_bank.json").read_text())
        self.assertEqual(made["stations"]["build"], kept["stations"]["build"])
        self.assertEqual({k: v for k, v in made["stations"]["replay"].items() if k != "replay_sha256"}, {k: v for k, v in kept["stations"]["replay"].items() if k != "replay_sha256"})


if __name__ == "__main__":
    unittest.main()
