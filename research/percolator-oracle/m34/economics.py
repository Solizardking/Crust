"""Longer lives of a market with trade fees, account fees and funding, in the exact M27 program. All made up.

Started by ``run.py``.

It starts from the book of M32 and adds what M32 left out. Two kinds of market, because funding works differently in them:

    feed    the price follows a price report, as in our test market. There is funding only for the slots between a report and the crank before it.
    mark    the price walks toward a mark that the market's authority sets, a little in each slot, and there is funding until it has arrived.

The book works out the price of the mark market, the funding and all fees on its own, and never reads them from the program. Nothing uses a
network, and the tokens are test tokens.
"""
from collections import Counter
import hashlib
from pathlib import Path
import random
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "m32"))
import lives                                                                                                        # noqa: E402
from lives import (Different, FIELDS, Instruction, Keypair, LEG, LIMIT, LOCKED, ONE, SCALE, TOKEN, TRADERS, cost, i128, m24, m27, positions,     # noqa: E402
                   readonly, signer, u16, u64, writable)

BPS, FUNDING = 10_000, 10**9                     # parts of a fee, and of a funding rate
LIFETIME = 216_000                               # slots: how long what losers paid stays reserved for the winners. Our test market has 100
NOT_THERE = 11                                   # the refusal when the vault itself does not hold that much
STEP = 4                                         # slots that one crank moves the market, at most
AT = {"fee": 83, "move": 131, "funding": 147, "lifetime": 179, "account_fee": 187}        # in the instruction that makes a market


