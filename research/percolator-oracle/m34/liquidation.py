"""Ordinary liquidations: a trader with too little money for the position, and enough to pay the loss. All made up, nothing uses a network.

Started by ``run.py``.

One trader takes a position of several times their money, against one to three others. The price goes against them a little at a time. As long as the
money covers a tenth of the position's value, a crank must find nothing to do. Below that, one crank must close exactly as much as brings them back to
a tenth, for the fee in the settings, and the other side must shrink by the same amount, each by their share.

A loss larger than the money (a bankrupt trader) is not covered here.
"""
import random
import struct

import economics
from economics import BPS, LIMIT, ONE, TRADERS, Different, cost, i128, up

LEAST = 1_000                                    # the smallest margin of any position, a thousandth of a test dollar
KEEP, OPEN, MOVE, WHOLE, NOTHING_TO_DO = 1_000, 2_000, 100, 10**15, 22       # margins and the most the price moves in a slot, in parts of 10,000


def settings(fee):
    data = bytearray(economics.settings(0, 0, MOVE, 0))
    for at, value in ((59, KEEP), (67, OPEN), (91, fee)):
        struct.pack_into("<Q", data, at, value)
    data[27:43], data[43:59] = i128(LEAST), i128(2 * LEAST)
    data[99:115] = i128(10**15)                  # no limit that matters here on the fee of one liquidation
    return bytes(data)


def needed(size, price, part=KEEP):
    return max(up(cost(size, price) * part, BPS), LEAST * part // KEEP) if size else 0


def to_close(money, size, price, fee):
    """The smallest amount after which the rest is covered again, with the fee already paid."""
    enough = lambda q: money - min(money, up(cost(q, price) * fee, BPS)) >= needed(size - q, price)
    low, high = 1, size
    while low < high:
        middle = (low + high) // 2
        low, high = (low, middle) if enough(middle) else (middle + 1, high)
    return low


class Fixture(economics.Life):
    def __init__(self, elf, deposits, price, fee):
        super().__init__(elf, deposits, price, "feed", 0, 0, MOVE, 0, {"init_hex": settings(fee).hex()})

    def idle(self):
        """A crank on a covered position. If the program's last look is old it looks again, otherwise it refuses."""
        self.desk.crank("nothing to do", self.feed, side=0, expect=NOTHING_TO_DO if self.current(0) else None)

    def check(self, step):
        pass                                     # the book here is another one, see compare

    def compare(self, step, money, sizes, gains, fees, paid_in):
        rows = [self.stored(side) for side in range(TRADERS)]
        longs, shorts = self.field("asset.oi_eff_long_q"), self.field("asset.oi_eff_short_q")
        facts = {"money": ([r["capital"] for r in rows], money), "gains": ([r["gain"] for r in rows], gains), "positions": ([r["position"] for r in rows], sizes),
                 "both sides": (longs, shorts), "open": (longs, abs(sizes[0])), "fees": (self.field("market.insurance"), fees), "vault": (self.field("market.vault"), paid_in)}
        for what, (one, other) in facts.items():
            if one != other:
                raise Different(step, what, one, other)
        if sum(money) + sum(gains) + fees > paid_in:
            raise Different(step, "more is owed than the vault holds")
        self.count["checks"] += 1
        return paid_in - sum(money) - sum(gains) - fees


def live(elf, seed):
    pick = random.Random(seed)
    fee, others, side = pick.choice((0, 10, 50, 100)), pick.randrange(1, TRADERS), pick.choice((1, -1))
    money = [pick.randrange(50 * ONE, 5_000 * ONE)] + [10**6 * ONE] * (TRADERS - 1)
    life = Fixture(elf, money, pick.randrange(20 * 10**8, 300 * 10**8), fee)
    count, paid_in, gains, fees, sizes, price, shut = life.count, sum(money), [0] * TRADERS, 0, [0] * TRADERS, life.price, 0
    most = money[0] * BPS // OPEN * ONE // price
    while needed(most + 1, price, OPEN) <= money[0]:
        most += 1
    while needed(most, price, OPEN) > money[0]:
        most -= 1
    life.trade_free = lambda who, amount, expect=None: life.trade(*((0, who) if side > 0 else (who, 0)), amount, expect)
    life.trade_free(1, most + 1, LIMIT)
    count["one more than the money allows, refused"] += 1
    size = most if pick.random() < 0.3 else pick.randrange(most * 6 // 10, most + 1)
    parts = sorted(pick.randrange(1, size) for _ in range(others - 1))
    for who, part in enumerate((b - a for a, b in zip([0, *parts], [*parts, size])), 1):
        if part:
            life.trade_free(who, part)
            sizes[0], sizes[who] = sizes[0] + side * part, -side * part
    whole, left = size, 0                        # what the other side has on paper, against what is really open
    life.compare("open", money, sizes, gains, fees, paid_in)
    for _ in range(40):
        before, share = life.price, abs(sizes[0]) * WHOLE // whole
        life.wait(4, 2, life.source * (10_000 - side * pick.randrange(20, 300)) // 10_000)
        price, change = life.price, life.price - before
        money[0] -= up(abs(sizes[0]) * abs(change), ONE)
        for who in pick.sample(range(TRADERS), TRADERS):
            if sizes[who]:
                life.crank("settle", who)
                if who:
                    gains[who] += abs(sizes[who]) * abs(change) * share // (WHOLE * ONE)
        left = life.compare("settled", money, sizes, gains, fees, paid_in)
        if money[0] >= needed(sizes[0], price):
            life.idle()
            life.compare("nothing to do", money, sizes, gains, fees, paid_in)
            count["covered, and nothing done"] += 1
            continue
        closed = to_close(money[0], abs(sizes[0]), price, fee)
        if not life.current(0):
            life.crank("look", 0)
            count["looks renewed"] += 1
            life.compare("only looked", money, sizes, gains, fees, paid_in)
        life.crank("liquidation", 0)
        taken = up(cost(closed, price) * fee, BPS)
        money[0], fees, sizes[0], shut = money[0] - taken, fees + taken, sizes[0] - side * closed, shut + closed
        left = life.compare("liquidation", money, sizes, gains, fees, paid_in)
        count["liquidations"] += 1
        life.idle()
        life.compare("nothing to do", money, sizes, gains, fees, paid_in)
        if count["liquidations"] == 3:
            break
    return economics.summary(life, left, {"liquidation fees": fees, "closed by liquidation": shut, "slots": life.slot - 1})
