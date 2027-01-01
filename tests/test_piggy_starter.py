"""The small starter is available through both the template API and CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from crustcli.codegen import generate_code, list_templates

class PiggyStarterTest(unittest.TestCase):
    def test_cli_starter_builds_and_proves(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn("solana-piggy-bank", [item["id"] for item in list_templates()])
        generated = generate_code("solana-piggy-bank")
        self.assertEqual(generated["source"], (root / "examples/programs/piggy_bank.crust").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "piggy.crust"
            new = subprocess.run([sys.executable, "-m", "crustcli", "new", "solana-piggy-bank", "--out", str(source)], capture_output=True, text=True)
            self.assertEqual(new.returncode, 0, new.stdout + new.stderr)
            build = Path(tmp) / "build"
            result = subprocess.run([sys.executable, "-m", "crustcli", "program", str(source), "--out-dir", str(build), "--json"], capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('"status": "proved"', result.stdout)
            self.assertTrue((build / "piggy_bank.so").exists())

if __name__ == "__main__":
    unittest.main()
