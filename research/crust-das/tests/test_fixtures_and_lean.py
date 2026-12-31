"""Required offline tests: fixture SHA-256 recomputation, OpenRPC coverage parity, and Lean 4.36.0 kernel check."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from crust_das.schema import sha256_hex

ALLOWED_LEAN_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}


class TestFixturesAndLean(unittest.TestCase):
    def test_recompute_all_fixture_hashes(self) -> None:
        fdir = ROOT / "fixtures"
        manifest = json.loads((fdir / "FIXTURE-MANIFEST.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(manifest["files"]), 3)
        for fname, meta in manifest["files"].items():
            p = fdir / fname
            self.assertTrue(p.is_file(), f"Missing fixture file: {fname}")
            raw = p.read_bytes()
            self.assertEqual(len(raw), meta["bytes"], f"Byte size mismatch for {fname}")
            self.assertEqual(sha256_hex(raw), meta["sha256"], f"SHA-256 mismatch for {fname}")

    def test_spec_coverage_matches_pinned_openrpc_methods(self) -> None:
        cov = json.loads((ROOT / "SPEC-COVERAGE.json").read_text(encoding="utf-8"))
        vec = json.loads((ROOT / "fixtures" / "openrpc_method_vectors.json").read_text(encoding="utf-8"))
        self.assertEqual(
            cov["upstream_pins"]["metaplex_das_api"]["openrpc_sha256"],
            vec["spec_sha256"],
        )
        for m in vec["methods"]:
            self.assertIn(m["name"], cov["methods"], f"OpenRPC method missing from SPEC-COVERAGE.json: {m['name']}")

    def test_lean_436_kernel_check_and_axioms(self) -> None:
        lean_dir = ROOT / "lean"
        model_src = (lean_dir / "CrustDas" / "Model.lean").read_text(encoding="utf-8")
        # Ensure zero sorry or native_decide in proof body (ignore comments)
        code_lines = [ln for ln in model_src.splitlines() if not ln.strip().startswith("--") and not ln.strip().startswith("-")]
        code_body = "\n".join(code_lines)
        self.assertNotIn("native_decide", code_body)

        b = subprocess.run(["lake", "build"], cwd=lean_dir, capture_output=True, text=True, timeout=180)
        self.assertEqual(b.returncode, 0, f"lake build failed:\n{b.stdout}\n{b.stderr}")

        ax = subprocess.run(
            ["lake", "env", "lean", "CrustDas/CheckAxioms.lean"],
            cwd=lean_dir,
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(ax.returncode, 0, f"CheckAxioms failed:\n{ax.stdout}\n{ax.stderr}")
        theorem_lines = [ln.strip() for ln in ax.stdout.splitlines() if ln.strip().startswith("'CrustDas.")]
        self.assertEqual(len(theorem_lines), 19)
        for ln in theorem_lines:
            self.assertNotIn("sorryAx", ln, f"Theorem uses sorryAx: {ln}")
            if "depends on axioms: [" in ln:
                inner = ln.split("[", 1)[1].rsplit("]", 1)[0]
                axioms = {x.strip() for x in inner.split(",") if x.strip()}
                unexpected = axioms - ALLOWED_LEAN_AXIOMS
                self.assertEqual(unexpected, set(), f"Unexpected axioms in {ln}: {unexpected}")


if __name__ == "__main__":
    unittest.main()
