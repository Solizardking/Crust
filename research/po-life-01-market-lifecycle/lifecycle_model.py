"""Deterministic offline synthetic model for PO-LIFE-01 market lifecycle stages.

Models fixture-only local market lifecycle transitions (init, updates, deposits,
positions, funding, settlement, closure) with explicit invariant checks and
refusal guards. No live RPC, wallet signing, or on-chain execution.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

PINNED_UPSTREAM = {
    "repo": "Solizardking/Crust",
    "base_commit": "98ccebb56",
    "bounty_issue": 1202,
    "master_issue": 1197,
    "source_prs": [1144, 1195, 1196],
    "m14_fixture": {
        "percolator_program_id": "5oEzAP4izB65uRm2yDAEf9oALGwHpWkDfyKb8zBY3euC",
        "market_group_address": "5sAHJgXjaUPK3X1YQWV9x2ZvaS9VVaS3ENzFCNE8nzDu",
        "portfolio_address": "5zzsbHTkm4ymKhWZH78zXn7T4kZtqhogMCKZK8KLHesK",
        "sol_usd_fixture_address": "7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE",
        "genesis_hash": "6RXq32uCupnpPhrqgQYHZrcnYXDk3XCtLu4mMGrs98db",
        "wrapper_elf_sha256": "6afacadef4b755f04fa209030b0874c3e9dd9cdf77a611c7f07ef641e613df9d",
        "initial_price_e6": 59615628,
        "initial_slot": 1,
    },
}

PRICE_SCALE_E6 = 1_000_000
MAX_ORACLE_STALENESS_SLOTS = 30
INITIAL_MARGIN_BPS = 1000  # 10%
MAINT_MARGIN_BPS = 500     # 5%
BPS_DENOM = 10_000


class LifecycleError(ValueError):
    """Raised when a lifecycle transition violates a precondition or invariant."""


@dataclass
class AccountState:
    """Synthetic trader margin & position state."""

    collateral_e6: int = 0
    position_qty_e6: int = 0  # >0 long, <0 short
    entry_price_e6: int = 0
    last_funding_idx_e6: int = 0
    realized_pnl_e6: int = 0


@dataclass
class MarketState:
    """Synthetic local market state across the 7 lifecycle stages."""

    stage: str = "uninitialized"
    authority: str = ""
    slot: int = 0
    oracle_price_e6: int = 0
    oracle_slot: int = 0
    cum_funding_e6: int = 0
    vault_balance_e6: int = 0
    closed: bool = False
    accounts: dict[str, AccountState] = field(default_factory=dict)


def canonical_json(obj: Any) -> str:
    """Serialize deterministically with sorted keys."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def state_sha256(state: MarketState) -> str:
    """Return deterministic SHA-256 hex digest of a MarketState snapshot."""
    return hashlib.sha256(canonical_json(asdict(state)).encode("utf-8")).hexdigest()


def _unrealized_pnl_e6(acct: AccountState, mark_price_e6: int) -> int:
    if acct.position_qty_e6 == 0:
        return 0
    return (acct.position_qty_e6 * (mark_price_e6 - acct.entry_price_e6)) // PRICE_SCALE_E6


def _notional_e6(qty_e6: int, price_e6: int) -> int:
    return (abs(qty_e6) * price_e6) // PRICE_SCALE_E6


def _account_equity_e6(acct: AccountState, mark_price_e6: int) -> int:
    return acct.collateral_e6 + _unrealized_pnl_e6(acct, mark_price_e6)


def check_invariants(state: MarketState) -> dict[str, Any]:
    """Verify conservation, zero-sum open interest, and margin invariants."""
    total_collateral = sum(a.collateral_e6 for a in state.accounts.values())
    net_qty = sum(a.position_qty_e6 for a in state.accounts.values())
    non_negative_collaterals = all(a.collateral_e6 >= 0 for a in state.accounts.values())

    if state.vault_balance_e6 != total_collateral:
        raise LifecycleError(
            f"conservation violated: vault={state.vault_balance_e6} != sum_collateral={total_collateral}"
        )
    if net_qty != 0:
        raise LifecycleError(f"open-interest symmetry violated: net_qty={net_qty}")
    if not non_negative_collaterals:
        raise LifecycleError("negative account collateral")
    if state.closed and any(a.position_qty_e6 != 0 for a in state.accounts.values()):
        raise LifecycleError("closed market has non-zero open positions")
    if state.closed and state.vault_balance_e6 != 0:
        raise LifecycleError("closed market has non-zero vault balance")

    return {
        "vault_equals_sum_collateral": True,
        "net_position_zero_sum": True,
        "non_negative_collaterals": True,
        "vault_balance_e6": state.vault_balance_e6,
        "total_collateral_e6": total_collateral,
        "net_qty_e6": net_qty,
    }


def _require_open(state: MarketState) -> None:
    if state.stage == "uninitialized":
        raise LifecycleError("market not initialized")
    if state.closed:
        raise LifecycleError("market is closed")


def _require_fresh_oracle(state: MarketState) -> None:
    if state.slot - state.oracle_slot > MAX_ORACLE_STALENESS_SLOTS:
        raise LifecycleError(
            f"stale oracle: slot={state.slot}, oracle_slot={state.oracle_slot}"
        )


