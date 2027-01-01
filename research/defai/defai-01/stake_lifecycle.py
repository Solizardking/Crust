#!/usr/bin/env python3
"""Read-only Solana Native Stake Program lifecycle & account status adapter (DEFAI-01).

Strictly read-only and offline: parses deterministic local JSON fixtures modeled on
Solana's native Stake Program (Stake11111111111111111111111111111111111111) account
layout and reports lifecycle phase, independently checked lamport balances, lockup
enforcement, and staker/withdrawer/custodian authority capabilities.

No transaction construction, signing, delegation, withdrawal, RPC calls, or key access.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "defai-01.stake-account.v1"
STAKE_PROGRAM_ID = "Stake11111111111111111111111111111111111111"
DEFAULT_CUSTODIAN = "11111111111111111111111111111111"
ALLOWED_CLUSTERS = ("localnet", "devnet", "testnet", "mainnet-beta")
SUPPORTED_STATE_TYPES = ("uninitialized", "initialized", "stake", "rewardsPool")
U64_MAX = (1 << 64) - 1
NEW_WARMUP_COOLDOWN_RATE = 0.09
LEGACY_WARMUP_COOLDOWN_RATE = 0.25
ALLOWED_RATES = (NEW_WARMUP_COOLDOWN_RATE, LEGACY_WARMUP_COOLDOWN_RATE)


def canonical_sha256(obj: Any) -> str:
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _error(code: str, message: str, fixture_id: str | None = None) -> dict[str, Any]:
    return {
        "ok": False,
        "error_code": code,
        "error": message,
        "fixture_id": fixture_id,
        "read_only": True,
        "execution_supported": False,
    }


def _is_non_neg_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool) and val >= 0


def _check_lockup(lockup: dict[str, Any], current_epoch: int, current_unix_ts: int) -> dict[str, Any]:
    unix_ts = lockup.get("unix_timestamp", 0)
    epoch = lockup.get("epoch", 0)
    custodian = lockup.get("custodian", DEFAULT_CUSTODIAN)
    if not (_is_non_neg_int(unix_ts) and _is_non_neg_int(epoch) and isinstance(custodian, str) and custodian):
        raise ValueError("ERR_MALFORMED_ACCOUNT: invalid lockup fields")
    in_force = (unix_ts > current_unix_ts) or (epoch > current_epoch)
    return {
        "unix_timestamp": unix_ts,
        "epoch": epoch,
        "custodian": custodian,
        "in_force": in_force,
        "custodian_is_default": custodian == DEFAULT_CUSTODIAN,
    }


def _compute_activation_schedule(
    delegated_stake: int,
    activation_epoch: int,
    deactivation_epoch: int,
    current_epoch: int,
    warmup_cooldown_rate: float,
    epoch_history: list[dict[str, Any]] | None,
) -> tuple[int, int, int, str]:
    """Compute (effective, activating, deactivating, lifecycle_phase) deterministically.

    Mirrors Solana's StakeHistory-based effective stake calculation:
    - Before or during activation_epoch: effective = 0, activating = delegated_stake (unless
      deactivated in the same epoch, in which case stake never activates -> deactivated).
    - After activation_epoch: stake warms up each epoch by up to
      floor(cluster_effective * rate * (remaining_activating / cluster_activating)), or
      fully in 1 epoch if no cluster history cap is present.
    - At/after deactivation_epoch: effective stake cools down similarly; once effective == 0,
      lifecycle_phase is 'deactivated'.
    """
    if deactivation_epoch < activation_epoch:
        raise ValueError("ERR_EPOCH_ORDER: deactivation_epoch cannot precede activation_epoch")

    # Stake deactivated in the same epoch it was activated never becomes effective
    if activation_epoch == deactivation_epoch:
        return (0, 0, 0, "deactivated")

    if current_epoch < activation_epoch:
        return (0, delegated_stake, 0, "activating")

    history_by_epoch: dict[int, dict[str, int]] = {}
    if epoch_history:
        for entry in epoch_history:
            ep = entry.get("epoch")
            c_eff = entry.get("cluster_effective")
            c_act = entry.get("cluster_activating", 0)
            c_deact = entry.get("cluster_deactivating", 0)
            if not (
                _is_non_neg_int(ep)
                and _is_non_neg_int(c_eff)
                and _is_non_neg_int(c_act)
                and _is_non_neg_int(c_deact)
            ):
                raise ValueError("ERR_MALFORMED_ACCOUNT: invalid epoch_history entry")
            history_by_epoch[ep] = {
                "effective": c_eff,
                "activating": c_act,
                "deactivating": c_deact,
            }

    # Phase 1: Warm-up from activation_epoch up to min(current_epoch, deactivation_epoch)
    effective = 0
    activating = delegated_stake
    warmup_end = min(current_epoch, deactivation_epoch)

    if current_epoch == activation_epoch:
        return (0, delegated_stake, 0, "activating")

    for ep in range(activation_epoch, warmup_end):
        if activating == 0:
            break
        hist = history_by_epoch.get(ep)
        if hist is None or hist["activating"] == 0:
            # Uncapped single-epoch warmup
            delta = activating
        else:
            max_cluster_delta = math.floor(hist["effective"] * warmup_cooldown_rate)
            if max_cluster_delta <= 0:
                delta = 0
            elif hist["activating"] <= max_cluster_delta:
                delta = activating
            else:
                delta = (activating * max_cluster_delta) // hist["activating"]
            delta = min(delta, activating)
        effective += delta
        activating -= delta

    if current_epoch < deactivation_epoch:
        phase = "active" if activating == 0 else "activating"
        return (effective, activating, 0, phase)

    # Phase 2: Cooldown starting at deactivation_epoch
    if current_epoch == deactivation_epoch:
        # In the deactivation epoch itself, any remaining activating stake cancels;
        # currently effective stake is now deactivating.
        if effective == 0:
            return (0, 0, 0, "deactivated")
        return (effective, 0, effective, "deactivating")

    deactivating = effective
    for ep in range(deactivation_epoch, current_epoch):
        if deactivating == 0:
            break
        hist = history_by_epoch.get(ep)
        if hist is None or hist["deactivating"] == 0:
            delta = deactivating
        else:
            max_cluster_delta = math.floor(hist["effective"] * warmup_cooldown_rate)
            if max_cluster_delta <= 0:
                delta = 0
            elif hist["deactivating"] <= max_cluster_delta:
                delta = deactivating
            else:
                delta = (deactivating * max_cluster_delta) // hist["deactivating"]
            delta = min(delta, deactivating)
        deactivating -= delta

    if deactivating == 0:
        return (0, 0, 0, "deactivated")
    return (deactivating, 0, deactivating, "deactivating")


def _authority_matrix(
    state_type: str,
    lifecycle_phase: str,
    staker: str | None,
    withdrawer: str | None,
    lockup_info: dict[str, Any] | None,
) -> dict[str, Any]:
    """Return read-only explanation of which authorities can perform which actions."""
    in_force = bool(lockup_info and lockup_info["in_force"])
    can_withdraw_all = state_type in ("initialized",) or (
        state_type == "stake" and lifecycle_phase == "deactivated"
    )
    return {
        "staker": {
            "pubkey": staker,
            "can_delegate": state_type == "initialized" or (state_type == "stake" and lifecycle_phase == "deactivated"),
            "can_deactivate": state_type == "stake" and lifecycle_phase in ("activating", "active"),
            "can_split": state_type in ("initialized", "stake"),
            "can_merge": state_type in ("initialized", "stake"),
            "can_authorize_staker": staker is not None,
            "can_withdraw": False,
        },
        "withdrawer": {
            "pubkey": withdrawer,
            "can_withdraw_excess": (state_type == "stake" and not in_force),
            "can_withdraw_full_balance": (can_withdraw_all and not in_force),
            "can_authorize_staker": withdrawer is not None,
            "can_authorize_withdrawer": withdrawer is not None,
            "blocked_by_lockup": in_force,
        },
        "custodian": {
            "pubkey": lockup_info["custodian"] if lockup_info else None,
            "lockup_in_force": in_force,
            "can_modify_lockup": bool(lockup_info and not lockup_info["custodian_is_default"]),
            "required_for_locked_withdrawal": in_force,
        },
    }


def evaluate_stake_account(fixture: dict[str, Any]) -> dict[str, Any]:
    """Validate and evaluate a single local stake-account fixture (strictly read-only)."""
    if not isinstance(fixture, dict):
        return _error("ERR_MALFORMED_ACCOUNT", "Fixture root must be a JSON object")

    fixture_id = fixture.get("fixture_id")
    if fixture.get("schema_version") != SCHEMA_VERSION:
        return _error(
            "ERR_SCHEMA_VERSION",
            f"Expected schema_version {SCHEMA_VERSION!r}, got {fixture.get('schema_version')!r}",
            fixture_id,
        )

    cluster = fixture.get("cluster")
    if cluster not in ALLOWED_CLUSTERS:
        return _error("ERR_UNKNOWN_CLUSTER", f"Unsupported cluster: {cluster!r}", fixture_id)

    observed_epoch = fixture.get("observed_epoch")
    observed_unix_ts = fixture.get("observed_unix_timestamp")
    max_staleness_epochs = fixture.get("max_staleness_epochs")
    fixture_epoch = fixture.get("fixture_epoch", observed_epoch)

    if not (_is_non_neg_int(observed_epoch) and _is_non_neg_int(observed_unix_ts) and _is_non_neg_int(fixture_epoch)):
        return _error("ERR_MALFORMED_ACCOUNT", "observed_epoch, fixture_epoch, and observed_unix_timestamp must be non-negative integers", fixture_id)

    if max_staleness_epochs is not None:
        if not _is_non_neg_int(max_staleness_epochs):
            return _error("ERR_MALFORMED_ACCOUNT", "max_staleness_epochs must be a non-negative integer", fixture_id)
        if observed_epoch - fixture_epoch > max_staleness_epochs:
            return _error(
                "ERR_STALE_FIXTURE",
                f"Fixture epoch {fixture_epoch} is stale relative to observed_epoch {observed_epoch} (max staleness {max_staleness_epochs})",
                fixture_id,
            )

    account = fixture.get("account")
    if not isinstance(account, dict):
        return _error("ERR_MALFORMED_ACCOUNT", "Missing or invalid account object", fixture_id)

    owner = account.get("owner")
    if owner != STAKE_PROGRAM_ID:
        return _error(
            "ERR_WRONG_OWNER",
            f"Account owner {owner!r} does not match Stake Program {STAKE_PROGRAM_ID}",
            fixture_id,
        )

    pubkey = account.get("pubkey")
    total_lamports = account.get("lamports")
    state_type = account.get("state_type")

    if not isinstance(pubkey, str) or not pubkey:
        return _error("ERR_MALFORMED_ACCOUNT", "Account pubkey must be a non-empty string", fixture_id)
    if not _is_non_neg_int(total_lamports):
        return _error("ERR_MALFORMED_ACCOUNT", "Account lamports must be a non-negative integer", fixture_id)
    if state_type not in SUPPORTED_STATE_TYPES:
        return _error("ERR_UNSUPPORTED_STATE", f"Unsupported stake state_type: {state_type!r}", fixture_id)

    digest = canonical_sha256(fixture)

    if state_type == "uninitialized":
        return {
            "ok": True,
            "fixture_id": fixture_id,
            "fixture_sha256": digest,
            "cluster": cluster,
            "program_id": STAKE_PROGRAM_ID,
            "pubkey": pubkey,
            "observed_epoch": observed_epoch,
            "state_type": "uninitialized",
            "lifecycle_phase": "uninitialized",
            "balances": {
                "total_lamports": total_lamports,
                "rent_exempt_reserve": 0,
                "delegated_stake": 0,
                "effective_stake": 0,
                "activating_stake": 0,
                "deactivating_stake": 0,
                "excess_lamports": total_lamports,
                "withdrawable_lamports": 0,
                "conservation_ok": True,
            },
            "lockup": None,
            "authorities": _authority_matrix("uninitialized", "uninitialized", None, None, None),
            "read_only": True,
            "execution_supported": False,
        }

    if state_type == "rewardsPool":
        return {
            "ok": True,
            "fixture_id": fixture_id,
            "fixture_sha256": digest,
            "cluster": cluster,
            "program_id": STAKE_PROGRAM_ID,
            "pubkey": pubkey,
            "observed_epoch": observed_epoch,
            "state_type": "rewardsPool",
            "lifecycle_phase": "rewards_pool",
            "balances": {
                "total_lamports": total_lamports,
                "rent_exempt_reserve": 0,
                "delegated_stake": 0,
                "effective_stake": 0,
                "activating_stake": 0,
                "deactivating_stake": 0,
                "excess_lamports": total_lamports,
                "withdrawable_lamports": 0,
                "conservation_ok": True,
            },
            "lockup": None,
            "authorities": _authority_matrix("rewardsPool", "rewards_pool", None, None, None),
            "notes": "RewardsPool accounts are protocol-reserved and cannot be delegated or withdrawn by users.",
            "read_only": True,
            "execution_supported": False,
        }

    meta = account.get("meta")
    if not isinstance(meta, dict):
        return _error("ERR_MALFORMED_ACCOUNT", "Missing meta object for initialized/stake account", fixture_id)

    rent_exempt_reserve = meta.get("rent_exempt_reserve")
    authorized = meta.get("authorized")
    lockup = meta.get("lockup")
    if not _is_non_neg_int(rent_exempt_reserve):
        return _error("ERR_MALFORMED_ACCOUNT", "meta.rent_exempt_reserve must be a non-negative integer", fixture_id)
    if total_lamports < rent_exempt_reserve:
        return _error(
            "ERR_BALANCE_INVARIANT",
            f"total_lamports ({total_lamports}) < rent_exempt_reserve ({rent_exempt_reserve})",
            fixture_id,
        )
    if not isinstance(authorized, dict):
        return _error("ERR_MALFORMED_ACCOUNT", "Missing meta.authorized", fixture_id)
    staker = authorized.get("staker")
    withdrawer = authorized.get("withdrawer")
    if not (isinstance(staker, str) and staker and isinstance(withdrawer, str) and withdrawer):
        return _error("ERR_MALFORMED_ACCOUNT", "meta.authorized.staker and withdrawer must be non-empty strings", fixture_id)
    if not isinstance(lockup, dict):
        return _error("ERR_MALFORMED_ACCOUNT", "Missing meta.lockup", fixture_id)

    try:
        lockup_info = _check_lockup(lockup, observed_epoch, observed_unix_ts)
    except ValueError as exc:
        code, _, msg = str(exc).partition(": ")
        return _error(code, msg or str(exc), fixture_id)

    if state_type == "initialized":
        excess = total_lamports - rent_exempt_reserve
        withdrawable = 0 if lockup_info["in_force"] else total_lamports
        return {
            "ok": True,
            "fixture_id": fixture_id,
            "fixture_sha256": digest,
            "cluster": cluster,
            "program_id": STAKE_PROGRAM_ID,
            "pubkey": pubkey,
            "observed_epoch": observed_epoch,
            "state_type": "initialized",
            "lifecycle_phase": "initialized",
            "balances": {
                "total_lamports": total_lamports,
                "rent_exempt_reserve": rent_exempt_reserve,
                "delegated_stake": 0,
                "effective_stake": 0,
                "activating_stake": 0,
                "deactivating_stake": 0,
                "excess_lamports": excess,
                "withdrawable_lamports": withdrawable,
                "conservation_ok": (rent_exempt_reserve + excess == total_lamports),
            },
            "lockup": lockup_info,
            "authorities": _authority_matrix("initialized", "initialized", staker, withdrawer, lockup_info),
            "read_only": True,
            "execution_supported": False,
        }

    # state_type == "stake"
    stake_obj = account.get("stake")
    if not isinstance(stake_obj, dict) or not isinstance(stake_obj.get("delegation"), dict):
        return _error("ERR_MALFORMED_ACCOUNT", "Missing stake.delegation object", fixture_id)

    delegation = stake_obj["delegation"]
    voter = delegation.get("voter")
    delegated_stake = delegation.get("stake")
    activation_epoch = delegation.get("activation_epoch")
    deactivation_epoch = delegation.get("deactivation_epoch", U64_MAX)
    rate = delegation.get("warmup_cooldown_rate", NEW_WARMUP_COOLDOWN_RATE)
    credits_observed = stake_obj.get("credits_observed", 0)

    if not isinstance(voter, str) or not voter:
        return _error("ERR_MALFORMED_ACCOUNT", "delegation.voter must be a non-empty string", fixture_id)
    if not (
        _is_non_neg_int(delegated_stake)
        and _is_non_neg_int(activation_epoch)
        and _is_non_neg_int(deactivation_epoch)
        and _is_non_neg_int(credits_observed)
    ):
        return _error("ERR_MALFORMED_ACCOUNT", "delegation numeric fields must be non-negative integers", fixture_id)
    if rate not in ALLOWED_RATES:
        return _error("ERR_MALFORMED_ACCOUNT", f"Unsupported warmup_cooldown_rate: {rate!r}", fixture_id)
    if rent_exempt_reserve + delegated_stake > total_lamports:
        return _error(
            "ERR_BALANCE_INVARIANT",
            f"rent_exempt_reserve ({rent_exempt_reserve}) + delegated_stake ({delegated_stake}) exceeds total_lamports ({total_lamports})",
            fixture_id,
        )

    epoch_history = fixture.get("epoch_history")
    try:
        effective, activating, deactivating, phase = _compute_activation_schedule(
            delegated_stake=delegated_stake,
            activation_epoch=activation_epoch,
            deactivation_epoch=deactivation_epoch,
            current_epoch=observed_epoch,
            warmup_cooldown_rate=rate,
            epoch_history=epoch_history,
        )
    except ValueError as exc:
        code, _, msg = str(exc).partition(": ")
        return _error(code, msg or str(exc), fixture_id)

    excess_lamports = total_lamports - rent_exempt_reserve - delegated_stake
    if lockup_info["in_force"]:
        withdrawable_lamports = 0
    elif phase == "deactivated":
        # Full account closure/withdrawal allowed once fully deactivated and unlocked
        withdrawable_lamports = total_lamports
    else:
        # While delegated/activating/active/deactivating, only excess rewards above
        # rent_exempt_reserve + delegated_stake may be withdrawn.
        withdrawable_lamports = excess_lamports

    conservation_ok = (rent_exempt_reserve + delegated_stake + excess_lamports) == total_lamports

    return {
        "ok": True,
        "fixture_id": fixture_id,
        "fixture_sha256": digest,
        "cluster": cluster,
        "program_id": STAKE_PROGRAM_ID,
        "pubkey": pubkey,
        "observed_epoch": observed_epoch,
        "state_type": "stake",
        "lifecycle_phase": phase,
        "delegation": {
            "voter": voter,
            "activation_epoch": activation_epoch,
            "deactivation_epoch": None if deactivation_epoch == U64_MAX else deactivation_epoch,
            "warmup_cooldown_rate": rate,
            "credits_observed": credits_observed,
        },
        "balances": {
            "total_lamports": total_lamports,
            "rent_exempt_reserve": rent_exempt_reserve,
            "delegated_stake": delegated_stake,
            "effective_stake": effective,
            "activating_stake": activating,
            "deactivating_stake": deactivating,
            "excess_lamports": excess_lamports,
            "withdrawable_lamports": withdrawable_lamports,
            "conservation_ok": conservation_ok,
        },
        "lockup": lockup_info,
        "authorities": _authority_matrix("stake", phase, staker, withdrawer, lockup_info),
        "read_only": True,
        "execution_supported": False,
    }


def evaluate_fixture_file(path: Path) -> Any:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return [evaluate_stake_account(item) for item in data]
    return evaluate_stake_account(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only Solana Native Stake lifecycle adapter (DEFAI-01)")
    parser.add_argument("--fixture", type=Path, help="Path to a single JSON fixture file")
    parser.add_argument("--all-fixtures", action="store_true", help="Evaluate all fixtures under fixtures/")
    args = parser.parse_args(argv)

    if args.fixture:
        result = evaluate_fixture_file(args.fixture)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0

    if args.all_fixtures:
        fixtures_dir = Path(__file__).resolve().parent / "fixtures"
        out = {}
        for p in sorted(fixtures_dir.glob("*.json")):
            out[p.name] = evaluate_fixture_file(p)
        print(json.dumps(out, indent=2, sort_keys=True))
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
