"""M31 offline + LiteSVM populated lifecycle tests."""
import os
from pathlib import Path
import unittest

from lifecycle_replay import run_populated_lifecycle, DEPOSIT

DEFAULT_ELF = Path(os.environ.get("M27_ELF_PATH", "/workspace/crust-percolator-qual-2026-12-30/patched_v3.so"))


class M31PopulatedMarketTests(unittest.TestCase):
    def test_populated_lifecycle_conservation_stale_refusal_and_auth(self):
        if not DEFAULT_ELF.is_file():
            self.skipTest(f"M27 exact ELF not present at {DEFAULT_ELF}")
        rep = run_populated_lifecycle(DEFAULT_ELF)
        self.assertEqual(rep["status"], "PASS")
        self.assertEqual(rep["elf_sha256"], "0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63")
        self.assertTrue(rep["total_tokens_conserved"])
        self.assertEqual(rep["held_long_final"] + rep["held_short_final"] + rep["vault_final"], 2 * DEPOSIT)
        self.assertTrue(rep["stale_refusals_zero_state_diff"])
        self.assertIsNotNone(rep["unauthorized_withdraw_refused"])


if __name__ == "__main__":
    unittest.main()
