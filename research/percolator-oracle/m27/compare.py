"""The wrapper with the price pause in LiteSVM: random cranks against M24's model, and two traders in the v0 and the v3 file.

    python compare.py PATH/TO/patched-v3.so PATH/TO/patched-v0.so PATH/TO/upstream-v3.so [--runs 600] [--seed 27]

The upstream file is the control: the same traders, with M24's window of 60 slots, trade on an old price there.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("m24_compare", HERE.parent / "m24" / "compare.py")
m24 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m24)
sys.path.insert(0, str(HERE))
import positions                                                                                                   # noqa: E402
from positions import FLAT_ONLY, INVALID, LOCKED, NO_PROGRESS, STALE, TOKEN                                                      # noqa: E402
from solders.account import Account                                                                                 # noqa: E402
from solders.instruction import AccountMeta, Instruction                                                            # noqa: E402
from solders.keypair import Keypair                                                                                 # noqa: E402
from solders.litesvm import LiteSVM                                                                                 # noqa: E402
from solders.message import Message                                                                                 # noqa: E402
from solders.transaction import Transaction                                                                         # noqa: E402

PATCHED = json.loads((HERE / "build.json").read_text())
ABI = json.loads((m24.M12 / "wrapper_abi.json").read_text())
START, PRICE = 1_800_000_000, 5_949_309_242


def known(path, name):
    elf = Path(path).read_bytes()
    wanted = PATCHED[name]
    if (m24.sha(elf), len(elf), elf[48]) != (wanted["sha256"], wanted["bytes"], wanted["sbpf"]):
        raise SystemExit(f"not the {name} file of this milestone: {m24.sha(elf)}")
    return elf


def fresh_market(elf):
    """M24's empty market, with the one stale window that the patched program accepts."""
    first, observed, _, _ = m24.load_snapshot(m24.M12 / "sol_receiver_snapshot.json")
    vm = LiteSVM().with_sigverify(False)
    vm.add_program(m24.WRAPPER, elf)
    for key in (m24.ADMIN, m24.CRANKER):
        vm.set_account(key, m24.FEE_PAYER_ACCOUNT)
    vm.set_account(m24.MARKET, Account(10**9, bytes(ABI["market_bytes"]), m24.WRAPPER, False, 0))
    vm.set_account(m24.PORTFOLIO, Account(10**9, bytes(m24.PORTFOLIO_BYTES), m24.WRAPPER, False, 0))
    vm.set_account(m24.MINT, Account(10**7, struct.pack("<I32sQBBI32s", 0, bytes(32), 0, 6, 1, 0, bytes(32)), TOKEN, False, 0))
    vm.set_account(m24.FEED_ACCOUNT, Account(10**7, observed, m24.RECEIVER, False, 0))
    m24.set_clock(vm, 1, first["block_time"])
    admin, market = AccountMeta(m24.ADMIN, True, True), AccountMeta(m24.MARKET, False, True)
    for data, key in ((bytes.fromhex(ABI["init_hex"]), AccountMeta(m24.MINT, False, False)),
                      (positions.configure(bytes.fromhex(ABI["configure_hex"])), AccountMeta(m24.FEED_ACCOUNT, False, False)), (b"\1", AccountMeta(m24.PORTFOLIO, False, True))):
        if m24.error(m24.send(vm, m24.ADMIN, data, [admin, market, key])) is not None:
            raise RuntimeError("the market could not be set up")
    return vm


class Vm:
    """A link for positions.Desk. Every refusal must leave all accounts as they were."""

    def __init__(self, elf, keys):
        self.vm, self.payer, self.rows, self.watched, self.now = LiteSVM(), keys[0], [], [], (1, START)
        self.vm.add_program(m24.WRAPPER, elf)
        self.vm.airdrop(self.payer.pubkey(), 10**12)

    def clock(self, slot, now):
        self.now = slot, now
        m24.set_clock(self.vm, slot, now)

    def feed(self, price, published):
        self.vm.set_account(m24.FEED_ACCOUNT, Account(10**7, m24.gate.encode(price=price, conf=0, publish_time=published), m24.RECEIVER, False, 0))

    def rent(self, size):
        return self.vm.minimum_balance_for_rent_exemption(size)

    def data(self, key):
        return bytes(self.vm.get_account(key).data)

    def state(self):
        return hashlib.sha256(b"".join(self.data(key) for key in self.watched if self.vm.get_account(key))).hexdigest()

    def step(self, name, instructions, *signers, expect=None):
        self.vm.expire_blockhash()
        blockhash, before = self.vm.latest_blockhash(), self.state()
        result = self.vm.send_transaction(Transaction([self.payer, *signers], Message.new_with_blockhash(instructions, self.payer.pubkey(), blockhash), blockhash))
        failed = m24.error(result)
        if failed != expect or (failed is not None and self.state() != before):
            raise AssertionError((name, failed, expect, (result.meta() if failed is not None else result).logs()[-4:]))
        self.rows.append({"name": name, "slot": self.now[0], "seconds": self.now[1] - START, "error": failed, "accounts_sha256": self.state(),
                          "units": (result.meta() if failed is not None else result).compute_units_consumed()})


def keys(count):
    return [Keypair.from_seed(hashlib.sha256(b"crust m27 local test only" + bytes([n])).digest()) for n in range(count)]


def refused(desk, when, feed=None):
    """What a trader can try while the price is old."""
    desk.trade(f"{when}: buy more", 1, STALE)
    desk.trade(f"{when}: sell some", -1, STALE)
    desk.reduce(f"{when}: reduce alone", 1, LOCKED)
    if feed:
        desk.crank(f"{when}: crank with the old price", feed, expect=STALE)


