"""Recorded public prices through M27's program, to see how much of the time its market would be open with each source.

    python sources.py --elf PATCHED-V3.so > sources.json

LiteSVM gets the real account bytes, slot and Clock of each read. The operator cranks every 2, 8, 20 or 40 seconds with an empty portfolio,
as in M27, and two traders hold a position. At each read a trade of one unit is tried without keeping it. The market is open when it passes.
"""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("m27_compare", HERE.parent / "m27" / "compare.py")
compare = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(compare)
positions, m24, Account, Message, Transaction = compare.positions, compare.m24, compare.Account, compare.Message, compare.Transaction
from solders.pubkey import Pubkey                                                                                   # noqa: E402

RECORDS = {"chainlink-devnet": HERE / "chainlink-devnet.json", "pyth-mainnet": HERE / "pyth-mainnet.json"}
FEED_NUMBER = bytes.fromhex("ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d")
CRANKS_IN_ONE, MAX_AGE = 20, 30
KEY, INVALID_PRICE = 29, 26


def reads(record):
    data = None
    for slot, now, changed in record["rows"]:
        data = bytes.fromhex(changed) if changed else data
        yield slot, now, data


def published(data):
    return struct.unpack_from("<I", data, 208)[0] if len(data) == 248 else struct.unpack_from("<q", data, 93)[0]


def price_e6(data):
    if len(data) == 248:
        return int.from_bytes(data[216:232], "little", signed=True) // 10 ** (data[138] - 6)
    price, _, exponent = struct.unpack_from("<qQi", data, 73)
    return price // 10 ** (-exponent - 6)


def configure(record):
    """M27's instruction. For Chainlink it has the address of the account where Pyth has its feed number."""
    data = bytearray(positions.configure(bytes.fromhex(compare.ABI["configure_hex"])))
    if data[68:100] != FEED_NUMBER:
        raise ValueError("the feed is not where it was")
    if record["store"] != str(m24.RECEIVER):
        data[68:100] = bytes(Pubkey.from_string(record["feed"]))
    return bytes(data)


class Link(compare.Vm):
    def try_only(self, name, instructions, *signers, expect=None):
        self.vm.expire_blockhash()
        blockhash = self.vm.latest_blockhash()
        self.tried = m24.error(self.vm.simulate_transaction(Transaction([self.payer, *signers], Message.new_with_blockhash(instructions, self.payer.pubkey(), blockhash), blockhash)))


def opened(elf, record):
    """The market with the recorded account as its feed, set up at the first read whose price is young enough, two funded traders and an empty portfolio for the operator."""
    payer, market, mint, keeper, *people = compare.keys(10)
    link, feed, store = Link(elf, [payer]), Pubkey.from_string(record["feed"]), Pubkey.from_string(record["store"])
    link.watched = [market.pubkey(), keeper.pubkey(), *(key.pubkey() for key in people)]
    desk = positions.Desk(link, m24.WRAPPER, market.pubkey(), mint.pubkey(), [tuple(people[:3]), tuple(people[3:])])

    def at(slot, now, data):
        link.clock(slot, now)
        link.vm.set_account(feed, Account(10**7, data, store, False, 0))
    all_reads = list(reads(record))
    while all_reads[0][1] - published(all_reads[0][2]) > MAX_AGE:
        all_reads.pop(0)
    at(*all_reads[0])
    new = lambda key, size, owner: positions.create_account(positions.CreateAccountParams(from_pubkey=payer.pubkey(), to_pubkey=key.pubkey(), lamports=link.rent(size), space=size, owner=owner))
    link.step("mint", [new(mint, 82, positions.TOKEN), compare.Instruction(positions.TOKEN, bytes([20, 6]) + bytes(payer.pubkey()) + b"\0", [positions.writable(mint.pubkey())])], mint)
    link.step("market account", [new(market, compare.ABI["market_bytes"], m24.WRAPPER)], market)
    admin, group = positions.signer(payer.pubkey()), positions.writable(market.pubkey())
    desk.call("init market", bytes.fromhex(compare.ABI["init_hex"]), [admin, group, positions.readonly(mint.pubkey())])
    desk.call("feed", configure(record), [admin, group, positions.readonly(feed)])
    desk.open_accounts(10**9)
    desk.open_keeper(keeper)
    desk.configure_exit()
    return link, desk, feed, store, at, all_reads


