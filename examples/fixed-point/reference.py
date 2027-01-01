#!/usr/bin/env python3
"""TEST ONLY: independent reference for the fixed-point helpers.

The Crust side (fixed_point.crust) computes with checked u64 integer splits:
`amount/10000*bps + amount%10000*bps/10000`, quotient-plus-conditional-increment
rounding. This reference shares no code and no algorithm shape with it: every
value here is computed as an exact rational with fractions.Fraction over
unbounded Python integers, then floored, and half-up is floor(x + 1/2).

Agreement between two different formulations over the whole fixture matrix is
the comparison the bounty asks for. This file never imports or executes any
Crust source.

TEST ONLY: fictional unit and percentage arithmetic. No wallets, no live data.
"""
from fractions import Fraction

U64_MAX = 18446744073709551615
SCALE = 1000000
BPS_DENOM = 10000
MAX_BPS = 65535


class ReferenceTrap(Exception):
    """Mirrors a Crust refusal: overflow (CSB-E005) or assertion (CSB-E012)."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def scale():
    return SCALE


def scale_half():
    return SCALE // 2


def bps_denom():
    return BPS_DENOM


def _fit(value):
    if value > U64_MAX:
        raise ReferenceTrap("CSB-E005")
    return value


def _cap(bps):
    if bps > MAX_BPS:
        raise ReferenceTrap("CSB-E012")


def to_base(human):
    return _fit(human * SCALE)


def from_base_floor(base):
    return base // SCALE


def from_base_round(base):
    # half-up: floor(base/scale + 1/2) as an exact rational
    return (Fraction(base, SCALE) + Fraction(1, 2)).__floor__()


def bps_floor(amount, bps):
    _cap(bps)
    return _fit((Fraction(amount * bps, BPS_DENOM)).__floor__())


def bps_remainder(amount, bps):
    _cap(bps)
    return (amount * bps) % BPS_DENOM


def bps_round(amount, bps):
    _cap(bps)
    return _fit((Fraction(amount * bps, BPS_DENOM) + Fraction(1, 2)).__floor__())
