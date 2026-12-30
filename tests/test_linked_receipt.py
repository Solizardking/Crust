"""The linked receipt: both checkers accept it, and both refuse every change."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "research" / "linked-receipt"
sys.path[:0] = [str(ROOT), str(HERE)]
import check  # noqa: E402
import page  # noqa: E402

RAW = (HERE / "receipt.json").read_bytes()
LEAN = shutil.which("lean")


def changes():
    """(what was changed, the bytes, whether the form alone is wrong)"""
    def edit(path, value):
        receipt = copy.deepcopy(json.loads(RAW))
        at = receipt
        for key in path[:-1]:
            at = at[key]
        at[path[-1]] = value(at[path[-1]]) if callable(value) else value
        return check.canonical(receipt)

    def drop(path):
        receipt = json.loads(RAW)
        at = receipt
        for key in path[:-1]:
            at = at[key]
        del at[path[-1]]
        return check.canonical(receipt)
    more = lambda text: str(int(text) + 1)
    call = ("amm", "calls", 20)
    story = json.loads(RAW)["price"]["calls"]
    old = next(n for n, c in enumerate(story) if c["error"] == "27")
    new = next(n for n, c in enumerate(story) if c["error"] == "0")
    yield "the program has another hash", edit(("amm", "files", check.FILES[0]), lambda h: h[::-1]), False
    yield "the theorems have another hash", edit(("amm", "files", check.FILES[2]), lambda h: h[::-1]), False
    yield "an amount", edit((*call, "data", 1), more), False
    yield "a pool before the call", edit((*call, "before", 1), more), False
    for runtime in check.RUNTIMES:
        yield f"a pool after the call in {runtime}", edit((*call, "seen", runtime, 2), more), False
        yield f"the units in {runtime}", edit((*call, "seen", runtime, 4), more), False
    yield "a refusal turned into a success", edit((*call, "seen", "crust-cv17", 0), "7"), False
    yield "a logged number", edit((*call, "log", 2), more), False
    yield "a trade on an old price is accepted", edit(("price", "calls", old, "error"), "0"), False
    yield "a fresh price made old", edit(("price", "calls", new, "in_force_from"), lambda t: str(int(t) - 60)), False
    yield "a price from the future", edit(("price", "calls", new, "in_force_from"), lambda t: str(int(t) + 600)), False
    yield "a longer limit", edit(("price", "limit_seconds"), "600"), False
    yield "a runtime is missing", drop((*call, "seen", "agave-4.5.2")), True
    yield "a runtime nobody ran", edit((*call, "seen"), lambda s: {**s, "firedancer": s["agave-4.5.2"]}), True
    yield "no log", drop((*call, "log")), True
    yield "no prices", edit(("price", "calls"), []), True
    yield "a claim of its own", edit(("amm",), lambda a: {**a, "proved": True}), True
    yield "a number that is not text", edit((*call, "data", 1), 5), True
    yield "a number with a zero in front", edit((*call, "data", 1), "05"), True
    yield "a number with a sign", edit((*call, "data", 1), "+5"), True
    yield "a number over 64 bits", edit((*call, "data", 1), str(1 << 64)), True
    yield "an unknown kind of market call", edit(("price", "calls", new, "kind"), "gift"), True
    yield "a call twice", edit((*call, "name"), json.loads(RAW)["amm"]["calls"][21]["name"]), True
    yield "another schema", edit(("schema",), "crust/linked-receipt/v2"), True
    yield "a space", RAW.replace(b":", b": ", 1), True
    yield "a field twice", RAW.replace(b'{"amm":', b'{"amm":{},"amm":', 1), True
    yield "no newline at the end", RAW[:-1], True
    yield "half of the file", RAW[:len(RAW) // 2], True
    yield "nothing", b"", True


class PythonTest(unittest.TestCase):
    def test_the_receipt_holds(self):
        result = check.report(RAW)
        self.assertEqual((result["differences"], result["amm_calls"], result["price_calls"]), ([], 500, 12))
        self.assertEqual(result["path_theorems"], "not_run")

    def test_every_change_is_refused(self):
        for name, raw, form in changes():
            with self.subTest(name):
                self.assertNotEqual(raw, RAW)
                if form:
                    self.assertRaises(check.Bad, check.load, raw)
                else:
                    self.assertTrue(check.differences(check.load(raw)))

    def test_no_lean_is_not_a_proof(self):
        self.assertEqual(check.theorems("/nowhere/lean"), "unknown")

    def test_the_page_comes_from_the_receipt(self):
        text = (HERE / "preview.html").read_text(encoding="utf-8")
        self.assertIn(text, [page.page(RAW, {**check.report(RAW), "path_theorems": status}) for status in ("proved", "not_run")])
        for word in ("<script", "http:", "https:", "<form", "<button", "url("):
            self.assertNotIn(word, text)
        self.assertIn("not run when this page was made", page.page(RAW, check.report(RAW)))
        with self.assertRaises(SystemExit):
            page.page(RAW, {**check.report(RAW), "differences": ["x"]})


@unittest.skipUnless(LEAN, "lean not installed")
class LeanTest(unittest.TestCase):
    def test_lean_refuses_the_same_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            env = {**os.environ, "LEAN_PATH": folder}
            subprocess.run([LEAN, "-o", f"{folder}/ArenaFast.olean", "native/ArenaFast.lean"], cwd=ROOT, check=True)
            files = []
            for n, (name, raw) in enumerate([("the receipt", RAW), *((name, raw) for name, raw, _ in changes())]):
                files.append((name, Path(folder) / f"{n}.json"))
                files[-1][1].write_bytes(raw)
            run = subprocess.run([LEAN, "--run", str(HERE / "LinkedReceipt.lean"), str(ROOT), *(str(path) for _, path in files)], env=env, capture_output=True, text=True)
            self.assertEqual((run.returncode, run.stderr), (2, ""))
            lines = run.stdout.splitlines()
            self.assertEqual(len(lines), len(files))
            self.assertTrue(lines[0].endswith(f" hold, receipt {check.identity(RAW)}"), lines[0])
            for (name, path), line in zip(files[1:], lines[1:]):
                with self.subTest(name):
                    self.assertTrue(line.startswith(f"{path}: refused: "), line)


if __name__ == "__main__":
    unittest.main()
