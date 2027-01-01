"""Math Lab: the split keeps the default bytes, is proved for every input, and each of its guards is needed."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from compiler.sbpf_wide_expr import compile_wide_expr

LAB = Path(__file__).resolve().parents[1] / "research/math-lab"
sys.path.insert(0, str(LAB))
M0, M1, M2 = (json.loads((LAB / f).read_text()) for f in ("receipt.json", "m1-receipt.json", "m2-receipt.json"))
sha = lambda b: hashlib.sha256(b).hexdigest()
try:
    import solders  # noqa: F401
    import z3  # noqa: F401
    import m1
except ImportError:
    m1 = None


class MathLab(unittest.TestCase):
    def test_the_recorded_bytes_are_what_the_compiler_makes(self):
        fee, split = ((LAB / f"fee_{k}.crust").read_text() for k in ("baseline", "split"))
        self.assertEqual(sha(compile_wide_expr(fee)), M0["artifacts"]["baseline"]["elf_sha256"])
        self.assertEqual(sha(compile_wide_expr(split)), M0["artifacts"]["split"]["elf_sha256"])
        self.assertEqual(sha(compile_wide_expr(fee, split=True)), M1["fee"]["elf_sha256"]["new"])

    def test_programs_without_a_small_literal_divisor_do_not_change(self):
        for body in ("muldiv(a, b, b)", "muldiv(a, b, 1)", "muldiv(a, b, 4294967296)", "ceildiv(a, b, 1)", "ceildiv(a, b, b)", "a * b / 10000"):
            source = f"fn f(a: u64, b: u64) -> u64 {{ {body} }}"
            self.assertEqual(compile_wide_expr(source), compile_wide_expr(source, split=True), body)

    def test_the_receipt_says_what_the_notes_say(self):
        self.assertEqual({v["status"] for v in M1["fee"]["guard_removed"].values()}, {"refused"})
        self.assertEqual({v["proof"]["status"] for v in M1["kinds"].values()}, {"proved"})
        self.assertEqual(M1["lean_sha256"], sha((LAB / "FeeSplit.lean").read_bytes()))
        self.assertEqual(M1["fee"]["cu"]["everyday/accepted"]["new_losses"], 0)
        self.assertEqual({v["status"] for v in M2["check_removed"].values()}, {"refused"})
        self.assertEqual({M2[k]["proof"]["status"] for k in ("margin", "fixed 5% margin")} | {v["proof"]["status"] for v in M2["real"].values()}, {"proved"})
        self.assertEqual(M2["lean_sha256"], sha((LAB / "CeilSplit.lean").read_bytes()))
        self.assertEqual(M2["margin"]["cu"]["everyday/accepted"]["new_losses"], 0)

    @unittest.skipIf(m1 is None, "needs z3-solver and solders")
    def test_the_receipts_repeat(self):
        runs = [subprocess.Popen([sys.executable, str(LAB / f)], cwd=LAB.parents[1], env={**os.environ, "PYTHONPATH": ".:sdk/python"}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for f in ("m1.py", "m2.py")]
        said = [run.communicate()[0] for run in runs]
        self.assertEqual([run.returncode for run in runs], [0, 0], said)

    @unittest.skipIf(m1 is None, "needs z3-solver and solders")
    def test_a_literal_rate_too_large_for_the_split_uses_the_helper(self):
        source = "fn f(a: u64) -> u64 { muldiv(a, 9223372036854775807, 10000) }"
        image, vm = compile_wide_expr(source, split=True), m1.VM()
        self.assertEqual(m1.proved(source, image)["status"], "proved")
        for a in (0, 2, 3, 9999, 20000, 20001, 1 << 63):
            want = a * ((1 << 63) - 1) // 10000
            self.assertEqual(vm.run(vm.deploy(image), [a])[0], want if want < 1 << 64 else None, a)

    @unittest.skipUnless(shutil.which("lean"), "needs Lean")
    def test_lean_accepts_the_identity(self):
        for name in ("FeeSplit.lean", "CeilSplit.lean"):
            done = subprocess.run(["lean", str(LAB / name)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout)
            self.assertEqual(done.stdout.count("depends on axioms") + done.stdout.count("does not depend"), 5)
            for word in ("sorryAx", "ofReduceBool", "Classical.choice"):
                self.assertNotIn(word, done.stdout)


if __name__ == "__main__":
    unittest.main()
