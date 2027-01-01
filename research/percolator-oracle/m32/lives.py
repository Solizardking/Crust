"""Ordinary lives of a market, in the exact M27 program: accounts open, trade, gain, lose, take their money and close. All made up.

    PYTHONPATH=../../.. python lives.py PATH/TO/patched-v3.so PATH/TO/patched-v0.so [--lives 240] [--seed 32] > NEW.json

Each life has four traders in LiteSVM, a market that runs inside one process. ``Book`` is a separate account of the money, written here from
one idea: whenever the program settles an account, the account gains its position times the change of the price since the last time, rounded
down, and the losers pay the winners. After every step the program's own numbers must be the same. Nothing uses a network, and the tokens are test tokens.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import struct

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("m27_compare", HERE.parent / "m27" / "compare.py")
m27 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m27)
positions, m24 = m27.positions, m27.m24
from positions import IDENTITY, LOCKED, SEQUENCE, TOKEN, i128, readonly, signer, u16, u64, writable                         # noqa: E402
from solders.instruction import Instruction                                                                         # noqa: E402
from solders.keypair import Keypair                                                                                 # noqa: E402

SCHEMA = "crust/percolator-oracle-m32-lives/v1"
TRADERS, ONE = 4, 1_000_000                      # one whole unit of SOL, and one test dollar
FIELDS = {name: (at, size) for at, size, name in m24.model.LAYOUT["fields"]}
CAPITAL, PNL, LEG = 148, 164, 356                # in a portfolio account; a leg is: active, u32, u64, side, position as i128


LIMIT = 14                                       # the program's answer when a position would be larger than the money allows
EPOCH = 0                                        # the market's authority never changed
SCALE = 10**12                                   # the program keeps these two sums with twelve more digits
OLD_LOOK = 19                                    # the program's answer when its last look at the account is out of date
WINDOW = 100                                     # slots; a market setting. Every life here ends before this, longer ones are not covered


class Different(Exception):
    pass


def cost(size, price):
    """The money that a position needs: its value, rounded up."""
    return -(-abs(size) * price // ONE)


class Book:
    """What each trader has: money, a position, the price at which it was last settled, and gains that are not money yet.

    Longs (+1) and shorts (-1) pay each other. ``paid[side]`` is what the losers of a side have paid in and no winner has taken yet, and a gain
    is kept under the side that owes it.
    """

    def __init__(self, deposits):
        self.paid_in, self.paid_out, self.paid = sum(deposits), 0, {1: 0, -1: 0}
        self.rows = [{"capital": d, "gains": {1: 0, -1: 0}, "position": 0, "price": 0} for d in deposits]

    def owed(self, side):
        return sum(row["gains"][side] for row in self.rows)

    def settle(self, who, price):
        row = self.rows[who]
        change = row["position"] * (price - row["price"]) // ONE                      # // rounds down, for a loss too
        row["price"] = price
        mine = 1 if row["position"] > 0 else -1
        if change >= 0:
            row["gains"][-mine] += change
            return
        loss, covered = -change, self.paid[mine] >= self.owed(mine)
        used = min(loss, row["gains"][-mine])                                         # first against what the other side owes this trader,
        row["gains"][-mine] -= used
        self.paid[-mine] -= used
        loss -= used
        self.paid[mine] += used
        if covered:                                                                   # then against what the own side owes, if all of that is there,
            used = min(loss, row["gains"][mine])
            row["gains"][mine] -= used
            loss -= used
        if loss > row["capital"]:
            raise Different("a loss larger than the money is not covered here")
        row["capital"] -= loss                                                        # and the rest is taken from the money at once
        self.paid[mine] += loss

    def trade(self, buyer, seller, size, price):
        for who, change in ((buyer, size), (seller, -size)):
            self.settle(who, price)
            self.rows[who]["position"] += change

    def take_gain(self, who):
        row = self.rows[who]
        for side in (1, -1):
            if self.paid[side] < self.owed(side):
                raise Different("a gain that is not paid for is not covered here")
            row["capital"] += row["gains"][side]
            self.paid[side] -= row["gains"][side]
            row["gains"][side] = 0

    def pay_out(self, who, amount):
        self.rows[who]["capital"] -= amount
        self.paid_out += amount

    def late(self, price):
        """Who has a position that was last settled at another price."""
        return [who for who, row in enumerate(self.rows) if row["position"] and row["price"] != price]


class Life:
    def __init__(self, elf, deposits, price=m27.PRICE):
        payer, market, mint, keeper, *people = m27.keys(4 + 3 * TRADERS)
        self.link = link = m27.Vm(elf, [payer])
        link.watched = [market.pubkey(), keeper.pubkey(), *(k.pubkey() for k in people)]
        self.slot, self.time, self.source = 1, m27.START, price
        link.clock(1, m27.START)
        link.feed(price, m27.START)
        self.desk = desk = positions.Desk(link, m24.WRAPPER, market.pubkey(), mint.pubkey(), [tuple(people[i:i + 3]) for i in range(0, 3 * TRADERS, 3)])
        new = lambda key, size, owner: positions.create_account(
            positions.CreateAccountParams(from_pubkey=payer.pubkey(), to_pubkey=key.pubkey(), lamports=link.rent(size), space=size, owner=owner))
        me, self.market, self.feed = signer(payer.pubkey()), market.pubkey(), m24.FEED_ACCOUNT
        link.step("mint", [new(mint, 82, TOKEN), Instruction(TOKEN, bytes([20, 6]) + bytes(payer.pubkey()) + b"\0", [writable(mint.pubkey())])], mint)
        link.step("market account", [new(market, m27.ABI["market_bytes"], m24.WRAPPER)], market)
        desk.call("market", bytes.fromhex(m27.ABI["init_hex"]), [me, writable(self.market), readonly(mint.pubkey())])
        desk.call("feed", positions.configure(bytes.fromhex(m27.ABI["configure_hex"])), [me, writable(self.market), readonly(self.feed)])
        link.step("vault", [Instruction(positions.ASSOCIATED, b"", [me, writable(desk.vault), readonly(desk.authority), readonly(mint.pubkey()), readonly(positions.SYSTEM), readonly(TOKEN)])])
        for (owner, book, purse), deposit in zip(desk.traders, deposits):
            link.step("test tokens", [new(purse, 165, TOKEN), Instruction(TOKEN, b"\x12" + bytes(owner.pubkey()), [writable(purse.pubkey()), readonly(mint.pubkey())]),
                                      Instruction(TOKEN, b"\7" + u64(deposit), [writable(mint.pubkey()), writable(purse.pubkey()), me])], purse)
            link.step("portfolio account", [new(book, positions.PORTFOLIO_BYTES, m24.WRAPPER)], book)
            desk.call("portfolio", b"\1", [signer(owner.pubkey()), writable(self.market), writable(book.pubkey())], owner)
            data = link.data(book.pubkey())
            desk.call("deposit", b"\3" + data[IDENTITY:IDENTITY + 8] + data[SEQUENCE:SEQUENCE + 8] + i128(deposit),
                      [signer(owner.pubkey()), writable(self.market), writable(book.pubkey()), writable(purse.pubkey()), writable(desk.vault), readonly(TOKEN)], owner)
        desk.open_keeper(keeper)
        desk.configure_exit()
        link.watched.append(desk.vault)
        self.book, self.count = Book(deposits), Counter()

    # ---- what the program says

    def field(self, name, signed=False):
        at, size = FIELDS[name]
        return int.from_bytes(self.link.data(self.market)[at:at + size], "little", signed=signed)

    def stored(self, side):
        data = self.link.data(self.desk.traders[side][1].pubkey())
        number = lambda at: int.from_bytes(data[at:at + 16], "little", signed=True)
        return {"capital": number(CAPITAL), "gain": number(PNL), "position": number(LEG + 14) if data[LEG] else 0}

    def check(self, step):
        rows = [self.stored(side) for side in range(TRADERS)]
        for side, (mine, row) in enumerate(zip(self.book.rows, rows)):
            if {"capital": mine["capital"], "gain": sum(mine["gains"].values()), "position": mine["position"]} != row:
                raise Different(step, side, mine, row)
        vault, money, insurance = self.field("market.vault"), sum(r["capital"] for r in rows), self.field("market.insurance")
        held = struct.unpack_from("<Q", self.link.data(self.desk.vault), 64)[0]
        longs, shorts = (sum(max(0, sign * r["position"]) for r in rows) for sign in (1, -1))
        owed = sum(r["capital"] + sum(r["gains"].values()) + r["position"] * (self.desk.price() - r["price"]) // ONE for r in self.book.rows)
        facts = {"tokens in the vault": (held, self.book.paid_in - self.book.paid_out), "vault": (vault, held), "money": (self.field("market.c_tot"), money),
                 "longs": (self.field("asset.oi_eff_long_q"), longs), "shorts": (self.field("asset.oi_eff_short_q"), shorts), "both sides": (longs, shorts), "insurance": (insurance, 0),
                 "gains": (self.field("market.pnl_pos_tot"), sum(r["gain"] for r in rows)), "gains owed": (self.field("market.source_claim_bound_total_num"), sum(r["gain"] for r in rows) * SCALE),
                 "paid by losers": (self.field("market.source_fresh_backing_total_num"), sum(self.book.paid.values()) * SCALE), "funding": (self.field("asset.f_long_num", True), 0)}
        for what, (one, other) in facts.items():
            if one != other:
                raise Different(step, what, one, other)
        # Every rounding is down, so together the traders are owed a little less than the vault has, never more.
        if not 0 <= vault - owed:
            raise Different(step, "the vault holds less than is owed", vault, owed)
        self.dust = vault - owed
        self.count["checks"] += 1

    # ---- steps

    def trade(self, buyer, seller, size, expect=None):
        (a, book_a, _), (b, book_b, _) = self.desk.traders[buyer], self.desk.traders[seller]
        price = self.desk.price()
        self.desk.call("trade", b"\6" + self.desk.book(buyer) + self.desk.book(seller) + u16(0) + u64(1) + i128(size) + u64(price) + u64(0) + u16(0),
                       [signer(a.pubkey()), signer(b.pubkey()), writable(self.market), writable(book_a.pubkey()), writable(book_b.pubkey())], a, b, expect=expect)
        if expect is None:
            self.book.trade(buyer, seller, size, price)

    def wait(self, slots, seconds, price=None):
        """Time passes, and a new report comes. Cranks follow it until the market has caught up."""
        self.slot, self.time = self.slot + slots, self.time + seconds
        self.link.clock(self.slot, self.time)
        if price:
            self.source = price
        self.link.feed(self.source, self.time)
        for _ in range(400):
            if self.desk.price() == self.source // 100 and self.desk.priced_at() == self.slot:
                return
            self.desk.crank("crank", self.feed, side=TRADERS)
            self.count["cranks"] += 1
        raise Different("the market did not catch up", self.desk.price(), self.source // 100)

    def touch(self, side):
        """A crank through a trader's own account settles it."""
        self.desk.crank("settle", self.feed, side=side)
        self.book.settle(side, self.desk.price())

    def owner_call(self, name, side, data, *more, expect=None):
        owner, book, _ = self.desk.traders[side]
        self.desk.call(name, data, [signer(owner.pubkey()), writable(self.market), writable(book.pubkey()), *more], owner, expect=expect)

    def current(self, side):
        """Is the program's last look at this account newer than everything that happened in the market since?"""
        data = self.link.data(self.desk.traders[side][1].pubkey())
        seen = {name.split(".")[1].removeprefix("cert_"): int.from_bytes(data[at:at + size], "little") for at, size, name in m24.model.LAYOUT["portfolio_fields"]}
        return seen["valid"] == 1 and all(seen[e] == self.field("market." + e) for e in ("oracle_epoch", "funding_epoch", "risk_epoch", "asset_set_epoch"))

    def take_gain(self, side, expect=None):
        """A trader without a position turns the gain into money. Each time this happens, the next one first needs a new look at the account."""
        if not self.current(side):
            self.owner_call("take the gain", side, b"\x1c" + self.desk.book(side) + i128(2**100), expect=OLD_LOOK)
            self.count["looks renewed"] += 1
            self.desk.crank("look", self.feed, side=side)
        self.owner_call("take the gain", side, b"\x1c" + self.desk.book(side) + i128(2**100), expect=expect)
        if expect is None:
            self.book.take_gain(side)

    def withdraw(self, side, amount, expect=None):
        self.desk.withdraw("withdraw", side, amount, expect)
        if expect is None:
            self.book.pay_out(side, amount)

    def close_account(self, side, expect=None):
        data, epoch = self.link.data(self.desk.traders[side][1].pubkey()), self.desk.book(side)[8:]
        self.owner_call("close the account", side, b"\x08" + data[IDENTITY:IDENTITY + 8] + data[SEQUENCE:SEQUENCE + 8] + epoch, expect=expect)

    def end(self):
        """Everybody is flat. They take their money, close their accounts, and the market is closed."""
        for side in range(TRADERS):
            row = self.book.rows[side]
            self.withdraw(side, row["capital"] + 1, LOCKED)
            self.withdraw(side, row["capital"])
            self.check("all money")
        for side in range(TRADERS + 1):
            self.close_account(side)
        left = self.field("market.vault")
        if left != self.dust or self.field("market.c_tot") or self.field("market.materialized_portfolio_count"):
            raise Different("something is left", left, self.dust)
        me = self.link.payer.pubkey()
        admin, vault = [signer(me), writable(self.market)], self.desk.vault
        self.desk.call("resolve the market", b"\x13" + self.link.data(self.market)[997:1005] + u64(EPOCH), admin)
        purse = Keypair.from_seed(hashlib.sha256(b"crust m32 local test only").digest())
        self.link.step("purse of the authority", [positions.create_account(positions.CreateAccountParams(from_pubkey=me, to_pubkey=purse.pubkey(), lamports=self.link.rent(165), space=165, owner=TOKEN)),
                                                  Instruction(TOKEN, b"\x12" + bytes(me), [writable(purse.pubkey()), readonly(self.desk.mint)])], purse)
        self.slot, self.time = self.slot + WINDOW, self.time + WINDOW
        self.link.clock(self.slot, self.time)
        for _ in range(8):
            if not self.link.vm.get_account(vault):
                break
            self.desk.call("close the market", b"\x0d" + u64(EPOCH), [*admin, writable(vault), readonly(self.desk.authority), writable(purse.pubkey()), readonly(TOKEN), writable(self.desk.mint)])
        else:
            raise Different("the market did not close")
        held = lambda key: struct.unpack_from("<Q", self.link.data(key), 64)[0]
        supply = struct.unpack_from("<Q", self.link.data(self.desk.mint), 36)[0]
        out = sum(self.desk.held(side) for side in range(TRADERS))
        if out + left != self.book.paid_in or supply != out + held(purse.pubkey()) or held(purse.pubkey()):
            raise Different("the tokens do not add up", left, supply, held(purse.pubkey()))
        self.count["markets closed"] += 1
        return left


