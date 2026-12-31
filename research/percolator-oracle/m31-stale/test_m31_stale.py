"""M31 Stale-Market Policy LiteSVM + bounded liquidation policy tests."""
import os
from pathlib import Path
import unittest

from stale_lifecycle_replay import (
    DEPOSIT,
    EXPECTED_NEW_ELF_SHA256,
    run_stale_policy_replay,
    stale_liquidation_policy,
)

DEFAULT_ELF = Path(os.environ.get("M31_STALE_ELF_PATH", "/workspace/percolator-mission/percolator-prog-m31-stale.so"))


class M31StalePolicyTests(unittest.TestCase):
    def test_litesvm_stale_reduce_only_and_refusals(self):
        if not DEFAULT_ELF.is_file():
            self.skipTest(f"Local undeployed M31 stale ELF not present at {DEFAULT_ELF}")
        rep = run_stale_policy_replay(DEFAULT_ELF)
        self.assertEqual(rep["status"], "PASS")
        self.assertEqual(rep["elf_sha256"], EXPECTED_NEW_ELF_SHA256)
        self.assertFalse(rep["deployed_on_devnet"])
        self.assertTrue(rep["stale_rebalance_reduce_ok"])
        self.assertTrue(rep["stale_bilateral_reduce_and_close_ok"])
        self.assertTrue(rep["total_tokens_conserved"])
        self.assertEqual(rep["held_long_final"] + rep["held_short_final"] + rep["vault_final"], 2 * DEPOSIT)

    def test_stale_liquidation_policy_bounded_haircut_and_conservation(self):
        # Underwater long liquidated at last_fresh_price * (10000 - 50) / 10000
        ok = stale_liquidation_policy(
            last_fresh_price=100_000_000,
            haircut_bps=50,
            under_maint_margin=True,
            long_pos=5,
            short_pos=-5,
            long_collat=20_000,
            short_collat=1_000_000,
            fee_pool=0,
            insurance=50_000,
            penalty=15_000,
        )
        self.assertTrue(ok["executed"])
        self.assertEqual(ok["liq_mark_long"], 99_500_000)
        self.assertEqual(ok["liq_mark_short"], 100_500_000)
        self.assertEqual(ok["long_pos_after"], 0)
        self.assertEqual(ok["short_pos_after"], 0)
        self.assertTrue(ok["vault_conserved"])

        # Healthy account cannot be liquidated while stale
        healthy = stale_liquidation_policy(
            last_fresh_price=100_000_000,
            haircut_bps=50,
            under_maint_margin=False,
            long_pos=5,
            short_pos=-5,
            long_collat=500_000,
            short_collat=1_000_000,
            fee_pool=0,
            insurance=50_000,
            penalty=15_000,
        )
        self.assertFalse(healthy["executed"])

        # Haircut > MAX_CONF_BPS (50 bps) is refused
        bad_haircut = stale_liquidation_policy(
            last_fresh_price=100_000_000,
            haircut_bps=51,
            under_maint_margin=True,
            long_pos=5,
            short_pos=-5,
            long_collat=20_000,
            short_collat=1_000_000,
            fee_pool=0,
            insurance=50_000,
            penalty=15_000,
        )
        self.assertFalse(bad_haircut["executed"])


if __name__ == "__main__":
    unittest.main()
