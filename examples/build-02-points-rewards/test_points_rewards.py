"""Independent exact-integer reference model and synthetic tests for BUILD-02."""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

U64_MAX = (1 << 64) - 1
BPS_DENOM = 10_000
HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent


def compute_tier(lifetime_earned: int) -> int:
    if lifetime_earned >= 5000:
        return 2
    if lifetime_earned >= 1000:
        return 1
    return 0


@dataclass
class PointsLedgerRef:
    owner: str
    cap: int
    points: int = 0
    lifetime_earned: int = 0
    lifetime_redeemed: int = 0
    tier: int = 0

    def __post_init__(self) -> None:
        if not (1 <= self.cap <= U64_MAX):
            raise ValueError("cap must be in [1, U64_MAX]")
        self._check_invariants()

    def _check_invariants(self) -> None:
        assert self.cap > 0
        assert 0 <= self.points <= self.cap
        assert 0 <= self.lifetime_earned <= U64_MAX
        assert 0 <= self.lifetime_redeemed <= self.lifetime_earned
        assert self.points + self.lifetime_redeemed == self.lifetime_earned
        assert 0 <= self.tier <= 2
        assert self.tier == compute_tier(self.lifetime_earned)

    def _apply_earn(self, owner: str, earned: int) -> int:
        if owner != self.owner:
            raise PermissionError("unauthorized owner")
        if earned > self.cap - self.points:
            raise ValueError("exceeds cap")
        if earned > U64_MAX - self.lifetime_earned:
            raise OverflowError("lifetime_earned overflow")
        self.points += earned
        self.lifetime_earned += earned
        self.tier = compute_tier(self.lifetime_earned)
        self._check_invariants()
        return earned

    def earn_floor(self, owner: str, amount: int, rate_bps: int) -> int:
        if amount < 0 or not (1 <= rate_bps <= BPS_DENOM):
            raise ValueError("invalid earn input")
        if amount > U64_MAX // rate_bps:
            raise OverflowError("amount * rate_bps overflows u64")
        earned = (amount * rate_bps) // BPS_DENOM
        assert earned * BPS_DENOM <= amount * rate_bps
        assert (earned + 1) * BPS_DENOM > amount * rate_bps
        return self._apply_earn(owner, earned)

    def earn_half_up(self, owner: str, amount: int, rate_bps: int) -> int:
        if amount < 0 or not (1 <= rate_bps <= BPS_DENOM):
            raise ValueError("invalid earn input")
        if amount > (U64_MAX - 5000) // rate_bps:
            raise OverflowError("amount * rate_bps + 5000 overflows u64")
        earned = (amount * rate_bps + 5000) // BPS_DENOM
        assert earned * BPS_DENOM <= amount * rate_bps + 5000
        assert (earned + 1) * BPS_DENOM > amount * rate_bps + 5000
        return self._apply_earn(owner, earned)

    def redeem(self, owner: str, cost: int) -> int:
        if owner != self.owner:
            raise PermissionError("unauthorized owner")
        if cost <= 0:
            raise ValueError("cost must be positive")
        if cost > self.points:
            raise ValueError("insufficient points")
        if cost > U64_MAX - self.lifetime_redeemed:
            raise OverflowError("lifetime_redeemed overflow")
        self.points -= cost
        self.lifetime_redeemed += cost
        self._check_invariants()
        return cost


