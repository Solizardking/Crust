"""CONTROL (deliberately wrong): scale of 100000 instead of 1000000.

A plausible mistake: an off-by-one-power-of-ten scale. check.py must catch
this on every unit-conversion fixture that is not zero.
"""

SCALE = 100000


def scale():
    return SCALE


def scale_half():
    return SCALE // 2


def bps_denom():
    return 10000


def to_base(human):
    return human * SCALE


def from_base_floor(base):
    return base // SCALE


def from_base_round(base):
    q = base // SCALE
    if base % SCALE >= SCALE // 2:
        return q + 1
    return q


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
    q = amount * bps // 10000
    return q + 1 if (amount * bps) % 10000 >= 5000 else q


class Refused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code
