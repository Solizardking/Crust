"""Two instruments in one market, with one purse for both. All made up, nothing uses a network.

Started by ``run.py``.

Both prices walk toward a mark that the market's authority sets. The book here knows what each trader is worth (money and gains together) and each
position in each instrument. How the program divides a trader's worth into money and gains while both instruments are open is not checked. Worth,
positions, prices, fees, funding and the sums are compared after each step.
"""
import random
import struct

import economics
from economics import BPS, FIELDS, LOCKED, ONE, TRADERS, Different, cost, i128, signer, u16, u64, up, writable
from lives import LEG

A, B = BOTH = 0, 1
WIDTH, LEG_BYTES, LEGS, UNIT = 1909, 152, 16, 10**15                         # bytes of one instrument and of one position, positions in an account


class Two(economics.Life):
    def __init__(self, elf, deposits, prices, fee, move, funding):
        init = bytearray(economics.settings(fee, 0, move, funding))
        init[1:3] = u16(2)
        super().__init__(elf, deposits, prices[A] * 100, "mark", fee, 0, move, funding, {"init_hex": init.hex(), "market_bytes": economics.m27.ABI["market_bytes"] + WIDTH})
        self.names = {a: int.from_bytes(self.raw(a, "asset.market_id"), "little") for a in BOTH}
        self.prices, self.marks, self.anchors, self.lefts = list(prices), list(prices), list(prices), [0, 0]
        self.push = [self.pushes, 0]
        self.set_mark(B, prices[B], 62)
        self.index = [{1: 0, -1: 0}, {1: 0, -1: 0}]
        self.rows = [{"worth": d, "sizes": [0, 0], "prices": [0, 0], "index": [0, 0]} for d in deposits]
        self.fee, self.fees, self.paid_in, self.changed = fee, 0, sum(deposits), [0, 0]
        self.seen = [[0, 0] for _ in range(TRADERS)]

    def raw(self, a, name):
        at, size = FIELDS[name]
        return self.link.data(self.market)[at + a * WIDTH:at + a * WIDTH + size]

    def set_mark(self, a, mark, tag=63):
        self.push[a] += 1
        self.desk.call("mark", bytes([tag]) + u16(a) + u64(self.names[a]) + u64(self.slot) + u64(mark) + u64(self.push[a]) + u64(0),
                       [signer(self.link.payer.pubkey()), writable(self.market)])

    def crank(self, name, side):
        self.desk.call(name, b"\5" + u64(2) + b"\2" + u16(A) + b"\0" + u16(B) + b"\0", [signer(self.link.payer.pubkey()), writable(self.market), writable(self.desk.traders[side][1].pubkey())])

    def settle(self, who):
        row = self.rows[who]
        for a in BOTH:
            size, side = row["sizes"][a], 1 if row["sizes"][a] > 0 else -1
            if size:
                funding = abs(size) * (self.index[a][side] - row["index"][a]) // (UNIT * ONE)
                row["worth"] += size * (self.prices[a] - row["prices"][a]) // ONE + funding
                row["index"][a] += up(funding * UNIT * ONE, abs(size))
            row["prices"][a] = self.prices[a]
        self.seen[who] = list(self.changed)

    def late(self):
        return [who for who in range(TRADERS) if any(self.rows[who]["sizes"][a] and self.seen[who][a] != self.changed[a] for a in BOTH)]

    def compare(self, step):
        money = gains = 0
        open_now = [[0, 0], [0, 0]]
        for who, row in enumerate(self.rows):
            data = self.link.data(self.desk.traders[who][1].pubkey())
            sizes = [0, 0]
            for at in range(LEG, LEG + LEGS * LEG_BYTES, LEG_BYTES):
                if data[at]:
                    sizes[struct.unpack_from("<I", data, at + 1)[0]] = int.from_bytes(data[at + 14:at + 30], "little", signed=True)
            stored = self.stored(who)
            money, gains = money + stored["capital"], gains + stored["gain"]
            if (stored["capital"] + stored["gain"], sizes) != (row["worth"], row["sizes"]):
                raise Different(step, who, stored, sizes, row)
            for a in BOTH:
                open_now[a][0] += max(0, sizes[a])
                open_now[a][1] += max(0, -sizes[a])
        number = lambda a, name, signed=False: int.from_bytes(self.raw(a, name), "little", signed=signed)
        facts = {"money": (self.field("market.c_tot"), money), "gains": (self.field("market.pnl_pos_tot"), gains), "fees": (self.field("market.insurance"), self.fees),
                 "vault": (self.field("market.vault"), self.paid_in)}
        for a in BOTH:
            facts |= {f"open {a}": ([number(a, "asset.oi_eff_long_q"), number(a, "asset.oi_eff_short_q")], open_now[a]), f"both sides {a}": (open_now[a][0], open_now[a][1]),
                      f"price {a}": (number(a, "asset.effective_price"), self.prices[a]), f"slot {a}": (number(a, "asset.slot_last"), self.slot),
                      f"funding {a}": ([number(a, "asset.f_long_num", True), number(a, "asset.f_short_num", True)], [self.index[a][1], self.index[a][-1]])}
        for what, (one, other) in facts.items():
            if one != other:
                raise Different(step, what, one, other)
        if self.paid_in < money + gains + self.fees and not self.late():
            raise Different(step, "more is owed than the vault holds")
        self.count["checks"] += 1
        return self.paid_in - money - gains - self.fees

    def deal(self, a, buyer, seller, size, expect=None):
        (one, book_one, _), (two, book_two, _) = self.desk.traders[buyer], self.desk.traders[seller]
        self.desk.call("trade", b"\6" + self.desk.book(buyer) + self.desk.book(seller) + u16(a) + u64(self.names[a]) + i128(size) + u64(self.prices[a]) + u64(self.fee) + u16(0),
                       [signer(one.pubkey()), signer(two.pubkey()), writable(self.market), writable(book_one.pubkey()), writable(book_two.pubkey())], one, two, expect=expect)
        if expect is None:
            taken = up(cost(size, self.prices[a]) * self.fee, BPS)
            for who, change in ((buyer, size), (seller, -size)):
                self.settle(who)
                row = self.rows[who]
                row["sizes"][a] += change
                row["index"][a] = self.index[a][1 if row["sizes"][a] > 0 else -1]
                row["worth"] -= taken
                self.fees += taken

    def pass_time(self, slots, marks):
        """The rule of ``economics.Life.walk``, for each instrument on its own."""
        self.slot, self.time = self.slot + slots, self.time + slots
        self.link.clock(self.slot, self.time)
        for _ in range(up(slots, economics.STEP)):
            self.crank("crank", TRADERS)
            self.count["cranks"] += 1
        for a in BOTH:
            self.price, self.mark, self.anchor, self.left = self.prices[a], self.marks[a], self.anchors[a], self.lefts[a]
            self.book.index, self.busy = self.index[a], any(row["sizes"][a] for row in self.rows)
            before = self.price, dict(self.index[a])
            self.walk(slots)
            self.changed[a] += before != (self.price, self.index[a])
            self.prices[a], self.lefts[a] = self.price, self.left
        for a, mark in enumerate(marks):
            if mark and mark != self.marks[a]:
                self.set_mark(a, mark)
                self.marks[a], self.anchors[a], self.lefts[a] = mark, self.prices[a], 0

    def exposed(self):
        return self.busy


