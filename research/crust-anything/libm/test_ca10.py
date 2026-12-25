"""Standalone verification tests for CA-10 (rust-lang/libm lowering & evidence)."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))


class TestCA10(unittest.TestCase):
    def test_generated_crust_loads_and_typechecks(self):
        from compiler.interp import load_module
        src = (HERE / "generated" / "libm_core.crust").read_text(encoding="utf-8")
        mod = load_module(src)
        rec = json.loads((HERE / "generated" / "lowering_receipt.json").read_text(encoding="utf-8"))
        fn_names = {item.name for item in mod.items if hasattr(item, "params")}
        self.assertEqual(rec["generated_count"], 44)
        self.assertEqual(rec["type_checked_count"], 44)
        self.assertEqual(len(rec["entries"]), 44)
        self.assertEqual(len({e["name"] for e in rec["entries"]}), 44)
        self.assertEqual(rec["hand_ported_counted_as_automatic"], 0)
        for entry in rec["entries"]:
            self.assertIn(entry["name"], fn_names)

    def test_out_of_width_float_inputs_trap(self):
        from compiler.interp import CrustTrap, call, load_module
        mod = load_module((HERE / "generated" / "libm_core.crust").read_text(encoding="utf-8"))
        rec = json.loads((HERE / "generated" / "lowering_receipt.json").read_text(encoding="utf-8"))
        for entry in rec["entries"]:
            w, ar, name = entry["width"], entry["arity"], entry["name"]
            if w >= 64:
                continue
            bad = 1 << w
            args = (bad,) if ar == 1 else (bad, 0)
            with self.assertRaises(CrustTrap, msg=f"{name} did not trap on out-of-width input"):
                call(mod, name, *args)

    def test_inventory_denominator_consistent(self):
        from collections import Counter
        inv = json.loads((HERE / "inventory.json").read_text(encoding="utf-8"))
        records = inv["records"]
        self.assertEqual(inv["total_active_bodies"], len(records))
        self.assertEqual(sum(inv["status_counts"].values()), inv["total_active_bodies"])
        self.assertEqual(dict(Counter(r["status"] for r in records)), inv["status_counts"])
        self.assertEqual(
            dict(Counter(r["blocked_reason"] for r in records if r["blocked_reason"])),
            inv["blocked_reason_counts"],
        )
        unreg = inv["blocked_reason_counts"].get("unreferenced_legacy_standalone_file", 0)
        self.assertEqual(inv["total_active_bodies"] - unreg, 413)

    def test_differential_and_real_crate_zero_mismatches(self):
        diff = json.loads((HERE / "differential_report.json").read_text(encoding="utf-8"))
        self.assertGreater(diff["total_comparisons"], 10000)
        self.assertEqual(diff["mismatches"], 0)
        self.assertEqual(diff["exact_bit_matches"], diff["total_comparisons"])
        real = json.loads((HERE / "real_libm_crate_receipt.json").read_text(encoding="utf-8"))
        self.assertGreater(real["comparisons"], 8000)
        self.assertEqual(real["mismatches"], 0)
        self.assertEqual(real["exact_bit_matches"], real["comparisons"])
        self.assertEqual(real["functions_tested"], 30)

    def test_sha256sums_match(self):
        sums = (HERE / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
        self.assertGreaterEqual(len(sums), 10)
        for line in sums:
            if not line.strip():
                continue
            expected, rel = line.split(None, 1)
            digest = hashlib.sha256((HERE / rel).read_bytes()).hexdigest()
            self.assertEqual(digest, expected, f"SHA-256 mismatch for {rel}")


if __name__ == "__main__":
    unittest.main()

