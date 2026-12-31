"""Tests of what stands around the compiled replay. They need neither the corpus nor a Rust compiler. See CRUST-FAST.md."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]), str(HERE.parents[1] / "sdk/python")]

import crust_changes
import crust_fast
import crust_mistakes
from verify_upstream import sha256_file

PYTHON, FIRST, SECOND, NOW = (json.loads((HERE / f"receipts/{name}-small-x86_64.json").read_text("utf-8")) for name in ("m1-crust", "crust-fast", "crust-fast-signatures", "crust-fast-one-by-one"))


class Receipts(unittest.TestCase):
    def test_the_last_one_names_every_source_as_it_is_now(self):
        files = {str(f.relative_to(HERE / "fast")) for f in (HERE / "fast").rglob("*") if f.is_file() and "target" not in f.parts}
        self.assertEqual(files, set(crust_fast.SOURCES))
        for name, want in NOW["engine"]["sources_sha256"].items():
            self.assertEqual(sha256_file(HERE.parents[1] / name), want, name)

    def test_each_receipt_changed_only_what_its_page_says(self):
        for before, after, changed in ((FIRST, SECOND, {"main.rs", "sig.rs"}), (SECOND, NOW, {"bank.rs", "corpus.rs", "main.rs", "sig.rs", "state.rs"})):
            old, new = before["engine"]["sources_sha256"], after["engine"]["sources_sha256"]
            self.assertEqual({Path(n).name for n in new if new[n] != old.get(n)}, changed)

    def test_all_replays_say_the_same(self):
        for found in (FIRST, SECOND, NOW):
            for name in ("upstream_commit", "agave_rows_sha256", "blocks_same_bank_hash_and_cu_as_agave", "swaps_executed", "ed25519_signatures_checked",
                         "bls_certificates_checked", "compute_units", "accounts_as_the_formula_says"):
                self.assertEqual(found[name], PYTHON[name], name)
            self.assertLessEqual(PYTHON["refused_mistakes"].keys(), found["refused_mistakes"].keys())
            self.assertLessEqual(FIRST["refused_mistakes"].items(), found["refused_mistakes"].items())
        for found in (FIRST, SECOND):
            self.assertEqual(found["not_checked"], PYTHON["not_checked"])

    def test_the_last_one_checks_what_the_others_left_out(self):
        self.assertEqual(NOW["not_checked"], crust_fast.NOT_CHECKED)
        self.assertEqual(NOW["refused_mistakes"].keys() - FIRST["refused_mistakes"].keys(), set(crust_mistakes.LATER))
        self.assertEqual(NOW["refused_mistakes_one_by_one"].keys(), NOW["refused_mistakes"].keys())
        self.assertTrue(all(NOW["refused_mistakes_one_by_one"].values()) and all(NOW["refused_mistakes"].values()))
        self.assertTrue(NOW["cost_of_every_block_and_its_costliest_account_as_agave_counts_them"])
        self.assertLess(NOW["cost_of_blocks"][1], NOW["most_cost_of_a_block"])

    def test_they_claim_no_race(self):
        for found in (FIRST, SECOND, NOW):
            self.assertFalse(found["comparable"] or found["timing_is_a_benchmark"] or found["fang_executed"])
        for kind in ("eight lanes", "one by one"):
            self.assertGreaterEqual(sum(r["signatures"].startswith(kind) and r["threads"] > 1 for r in SECOND["all_runs"]), 5)
        for blocks in ("together", "one by one"):
            self.assertGreaterEqual(sum(r["blocks"] == blocks and r["signatures"] == "eight lanes" and r["threads"] > 1 for r in NOW["all_runs"]), 5)


class Changes(unittest.TestCase):
    def test_a_change_is_one_change(self):
        self.assertEqual(crust_changes.flip(b"\0\1\2", 1, 128), b"\0\x81\2")


if __name__ == "__main__":
    unittest.main()
