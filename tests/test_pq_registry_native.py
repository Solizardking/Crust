"""Correspondence tests for native .crust PQ registry decoder, intent serializer,
policy state machine, compiled x86_64 artifact, and Lean 4.36.0 specification.
"""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research" / "pq-verifier"))
import native_correspondence as nc  # noqa: E402
from compiler import codegen_rust  # noqa: E402


class NativePqRegistryCorrespondence(unittest.TestCase):
    def test_codegen_rust_supports_str_and_208_byte_arrays(self):
        src = (ROOT / "stdlib" / "pq_registry.crust").read_text()
        rs = codegen_rust.generate_rust(src)
        self.assertIn("pub fn validate_record_120(", rs)
        self.assertIn("pub fn intent_body_bytes(", rs)
        self.assertIn("pub fn registry_intent_verdict(", rs)
        self.assertIn("&'static str", rs)

    @unittest.skipUnless(shutil.which("rustc"), "rustc required for native artifact test")
    def test_native_elf_matches_crust_interp_and_vectors(self):
        res = nc.run_correspondence(iters=100)
        corr = res["correspondence"]
        self.assertEqual(corr["registry_vectors_matched"], 4)
        self.assertEqual(corr["negative_record_mutations_matched"], 11)
        self.assertEqual(corr["proof_shapes_matched"], 36)
        self.assertEqual(corr["intent_bodies_matched"], 11)
        self.assertEqual(corr["policy_matrix_matched"], 256)

    @unittest.skipUnless(shutil.which("elan") or shutil.which("lean"), "Lean 4.36.0 required")
    def test_lean_436_spec_passes_with_no_sorry(self):
        spec = ROOT / "research" / "pq-verifier" / "PqRegistrySpec.lean"
        cmd = (
            ["elan", "run", "leanprover/lean4:v4.36.0", "lean", str(spec)]
            if shutil.which("elan")
            else ["lean", str(spec)]
        )
        r = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("sorryAx", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
