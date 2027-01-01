"""What settling a price change costs on nine different made-up markets, not only on the one of M35 and M36. In LiteSVM.

    PYTHONPATH=../../.. python workloads.py PATCHED-v3.so > NEW.json

M35 and M36 measured 48 positions of the same size, a price that goes up and down by one percent, and nothing else. Here the sizes differ, there is funding, there
are fees, people trade in between, and the number of traders differs. Each market is played with one settlement in a transaction, and with 4 to 12, and the same
things happen each time. After every price change the book of M34 has to agree with every account, and all sizes must leave the same bytes.

A batch that does not fit is written down as that. Nothing is sent to a network, and no market of ours settles in batches today. Run it alone: it takes times.
"""
import json
import os
import platform
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "m34")]
import economics                                                                                                    # noqa: E402
import keeper_load                                                                                                  # noqa: E402
import lives                                                                                                        # noqa: E402
from economics import ONE, m24, m27                                                                                 # noqa: E402

ROUNDS, SIZES, TURNS, MOST, BASE_FEE = 10, (1, 4, 5, 6, 8, 10, 12), 3, 1_400_000, keeper_load.BASE_FEE
PLAIN = {"traders": 48, "sizes": "the same", "percent": 1, "slots": [4], "funding": 0, "trade fee, parts of 10,000": 5, "account fee, atoms in a slot": 0, "trades between": 0}
MARKETS = {
    "like M35": {},
    "12 traders": {"traders": 12},
    "80 traders": {"traders": 80},
    "very different sizes": {"sizes": "1 to 10,000,000,000"},
    "large price changes": {"percent": 4},
    "funding": {"slots": [2, 3, 7, 11, 40], "funding": 10_000},
    "account fees": {"account fee, atoms in a slot": 50},
    "trades between the price changes": {"trades between": 12},
    "all of it": {"sizes": "1 to 10,000,000,000", "percent": 4, "slots": [2, 3, 7, 11, 40], "funding": 10_000, "account fee, atoms in a slot": 50, "trades between": 12},
}


def spread(numbers):
    """Smallest, a quarter, half, three quarters, 95 percent, largest. Each is a number that was measured."""
    numbers = sorted(numbers)
    at = lambda part: numbers[min(len(numbers) - 1, int(len(numbers) * part))]
    return {"lowest": numbers[0], "a quarter below": at(.25), "half below": at(.5), "three quarters below": at(.75), "95 percent below": at(.95), "highest": numbers[-1]}


def play(elf, name, together):
    """One market. What happens in it comes from its name only, so it is the same for every size of the batches."""
    market, pick = PLAIN | MARKETS[name], random.Random("37:" + name)
    traders = market["traders"]
    for module in (lives, economics):
        module.TRADERS = traders
    life = economics.Life(elf, [10**8 * ONE] * traders, 60 * 10**8, "feed", market["trade fee, parts of 10,000"], market["account fee, atoms in a slot"], 1000, market["funding"])
    life.link.watched = []                                                  # hashing all accounts after every step would be most of the time
    size = lambda: ONE if market["sizes"] == "the same" else int(10 ** pick.uniform(0, 10))
    for side in range(0, traders, 2):
        life.trade(side, side + 1, size())
    life.check("start")
    units, times, states, most, sent = [], [], [], 0, 0
    for n in range(ROUNDS):
        life.wait(pick.choice(market["slots"]), 2, life.source * (100 + market["percent"] * (1 if n % 2 else -1)) // 100)
        late = [side for side in range(traders) if life.book.rows[side]["position"]]
        start = time.perf_counter()
        for first in range(0, len(late), together):
            some = late[first:first + together]
            try:
                fits, used = keeper_load.settle_many(life, some)
            except AssertionError as error:
                if "exceeded CUs" in str(error) or "ComputationalBudget" in str(error):
                    return {"fits": False, "why": "a transaction would use more than 1,400,000 compute units", "at price change": n + 1}, None
                raise
            if used is None:
                return {"fits": False, "why": f"a transaction would have {fits} bytes, and 1,232 is the most"}, None
            most = max(most, fits)
            units.append(used)
        times.append(round((time.perf_counter() - start) * 1000, 2))
        sent += -(-len(late) // together)
        for side in late:
            life.book.rent(side, life.price)
            life.book.settle(side, life.price)
        life.check(f"price change {n + 1}")
        states.append(m24.sha(b"".join(life.link.data(key) for key in [life.market, *(book.pubkey() for _, book, _ in life.desk.traders[:traders])])))
        for _ in range(market["trades between"]):
            buyer, seller = pick.sample(range(traders), 2)
            life.trade(buyer, seller, size())
        if market["trades between"]:
            life.check("trades")
    paid = {"funding paid": life.book.funding["paid"], "account fees": life.book.fees["account"]}
    return {"fits": True, "transactions": sent, "settlements": sum(1 for _ in units) if together == 1 else None, "bytes": most, "units": units, "times": times, "paid": paid}, states


def market(elf, name):
    runs = {together: [play(elf, name, together) for _ in range(TURNS if together in (1, 5) else 1)] for together in SIZES}
    alone, states = runs[1][0]
    rows = []
    for together, done in runs.items():
        first = done[0][0]
        if not first["fits"]:
            rows.append({"settlements in one transaction": together, **first})
            continue
        if any(run["units"] != first["units"] or got != states for run, got in done):
            raise SystemExit(f"{name}, {together}: not the same each time")
        highest = max(first["units"])
        rows.append({"settlements in one transaction": together, "fits": True, "transactions for ten price changes": first["transactions"], "base fee for them, lamports": first["transactions"] * BASE_FEE,
                     "compute units for them": sum(first["units"]), "compute units of one transaction": spread(first["units"]), "room under the limit, percent": round((MOST - highest) / MOST * 100, 1),
                     "bytes of one transaction, most": first["bytes"], "milliseconds for one price change": spread([t for run, _ in done for t in run["times"]])})
    return {"market": name, "settings": PLAIN | MARKETS[name], "settlements": alone["settlements"], "atoms": alone["paid"], "the same bytes in all accounts for every size that fits": True, "sizes": rows}


if __name__ == "__main__":
    elf = m27.known(sys.argv[1], "v3")
    play(elf, "like M35", 1)                                                # once to warm up, not counted
    rows = [market(elf, name) for name in (sys.argv[2:] or MARKETS)]
    print(json.dumps({"schema": "crust/percolator-oracle-m37-workloads/v1", "elf_sha256": m24.sha(elf), "runtime": f"Solders LiteSVM {m24.solders.__version__}", "machine": f"{platform.system()} {platform.machine()}, {os.cpu_count()} cores",
                      "python": platform.python_version(), "price changes in each": ROUNDS, "a priority fee": "not measured. It is paid for compute units", "not covered": ["liquidations", "more than one asset", "a full block", "a real network"],
                      "markets": rows}, indent=1))
