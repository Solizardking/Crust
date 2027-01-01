"""Deterministic unit tests for the DEFAI-01 read-only Solana Stake lifecycle adapter."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import stake_lifecycle as sl  # noqa: E402

FIXTURES_DIR = ROOT / "fixtures"


class TestStakeLifecycleFixtures(unittest.TestCase):
    def _load(self, name: str) -> dict:
        return sl.evaluate_fixture_file(FIXTURES_DIR / name)

    def test_01_uninitialized(self) -> None:
        r = self._load("01_uninitialized.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["lifecycle_phase"], "uninitialized")
        self.assertEqual(r["balances"]["withdrawable_lamports"], 0)
        self.assertTrue(r["balances"]["conservation_ok"])
        self.assertTrue(r["read_only"])
        self.assertFalse(r["execution_supported"])

    def test_02_initialized_unlocked(self) -> None:
        r = self._load("02_initialized_unlocked.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["lifecycle_phase"], "initialized")
        self.assertEqual(r["balances"]["rent_exempt_reserve"], 2282880)
        self.assertEqual(r["balances"]["excess_lamports"], 5_000_000_000)
        self.assertEqual(r["balances"]["withdrawable_lamports"], 5_002_282_880)
        self.assertTrue(r["authorities"]["staker"]["can_delegate"])
        self.assertFalse(r["authorities"]["staker"]["can_withdraw"])
        self.assertTrue(r["authorities"]["withdrawer"]["can_withdraw_full_balance"])
        self.assertFalse(r["lockup"]["in_force"])

    def test_03_stake_activating_epoch0(self) -> None:
        r = self._load("03_stake_activating_epoch0.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["lifecycle_phase"], "activating")
        self.assertEqual(r["balances"]["effective_stake"], 0)
        self.assertEqual(r["balances"]["activating_stake"], 10_000_000_000)
        self.assertEqual(r["balances"]["deactivating_stake"], 0)
        self.assertEqual(r["balances"]["withdrawable_lamports"], 0)
        self.assertTrue(r["authorities"]["staker"]["can_deactivate"])

    def test_04_stake_activating_partial_warmup_new_rate(self) -> None:
        r = self._load("04_stake_activating_partial_warmup.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["lifecycle_phase"], "activating")
        # Cluster effective=100B, rate=0.09 -> max_cluster_delta=9B.
        # Cluster activating=20B, our stake=10B -> our delta = floor(10B * 9B / 20B) = 4.5B.
        self.assertEqual(r["balances"]["effective_stake"], 4_500_000_000)
        self.assertEqual(r["balances"]["activating_stake"], 5_500_000_000)
        self.assertEqual(r["balances"]["deactivating_stake"], 0)
        self.assertTrue(r["balances"]["conservation_ok"])

    def test_05_stake_active_earning_with_excess(self) -> None:
        r = self._load("05_stake_active_earning.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["lifecycle_phase"], "active")
        self.assertEqual(r["balances"]["effective_stake"], 10_000_000_000)
        self.assertEqual(r["balances"]["activating_stake"], 0)
        self.assertEqual(r["balances"]["excess_lamports"], 50_000_000)
        self.assertEqual(r["balances"]["withdrawable_lamports"], 50_000_000)
        self.assertTrue(r["authorities"]["withdrawer"]["can_withdraw_excess"])
        self.assertFalse(r["authorities"]["withdrawer"]["can_withdraw_full_balance"])

    def test_06_stake_deactivating_cooldown(self) -> None:
        r = self._load("06_stake_deactivating_cooldown.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["lifecycle_phase"], "deactivating")
        self.assertEqual(r["balances"]["effective_stake"], 10_000_000_000)
        self.assertEqual(r["balances"]["deactivating_stake"], 10_000_000_000)
        self.assertEqual(r["balances"]["withdrawable_lamports"], 50_000_000)
        self.assertFalse(r["authorities"]["staker"]["can_deactivate"])

    def test_07_stake_deactivated_withdrawable(self) -> None:
        r = self._load("07_stake_deactivated_withdrawable.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["lifecycle_phase"], "deactivated")
        self.assertEqual(r["balances"]["effective_stake"], 0)
        self.assertEqual(r["balances"]["deactivating_stake"], 0)
        self.assertEqual(r["balances"]["withdrawable_lamports"], 10_052_282_880)
        self.assertTrue(r["authorities"]["staker"]["can_delegate"])
        self.assertTrue(r["authorities"]["withdrawer"]["can_withdraw_full_balance"])

    def test_08_stake_active_locked(self) -> None:
        r = self._load("08_stake_active_locked.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["lifecycle_phase"], "active")
        self.assertTrue(r["lockup"]["in_force"])
        self.assertFalse(r["lockup"]["custodian_is_default"])
        self.assertEqual(r["balances"]["withdrawable_lamports"], 0)
        self.assertTrue(r["authorities"]["withdrawer"]["blocked_by_lockup"])
        self.assertTrue(r["authorities"]["custodian"]["required_for_locked_withdrawal"])

    def test_09_rewards_pool(self) -> None:
        r = self._load("09_rewards_pool_unsupported.json")
        self.assertTrue(r["ok"])
        self.assertEqual(r["lifecycle_phase"], "rewards_pool")
        self.assertEqual(r["balances"]["withdrawable_lamports"], 0)
        self.assertFalse(r["authorities"]["staker"]["can_delegate"])

    def test_10_invalid_cases(self) -> None:
        results = self._load("10_invalid_cases.json")
        self.assertIsInstance(results, list)
        expected = [
            ("invalid-unknown-cluster", "ERR_UNKNOWN_CLUSTER"),
            ("invalid-wrong-owner", "ERR_WRONG_OWNER"),
            ("invalid-balance-invariant", "ERR_BALANCE_INVARIANT"),
            ("invalid-epoch-order", "ERR_EPOCH_ORDER"),
            ("invalid-stale-fixture", "ERR_STALE_FIXTURE"),
        ]
        self.assertEqual(len(results), len(expected))
        for res, (fid, code) in zip(results, expected):
            self.assertFalse(res["ok"])
            self.assertEqual(res["fixture_id"], fid)
            self.assertEqual(res["error_code"], code)
            self.assertTrue(res["read_only"])
            self.assertFalse(res["execution_supported"])


class TestEdgeCasesAndSafety(unittest.TestCase):
    def test_same_epoch_activate_and_deactivate_stays_deactivated(self) -> None:
        eff, act, deact, phase = sl._compute_activation_schedule(
            delegated_stake=1_000_000_000,
            activation_epoch=710,
            deactivation_epoch=710,
            current_epoch=710,
            warmup_cooldown_rate=0.09,
            epoch_history=None,
        )
        self.assertEqual((eff, act, deact, phase), (0, 0, 0, "deactivated"))

    def test_partial_cooldown_with_history(self) -> None:
        eff, act, deact, phase = sl._compute_activation_schedule(
            delegated_stake=10_000_000_000,
            activation_epoch=700,
            deactivation_epoch=710,
            current_epoch=711,
            warmup_cooldown_rate=0.09,
            epoch_history=[
                {
                    "epoch": 710,
                    "cluster_effective": 100_000_000_000,
                    "cluster_activating": 0,
                    "cluster_deactivating": 20_000_000_000,
                }
            ],
        )
        # Cooldown delta = floor(10B * 9B / 20B) = 4.5B -> remaining deactivating = 5.5B
        self.assertEqual((eff, act, deact, phase), (5_500_000_000, 0, 5_500_000_000, "deactivating"))

    def test_deterministic_digest_stability(self) -> None:
        p = FIXTURES_DIR / "05_stake_active_earning.json"
        r1 = sl.evaluate_fixture_file(p)
        r2 = sl.evaluate_fixture_file(p)
        self.assertEqual(r1, r2)
        self.assertEqual(len(r1["fixture_sha256"]), 64)

    def test_cli_all_fixtures_runs_offline(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "stake_lifecycle.py"), "--all-fixtures"],
            capture_output=True,
            text=True,
            check=True,
        )
        parsed = json.loads(proc.stdout)
        self.assertEqual(len(parsed), 10)
        self.assertEqual(parsed["05_stake_active_earning.json"]["lifecycle_phase"], "active")

    def test_no_network_or_signing_imports(self) -> None:
        tree = ast.parse((ROOT / "stake_lifecycle.py").read_text(encoding="utf-8"))
        forbidden = {"urllib", "http", "socket", "requests", "httpx", "solana", "solders", "nacl", "cryptography"}
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertTrue(imported.isdisjoint(forbidden), f"Forbidden imports found: {imported & forbidden}")


if __name__ == "__main__":
    unittest.main()
