"""CI smoke/correctness gate for CQ full (research/crust-query/full).

Checks, deterministically and without any wall-clock assertion:
  1. cq_full.crust -> emit_c.py -> gcc -O3 -std=c11 builds twice, byte-identical (repeatable artifact).
  2. All 38 committed race cases produce the exact output SHA-256 recorded in
     research/crust-query/full/receipt.json (37 vs the jq 1.7 reference digest, plus
     'defs', which jq 1.7 rejects, vs the pinned spec digest sha256(b"")).
  3. When jq is installed, the 37 jq-supported cases are re-derived live from jq and must
     agree with the recorded digests, and jq must still reject 'defs'.

The 38-case inputs come from tests/fixtures/cq_race38_spec.json (Kova bench/build_vs_run
checks.py inputs, Apache-2.0, kovalang-org/kova@4078d472) through the unchanged
race38_local.ensure_fixtures, which verifies fixture SHA-256 digests.
Timing is deliberately not asserted here; use the paired benchmark separately.

    python3 -m unittest tests.test_cq_full_smoke -v
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FULL = ROOT / "research" / "crust-query" / "full"
SPEC = ROOT / "tests" / "fixtures" / "cq_race38_spec.json"
RECEIPT = FULL / "receipt.json"
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LC_ALL": "C.UTF-8", "TZ": "UTC"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@unittest.skipUnless(shutil.which("gcc"), "gcc is required to build cq-full")
class CqFullSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="cq-full-smoke-")
        cls.dir = Path(cls.tmp.name)
        cls.bins = []
        for i in (1, 2):
            out = cls.dir / f"cq-full-{i}"
            subprocess.run([sys.executable, str(FULL / "build.py"), "--out", str(out)],
                           cwd=ROOT, check=True, capture_output=True, timeout=600)
            cls.bins.append(out)
        sys.path.insert(0, str(FULL))
        import race38_local  # noqa: E402
        cls.cases = race38_local.ensure_fixtures(cls.dir / "fixtures", SPEC)
        cls.expected = {k: v["cq_sha256"] for k, v in json.loads(RECEIPT.read_text())["cases"].items()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_engine(self, binary, key):
        args, stdin_text, _ = self.cases[key]
        p = subprocess.run([str(binary), *args], input=stdin_text.encode(), capture_output=True,
                           env=ENV, timeout=300)
        return p.returncode, p.stdout

    def test_repeat_build_is_byte_identical(self):
        a, b = (p.read_bytes() for p in self.bins)
        self.assertEqual(sha256(a), sha256(b))
        assembled = (FULL / "cq_full.crust").read_bytes()
        receipt_src = json.loads(RECEIPT.read_text())["artifacts"]["cq_full_crust"]["sha256"]
        self.assertEqual(sha256(assembled), receipt_src)

    def test_corpus_has_38_cases(self):
        self.assertEqual(len(self.cases), 38)
        self.assertEqual(set(self.cases), set(self.expected))

    def test_all_38_cases_match_recorded_digests(self):
        failures = []
        for key in sorted(self.cases):
            rc, out = self.run_engine(self.bins[0], key)
            if rc != 0 or sha256(out) != self.expected[key]:
                failures.append((key, rc, sha256(out), self.expected[key]))
        self.assertEqual(failures, [], f"{38 - len(failures)}/38 matched")

    def test_defs_expected_digest_is_empty_output(self):
        self.assertEqual(self.expected["defs"], sha256(b""))

    @unittest.skipUnless(shutil.which("jq"), "jq not installed; recorded digests still checked")
    def test_recorded_digests_agree_with_live_jq(self):
        jq = shutil.which("jq")
        for key in sorted(self.cases):
            rc, out = self.run_engine(jq, key)
            if key == "defs":
                self.assertNotEqual(rc, 0, "jq was expected to reject the 100,000-def program")
                continue
            self.assertEqual(rc, 0, key)
            self.assertEqual(sha256(out), self.expected[key], key)


if __name__ == "__main__":
    unittest.main()
