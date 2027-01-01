"""Judges the recorded runs again, then damages them: every damaged copy must fail.

    CRUST_VOTOR_TOOLS="VOTOR AGAVE LEAN AGAVE_TREE LEAN_CHAIN" python3 -B -m unittest discover -s research/votor-localnet -p "test_*.py"
"""
import json
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
RUNS = sorted((HERE / "evidence").glob("run-*"))
NAMES = ("votor", "agave", "lean", "agave-tree", "lean-chain")
TOOLS = os.environ.get("CRUST_VOTOR_TOOLS", "").split()


def judge(folder):
    args = [x for name, tool in zip(NAMES, TOOLS) for x in (f"--{name}", tool)]
    return subprocess.run([sys.executable, "-B", str(HERE / "judge.py"), str(folder), *args], capture_output=True, text=True, check=False)


@unittest.skipUnless(len(TOOLS) == 5, "needs the five programs in CRUST_VOTOR_TOOLS")
class Evidence(unittest.TestCase):
    def test_recorded_runs(self):
        for run in RUNS:
            with self.subTest(run=run.name):
                done = judge(run)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(json.loads(done.stdout), json.loads((run / "result.json").read_text()))

    def damaged(self, change):
        with tempfile.TemporaryDirectory() as t:
            copy = Path(t) / "run"
            shutil.copytree(RUNS[0], copy)
            change(copy)
            done = judge(copy)
            self.assertNotEqual(done.returncode, 0)
            return done.stdout + done.stderr

    def log(self, change):
        def run(folder):
            file = folder / "log.txt.xz"
            file.write_bytes(lzma.compress(change(lzma.decompress(file.read_bytes()).decode().splitlines(True)).encode()))
        return self.damaged(run)

    def certificate(self, change):
        def run(folder):
            file = folder / "certificates.jsonl"
            lines = [json.loads(x) for x in file.read_text().splitlines()]
            change(lines[len(lines) // 2])
            file.write_text("".join(json.dumps(x) + "\n" for x in lines))
        return self.damaged(run)

    def test_a_vote_is_missing_from_the_log(self):
        def drop(lines):
            at = [i for i, x in enumerate(lines) if "Voting finalize" in x]
            return "".join(x for i, x in enumerate(lines) if i != at[len(at) // 2])
        self.assertIn("did not log it", self.log(drop))

    def test_a_vote_for_another_block(self):
        def swap(lines):
            at = [i for i, x in enumerate(lines) if "Voting notarize for" in x]
            a, b = at[40], at[60]
            lines[a] = lines[a].rsplit(" ", 1)[0] + " " + lines[b].rsplit(" ", 1)[1]
            return "".join(lines)
        self.log(swap)

    def test_another_slot(self):
        self.certificate(lambda c: c.update(slot=c["slot"] + 1))

    def test_one_signer_more_or_less(self):
        def flip(c):
            bits = bytearray.fromhex(c["final"]["bitmap"])
            bits[3] ^= 1
            c["final"]["bitmap"] = bits.hex()
        self.certificate(flip)

    def test_another_parent(self):
        def change(folder):
            file = folder / "blocks.jsonl"
            lines = [json.loads(x) for x in file.read_text().splitlines()]
            lines[30]["parent_block_id"] = lines[3]["parent_block_id"]
            file.write_text("".join(json.dumps(x) + "\n" for x in lines))
        self.damaged(change)


if __name__ == "__main__":
    unittest.main()
