# SPDX-License-Identifier: Apache-2.0
"""IMP-03 independent reference: fictional fee and funding display.

Written separately from ``reference.py`` / ``subject.py``: every amount is
derived with exact ``fractions.Fraction`` arithmetic and floored once per
documented step, so parity with the integer model is a real cross-check
rather than the same formula restated.

Units (fictional records only, paper-only):
- money is integer micro-USD (1 USD = 1_000_000 micro);
- a fee rate is integer basis points (1 bp = 1/10000);  # pragma: allowlist secret
- a funding rate is integer ``rate_e9`` per hour
  (0.001%/hour = 10000 rate_e9, because 0.001% = 1e-5 and 1e-5 * 1e9 = 10000).  # pragma: allowlist secret

No network, no live quotes, no wallets or keys. No Imperial affiliation.
"""
from __future__ import annotations

from fractions import Fraction

U64_MAX = 2**64 - 1
MICRO_PER_USD = 1_000_000
MICRO_PER_CENT = 10_000
MAX_FEE_BPS = 100
MAX_BUILDER_BPS = 10


def _check_u64(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int")
    if value < 0 or value > U64_MAX:
        raise ValueError(f"{name} outside u64 range")
    return value


def fee_micro(notional_micro: int, fee_bps: int) -> int:
    """Floor fee: floor(notional_micro * fee_bps / 10000)."""  # pragma: allowlist secret
    _check_u64("notional_micro", notional_micro)
    _check_u64("fee_bps", fee_bps)
    if fee_bps > MAX_FEE_BPS:
        raise ValueError("fee_bps above documented bound 100")
    exact = Fraction(notional_micro * fee_bps, 10_000)
    return exact.numerator // exact.denominator


def builder_fee_micro(notional_micro: int, builder_bps: int) -> int:
    """Floor builder fee, bounded at 10 bps like the subject model."""
    _check_u64("notional_micro", notional_micro)
    _check_u64("builder_bps", builder_bps)
    if builder_bps > MAX_BUILDER_BPS:
        raise ValueError("builder_bps above documented bound 10")
    exact = Fraction(notional_micro * builder_bps, 10_000)
    return exact.numerator // exact.denominator


def funding_hourly_micro(notional_micro: int, rate_e9: int) -> int:
    """Step 1 of two-step funding: floor(notional_micro * rate_e9 / 1e9)."""
    _check_u64("notional_micro", notional_micro)
    _check_u64("rate_e9", rate_e9)
    exact = Fraction(notional_micro * rate_e9, 1_000_000_000)
    return exact.numerator // exact.denominator


def funding_micro_twostep(notional_micro: int, rate_e9: int, seconds: int) -> int:
    """Two-step funding: floor(hourly * seconds / 3600), hourly floored first.  # pragma: allowlist secret

    The intermediate floor is part of the documented model, so this can be
    strictly below the single-step exact amount (never above it).
    """
    _check_u64("seconds", seconds)
    hourly = funding_hourly_micro(notional_micro, rate_e9)
    exact = Fraction(hourly * seconds, 3600)  # pragma: allowlist secret
    result = exact.numerator // exact.denominator
    if result > U64_MAX:
        raise ValueError("funding amount exceeds u64")
    return result


def funding_micro_exact(notional_micro: int, rate_e9: int, seconds: int) -> int:
    """Single-step comparison amount, floored only at the end."""
    _check_u64("notional_micro", notional_micro)
    _check_u64("rate_e9", rate_e9)
    _check_u64("seconds", seconds)
    exact = Fraction(notional_micro * rate_e9 * seconds, 1_000_000_000 * 3600)  # pragma: allowlist secret
    return exact.numerator // exact.denominator


def display_split(usd_micro: int) -> tuple[int, int]:
    """Split micro-USD into (display cents, remainder micro)."""
    _check_u64("usd_micro", usd_micro)
    cents = Fraction(usd_micro, MICRO_PER_CENT)
    whole_cents = cents.numerator // cents.denominator
    return whole_cents, usd_micro - whole_cents * MICRO_PER_CENT


def reconcile_micro(cents: int, remainder_micro: int) -> int:
    """Inverse of display_split; remainder must stay below one cent."""
    _check_u64("cents", cents)
    _check_u64("remainder_micro", remainder_micro)
    if remainder_micro >= MICRO_PER_CENT:
        raise ValueError("remainder_micro must be < 10000")  # pragma: allowlist secret
    result = cents * MICRO_PER_CENT + remainder_micro
    if result > U64_MAX:
        raise ValueError("reconciled amount exceeds u64")
    return result


def funding_display(record: dict) -> dict:
    """Funding state for a fictional record.

    Absent or null funding inputs stay ``unavailable`` and are never
    coerced to a zero amount. A present zero rate is a real zero.
    """
    rate = record.get("rate_e9")
    seconds = record.get("hold_seconds")
    if rate is None or seconds is None:
        return {"state": "unavailable", "amount_micro": None}
    amount = funding_micro_twostep(record["notional_micro"], rate, seconds)
    cents, remainder = display_split(amount)
    return {
        "state": "present",
        "amount_micro": amount,
        "display_cents": cents,
        "remainder_micro": remainder,
        "reconciled_micro": reconcile_micro(cents, remainder),
    }


WORKED_EXAMPLES = (
    # $10,000 fictional notional at 1 bp -> $1 fee.
    ("fee", 10_000 * MICRO_PER_USD, 1, 1_000_000),
    # $20,000 fictional notional at 0.001%/hour for 24h -> $4.80 funding.
    ("funding", 20_000 * MICRO_PER_USD, 10_000, 4_800_000),
)


def main() -> int:
    fee = fee_micro(10_000 * MICRO_PER_USD, 1)
    funding = funding_micro_twostep(20_000 * MICRO_PER_USD, 10_000, 86_400)
    print(f"worked fee micro: {fee} (expected 1000000)")  # pragma: allowlist secret
    print(f"worked funding micro: {funding} (expected 4800000)")  # pragma: allowlist secret
    cents, remainder = display_split(funding)
    print(f"funding display: {cents} cents + {remainder} micro remainder")
    print(f"reconciled micro: {reconcile_micro(cents, remainder)}")
    missing = funding_display({"notional_micro": 10_000 * MICRO_PER_USD,
                               "rate_e9": None, "hold_seconds": 3600})  # pragma: allowlist secret
    print(f"missing funding: {missing['state']} (amount {missing['amount_micro']})")
    ok = fee == 1_000_000 and funding == 4_800_000 and missing["state"] == "unavailable"
    print("imp03 reference check:", "ok" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