class TestPointsRewardsReference(unittest.TestCase):
    def test_expected_results_cases(self) -> None:
        exp_path = HERE / "expected_results.json"
        cases = json.loads(exp_path.read_text(encoding="utf-8"))["cases"]
        self.assertGreaterEqual(len(cases), 25)
        for case in cases:
            with self.subTest(case=case["id"]):
                op = case["op"]
                if op == "open":
                    if case["expect_ok"]:
                        ledger = PointsLedgerRef(owner="alice", cap=case["cap"])
                        self.assertEqual(ledger.points, case["expected_points"])
                        self.assertEqual(ledger.lifetime_earned, case["expected_lifetime_earned"])
                        self.assertEqual(ledger.lifetime_redeemed, case["expected_lifetime_redeemed"])
                        self.assertEqual(ledger.tier, case["expected_tier"])
                    else:
                        with self.assertRaises(ValueError):
                            PointsLedgerRef(owner="alice", cap=case["cap"])
                    continue

                ledger = PointsLedgerRef(owner="alice", cap=case["cap"])
                if case.get("preload_points"):
                    preload = case["preload_points"]
                    ledger.points = preload
                    ledger.lifetime_earned = preload
                    ledger.tier = compute_tier(preload)
                    ledger._check_invariants()
                actor = case.get("owner", "alice")
                if case["expect_ok"]:
                    if op == "earn_floor":
                        delta = ledger.earn_floor(actor, case["amount"], case["rate_bps"])
                    elif op == "earn_half_up":
                        delta = ledger.earn_half_up(actor, case["amount"], case["rate_bps"])
                    elif op == "redeem":
                        delta = ledger.redeem(actor, case["cost"])
                    else:
                        self.fail(f"unexpected op: {op}")
                    self.assertEqual(delta, case["expected_delta"])
                    self.assertEqual(ledger.points, case["expected_points"])
                    self.assertEqual(ledger.lifetime_earned, case["expected_lifetime_earned"])
                    self.assertEqual(ledger.lifetime_redeemed, case["expected_lifetime_redeemed"])
                    self.assertEqual(ledger.tier, case["expected_tier"])
                else:
                    before = (
                        ledger.points,
                        ledger.lifetime_earned,
                        ledger.lifetime_redeemed,
                        ledger.tier,
                    )
                    with self.assertRaises((ValueError, OverflowError, PermissionError)):
                        if op == "earn_floor":
                            ledger.earn_floor(actor, case["amount"], case["rate_bps"])
                        elif op == "earn_half_up":
                            ledger.earn_half_up(actor, case["amount"], case["rate_bps"])
                        elif op == "redeem":
                            ledger.redeem(actor, case["cost"])
                        else:
                            self.fail(f"unexpected op: {op}")
                    after = (
                        ledger.points,
                        ledger.lifetime_earned,
                        ledger.lifetime_redeemed,
                        ledger.tier,
                    )
                    self.assertEqual(before, after)

    def test_multi_step_sequence_conservation(self) -> None:
        ledger = PointsLedgerRef(owner="alice", cap=6000)
        self.assertEqual(ledger.earn_floor("alice", 999, 10000), 999)
        self.assertEqual(ledger.tier, 0)
        self.assertEqual(ledger.earn_half_up("alice", 5000, 1), 1)
        self.assertEqual((ledger.points, ledger.lifetime_earned, ledger.tier), (1000, 1000, 1))
        self.assertEqual(ledger.redeem("alice", 250), 250)
        self.assertEqual((ledger.points, ledger.lifetime_earned, ledger.lifetime_redeemed, ledger.tier), (750, 1000, 250, 1))
        self.assertEqual(ledger.earn_floor("alice", 4000, 10000), 4000)
        self.assertEqual((ledger.points, ledger.lifetime_earned, ledger.lifetime_redeemed, ledger.tier), (4750, 5000, 250, 2))
        self.assertEqual(ledger.redeem("alice", 4750), 4750)
        self.assertEqual((ledger.points, ledger.lifetime_earned, ledger.lifetime_redeemed, ledger.tier), (0, 5000, 5000, 2))

    def test_floor_and_half_up_negative_control(self) -> None:
        floor_ledger = PointsLedgerRef(owner="alice", cap=100)
        half_up_ledger = PointsLedgerRef(owner="alice", cap=100)
        self.assertEqual(floor_ledger.earn_floor("alice", 5000, 1), 0)
        self.assertEqual(half_up_ledger.earn_half_up("alice", 5000, 1), 1)
        self.assertNotEqual(floor_ledger.points, half_up_ledger.points)

    @unittest.skipUnless(importlib.util.find_spec("z3") is not None, "z3-solver not installed")
    def test_negative_control_missing_cap_guard_fails_proof(self) -> None:
        src = (HERE / "points_rewards.crust").read_text(encoding="utf-8")
        needle = "    require earned <= ledger.cap - ledger.points;\n"
        self.assertEqual(src.count(needle), 2)
        broken = src.replace(needle, "", 1)
        with tempfile.TemporaryDirectory() as tmp:
            broken_path = Path(tmp) / "points_rewards_broken.crust"
            broken_path.write_text(broken, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "crust"), "program", str(broken_path), "--out-dir", tmp],
                capture_output=True,
                text=True,
                cwd=str(REPO_ROOT),
                timeout=120,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("BROKEN", proc.stdout + proc.stderr)
            self.assertIn("always points <= cap", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