def up(number, part):
    return -(-number // part)


def settings(fee, account_fee, move, funding):
    data = bytearray.fromhex(m27.ABI["init_hex"])
    for name, value in (("fee", fee), ("move", move), ("funding", funding), ("lifetime", LIFETIME)):
        struct.pack_into("<Q", data, AT[name], value)
    data[AT["account_fee"]:AT["account_fee"] + 16] = i128(account_fee)
    return bytes(data)


class Book(lives.Book):
    """M32's book with fees and funding.

    ``index[side]`` is what one unit on that side has received in funding since the start, in parts of 10^-24 test dollars. ``moved`` counts how often the
    price or the index changed, so an account with another count than the market is late.
    """
    UNIT = 10**15

    def __init__(self, deposits, slot, fee, account_fee):
        super().__init__(deposits)
        self.fee, self.account_fee, self.fees, self.slot = fee, account_fee, {"trade": 0, "account": 0}, slot
        self.index, self.moved, self.funding = {1: 0, -1: 0}, 0, {"paid": 0, "received": 0}
        for row in self.rows:
            row |= {"index": 0, "moved": 0, "since": slot}

    def segment(self, slots, rate, price):
        """``slots`` pass at one price and one funding rate. Longs pay shorts if the rate is positive. Nothing is rounded here."""
        step = rate * slots * price * (self.UNIT // FUNDING)
        self.index[1] -= step
        self.index[-1] += step

    def settle(self, who, price):
        row = self.rows[who]
        size, mine = abs(row["position"]), 1 if row["position"] > 0 else -1
        whole = self.UNIT * ONE
        funding = size * (self.index[mine] - row["index"]) // whole if size else 0
        # What is left over is less than one millionth of a test dollar. It waits for the next time.
        row["index"] = row["index"] + up(funding * whole, size) if size else 0
        row["moved"] = self.moved
        self.funding["received" if funding > 0 else "paid"] += abs(funding)
        change = row["position"] * (price - row["price"]) // ONE + funding
        row["price"] = price
        self.book_change(row, mine, change)

    def book_change(self, row, mine, change):
        if change >= 0:
            row["gains"][-mine] += change
            return
        loss, covered = -change, self.paid[mine] >= self.owed(mine)
        used = min(loss, row["gains"][-mine])
        row["gains"][-mine] -= used
        self.paid[-mine] -= used
        loss -= used
        self.paid[mine] += used
        if covered:
            used = min(loss, row["gains"][mine])
            row["gains"][mine] -= used
            loss -= used
        if loss > row["capital"]:
            raise Different("a loss larger than the money is not covered here")
        row["capital"] -= loss
        self.paid[mine] += loss

    def charge(self, who, what, amount):
        taken = min(amount, self.rows[who]["capital"])
        self.rows[who]["capital"] -= taken
        self.fees[what] += taken

    def rent(self, who, price):
        """The account's own fee for every slot since the last time. First the account is settled."""
        row = self.rows[who]
        if self.account_fee and self.slot > row["since"]:
            self.settle(who, price)
            self.charge(who, "account", self.account_fee * (self.slot - row["since"]))
            row["since"] = self.slot

    def trade_fee(self, size, price):
        return up(cost(size, price) * self.fee, BPS)

    def trade(self, buyer, seller, size, price):
        for who in (buyer, seller):
            self.rent(who, price)
        for who, change in ((buyer, size), (seller, -size)):
            self.settle(who, price)
            row = self.rows[who]
            row["position"] += change
            side = 1 if row["position"] > 0 else -1
            row["index"] = self.index[side] if row["position"] else 0
            self.charge(who, "trade", self.trade_fee(size, price))

    def late(self, price):
        return [who for who, row in enumerate(self.rows) if row["position"] and row["moved"] != self.moved]


class Life(lives.Life):
    def __init__(self, elf, deposits, price, kind, fee, account_fee, move, funding, abi=None):
        ABI, self.kind, self.move, self.most_funding = m27.ABI, kind, move, funding
        m27.ABI = ABI | {"init_hex": settings(fee, account_fee, move, funding).hex()} | (abi or {})
        try:
            super().__init__(elf, deposits, price)
        finally:
            m27.ABI = ABI
        self.book = Book(deposits, self.slot, fee, account_fee)
        self.pushes = 1
        if kind == "mark":
            self.mark = self.price = self.source // 100
            self.left, self.anchor = 0, self.price
            self.authority(62, self.price)
        else:
            self.price = self.desk.price()

    def authority(self, tag, mark):
        self.pushes += 1
        self.desk.call("mark", bytes([tag]) + u16(0) + u64(1) + u64(self.slot) + u64(mark) + u64(self.pushes) + u64(lives.EPOCH),
                       [signer(self.link.payer.pubkey()), writable(self.market)])

    def check(self, step):
        """M32's comparison, with the fees in the insurance and the funding in both indexes."""
        rows = [self.stored(side) for side in range(TRADERS)]
        for side, (mine, row) in enumerate(zip(self.book.rows, rows)):
            if {"capital": mine["capital"], "gain": sum(mine["gains"].values()), "position": mine["position"]} != row:
                raise Different(step, side, mine, row)
        book, vault = self.book, self.field("market.vault")
        held = struct.unpack_from("<Q", self.link.data(self.desk.vault), 64)[0]
        longs, shorts = (sum(max(0, sign * r["position"]) for r in rows) for sign in (1, -1))
        fees, gains = sum(book.fees.values()), sum(r["gain"] for r in rows)
        facts = {"tokens in the vault": (held, book.paid_in - book.paid_out), "vault": (vault, held), "money": (self.field("market.c_tot"), sum(r["capital"] for r in rows)),
                 "longs": (self.field("asset.oi_eff_long_q"), longs), "shorts": (self.field("asset.oi_eff_short_q"), shorts), "both sides": (longs, shorts),
                 "fees": (self.field("market.insurance"), fees), "fees by side": (self.field("market.insurance_domain_budget_remaining_total"), fees),
                 "gains": (self.field("market.pnl_pos_tot"), gains), "gains owed": (self.field("market.source_claim_bound_total_num"), gains * SCALE),
                 "paid by losers": (self.field("market.source_fresh_backing_total_num"), sum(book.paid.values()) * SCALE),
                 "funding of longs": (self.field("asset.f_long_num", True), book.index[1]), "funding of shorts": (self.field("asset.f_short_num", True), book.index[-1]),
                 "price": (self.desk.price(), self.price), "slot": (self.desk.priced_at(), self.slot)}
        for what, (one, other) in facts.items():
            if one != other:
                raise Different(step, what, one, other)
        owed = fees
        for row in book.rows:
            side = 1 if row["position"] > 0 else -1
            waiting = row["position"] * (self.price - row["price"]) // ONE + abs(row["position"]) * (book.index[side] - row["index"]) // (Book.UNIT * ONE)
            owed += row["capital"] + sum(row["gains"].values()) + waiting
        if vault < owed:
            raise Different(step, "the vault holds less than is owed", vault, owed)
        self.dust = vault - owed
        self.count["checks"] += 1

    def trade(self, buyer, seller, size, expect=None):
        (a, book_a, _), (b, book_b, _) = self.desk.traders[buyer], self.desk.traders[seller]
        self.desk.call("trade", b"\6" + self.desk.book(buyer) + self.desk.book(seller) + u16(0) + u64(1) + i128(size) + u64(self.price) + u64(self.book.fee) + u16(0),
                       [signer(a.pubkey()), signer(b.pubkey()), writable(self.market), writable(book_a.pubkey()), writable(book_b.pubkey())], a, b, expect=expect)
        if expect is None:
            self.book.trade(buyer, seller, size, self.price)

    def touch(self, side):
        self.crank("settle", side)
        self.book.rent(side, self.price)
        self.book.settle(side, self.price)

    def crank(self, name, side):
        if self.kind == "feed":
            return self.desk.crank(name, self.feed, side=side)
        self.desk.call(name, b"\5" + u64(2) + b"\1" + u16(0) + b"\0", [signer(self.link.payer.pubkey()), writable(self.market), writable(self.desk.traders[side][1].pubkey())])

    def walking(self):
        """Is the price still on its way to the mark? Then nobody can make a position bigger."""
        return self.kind == "mark" and self.price != self.mark

    def exposed(self):
        return any(row["position"] for row in self.book.rows)

    def rate(self, mark):
        """How far the mark is from the price, in parts of the price, but never more than the market allows."""
        return min(abs(mark - self.price) * FUNDING // self.price, self.most_funding) * (1 if mark > self.price else -1)

    def walk(self, slots):
        """The rule of the mark market: in each slot the price moves toward the mark, and the rate is how far it still is from there."""
        before = self.price, dict(self.book.index)
        for _ in range(slots):
            if not self.exposed():
                self.price, self.left, rate = self.mark, 0, 0
            else:
                if self.price == self.mark:
                    self.left = 0
                else:
                    room, left = divmod(self.anchor * self.move + self.left, BPS)
                    if room >= abs(self.mark - self.price):
                        self.price, self.left = self.mark, 0
                    else:
                        self.price, self.left = self.price + (room if self.mark > self.price else -room), left
                rate = self.rate(self.mark)
                self.book.segment(1, rate, self.price)
        self.book.moved += (self.price, self.book.index) != before

    def wait(self, slots, seconds, price=None):
        if self.kind == "feed":
            before, busy = self.price, self.exposed()
            super().wait(slots, seconds, price)
            self.price = self.source // 100
            self.book.moved += self.price != before
            if busy:
                # The new price counts from the start of the last crank's slots, but the mark only from the slot of the report. In between there is funding.
                self.book.segment((slots - 1) % STEP, self.rate(before), self.price)
        else:
            self.slot, self.time = self.slot + slots, self.time + seconds
            self.link.clock(self.slot, self.time)
            for _ in range(up(slots, STEP)):
                self.crank("crank", TRADERS)
                self.count["cranks"] += 1
            self.walk(slots)
            if price and price != self.mark:
                self.authority(63, price)
                self.mark, self.anchor, self.left = price, self.price, 0
        self.book.slot = self.slot

    def take_gain(self, side):
        if not self.current(side):
            self.owner_call("take the gain", side, b"\x1c" + self.desk.book(side) + i128(2**100), expect=lives.OLD_LOOK)
            self.count["looks renewed"] += 1
            self.crank("look", side)
        self.owner_call("take the gain", side, b"\x1c" + self.desk.book(side) + i128(2**100))
        self.book.take_gain(side)

    def withdraw(self, side, amount, expect=None):
        """Who asks for exactly everything gets what is left after the fee that is due at that moment. Any other amount is paid as asked, or refused."""
        self.desk.withdraw("withdraw", side, amount, expect)
        if expect is None:
            everything = amount == self.book.rows[side]["capital"]
            self.book.rent(side, self.price)
            self.book.pay_out(side, self.book.rows[side]["capital"] if everything else amount)

    def end(self):
        """Everybody is flat. They take their money and close their accounts. The authority takes the fees, and the market is closed."""
        for side in range(TRADERS):
            row = self.book.rows[side]
            everything, due = row["capital"], min(row["capital"], self.book.account_fee * (self.slot - row["since"]))
            if due != 1:
                self.withdraw(side, everything - due + 1, LOCKED)
            self.withdraw(side, everything)
            self.count["all money, less a fee that was due"] += due > 0
            self.check("all money")
        for side in range(TRADERS + 1):
            self.close_account(side)
        fees, me = sum(self.book.fees.values()), self.link.payer.pubkey()
        if self.field("market.vault") != self.dust + fees or self.field("market.c_tot") or self.field("market.materialized_portfolio_count"):
            raise Different("something is left", self.field("market.vault"), self.dust, fees)
        admin, vault, epoch = [signer(me), writable(self.market)], self.desk.vault, u64(lives.EPOCH)
        self.desk.call("resolve the market", b"\x13" + self.link.data(self.market)[997:1005] + epoch, admin)
        purse = Keypair.from_seed(hashlib.sha256(b"crust m34 local test only").digest())
        self.link.step("purse of the authority", [positions.create_account(positions.CreateAccountParams(from_pubkey=me, to_pubkey=purse.pubkey(), lamports=self.link.rent(165), space=165, owner=TOKEN)),
                                                  Instruction(TOKEN, b"\x12" + bytes(me), [writable(purse.pubkey()), readonly(self.desk.mint)])], purse)
        held = lambda key: struct.unpack_from("<Q", self.link.data(key), 64)[0]
        out = [*admin, writable(purse.pubkey()), writable(vault), readonly(self.desk.authority), readonly(TOKEN)]
        if fees:
            self.desk.call("one more than the fees", b"\x39" + u16(0) + u64(1) + epoch + i128(fees + 1), out, expect=LOCKED if self.dust else NOT_THERE)
            self.desk.call("the fees", b"\x39" + u16(0) + u64(1) + epoch + i128(fees), out)
        if held(purse.pubkey()) != fees:
            raise Different("the fees", held(purse.pubkey()), fees)
        self.slot, self.time = self.slot + LIFETIME, self.time + LIFETIME
        self.link.clock(self.slot, self.time)
        # Taking the fees used up the authority's ticket, so the next order needs the next one.
        epoch = u64(lives.EPOCH + bool(fees))
        for _ in range(8):
            if not self.link.vm.get_account(vault):
                break
            self.desk.call("close the market", b"\x0d" + epoch, [*admin, writable(vault), readonly(self.desk.authority), writable(purse.pubkey()), readonly(TOKEN), writable(self.desk.mint)])
        else:
            raise Different("the market did not close")
        supply, traders = struct.unpack_from("<Q", self.link.data(self.desk.mint), 36)[0], sum(self.desk.held(side) for side in range(TRADERS))
        if traders + fees + self.dust != self.book.paid_in or supply != traders + fees or held(purse.pubkey()) != fees:
            raise Different("the tokens do not add up", supply, traders, fees, self.dust)
        self.count["markets closed"] += 1
        return self.dust


def summary(life, left, sums):
    """What one life leaves for the receipt: every kind of step with its answers, the sums, and one hash over the states of all accounts after each step."""
    answers = Counter((row["name"], "done" if row["error"] is None else f"refused, {row['error']}") for row in life.link.rows)
    return {"left": left, "counts": life.count, "sums": Counter(sums), "answers": answers, "steps": len(life.link.rows), "units": max(row["units"] for row in life.link.rows),
            "states": hashlib.sha256("".join(row["accounts_sha256"] for row in life.link.rows).encode()).hexdigest()}


def live(elf, seed, kind):
    """One random life of a market and its four traders."""
    pick = random.Random(seed)
    deposits = [pick.choice((pick.randrange(ONE, 100 * ONE), pick.randrange(100 * ONE, 10_000 * ONE))) for _ in range(TRADERS)]
    fee, account_fee = pick.choice((0, 1, 5, 30, 100)), pick.choice((0, 0, 1, 50))
    move, funding = 1000 if kind == "feed" else pick.choice((1, 5, 20)), pick.choice((100, 3_000, 10_000))
    life = Life(elf, deposits, pick.randrange(20 * 10**8, 300 * 10**8), kind, fee, account_fee, move, funding)
    life.check("start")
    book, rows, count, born = life.book, life.book.rows, life.count, life.slot

    def fits(side, change):
        """Does the money pay the fees and then still hold the whole value of the position?"""
        row = rows[side]
        due = book.account_fee * (life.slot - row["since"]) + book.trade_fee(change, life.price)
        return row["capital"] - due >= cost(row["position"] + change, life.price)

    def most(buyer, seller):
        low, high = 0, 10**13
        while low < high:
            middle = (low + high + 1) // 2
            low, high = (middle, high) if fits(buyer, middle) and fits(seller, -middle) else (low, middle - 1)
        return low

    def settle_all(step):
        late = book.late(life.price)
        pick.shuffle(late)
        for side in late:
            life.touch(side)
            life.check(step)
            count["settled"] += 1

    for _ in range(pick.choice((1, 2, 3, 6))):
        count["rounds"] += 1
        for _ in range(pick.randrange(8, 25)):
            action, late = pick.random(), book.late(life.price)
            if late and action < 0.25:
                a, b = pick.sample(range(TRADERS), 2)
                if set(late) - {a, b}:
                    smaller = rows[a]["position"] < 0 < rows[b]["position"]
                    life.trade(a, b, 1, None if smaller else LOCKED)
                    count["trades while others are late, both smaller" if smaller else "trades refused, others are late"] += 1
                    if smaller:
                        life.check("smaller")
            settle_all("settle")
            buyer, seller = pick.sample(range(TRADERS), 2)
            if action < 0.65:
                room = most(buyer, seller)
                if room and action >= 0.55 and not life.walking() and not any(any(rows[s]["gains"].values()) for s in (buyer, seller)):
                    short = [s for s, sign in ((buyer, 1), (seller, -1)) if not fits(s, sign * (room + 1))]
                    if any(abs(rows[s]["position"] + (room + 1) * (1 if s == buyer else -1)) > abs(rows[s]["position"]) for s in short):
                        life.trade(buyer, seller, room + 1, LIMIT)
                        life.trade(buyer, seller, room)
                        life.check("limit")
                        count["at the limit, and one more refused"] += 1
                elif room:
                    amount = pick.randrange(1, room + 1)
                    if life.walking():
                        bigger = abs(rows[buyer]["position"] + amount) > abs(rows[buyer]["position"]) or abs(rows[seller]["position"] - amount) > abs(rows[seller]["position"])
                        if bigger:
                            life.trade(buyer, seller, amount, LOCKED)
                            count["bigger positions refused, the price still walks"] += 1
                            if pick.random() < 0.6:
                                life.wait(pick.randrange(8, 60), 1)
                                life.check("new price")
                            continue
                    before = [rows[s]["position"] for s in (buyer, seller)]
                    life.trade(buyer, seller, amount)
                    life.check("trade")
                    count["trades"] += 1
                    count["sides turned"] += sum(b * rows[s]["position"] < 0 for b, s in zip(before, (buyer, seller)))
            elif action < 0.8:
                row = rows[buyer]
                if row["position"]:
                    life.withdraw(buyer, 1, positions.FLAT_ONLY)
                    count["withdrawals refused, still in a position"] += 1
                else:
                    if any(row["gains"].values()):
                        life.take_gain(buyer)
                        count["gains taken"] += 1
                    if row["capital"] > ONE:
                        life.withdraw(buyer, pick.randrange(1, row["capital"] // 2))
                        count["withdrawals"] += 1
                    life.check("money out")
            if pick.random() < 0.8:
                slots = pick.choice((1, 2, 3, 7, 11, 40) if kind == "feed" else (1, 2, 3, 4, 5, 9, 24))
                if kind == "feed":
                    life.wait(slots, pick.randrange(1, 25), life.source * pick.randrange(960, 1042) // 1000)
                else:
                    life.wait(slots, slots, life.mark * pick.randrange(970, 1031) // 1000 if pick.random() < 0.5 else None)
                count["price changes" if kind == "feed" else "walks toward the mark"] += 1
                life.check("new price")
        settle_all("before the end")
        while any(r["position"] for r in rows):
            long, short = max(range(TRADERS), key=lambda s: rows[s]["position"]), min(range(TRADERS), key=lambda s: rows[s]["position"])
            life.trade(short, long, min(rows[long]["position"], -rows[short]["position"]))
            life.check("close")
            count["trades"] += 1
        for side in range(TRADERS):
            if any(rows[side]["gains"].values()):
                life.take_gain(side)
                life.check("gain")
                count["gains taken"] += 1
    count["longer than 100 slots"] += life.slot - born > 100
    slots = life.slot - born
    left = life.end()
    sums = {"trade fees": book.fees["trade"], "account fees": book.fees["account"], "funding paid": book.funding["paid"], "funding received": book.funding["received"], "slots": slots}
    return summary(life, left, sums)
