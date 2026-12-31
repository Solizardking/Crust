"""Tests of what stands around the compiled replay. They need neither the corpus nor a Rust compiler. See CRUST-FAST.md."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]), str(HERE.parents[1] / "sdk/python")]

import crust_changes
import crust_fast
from verify_upstream import sha256_file

RECEIPT = json.loads((HERE / "receipts/crust-fast-small-x86_64.json").read_text("utf-8"))


class Receipt(unittest.TestCase):
    def test_it_names_every_source_as_it_is_now(self):
        files = {str(f.relative_to(HERE / "fast")) for f in (HERE / "fast").rglob("*") if f.is_file() and "target" not in f.parts}
        self.assertEqual(files, set(crust_fast.SOURCES))
        for name, want in RECEIPT["engine"]["sources_sha256"].items():
            self.assertEqual(sha256_file(HERE.parents[1] / name), want, name)

    def test_it_says_the_same_as_the_python_replay(self):
        python = json.loads((HERE / "receipts/m1-crust-small-x86_64.json").read_text("utf-8"))
        for name in ("upstream_commit", "agave_rows_sha256", "blocks_same_bank_hash_and_cu_as_agave", "swaps_executed", "ed25519_signatures_checked",
                     "bls_certificates_checked", "compute_units", "accounts_as_the_formula_says", "not_checked"):
            self.assertEqual(RECEIPT[name], python[name], name)
        self.assertEqual(RECEIPT["refused_mistakes"].keys(), python["refused_mistakes"].keys())
        self.assertTrue(all(RECEIPT["refused_mistakes"].values()))

    def test_it_claims_no_race(self):
        self.assertFalse(RECEIPT["comparable"] or RECEIPT["timing_is_a_benchmark"] or RECEIPT["fang_executed"])
        self.assertGreaterEqual(len(RECEIPT["all_runs"]), 6)


class Changes(unittest.TestCase):
    def test_a_change_is_one_change(self):
        self.assertEqual(crust_changes.flip(b"\0\1\2", 1, 128), b"\0\x81\2")


if __name__ == "__main__":
    unittest.main()
