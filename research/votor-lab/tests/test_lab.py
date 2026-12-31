"""python3 -m unittest discover -s research/votor-lab/tests. Set CRUST_VOTOR_LAB and CRUST_VOTOR_CHECK to run the programs too."""
import hashlib
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE / "localnet")]
import dry_run  # noqa: E402
import qualify  # noqa: E402

LAB, CHECK = os.environ.get("CRUST_VOTOR_LAB"), os.environ.get("CRUST_VOTOR_CHECK")
RESULTS, GATES = (json.loads((HERE / f).read_text()) for f in ("results.json", "qualification.json"))


class Files(unittest.TestCase):
    def test_hashes(self):
        listed = dict(reversed(line.split("  ")) for line in (HERE / "SHA256SUMS").read_text().splitlines())
        for path, digest in listed.items():
            self.assertEqual(hashlib.sha256((HERE / path).read_bytes()).hexdigest(), digest, path)
        for path, pin in json.loads((HERE / "SOURCE-PINS.json").read_text())["files"].items():
            self.assertEqual(listed[path], pin["sha256"])

    def test_results_have_no_failure_and_match_the_gates(self):
        self.assertEqual((RESULTS["runs"], RESULTS["accepted"]), (65, 65))
        self.assertEqual(set(RESULTS["scenarios"]), set(qualify.SCENARIOS))
        rows = [r for part in ("scenarios", "controls") for s in RESULTS[part].values() for r in s["runs"]]
        self.assertTrue(all(r["failed"] == [] for r in rows))
        self.assertEqual({r["verdict"] for r in RESULTS["controls"]["lost-history"]["runs"]}, {"refused"})
        self.assertTrue(all(e["verdict"] != "accepted" for e in RESULTS["edited_traces"]))
        self.assertFalse(GATES["may_vote"])
        self.assertEqual({g["status"] for g in GATES["gates"]}, {"PASS", "NOT_RUN"})
        self.assertIn(f"{RESULTS['decisions_checked']:,}", (HERE / "README.md").read_text())

    def test_nothing_signs_and_nothing_connects(self):
        source = "\n".join(p.read_text() for p in (HERE / "lab/src").glob("*.rs"))
        for word in ("TcpStream", "TcpListener", "UdpSocket", "Keypair", "SecretKey", ".sign(&", "http"):
            self.assertNotIn(word, source)
        self.assertNotRegex(source, r"\bunsafe\b")
        lean = "\n".join(p.read_text() for p in (HERE / "lean/VotorLab").glob("*.lean"))
        self.assertIsNone(re.search(r"\b(sorry|admit|native_decide|axiom|unsafe|implemented_by|extern)\b", lean))

    def test_the_dry_run_only_prints(self):
        source = (HERE / "localnet/dry_run.py").read_text()
        self.assertEqual(source.count("subprocess.run"), 1)
        self.assertIn('subprocess.run(["git"', source)
        self.assertTrue(all(c.startswith("unshare -rn ") for c in list(dry_run.commands())[1:]))


@unittest.skipUnless(LAB and CHECK, "set CRUST_VOTOR_LAB and CRUST_VOTOR_CHECK")
class Programs(unittest.TestCase):
    def run_one(self, name, seed=1):
        with tempfile.TemporaryDirectory() as d:
            report, trace = qualify.simulate(LAB, d, name, seed)
            return report, trace.read_text(), qualify.check(CHECK, trace)

    def judge(self, text):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "t"
            path.write_text(text)
            return qualify.check(CHECK, path)

    def test_a_new_seed(self):
        for name in ("fast", "late-blocks", "restart"):
            report, _, said = self.run_one(name, 77)
            self.assertEqual(qualify.wrong(name, 77, report, said), [], name)

    def test_broken_input_is_malformed(self):
        _, text, _ = self.run_one("fast")
        for a, b in (("voters 8", "voters 0"), ("voters 8", "voters 8\nvoters 8"), ("faulty\n", "faulty 9\n"), ("faulty\n", "faulty 1 1\n"),
                     ("faulty\n", ""), ("block 1 0", "block 1 7"), ("events\n", "events\nr 0 x\n"), ("events\n", "events\nr 0\n"),
                     ("events\n", "events\n\n"), ("events\n", "events\nr 0 99999999999999\n"), ("table 100", "table -1")):
            with self.subTest(b):
                self.assertEqual(self.judge(text.replace(a, b, 1))["verdict"], "malformed")

    def test_a_faulty_node_may_sign_anything_and_a_correct_one_may_not(self):
        _, text, _ = self.run_one("fast")
        lie = text.rstrip("\n") + "\ns 0 1\n"
        self.assertEqual(self.judge(lie)["verdict"], "refused")
        said = self.judge(lie.replace("faulty\n", "faulty 0\n", 1))
        self.assertEqual((said["verdict"], said["under_20_percent_faulty"]), ("accepted", True))


if __name__ == "__main__":
    unittest.main()
