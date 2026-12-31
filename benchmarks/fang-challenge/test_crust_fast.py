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

PYTHON, FIRST, NOW = (json.loads((HERE / f"receipts/{name}-small-x86_64.json").read_text("utf-8")) for name in ("m1-crust", "crust-fast", "crust-fast-signatures"))


class Receipts(unittest.TestCase):
    def test_the_last_one_names_every_source_as_it_is_now(self):
        files = {str(f.relative_to(HERE / "fast")) for f in (HERE / "fast").rglob("*") if f.is_file() and "target" not in f.parts}
        self.assertEqual(files, set(crust_fast.SOURCES))
        for name, want in NOW["engine"]["sources_sha256"].items():
            self.assertEqual(sha256_file(HERE.parents[1] / name), want, name)

    def test_only_signatures_and_the_main_program_changed_since_the_first_one(self):
        old, new = FIRST["engine"]["sources_sha256"], NOW["engine"]["sources_sha256"]
        self.assertEqual({Path(n).name for n in new if new[n] != old.get(n)}, {"main.rs", "sig.rs"})

    def test_all_replays_say_the_same(self):
        for found in (FIRST, NOW):
            for name in ("upstream_commit", "agave_rows_sha256", "blocks_same_bank_hash_and_cu_as_agave", "swaps_executed", "ed25519_signatures_checked",
                         "bls_certificates_checked", "compute_units", "accounts_as_the_formula_says", "not_checked"):
                self.assertEqual(found[name], PYTHON[name], name)
            self.assertEqual(found["refused_mistakes"].keys(), PYTHON["refused_mistakes"].keys())
        self.assertEqual(NOW["refused_mistakes"], FIRST["refused_mistakes"])

    def test_they_claim_no_race(self):
        for found in (FIRST, NOW):
            self.assertFalse(found["comparable"] or found["timing_is_a_benchmark"] or found["fang_executed"])
        for kind in ("eight lanes", "one by one"):
            self.assertGreaterEqual(sum(r["signatures"].startswith(kind) and r["threads"] > 1 for r in NOW["all_runs"]), 5)


class Changes(unittest.TestCase):
    def test_a_change_is_one_change(self):
        self.assertEqual(crust_changes.flip(b"\0\1\2", 1, 128), b"\0\x81\2")


if __name__ == "__main__":
    unittest.main()
