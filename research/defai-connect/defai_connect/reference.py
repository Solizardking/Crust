"""Independent clean-room reference implementation for C1 stake lifecycle and accounting.

Used strictly for differential testing against defai_connect.adapters/pipeline.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RefStakeLedger:
    principal_deposited: int
    total_rewards_credited: int
    inactive_units: int
    warmup_units: int
    active_units: int
    cooling_units: int
    withdrawn_units: int
    slashed_units: int
    next_epoch: int

    def total_buckets(self) -> int:
        return (
            self.inactive_units
            + self.warmup_units
            + self.active_units
            + self.cooling_units
            + self.withdrawn_units
            + self.slashed_units
        )

    def conserved(self) -> bool:
        return self.total_buckets() == self.principal_deposited + self.total_rewards_credited


def ref_classify_stake_state(
    state_tag: str,
    activation_epoch: int | None,
    deactivation_epoch: int | None,
    current_epoch: int,
) -> tuple[bool, str]:
    """Independent DEFAI-01 lifecycle classification."""
    if state_tag == "rewards_pool":
        return False, "UNSUPPORTED_STAKE_STATE"
    if state_tag == "uninitialized":
        return True, "uninitialized"
    if state_tag == "initialized":
        return True, "initialized"
    if state_tag != "stake":
        return False, "UNSUPPORTED_STAKE_STATE"
    if activation_epoch is None or deactivation_epoch is None:
        return False, "SCHEMA_MISMATCH"
    u64_max = (1 << 64) - 1
    if deactivation_epoch == u64_max:
        if current_epoch <= activation_epoch:
            return True, "activating"
        return True, "active"
    if current_epoch <= deactivation_epoch:
        return True, "deactivating"
    return True, "deactivated"


def ref_apply_action(
    ledger: RefStakeLedger,
    action: str,
    amount: int,
    epoch: int,
) -> tuple[bool, str, RefStakeLedger | None]:
    """Independent DEFAI-02 checked integer stake accounting transition."""
    if amount <= 0 or amount >= (1 << 64):
        return False, "INVALID_AMOUNT", None
    if epoch < ledger.next_epoch:
        return False, "REPLAYED_INVOCATION", None
    if not ledger.conserved():
        return False, "POSITION_SUM_MISMATCH", None

    if action == "stake":
        if ledger.principal_deposited + amount >= (1 << 64):
            return False, "INVALID_AMOUNT", None
        nxt = RefStakeLedger(
            principal_deposited=ledger.principal_deposited + amount,
            total_rewards_credited=ledger.total_rewards_credited,
            inactive_units=ledger.inactive_units + amount,
            warmup_units=ledger.warmup_units,
            active_units=ledger.active_units,
            cooling_units=ledger.cooling_units,
            withdrawn_units=ledger.withdrawn_units,
            slashed_units=ledger.slashed_units,
            next_epoch=epoch + 1,
        )
        return True, "ok", nxt

    if action == "delegate":
        if amount > ledger.inactive_units:
            return False, "INSUFFICIENT_BALANCE", None
        nxt = RefStakeLedger(
            principal_deposited=ledger.principal_deposited,
            total_rewards_credited=ledger.total_rewards_credited,
            inactive_units=ledger.inactive_units - amount,
            warmup_units=ledger.warmup_units + amount,
            active_units=ledger.active_units,
            cooling_units=ledger.cooling_units,
            withdrawn_units=ledger.withdrawn_units,
            slashed_units=ledger.slashed_units,
            next_epoch=epoch + 1,
        )
        return True, "ok", nxt

    if action == "deactivate":
        if amount > ledger.active_units:
            return False, "INSUFFICIENT_BALANCE", None
        nxt = RefStakeLedger(
            principal_deposited=ledger.principal_deposited,
            total_rewards_credited=ledger.total_rewards_credited,
            inactive_units=ledger.inactive_units,
            warmup_units=ledger.warmup_units,
            active_units=ledger.active_units - amount,
            cooling_units=ledger.cooling_units + amount,
            withdrawn_units=ledger.withdrawn_units,
            slashed_units=ledger.slashed_units,
            next_epoch=epoch + 1,
        )
        return True, "ok", nxt

    if action == "withdraw":
        if amount > ledger.inactive_units:
            return False, "INSUFFICIENT_BALANCE", None
        nxt = RefStakeLedger(
            principal_deposited=ledger.principal_deposited,
            total_rewards_credited=ledger.total_rewards_credited,
            inactive_units=ledger.inactive_units - amount,
            warmup_units=ledger.warmup_units,
            active_units=ledger.active_units,
            cooling_units=ledger.cooling_units,
            withdrawn_units=ledger.withdrawn_units + amount,
            slashed_units=ledger.slashed_units,
            next_epoch=epoch + 1,
        )
        return True, "ok", nxt

    return False, "UNSUPPORTED_INPUT", None


def ref_reward_share(reward_pool: int, stake_weight: int, total_weight: int) -> tuple[bool, int, int]:
    """Independent floor-division reward share with exact dust remainder."""
    if reward_pool < 0 or stake_weight < 0 or total_weight <= 0 or stake_weight > total_weight:
        return False, 0, 0
    num = reward_pool * stake_weight
    return True, num // total_weight, num % total_weight


def ref_check_positions_sum(positions: list[dict[str, Any]], expected_total: int) -> bool:
    return sum(int(p["amount"]) for p in positions) == expected_total
