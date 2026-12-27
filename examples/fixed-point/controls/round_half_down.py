"""CONTROL (deliberately wrong): rounding half-DOWN.

A plausible mistake: ties truncating instead of rounding up. check.py must
catch this on every half-up tie fixture.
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
    return base // 1000000  # wrong: ties and above-tie fractions go down


def bps_floor(amount, bps):
    if bps > 65535:
        raise Refused("CSB-E012")
    return amount * bps // 10000


def bps_remainder(amount, bps):
    if bps > 65535:
        raise Refused("CSB-E012")
    return (amount * bps) % 10000


def bps_round(amount, bps):
    if bps > 65535:
        raise Refused("CSB-E012")
    return amount * bps // 10000  # wrong: never rounds up


class Refused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code
