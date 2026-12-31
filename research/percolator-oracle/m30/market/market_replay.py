"""Runs a local market with two traders in the exact Percolator program (M27's file) and compares it with market_model.py after every call.

    python market_replay.py PATH/TO/percolator_prog.so > receipt.json

Everything is local: LiteSVM, test keys, made-up prices in an account that the test writes. Nothing is signed for a network.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from market_model import Account, BeyondDeposit, Market, Refused                               # noqa: E402

spec = importlib.util.spec_from_file_location("m27_compare", HERE.parents[1] / "m27/compare.py")
m27 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m27)
positions, m24 = m27.positions, m27.m24
FEED, DEPOSIT, NO_PROGRESS = m24.FEED_ACCOUNT, 10**9, 22
CAP = 1_000                                                                     # a funding cap of 0.0001% a slot, for these tests only


def with_cap(cap):
    """M12's recorded settings with another funding cap. Our Devnet market was opened with M12's own: a cap of 0."""
    data = bytearray.fromhex(m27.ABI["init_hex"])
    at = data.index((1_000).to_bytes(8, "little") + (4).to_bytes(8, "little")) + 16     # after the 10% a slot and the 4 slots a call
    if data[at:at + 8] != bytes(8):
        raise ValueError("not M12's settings")
    data[at:at + 8] = cap.to_bytes(8, "little")
    return bytes(data)


def open_market(elf, units, cap, slot=1, time=lambda slot: m27.START + slot):
    payer, market, mint, keeper, *people = m27.keys(10)
    link = m27.Vm(elf, [payer])
    link.watched = [market.pubkey(), keeper.pubkey(), *(k.pubkey() for k in people)]
    desk = positions.Desk(link, m24.WRAPPER, market.pubkey(), mint.pubkey(), [tuple(people[:3]), tuple(people[3:])])
    link.clock(slot, time(slot))
    link.feed(m27.PRICE, time(slot))
    new = lambda key, size, owner: positions.create_account(positions.CreateAccountParams(from_pubkey=payer.pubkey(), to_pubkey=key.pubkey(), lamports=link.rent(size), space=size, owner=owner))
    link.step("mint", [new(mint, 82, positions.TOKEN), m27.Instruction(positions.TOKEN, bytes([20, 6]) + bytes(payer.pubkey()) + b"\0", [positions.writable(mint.pubkey())])], mint)
    link.step("market account", [new(market, m27.ABI["market_bytes"], m24.WRAPPER)], market)
    admin, group = positions.signer(payer.pubkey()), positions.writable(market.pubkey())
    desk.call("init market", with_cap(cap), [admin, group, positions.readonly(mint.pubkey())])
    desk.call("feed", positions.configure(bytes.fromhex(m27.ABI["configure_hex"])), [admin, group, positions.readonly(FEED)])
    desk.open_accounts(DEPOSIT)
    desk.open_keeper(keeper)
    desk.configure_exit()
    desk.trade("open", units)
    return link, desk


def whole(data, at, size=16):
    return int.from_bytes(data[at:at + size], "little", signed=size == 16)


def on_chain(desk):
    """The same fields as ``modelled``, read from the accounts."""
    m = desk.link.data(desk.market)
    books = [desk.link.data(book.pubkey()) for _, book, _ in desk.traders[:2]]
    return {
        "price": whole(m, 1710, 8), "target": whole(m, 1702, 8), "slot": whole(m, 1726, 8), "scale": [whole(m, 1734), whole(m, 1750)],
        "k": [whole(m, 1766), whole(m, 1782)], "f": [whole(m, 1798), whole(m, 1814)], "open": [whole(m, 1974), whole(m, 1990)],
        "accounts": [{"units": whole(b, 370), "capital": whole(b, 148), "gain": whole(b, 164), "k_seen": whole(b, 402), "f_seen": whole(b, 418),
                      "paid": whole(b, 244) + whole(b, 276), "received": whole(b, 260) + whole(b, 292)} for b in books]}


def modelled(market, accounts):
    return {"price": market.price, "target": market.target, "slot": market.slot, "scale": market.scale, "k": market.k, "f": market.f, "open": market.open_units,
            "accounts": [{"units": a.units, "capital": a.capital, "gain": a.gain, "k_seen": a.k_seen, "f_seen": a.f_seen, "paid": a.paid, "received": a.received} for a in accounts[:2]]}


def checked(desk, side):
    b = desk.link.data(desk.traders[side][1].pubkey())
    return whole(b, 9060), whole(b, 9092)                                       # what covers the position, what it needs


class Pair:
    """The program and the model, fed the same calls."""

    def __init__(self, elf, units, cap, slot=1, time=lambda slot: m27.START + slot):
        self.link, self.desk = open_market(elf, units, cap, slot, time)
        self.market, self.time = Market(price=m27.PRICE // 100, slot=slot, funding_cap=cap, reported=slot, published=time(slot), in_force=time(slot)), time
        self.accounts = [Account(units * 10**6, DEPOSIT), Account(-units * 10**6, DEPOSIT), Account(0, 0)]
        self.market.open_units, self.market.nominal = [units * 10**6] * 2, [units * 10**6] * 2
        for a in self.accounts[:2]:                                              # the keeper's account has never been checked
            self.market.check(a)
        self.slot, self.price, self.published, self.counts, self.most_units, self.calls = slot, m27.PRICE, time(slot), {}, 0, []
        self.compare("open")

    def compare(self, when):
        a, b = on_chain(self.desk), modelled(self.market, self.accounts)
        if a != b:
            raise AssertionError((when, {k: (a[k], b[k]) for k in a if a[k] != b[k]}))

    def at(self, slot, price=None):
        """The clock moves; with a price, a new report arrives. Reports are always younger than 30 seconds."""
        self.slot = slot
        if price is not None:
            self.price, self.published = price, self.time(slot)
        self.link.clock(slot, self.time(slot))
        self.link.feed(self.price, self.published)

    def crank(self, side=2):
        before = copy.deepcopy((self.market, self.accounts))
        try:
            done = self.market.crank(self.slot, self.price // 100, self.published, self.accounts[side])
        except Refused:
            done, (self.market, self.accounts) = "refused", before
        try:
            self.desk.crank("crank", FEED, side=side, expect=NO_PROGRESS if done == "refused" else None)
        except AssertionError as problem:
            raise AssertionError((f"slot {self.slot}, side {side}: the model says {done}", str(problem)[:120])) from None
        self.compare(f"slot {self.slot}, side {side}, {done}")
        if done in ("refresh", "liquidate") and side < 2:
            a = self.accounts[side]
            if checked(self.desk, side) != (a.equity, a.needed):
                raise AssertionError((self.slot, side, done, checked(self.desk, side), (a.equity, a.needed)))
        self.counts[done] = self.counts.get(done, 0) + 1
        self.calls.append((self.slot, side, done, self.price, self.published, self.link.rows[-1]))
        self.most_units = max(self.most_units, self.link.rows[-1]["units"])
        return done


    def watched(self):
        return [self.desk.market, *(book.pubkey() for _, book, _ in self.desk.traders)]

    def try_(self, what, *args):
        """The error of a call that the model does not cover, or None."""
        try:
            what(*args)
        except AssertionError as problem:
            return problem.args[0][1]


def paths(elf, seeds):
    """Made-up price paths with gaps, repeated reports and calls in any order. Every call must agree."""
    total = {"paths": 0, "stopped_at_a_loss_beyond_the_deposit": 0, "with_funding": 0, "most_compute_units": 0, "calls": {}}
    for seed in seeds:
        r = random.Random(seed)
        pair, slot = Pair(elf, r.randint(1, 16), r.choice((0, CAP))), 1
        try:
            for _ in range(12):
                slot += r.choice((1, 1, 1, 2, 3, 4, 5, 9))
                pair.at(slot, max(10**8, pair.price * r.randint(80, 125) // 100 + r.randint(-99, 99)) if r.random() < .8 else None)
                for _ in range(r.randint(1, 5)):
                    pair.crank(r.choice((0, 1, 2)))
        except BeyondDeposit:
            total["stopped_at_a_loss_beyond_the_deposit"] += 1
        total["paths"] += 1
        total["with_funding"] += any(a.paid or a.received for a in pair.accounts)
        if not pair.market.funding_cap and any(pair.market.f):
            raise AssertionError("funding with a cap of 0")
        total["most_compute_units"] = max(total["most_compute_units"], pair.most_units)
        for name, n in pair.counts.items():
            total["calls"][name] = total["calls"].get(name, 0) + n
    return total


def close(pair, millionths, expect=None):
    desk, p = pair.desk, positions
    (a, book_a, _), (b, book_b, _) = desk.traders[:2]
    desk.call("close", b"\6" + desk.book(0) + desk.book(1) + p.u16(0) + p.u64(1) + p.i128(-millionths) + p.u64(desk.price()) + p.u64(0) + p.u16(0),
              [p.signer(a.pubkey()), p.signer(b.pubkey()), p.writable(desk.market), p.writable(book_a.pubkey()), p.writable(book_b.pubkey())], a, b, expect=expect)


def to_capital(pair, side, most, expect=None):
    """The instruction that turns a settled gain into money that can be withdrawn."""
    owner, book, _ = pair.desk.traders[side]
    pair.desk.call("gain to capital", b"\x1c" + pair.desk.book(side) + positions.i128(most),
                   [positions.signer(owner.pubkey()), positions.writable(pair.desk.market), positions.writable(book.pubkey())], owner, expect=expect)


def story(elf):
    """Open, a 70% rise, liquidations, close, and both sides withdraw everything."""
    pair = Pair(elf, 8, CAP)
    desk = pair.desk
    for slot in range(3, 11):
        pair.at(slot, m27.PRICE * 170 // 100)
        for side in (1, 1, 1, 0):
            pair.crank(side)
    long, short = copy.deepcopy(pair.accounts[:2])
    left = pair.market.open_units[0]
    desk.withdraw("withdraw with an open position", 1, 1, positions.FLAT_ONLY)
    close(pair, left)
    desk.withdraw("withdraw more than the capital", 0, long.capital + long.gain, positions.LOCKED)
    pair.at(11, m27.PRICE * 170 // 100)
    for side in (2, 0, 1):
        desk.crank("after the close", FEED, side=side)
    to_capital(pair, 0, long.gain - 1, positions.LOCKED)                            # less than the gain: refused, nothing is split
    to_capital(pair, 0, long.gain)
    desk.withdraw("winner", 0, long.capital + long.gain)
    desk.withdraw("loser", 1, short.capital)
    vault = whole(pair.link.data(desk.vault), 64, 8)
    paid = [desk.held(0), desk.held(1)]
    assert paid == [long.capital + long.gain, short.capital] and sum(paid) + vault == 2 * DEPOSIT and vault < 10
    return pair, {"calls": pair.counts, "liquidated_of_8000000": 8 * 10**6 - left, "winner_received": paid[0], "loser_received": paid[1], "left_in_the_vault": vault, "deposited": 2 * DEPOSIT}


def late(elf):
    """Nobody checks the accounts until the loss is larger than the deposit. Observed, not modelled."""
    pair = Pair(elf, 16, 0)
    desk = pair.desk
    for slot in range(3, 21):
        pair.at(slot, m27.PRICE * (150 if slot < 9 else 220) // 100)
        desk.crank("keeper", FEED, side=2)
    loss = 16 * (desk.price() - m27.PRICE // 100)
    for side in (1, 1, 0, 0):
        desk.crank("late", FEED, side=side)
    after = on_chain(desk)
    winner, loser = after["accounts"]
    held = winner["capital"] + winner["gain"] + loser["capital"] + loser["gain"]
    assert loss > DEPOSIT and winner["gain"] == DEPOSIT and (loser["capital"], loser["gain"], loser["units"]) == (0, 0, 0) and held == 2 * DEPOSIT
    return {"loss_at_the_last_price": loss, "deposit_of_the_loser": DEPOSIT, "gain_of_the_winner": winner["gain"], "open_after": after["open"]}


def one_slot(elf):
    """An account can be checked or liquidated only in a slot in which a new report arrived."""
    pair = Pair(elf, 8, 0)
    for slot in range(3, 10):
        pair.at(slot, m27.PRICE * 170 // 100)
        pair.crank(2)
    pair.at(10)
    pair.crank(2)
    short = pair.accounts[1]
    owed = short.capital - 8 * (pair.market.price - m27.PRICE // 100)
    too_late = pair.crank(1)
    pair.at(11, m27.PRICE * 170 // 100)
    in_time = [pair.crank(1), pair.crank(1)]
    assert owed < 8 * pair.market.price and too_late == "refused" and in_time == ["refresh", "liquidate"]
    return {"left_of_the_deposit": owed, "needed": 8 * pair.market.price, "one_slot_after_the_report": too_late, "with_the_next_report": in_time}


def main(path):
    from concurrent.futures import ProcessPoolExecutor
    elf, count, parts = m27.known(path, "v3"), 1200, 4
    with ProcessPoolExecutor(parts) as pool:
        done = list(pool.map(paths, [elf] * parts, [range(n, count, parts) for n in range(parts)]))
    total = done[0]
    for part in done[1:]:
        for key, n in part.items():
            if key == "calls":
                total[key] = {k: total[key].get(k, 0) + n.get(k, 0) for k in sorted({*total[key], *n})}
            else:
                total[key] = max(total[key], n) if key.startswith("most") else total[key] + n
    print(json.dumps({
        "schema": "crust/percolator-m30-market/v1", "elf_sha256": hashlib.sha256(elf).hexdigest(), "runtime": "LiteSVM (solders 0.29.0)",
        "random_paths": total, "differences": 0, "from_open_to_withdrawal": story(elf)[1], "loss_beyond_the_deposit": late(elf), "only_with_a_new_report": one_slot(elf),
        "funding_cap_of_our_devnet_settings": int.from_bytes(with_cap(0)[bytearray.fromhex(m27.ABI["init_hex"]).index((1_000).to_bytes(8, "little") + (4).to_bytes(8, "little")) + 16:][:8], "little"),
        "funding_cap_in_the_funding_tests": CAP, "public_network": False, "real_price": False, "whole_program_proved": False}, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