def live(elf, seed):
    pick = random.Random(seed)
    prices = [pick.randrange(20 * ONE, 300 * ONE), pick.randrange(ONE // 100, 2_000 * ONE)]
    life = Two(elf, [pick.randrange(1_000 * ONE, 10_000 * ONE) for _ in range(TRADERS)], prices, pick.choice((0, 5, 30)), pick.choice((1, 5, 20)), pick.choice((100, 3_000, 10_000)))
    count, rows = life.count, life.rows
    life.compare("start")
    for _ in range(pick.randrange(12, 40)):
        for who in pick.sample(life.late(), len(life.late())):
            life.crank("settle", who)
            life.settle(who)
            life.compare("settle")
            count["settled"] += 1
        a, (buyer, seller) = pick.choice(BOTH), pick.sample(range(TRADERS), 2)
        size = pick.randrange(1, max(2, min(rows[s]["worth"] for s in (buyer, seller)) * ONE // (20 * life.prices[a])))
        if life.prices[a] != life.marks[a] and any(abs(rows[s]["sizes"][a] + d) > abs(rows[s]["sizes"][a]) for s, d in ((buyer, size), (seller, -size))):
            life.deal(a, buyer, seller, size, LOCKED)
            count["bigger positions refused, the price still walks"] += 1
        else:
            life.deal(a, buyer, seller, size)
            count["trades"] += 1
            count["a trader in both instruments"] += any(all(rows[s]["sizes"]) for s in (buyer, seller))
        life.compare("trade")
        if pick.random() < 0.7:
            life.pass_time(pick.choice((1, 2, 3, 4, 9, 30, 60)), [m * pick.randrange(970, 1031) // 1000 if pick.random() < 0.3 else None for m in life.marks])
            count["walks toward the marks"] += 1
            life.compare("time")
    for who in life.late():
        life.crank("settle", who)
        life.settle(who)
    for a in BOTH:
        while any(row["sizes"][a] for row in rows):
            long, short = max(range(TRADERS), key=lambda s: rows[s]["sizes"][a]), min(range(TRADERS), key=lambda s: rows[s]["sizes"][a])
            life.deal(a, short, long, min(rows[long]["sizes"][a], -rows[short]["sizes"][a]))
            life.compare("close")
            count["trades"] += 1
    return economics.summary(life, life.compare("end"), {"trade fees": life.fees, "slots": life.slot - 1})