def live(elf, seed):
    """One random life. Returns the tokens left over by rounding, and counts."""
    pick = random.Random(seed)
    deposits = [pick.choice((pick.randrange(ONE, 100 * ONE), pick.randrange(100 * ONE, 10_000 * ONE))) for _ in range(TRADERS)]
    life = Life(elf, deposits, pick.randrange(20 * 10**8, 300 * 10**8))
    life.check("start")
    book, rows, count = life.book, life.book.rows, life.count

    def size(buyer, seller, price):
        """A trade that both can pay for with the money they have."""
        room = []
        for side, sign in ((buyer, 1), (seller, -1)):
            most = rows[side]["capital"] * ONE // price
            room.append(most - sign * rows[side]["position"])
        most = min(room)
        return most if most > 0 and pick.random() < 0.1 else pick.randrange(1, most + 1) if most > 0 else 0

    # The whole life is shorter than WINDOW slots. A round ends with everybody flat and every gain taken.
    last = life.slot + WINDOW
    for _ in range(pick.randrange(1, 4)):
        count["rounds"] += 1
        for _ in range(pick.randrange(4, 9)):
            price = life.desk.price()
            late = book.late(price)
            action = pick.random()
            if late and action < 0.25:
                # Until everybody else is settled at the new price, two traders can only make both their positions smaller.
                a, b = pick.sample(range(TRADERS), 2)
                if set(late) - {a, b}:
                    smaller = rows[a]["position"] < 0 < rows[b]["position"]
                    life.trade(a, b, 1, None if smaller else LOCKED)
                    count["trades while others are late, both smaller" if smaller else "trades refused, others are late"] += 1
                    if smaller:
                        life.check("smaller")
                    late = book.late(price)
            if late:
                pick.shuffle(late)
                for side in late:
                    life.touch(side)
                    life.check("settle")
                    count["settled"] += 1
            buyer, seller = pick.sample(range(TRADERS), 2)
            if action < 0.55:
                amount = size(buyer, seller, price)
                if amount:
                    before = [rows[s]["position"] for s in (buyer, seller)]
                    life.trade(buyer, seller, amount)
                    life.check("trade")
                    count["trades"] += 1
                    count["sides turned"] += sum(b * rows[s]["position"] < 0 for b, s in zip(before, (buyer, seller)))
            elif action < 0.65:
                fresh = [s for s in range(TRADERS) if not any(rows[s]["gains"].values())]
                if len(fresh) > 1:
                    poor, rich = sorted(fresh, key=lambda s: rows[s]["capital"])[:2]
                    most = rows[poor]["capital"] * ONE // price - rows[poor]["position"]
                    if 0 < most and cost(rows[rich]["position"] - most - 1, price) < rows[rich]["capital"] and abs(rows[poor]["position"] + most + 1) > abs(rows[poor]["position"]):
                        life.trade(poor, rich, most + 1, LIMIT)
                        life.trade(poor, rich, most)
                        life.check("limit")
                        count["at the limit, and one more refused"] += 1
            elif action < 0.8:
                side = pick.randrange(TRADERS)
                row = rows[side]
                if row["position"]:
                    life.withdraw(side, 1, positions.FLAT_ONLY)
                    count["withdrawals refused, still in a position"] += 1
                else:
                    if any(row["gains"].values()):
                        life.take_gain(side)
                        count["gains taken"] += 1
                    if row["capital"] > ONE:
                        life.withdraw(side, pick.randrange(1, row["capital"] // 2))
                        count["withdrawals"] += 1
                    life.check("money out")
            slots = pick.choice((1, 2, 3, 7, 11))
            if pick.random() < 0.8 and life.slot + slots < last:
                life.wait(slots, pick.randrange(1, 25), life.source * pick.randrange(960, 1042) // 1000)
                count["price changes"] += 1
                life.check("new price")
        for side in book.late(life.desk.price()):
            life.touch(side)
        life.check("before the end")
        while any(r["position"] for r in rows):
            long = max(range(TRADERS), key=lambda s: rows[s]["position"])
            short = min(range(TRADERS), key=lambda s: rows[s]["position"])
            life.trade(short, long, min(rows[long]["position"], -rows[short]["position"]))
            life.check("close")
            count["trades"] += 1
        for side in range(TRADERS):
            if any(rows[side]["gains"].values()):
                life.take_gain(side)
                life.check("gain")
                count["gains taken"] += 1
    left = life.end()
    count["steps"] = len(life.link.rows)
    return left, count, max(r["units"] for r in life.link.rows), hashlib.sha256("".join(r["accounts_sha256"] for r in life.link.rows).encode()).hexdigest()


def many(elf, lives, seed):
    total, left, units, digest = Counter(), [], 0, hashlib.sha256()
    for n in range(lives):
        try:
            one, count, most, states = live(elf, f"{seed}:{n}")
        except (Different, AssertionError) as error:
            raise SystemExit(f"life {n}: {error}") from error
        total, units = total + count, max(units, most)
        left.append(one)
        digest.update(bytes.fromhex(states))
    return {"lives": lives, "seed": seed, "count": dict(sorted(total.items())), "different": 0, "left_over_by_rounding": {"most": max(left), "sum": sum(left)},
            "most_compute_units": units, "all_account_states_sha256": digest.hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v3", type=Path)
    parser.add_argument("v0", type=Path)
    parser.add_argument("--lives", type=int, default=240)
    parser.add_argument("--seed", type=int, default=32)
    args = parser.parse_args()
    out = {"schema": SCHEMA, "programs": {}}
    for name, path in (("v3", args.v3), ("v0", args.v0)):
        elf = m27.known(path, name)
        out["programs"][name] = {"sha256": m24.sha(elf), "bytes": len(elf), **many(elf, args.lives, args.seed)}
    one, other = (out["programs"][n]["all_account_states_sha256"] for n in ("v3", "v0"))
    out["same_account_states_in_both_programs"] = one == other
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
