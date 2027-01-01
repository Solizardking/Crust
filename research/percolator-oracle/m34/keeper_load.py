"""How much work is it to keep a market current as it gets more traders? In LiteSVM on this machine, with made-up traders.

    PYTHONPATH=../../.. python keeper_load.py PATCHED-v3.so > NEW.json

After each price change every open position has to be settled by one crank before anybody can open or enlarge a position. This counts those cranks and what
they cost, one per transaction as our keeper does it, and several in one transaction. It changes nothing in the program. Run it alone: it takes times.
"""
import json
import platform
import resource
import statistics
import sys
import time

import economics
import lives
from economics import LOCKED, ONE, m24, m27, signer, u16, u64, writable
from solders.transaction import Transaction

ROUNDS, MOST = 5, 1_400_000                      # price changes for each number of traders; compute units of one transaction
SIZE, BASE_FEE = 1_232, 5_000                    # bytes of one transaction at most; lamports for one signature


def market(elf, traders):
    for module in (lives, economics):
        module.TRADERS = traders
    life = economics.Life(elf, [1_000 * ONE] * traders, 60 * 10**8, "feed", 5, 0, 1000, 0)
    for side in range(0, traders, 2):
        life.trade(side, side + 1, ONE)
    return life


def settle_many(life, sides):
    """Several settlements in one transaction: bytes of it and compute units, or nothing if it does not fit."""
    desk, link = life.desk, life.link
    orders = [*desk.budget, *(desk.crank_instruction(life.feed, side) for side in sides)]
    size = len(bytes(Transaction.new_signed_with_payer(orders, link.payer.pubkey(), [link.payer], link.vm.latest_blockhash())))
    if size > SIZE:
        return size, None
    link.step("settle many", orders)
    return size, link.rows[-1]["units"]


def measure(elf, traders):
    life, units, times, crank = market(elf, traders), [], [], []
    watched, life.link.watched = life.link.watched, []                      # hashing all accounts would be most of the time
    for n in range(ROUNDS):
        life.wait(4, 2, life.source * (101 if n % 2 else 99) // 100)
        crank.append(life.link.rows[-1]["units"])
        if traders > 2:
            life.trade(0, 1, 1, LOCKED)
        for side in range(traders):
            start = time.perf_counter()
            life.touch(side)
            times.append((time.perf_counter() - start) * 1000)
            units.append(life.link.rows[-1]["units"])
        life.trade(0, 1, 1)
    life.link.watched = watched
    total = sum(units) // ROUNDS
    return {"traders": traders, "cranks for one price change": traders + 1, "units of the price crank": max(crank), "units of one settlement": [min(units), max(units)],
            "units for one price change": total + max(crank), "milliseconds of one settlement, half are faster": round(statistics.median(times), 2), "slowest": round(max(times), 2),
            "lamports for one price change": (traders + 1) * BASE_FEE, "bytes of the market account": len(life.link.data(life.market)), "bytes of all trader accounts": traders * len(life.link.data(life.desk.traders[0][1].pubkey()))}


def together(elf):
    """One price change for 32 traders, with more and more settlements in one transaction. Starts a new market for each, so that all do the same work."""
    rows = []
    for count in (1, 2, 4, 8, 12, 16, 24, 32):
        life = market(elf, 32)
        life.wait(4, 2, life.source * 99 // 100)
        try:
            size, units = settle_many(life, range(count))
        except AssertionError as error:
            rows.append({"settlements": count, "units": None, "why": "more compute units than one transaction may use" if "exceeded CUs" in str(error) or "ComputationalBudget" in str(error) else str(error)[:200]})
            break
        if units is None:
            rows.append({"settlements": count, "bytes": size, "units": None, "why": "more bytes than one transaction may have"})
            break
        rows.append({"settlements": count, "bytes": size, "units": units, "lamports for each": BASE_FEE / count})
    return rows


if __name__ == "__main__":
    elf = m27.known(sys.argv[1], "v3")
    rows = [measure(elf, traders) for traders in (2, 4, 8, 16, 32, 64, 80)]
    print(json.dumps({"schema": "crust/percolator-oracle-m34-keeper-load/v1", "elf_sha256": m24.sha(elf), "runtime": f"Solders LiteSVM {m24.solders.__version__}", "machine": platform.machine(),
                      "price_changes_each": ROUNDS, "rows": rows, "several settlements in one transaction": together(elf),
                      "most memory of the whole process, megabytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}, indent=1))