def run(elf, record, every):
    link, desk, feed, _, at, all_reads = opened(elf, record)
    answers, refused_cranks, ages, cranks, sent, worked, traded, real = Counter(), Counter(), [], 0, 0, None, False, link.step
    for slot, now, data in all_reads:
        at(slot, now, data)
        ages.append(now - published(data))
        if worked is None or now - worked >= every:
            worked = now
            while desk.priced_at() < slot or desk.price() != price_e6(data):
                lag = slot - desk.priced_at()
                count = max(1, min(CRANKS_IN_ONE, lag // 4))
                try:
                    real("cranks", [*desk.budget, *[desk.crank_instruction(feed, 2, slot)] * count])
                except AssertionError as refused:                                 # the program refused this report, so the operator tries the next one
                    refused_cranks[str(refused.args[0][1])] += 1
                    break
                cranks, sent = cranks + count, sent + 1
        if not traded and desk.price() == price_e6(data):
            desk.trade("open 10 units", 10)
            traded = True
        link.step = link.try_only
        desk.trade("would a trade pass?", 1)
        link.step = real
        answers["open" if link.tried is None else str(link.tried)] += 1
    asked = len(all_reads)
    return {"operator_every_seconds": every, "reads": asked, "seconds": all_reads[-1][1] - all_reads[0][1], "slots": all_reads[-1][0] - all_reads[0][0],
            "answers": dict(sorted(answers.items())), "open_percent": round(100 * answers["open"] / asked, 1), "cranks": cranks, "crank_transactions": sent, "refused_crank_transactions": dict(sorted(refused_cranks.items())),
            "most_units_in_a_transaction": max(row["units"] for row in link.rows if row["name"] == "cranks"), "age_seconds": {"least": min(ages), "most": max(ages)}}


def refusals(elf, record):
    """What the program does with an account that is not what it should be. The market already has a position and a good price."""
    link, desk, feed, store, at, all_reads = opened(elf, record)
    slot, now, data = all_reads[0]
    desk.trade("open 10 units", 10)
    crank = lambda name, bad, owner=store, account=feed, later=1, expect=None: (
        at(slot + 4, now + later, data), link.vm.set_account(account, Account(10**7, bytes(bad), owner, False, 0)),
        link.step(name, [*desk.budget, desk.crank_instruction(account, 2, slot + 4)], expect=expect))
    put = lambda at_, form, value: data[:at_] + struct.pack(form, value) + data[at_ + struct.calcsize(form):]
    first = len(link.rows)
    crank("another owner", data, owner=positions.TOKEN, expect="IllegalOwner")
    crank("a copy at another address", data, account=compare.keys(12)[-1].pubkey(), expect=KEY)
    crank("another kind of account", put(0, "<B", data[0] ^ 1), expect=INVALID_PRICE)
    crank("too short", data[:-1], expect="InvalidAccountData")
    crank("a price of zero", data[:216] + bytes(16) + data[232:], expect=INVALID_PRICE)
    crank("a negative price", data[:216] + (-1).to_bytes(16, "little", signed=True) + data[232:], expect=INVALID_PRICE)
    crank("one second in the future", put(208, "<I", now + 2), expect=positions.STALE)
    crank("an older report than the last one", put(208, "<I", published(data) - 1), expect=positions.STALE)
    crank("another price with the same time", data[:216] + (int.from_bytes(data[216:232], "little") + 100).to_bytes(16, "little") + data[232:], expect=INVALID_PRICE)
    crank("the report when it is 31 seconds old", data, later=published(data) + 31 - now, expect=positions.STALE)
    crank("the report when it is 30 seconds old", data, later=published(data) + 30 - now)
    link.clock(slot + 4, published(data) + 31)
    desk.trade("trade when the price in force is 31 seconds old", 1, positions.STALE)
    desk.reduce("reduce alone then", 1, positions.LOCKED)
    link.clock(slot + 4, published(data) + 30)
    desk.trade("trade when it is 30 seconds old", 1)
    return [{"name": row["name"], "answer": row["error"]} for row in link.rows[first:]]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--elf", required=True)
    args = parser.parse_args()
    elf, texts = compare.known(args.elf, "v3"), {name: path.read_bytes() for name, path in RECORDS.items()}
    records = {name: json.loads(text) for name, text in texts.items()}
    print(json.dumps({"schema": "crust/percolator-oracle-m28-replay/v1", "elf": compare.PATCHED["v3"], "runtime": f"Solders LiteSVM {m24.solders.__version__}",
                      "refusals": refusals(elf, records["chainlink-devnet"]),
                      "sources": {name: {"record_sha256": m24.sha(texts[name]), "runs": [run(elf, record, every) for every in (2, 8, 20, 40)]} for name, record in records.items()}}, indent=1))


if __name__ == "__main__":
    main()
