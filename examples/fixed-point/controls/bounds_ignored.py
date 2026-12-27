"""CONTROL (deliberately wrong): bounds ignored.

A plausible mistake: computing with unbounded integers and never refusing - no
bps cap, no u64 overflow check. check.py must catch this on the cap and
overflow fixtures, where the real implementation refuses.
"""


def to_base(human):
    return human * 1000000


def scale():
    return 1000000


def scale_half():
    return 500000


def bps_denom():
    return 10000


def from_base_floor(base):
    return base // 1000000


def from_base_round(base):
    q = base // 1000000
    if base % 1000000 >= 500000:
        return q + 1
    return q


def bps_floor(amount, bps):
    return amount * bps // 10000  # no cap, no overflow check


def bps_remainder(amount, bps):
    return (amount * bps) % 10000


def bps_round(amount, bps):
    q = amount * bps // 10000
    return q + 1 if (amount * bps) % 10000 >= 5000 else q