def step_init(
    authority: str, slot: int, initial_price_e6: int
) -> MarketState:
    """Stage 1 (init): Initialize synthetic local market with pinned price."""
    if not authority:
        raise LifecycleError("authority must be non-empty")
    if initial_price_e6 <= 0:
        raise LifecycleError("initial price must be positive")
    state = MarketState(
        stage="init",
        authority=authority,
        slot=slot,
        oracle_price_e6=initial_price_e6,
        oracle_slot=slot,
    )
    check_invariants(state)
    return state


def step_update(
    state: MarketState, signer: str, new_slot: int, new_price_e6: int
) -> MarketState:
    """Stage 2 (updates): Advance slot and refresh oracle price."""
    _require_open(state)
    if signer != state.authority:
        raise LifecycleError("unauthorized oracle update")
    if new_slot < state.slot:
        raise LifecycleError("slot regression")
    if new_price_e6 <= 0:
        raise LifecycleError("price must be positive")
    nxt = copy.deepcopy(state)
    nxt.stage = "updates"
    nxt.slot = new_slot
    nxt.oracle_price_e6 = new_price_e6
    nxt.oracle_slot = new_slot
    check_invariants(nxt)
    return nxt


def step_deposit(
    state: MarketState, trader: str, amount_e6: int
) -> MarketState:
    """Stage 3 (deposits): Credit collateral into trader account and vault."""
    _require_open(state)
    if amount_e6 <= 0:
        raise LifecycleError("deposit amount must be positive")
    nxt = copy.deepcopy(state)
    nxt.stage = "deposits"
    acct = nxt.accounts.setdefault(trader, AccountState(last_funding_idx_e6=nxt.cum_funding_e6))
    acct.collateral_e6 += amount_e6
    nxt.vault_balance_e6 += amount_e6
    check_invariants(nxt)
    return nxt


def step_positions(
    state: MarketState, long_trader: str, short_trader: str, qty_e6: int
) -> MarketState:
    """Stage 4 (positions): Match a zero-sum synthetic long/short position."""
    _require_open(state)
    _require_fresh_oracle(state)
    if qty_e6 <= 0 or long_trader == short_trader:
        raise LifecycleError("invalid position match parameters")
    nxt = copy.deepcopy(state)
    nxt.stage = "positions"
    if long_trader not in nxt.accounts or short_trader not in nxt.accounts:
        raise LifecycleError("both traders must exist")

    long_acct = nxt.accounts[long_trader]
    short_acct = nxt.accounts[short_trader]
    if long_acct.position_qty_e6 != 0 or short_acct.position_qty_e6 != 0:
        raise LifecycleError("fixture expects flat starting positions")

    req_margin = (_notional_e6(qty_e6, nxt.oracle_price_e6) * INITIAL_MARGIN_BPS) // BPS_DENOM
    if long_acct.collateral_e6 < req_margin or short_acct.collateral_e6 < req_margin:
        raise LifecycleError(f"insufficient initial margin: required={req_margin}")

    long_acct.position_qty_e6 = qty_e6
    long_acct.entry_price_e6 = nxt.oracle_price_e6
    long_acct.last_funding_idx_e6 = nxt.cum_funding_e6

    short_acct.position_qty_e6 = -qty_e6
    short_acct.entry_price_e6 = nxt.oracle_price_e6
    short_acct.last_funding_idx_e6 = nxt.cum_funding_e6

    check_invariants(nxt)
    return nxt


def step_funding(
    state: MarketState, new_slot: int, funding_delta_per_unit_e6: int
) -> MarketState:
    """Stage 5 (funding): Apply zero-sum funding accrual across open positions."""
    _require_open(state)
    if new_slot < state.slot:
        raise LifecycleError("slot regression")
    nxt = copy.deepcopy(state)
    nxt.stage = "funding"
    nxt.slot = new_slot
    nxt.cum_funding_e6 += funding_delta_per_unit_e6

    for acct in nxt.accounts.values():
        if acct.position_qty_e6 != 0:
            delta_idx = nxt.cum_funding_e6 - acct.last_funding_idx_e6
            # Positive delta_idx: longs pay shorts.
            payment = (acct.position_qty_e6 * delta_idx) // PRICE_SCALE_E6
            acct.collateral_e6 -= payment
            acct.realized_pnl_e6 -= payment
            acct.last_funding_idx_e6 = nxt.cum_funding_e6

    check_invariants(nxt)
    return nxt


