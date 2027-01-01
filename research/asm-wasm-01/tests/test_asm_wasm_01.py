import ctypes
import hashlib
import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))
from reference import parser
from reference.guard import checked_call
from reference.interp import CrustTrap, load_module
from reference.typecheck import U64_MAX
from scripts.vectors import build_vectors, PERMUTATIONS

SOURCE = (ROOT / "native/PINNED_SOURCE.crust").read_text(encoding="utf-8")


def git_blob_sha1(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


class ASM_WASM_01_Tests(unittest.TestCase):
    def test_01_pinned_source_and_upstream_reference_files(self):
        pins = json.loads((ROOT / "SOURCE-PINS.json").read_text())
        self.assertEqual(pins["commit"], "c6cca119e4ade44472b2cafcabd8febe999e191e")
        self.assertEqual(git_blob_sha1((ROOT / "native/PINNED_SOURCE.crust").read_bytes()), pins["source_blob_sha1"])
        for path, expected in pins["reference_files"].items():
            self.assertEqual(git_blob_sha1((ROOT / "reference" / Path(path).name).read_bytes()), expected)

    def test_02_all_six_signature_permutations(self):
        fn = "fn checked_debit({params}) -> bool {{ if balance < amount {{ false }} else {{ balance - amount == expected }} }}"
        roles = {"b": "balance: u64", "a": "amount: u64", "e": "expected: u64"}
        sample = {"balance": 23, "amount": 7, "expected": 16}
        for perm, keys in PERMUTATIONS.items():
            source = fn.format(params=", ".join(roles[k] for k in perm))
            module = load_module(source)
            args = [sample[roles[k].split(":")[0]] for k in perm]
            self.assertTrue(checked_call(module, "checked_debit", *args), perm)
            self.assertEqual(len(module.items[0].params), 3)

    def test_03_vector_set_is_fixed_and_reproducible(self):
        first = build_vectors()
        second = build_vectors()
        self.assertEqual(first, second)
        self.assertEqual(len(first), 8212)
        self.assertEqual(first[0], {"balance": 0, "amount": 0, "expected": 0})
        self.assertEqual(first[10]["balance"], U64_MAX)

    def test_04_unsupported_source_mutations_fail_closed(self):
        mutations = [
            SOURCE.replace("checked_debit", "checked_debit_v2", 1),
            SOURCE.replace("amount: u64", "amount: u128", 1),
            SOURCE.replace("balance < amount", "balance <= amount"),
            SOURCE.replace("balance - amount == expected", "balance + amount == expected"),
            SOURCE.replace("balance - amount == expected", "balance - amount != expected"),
            SOURCE.replace("else { balance - amount == expected }", "else { false }"),
            SOURCE + "\nfn unrelated(x: u64) -> bool { x == 0 }\n",
        ]
        self.assertEqual(len(mutations), 7)
        for mutated in mutations:
            with self.subTest(mutated=mutated[-60:]):
                with self.assertRaises(parser.UnsupportedSource):
                    parser.parse_source(mutated)

    def test_05_reference_guard_rejects_invalid_u64_values(self):
        module = load_module(SOURCE)
        for bad in (-1, U64_MAX + 1, True, "1"):
            with self.subTest(value=repr(bad)):
                with self.assertRaises(CrustTrap):
                    checked_call(module, "checked_debit", bad, 0, 0)

    def test_06_differential_logs_have_complete_zero_mismatch_matrix(self):
        summary = json.loads((ROOT / "results/differential-summary.json").read_text())
        self.assertEqual(summary["vectors_total"], 8212)
        self.assertEqual(summary["parameter_permutations"], list(PERMUTATIONS))
        self.assertEqual(summary["comparisons_per_backend"], 49272)
        self.assertEqual(summary["native_vs_interpreter"], {"comparisons": 49272, "mismatches": 0})
        self.assertEqual(summary["wasm_vs_interpreter"], {"comparisons": 49272, "mismatches": 0})
        for name in ("native-differential.jsonl", "wasm-differential.jsonl"):
            lines = (ROOT / "results" / name).read_text().splitlines()
            self.assertEqual(len(lines), 49272)
            self.assertTrue(all(line.split("\t")[2] == line.split("\t")[3] for line in lines))

    def test_07_wasm_module_has_no_imports_and_expected_exports(self):
        proc = subprocess.run(["node", "wasm/inspect.mjs", "wasm/checked_debit.wasm"], cwd=ROOT, check=True, capture_output=True, text=True)
        info = json.loads(proc.stdout)
        self.assertEqual(info["imports"], [])
        names = {(x["name"], x["kind"]) for x in info["exports"]}
        self.assertIn(("memory", "memory"), names)
        expected = {(f"checked_debit_{p}", "function") for p in PERMUTATIONS}
        self.assertEqual(names - {("memory", "memory")}, expected)

    def test_08_native_elf_and_unsigned_disassembly(self):
        hdr = subprocess.check_output(["readelf", "-h", "native/libchecked_debit.so"], cwd=ROOT, text=True)
        self.assertIn("ELF64", hdr)
        syms = subprocess.check_output(["nm", "-D", "--defined-only", "native/libchecked_debit.so"], cwd=ROOT, text=True)
        exported = {line.split()[-1] for line in syms.splitlines() if line.strip()}
        self.assertEqual(exported, {f"checked_debit_{p}" for p in PERMUTATIONS})
        undefined = subprocess.check_output(["nm", "-D", "--undefined-only", "native/libchecked_debit.so"], cwd=ROOT, text=True)
        self.assertEqual(undefined.strip(), "")
        native_dis = (ROOT / "results/native-disassembly.txt").read_text().lower()
        wasm_dis = (ROOT / "results/wasm-disassembly.txt").read_text().lower()
        self.assertRegex(native_dis, r"\bj[b|c|nae]\b")
        self.assertIn("i64.lt_u", wasm_dis)

    def test_09_receipt_hashes_and_clean_rebuild_reproducibility(self):
        receipt = json.loads((ROOT / "results/deterministic-receipt.json").read_text())
        self.assertGreaterEqual(receipt["artifact_count"], 20)
        for rel, expected in receipt["artifacts"].items():
            self.assertEqual(hashlib.sha256((ROOT / rel).read_bytes()).hexdigest(), expected, rel)
        repro = json.loads((ROOT / "results/reproducibility-check.json").read_text())
        self.assertTrue(repro["all_identical"])
        self.assertEqual(repro["clean_builds"], 2)
        self.assertGreaterEqual(repro["compared_outputs"], 8)


if __name__ == "__main__":
    unittest.main(verbosity=2)