def traders(elf, soft=positions.NEVER):
    """The whole story of two positions. With ``soft=60`` it is the control on the upstream program."""
    payer, market, mint, keeper, *people = keys(10)
    link = Vm(elf, [payer])
    link.watched = [market.pubkey(), keeper.pubkey(), *(key.pubkey() for key in people)]
    feed = m24.FEED_ACCOUNT
    desk = positions.Desk(link, m24.WRAPPER, market.pubkey(), mint.pubkey(), [tuple(people[:3]), tuple(people[3:])])
    link.clock(1, START)
    link.feed(PRICE, START)
    new = lambda key, size, owner: positions.create_account(positions.CreateAccountParams(from_pubkey=payer.pubkey(), to_pubkey=key.pubkey(), lamports=link.rent(size), space=size, owner=owner))
    link.step("mint", [new(mint, 82, TOKEN), Instruction(TOKEN, bytes([20, 6]) + bytes(payer.pubkey()) + b"\0", [positions.writable(mint.pubkey())])], mint)
    link.step("market account", [new(market, ABI["market_bytes"], m24.WRAPPER)], market)
    admin, group = positions.signer(payer.pubkey()), positions.writable(market.pubkey())
    desk.call("init market", bytes.fromhex(ABI["init_hex"]), [admin, group, positions.readonly(mint.pubkey())])
    recorded = bytes.fromhex(ABI["configure_hex"])
    configure = lambda name, soft, conf, expect=None: desk.call(name, positions.configure(recorded, soft, conf), [admin, group, positions.readonly(feed)], expect=expect)
    if soft == positions.NEVER:
        configure("feed with M24's window of 60 slots", 60, 50, INVALID)
        configure("feed without a confidence limit", soft, 0, INVALID)
        configure("feed with a confidence limit of 0.51%", soft, 51, INVALID)
    configure("feed", soft, 50)
    desk.open_accounts(10**9)
    desk.open_keeper(keeper)
    if soft == positions.NEVER:
        desk.trade("trade before an exit is configured", 1, STALE)
    desk.configure_exit()
    desk.trade("open 10 units", 10)
    link.clock(70, START + 30)
    desk.trade("price 30 seconds old: buy more", 1)
    link.clock(72, START + 31)
    if soft != positions.NEVER:
        link.clock(200, START + 5_000)
        for number in range(80):
            if desk.priced_at() == 200:
                break
            desk.crank(f"control: crank {number + 1} with a price 5,000 seconds old", feed)
        desk.trade("control: buy more on a price 5,000 seconds old", 1)
        desk.reduce("control: reduce on it", 1)
        return link.rows, {}
    refused(desk, "price 31 seconds old", feed)
    link.clock(400, START + 170)
    refused(desk, "price 170 seconds old", feed)
    higher, cranks, told = PRICE * 105 // 100, 0, False
    link.feed(higher, START + 170)
    while desk.price() != higher // 100:
        if cranks:
            refused(desk, f"after crank {cranks} of the catch-up")
            link.clock(400 + cranks // 5, START + 170 + cranks // 25)                    # blocks go on
        cranks += 1
        if not told and link.now[0] - desk.priced_at() <= 4:
            told = desk.crank("the last piece through an account with a position", feed, expect=NO_PROGRESS) is None
        desk.crank(f"catch-up, crank {cranks}", feed, side=2)
    if not told:
        raise AssertionError("the last piece was never tried through an account with a position")
    link.clock(link.now[0] + 1, START + 174)
    desk.crank("last crank of the keeper", feed, side=2)
    reached = desk.priced_at()
    desk.trade("new price in force: sell some", -1)
    desk.reduce("new price in force: reduce alone", 1)
    desk.withdraw("withdraw with an open position", 1, 1, FLAT_ONLY)
    # The long side reduced one unit alone, so the engine wrote the same unit off the short side: 9 are left on each.
    desk.trade("close the rest", -9)
    link.clock(9_000, START + 4_000)
    capital = 10**9 - 11 * (higher // 100 - PRICE // 100)
    desk.withdraw("price 3,830 seconds old: the flat short side leaves", 1, capital)
    if desk.held(1) != capital:
        raise AssertionError("the short side was not paid")
    return link.rows, {"catch_up_from_slot": 1, "catch_up_to_slot": reached, "catch_up_cranks": cranks, "short_side_paid": capital}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("v3", "v0", "upstream"):
        parser.add_argument(name)
    parser.add_argument("--seed", type=int, default=27)
    parser.add_argument("--runs", type=int, default=600)
    args = parser.parse_args()
    v3, v0, upstream = known(args.v3, "v3"), known(args.v0, "v0"), known(args.upstream, "upstream v3")
    m24.fresh_market = fresh_market
    cranks = m24.random_runs(v3, args.runs, 60, args.seed)
    same = cranks["accepted"]
    same["same price again"] += same.pop("own average")                          # M24 counts by slots since the last new price; there is no average here
    new, facts = traders(v3)
    old, _ = traders(v0)
    strip = lambda rows: [{k: v for k, v in row.items() if k != "units"} for row in rows]
    if strip(new) != strip(old):
        raise AssertionError("the v0 and the v3 file differ")
    for row, other in zip(new, old, strict=True):
        row["v0_units"] = other["units"]
    print(json.dumps({"schema": "crust/percolator-oracle-m27-model/v1", "elf": PATCHED, "runtime": f"Solders LiteSVM {m24.solders.__version__}", "seed": args.seed,
                      "random_cranks": cranks, "traders": {**facts, "steps": new}, "upstream_control": traders(upstream, 60)[0]}, indent=1))


if __name__ == "__main__":
    main()