def step_settlement(
    state: MarketState, long_trader: str, short_trader: str, settle_price_e6: int
) -> MarketState:
    """Stage 6 (settlement): Settle positions at mark price and withdraw balances."""
    _require_open(state)
    if settle_price_e6 <= 0:
        raise LifecycleError("settlement price must be positive")
    nxt = copy.deepcopy(state)
    nxt.stage = "settlement"
    nxt.oracle_price_e6 = settle_price_e6
    nxt.oracle_slot = nxt.slot

    long_acct = nxt.accounts[long_trader]
    short_acct = nxt.accounts[short_trader]
    if long_acct.position_qty_e6 + short_acct.position_qty_e6 != 0:
        raise LifecycleError("counterparties do not net to zero")

    for acct in (long_acct, short_acct):
        pnl = _unrealized_pnl_e6(acct, settle_price_e6)
        acct.collateral_e6 += pnl
        acct.realized_pnl_e6 += pnl
        acct.position_qty_e6 = 0
        acct.entry_price_e6 = 0

    check_invariants(nxt)

    # Withdraw all settled collateral back out of the local vault.
    for acct in nxt.accounts.values():
        nxt.vault_balance_e6 -= acct.collateral_e6
        acct.collateral_e6 = 0

    check_invariants(nxt)
    return nxt


def step_closure(state: MarketState, signer: str) -> MarketState:
    """Stage 7 (closure): Close market once open interest and vault are zero."""
    _require_open(state)
    if signer != state.authority:
        raise LifecycleError("unauthorized closure")
    nxt = copy.deepcopy(state)
    nxt.stage = "closure"
    nxt.closed = True
    check_invariants(nxt)
    return nxt


def build_expected_records() -> dict[str, Any]:
    """Run the canonical 7-stage synthetic trace + 7 negative controls."""
    authority = "fixture_keeper_auth"
    alice = "fixture_trader_alice"
    bob = "fixture_trader_bob"

    stages: list[dict[str, Any]] = []

    def record(name: str, pre: MarketState | None, post: MarketState, action: str) -> None:
        stages.append(
            {
                "stage": name,
                "action": action,
                "pre_sha256": state_sha256(pre) if pre is not None else None,
                "post_sha256": state_sha256(post),
                "invariants": check_invariants(post),
                "state": asdict(post),
            }
        )

    s1 = step_init(authority, slot=1, initial_price_e6=59_615_628)
    record("init", None, s1, "Initialize local fixture market from M14 baseline (59.615628 USD)")

    s2 = step_update(s1, signer=authority, new_slot=2, new_price_e6=59_493_092)
    record("updates", s1, s2, "Refresh oracle slot 1 -> 2, price 59.615628 -> 59.493092 USD")

    s3a = step_deposit(s2, trader=alice, amount_e6=20_000_000)
    s3 = step_deposit(s3a, trader=bob, amount_e6=20_000_000)
    record("deposits", s2, s3, "Deposit 20.000000 USDC-e6 each for alice and bob")

    s4 = step_positions(s3, long_trader=alice, short_trader=bob, qty_e6=2_000_000)
    record("positions", s3, s4, "Match 2.000000 unit long(alice)/short(bob) at 59.493092")

    s5 = step_funding(s4, new_slot=10, funding_delta_per_unit_e6=50_000)
    record("funding", s4, s5, "Apply 0.050000/unit zero-sum funding at slot 10")

    s6 = step_settlement(s5, long_trader=alice, short_trader=bob, settle_price_e6=60_493_092)
    record("settlement", s5, s6, "Settle at 60.493092 (+1.00/unit) and withdraw all collateral")

    s7 = step_closure(s6, signer=authority)
    record("closure", s6, s7, "Close settled market with zero open interest and zero vault balance")

    # Negative controls: one refusal check per lifecycle risk surface.
    negative_specs = [
        ("neg_init_zero_price", lambda: step_init(authority, 1, 0)),
        ("neg_update_unauthorized", lambda: step_update(s1, "rogue_signer", 2, 59_500_000)),
        ("neg_deposit_non_positive", lambda: step_deposit(s2, alice, 0)),
        ("neg_position_insufficient_margin", lambda: step_positions(s3, alice, bob, 10_000_000)),
        (
            "neg_position_stale_oracle",
            lambda: step_positions(
                MarketState(
                    stage=s3.stage,
                    authority=s3.authority,
                    slot=s3.oracle_slot + MAX_ORACLE_STALENESS_SLOTS + 1,
                    oracle_price_e6=s3.oracle_price_e6,
                    oracle_slot=s3.oracle_slot,
                    cum_funding_e6=s3.cum_funding_e6,
                    vault_balance_e6=s3.vault_balance_e6,
                    closed=s3.closed,
                    accounts=copy.deepcopy(s3.accounts),
                ),
                alice,
                bob,
                1_000_000,
            ),
        ),
        ("neg_closure_open_interest_or_vault", lambda: step_closure(s5, authority)),
        ("neg_post_closure_deposit", lambda: step_deposit(s7, alice, 1_000_000)),
    ]

    negatives: list[dict[str, Any]] = []
    for name, fn in negative_specs:
        try:
            fn()
        except LifecycleError as exc:
            negatives.append({"case": name, "refused": True, "reason": str(exc)})
        else:
            raise AssertionError(f"Expected LifecycleError for {name}")

    return {
        "schema_version": "po-life-01/v1",
        "scope": "offline_synthetic_fixture_only",
        "pinned_upstream": PINNED_UPSTREAM,
        "stages": stages,
        "negative_controls": negatives,
    }


if __name__ == "__main__":
    print(json.dumps(build_expected_records(), indent=2, sort_keys=True))
