"""Percolator's price walk, funding, account settlement and liquidation size, written again from the rules in plain integers.

It shares no code with the program. It covers one asset, two traders and no fees, as in the local market of market_replay.py, and it
stops at a loss larger than the deposit: how that loss is spread is not modelled.
"""
from dataclasses import dataclass, field

BPS, FUNDING, UNIT, WHOLE, RATE = 10_000, 10**9, 10**6, 10**15, 10**12  # 1/10,000; funding per 1e9; one unit; an undiluted side
MOST_STEPS, MOST_MOVE_BPS = 4, 1_000                               # slots per call; 10% of the starting price per slot


def up(a, b):
    return -(-a // b)


class Refused(Exception):
    """Nothing to do, or no new report in this slot: the program answers with error 22."""


class BeyondDeposit(Exception):
    pass


@dataclass
class Account:
    units: int                                                     # in millionths; negative is short
    deposit: int
    capital: int = 0
    gain: int = 0
    side_at: int = WHOLE                                            # the side's scale when the position was opened or last cut
    k_seen: int = 0
    f_seen: int = 0
    paid: int = 0
    received: int = 0
    equity: int = 0
    needed: int = 0
    checked: int = -1                                              # the market's version when it was last checked

    def __post_init__(self):
        self.capital = self.deposit

    @property
    def side(self):
        return 0 if self.units > 0 else 1


@dataclass
class Market:
    price: int
    slot: int
    funding_cap: int                                               # largest funding rate per slot, per 1e9
    target: int = 0
    anchor: int = 0
    carry: int = 0
    mark: int = 0                                                  # funding compares this price with the one in force
    mark_next: tuple = ()                                          # (price, slot) that replaces it later
    latest: tuple = ()                                             # the last price recorded for funding, and its slot
    reported: int = 1                                              # slot in which the last new report was seen
    published: int = 0                                             # its own time
    in_force: int = 0                                              # the time of the report whose price is the target
    k: list = field(default_factory=lambda: [0, 0])
    f: list = field(default_factory=lambda: [0, 0])
    scale: list = field(default_factory=lambda: [WHOLE, WHOLE])
    open_units: list = field(default_factory=lambda: [0, 0])
    nominal: list = field(default_factory=lambda: [0, 0])          # the same before the other side's liquidations thinned it
    collected: list = field(default_factory=lambda: [0, 0])        # losses really taken from one side, which cover the other side's gains
    version: int = 0

    def __post_init__(self):
        self.target = self.anchor = self.mark = self.price
        self.latest = (self.price, self.slot)

    def _step(self, price, target):
        """One slot towards the target, by at most 10% of the anchor. The fraction is carried to the next slot."""
        if price == target:
            return price, 0
        most, rest = divmod(self.anchor * MOST_MOVE_BPS + self.carry, BPS)
        if most >= abs(target - price):
            return target, 0
        return (price + most if target > price else price - most), rest

    def _activate(self, slot):
        """The waiting price becomes the compared one once the market has reached its slot."""
        if self.mark_next and self.mark_next[1] <= slot:
            since = self.mark_next[1]
            self.mark, self.mark_next = self.mark_next[0], ()
            if self.latest[1] > since:
                if self.latest[1] <= slot:
                    self.mark = self.latest[0]
                else:
                    self.mark_next = self.latest

    def _record(self, price, slot, reached):
        """A new price for funding from ``slot`` on. The first one that waits keeps its place; only the same slot replaces it."""
        self._activate(reached)
        if self.mark_next:
            if self.mark_next[1] == slot:
                self.mark_next = (price, slot)
        elif slot <= reached:
            self.mark = price
        else:
            self.mark_next = (price, slot)
        self.latest = (price, slot)

    def _all(self):
        return (self.price, self.target, tuple(self.f), self.slot, self.anchor, self.carry, self.mark, self.mark_next, self.latest, self.reported, self.published, self.in_force)

    def advance(self, now, report, published):
        """The market takes a report and moves up to four slots. Returns whether it reached ``now`` and whether anything changed."""
        before = self._all()
        if published > self.published:
            self.published, self.reported = published, now
        # After a longer gap the old target finishes first; a new one waits for a later call.
        target = report if now - self.slot <= MOST_STEPS else self.target
        if target == report:
            self.in_force = published
        if target != self.target:
            self.target, self.anchor, self.carry = target, self.price, 0
        for _ in range(min(now - self.slot, MOST_STEPS)):
            self._activate(self.slot)
            old, reached, step = self.price, self.slot, self.slot + 1
            new, self.carry = self._step(old, target)
            if step >= self.reported and new != self.latest[0]:
                self._record(new, step, reached)
            waiting = self.mark_next and self.mark_next[1] > reached
            compared = self._limited(old, self.mark) if waiting else new
            rate = min(abs(self.mark - compared) * FUNDING // compared, self.funding_cap) * (1 if self.mark > compared else -1)
            for side, sign in ((0, 1), (1, -1)):
                self.k[side] += sign * (new - old) * self.scale[side]
                self.f[side] += -sign * rate * new * self.scale[side] // FUNDING
            self.price, self.slot = new, step
            self._activate(step)
        if self.price != self.latest[0]:
            self._record(self.price, now, self.slot)
        if self.price == self.target:
            self.anchor = self.price
        after = self._all()
        if after[:3] != before[:3]:
            self.version += 1
        return self.slot == now, after != before

    @staticmethod
    def _limited(price, towards):
        most = price * MOST_MOVE_BPS // BPS
        return towards if abs(towards - price) <= most else price + (most if towards > price else -most)

    def held(self, a):
        """The position after the other side's liquidations have thinned it, rounded up."""
        return up(abs(a.units) * self.scale[a.side], a.side_at)

    def _needed(self, units, side):
        """Margin is the whole position at the price in force, plus what the price still has to move against it."""
        lag = max(0, (self.price - self.target) if side == 0 else (self.target - self.price))
        return max(1, up(units * self.price, UNIT)) + up(units * lag, UNIT) if units else 0

    def refresh(self, a):
        if not a.units:
            return self.check(a)
        whole = a.side_at * UNIT
        moved = abs(a.units) * (self.k[a.side] - a.k_seen) // whole
        funding = abs(a.units) * (self.f[a.side] - a.f_seen) // whole      # paid is rounded up, received is rounded down
        a.k_seen = self.k[a.side]
        a.f_seen += up(funding * whole, abs(a.units))                          # the fraction not settled yet stays owed
        a.paid, a.received = a.paid + max(0, -funding), a.received + max(0, funding)
        net = moved + funding
        before = a.gain
        a.gain += net
        if net < 0:
            own, other = a.side, 1 - a.side
            from_gain = min(before, -net)
            covered = min(from_gain, up(from_gain * self.collected[own], before)) if from_gain else 0
            self.collected[own] -= covered
            self.collected[other] += covered + (-net - from_gain)
        if a.gain < 0:                                                     # a loss is taken from the deposit
            if a.capital + a.gain < 0:
                raise BeyondDeposit
            a.capital, a.gain = a.capital + a.gain, 0
        if a.gain != before or net < 0:
            self.version += 1
        self.check(a)

    def _cover(self, a):
        """How much of a gain counts: as much as has been collected from the losers, through a rate rounded down."""
        return a.gain * min(RATE, self.collected[a.side] * RATE // a.gain) // RATE if a.gain else 0

    def check(self, a):
        a.equity, a.needed, a.checked = a.capital + self._cover(a), self._needed(self.held(a), a.side), self.version

    def liquidate(self, a):
        """Closes the smallest amount after which the rest is covered. The other side is thinned by the same amount."""
        units, side = self.held(a), a.side
        low, high = 1, units
        while low < high:
            middle = (low + high) // 2
            if self._needed(units - middle, side) <= a.equity:
                high = middle
            else:
                low = middle + 1
        left = units - low
        raw = left * a.side_at // self.scale[side]                         # the largest position that still counts as ``left``
        a.units = raw if side == 0 else -raw
        self.nominal[side] = raw
        self.scale[side] = left * a.side_at // raw if raw else self.scale[side]
        a.f_seen = self.f[side]                                             # the unpaid fraction of funding is dropped
        other = 1 - side
        self.scale[other] = (self.open_units[other] - low) * WHOLE // self.nominal[other]
        self.open_units = [n - low for n in self.open_units]
        self.check(a)
        return low

    def crank(self, now, report, published, a):
        """One call on one account, which may be the keeper's own empty one. Returns what was done."""
        there, moved = self.advance(now, report, published)
        if not there:
            return "market"
        if a.checked == self.version and a.equity >= a.needed:
            if moved:
                return "market"
            raise Refused
        if a.units and self.reported != now:
            raise Refused
        if a.checked != self.version:
            self.refresh(a)
            return "refresh"
        self.liquidate(a)
        return "liquidate"
