"""One settlement in each transaction, or twelve: the same work on the same machine, before and after. In LiteSVM, with made-up traders.

    PYTHONPATH=../../.. python batch.py PATCHED-v3.so > NEW.json

After a price change every position needs a settlement. The simple way is one in each transaction. This measures what sending twelve together would save, which
is the most that fits, and checks that both ways leave every account of the market with the same bytes. It also shows what gets worse. Nothing is sent to a
network. Our Devnet keeper only moves the price and settles no traders, and nothing here changes it.
Run it alone: it takes times.
"""
import json
import platform
import resource
import statistics
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "m34")]
import schedules                                                                                                    # noqa: E402
import keeper_load                                                                                                  # noqa: E402
from economics import m24, m27                                                                                      # noqa: E402

TRADERS, ROUNDS, TOGETHER = 48, 10, 12
NOTHING_NEW = 22


def accounts(life):
    """The bytes of the market and of all traders."""
    link = life.link
    return m24.sha(b"".join(link.data(key) for key in [life.market, *(book.pubkey() for _, book, _ in life.desk.traders[:TRADERS])]))


def measure(elf, together):
    life = keeper_load.market(elf, TRADERS)
    life.link.watched = []                                                  # hashing all accounts would be most of the time
    seconds, processor, units, sent, size, states = [], [], [], 0, 0, []
    for n in range(ROUNDS):
        life.wait(4, 2, life.source * (101 if n % 2 else 99) // 100)
        before, start, own = len(life.link.rows), time.perf_counter(), time.process_time()
        for first in range(0, TRADERS, together):
            size = max(size, keeper_load.settle_many(life, range(first, first + together))[0])
        seconds.append(time.perf_counter() - start)
        processor.append(time.process_time() - own)
        units.append(sum(row["units"] for row in life.link.rows[before:]))
        sent += len(life.link.rows) - before
        states.append(accounts(life))
    return {"settlements in one transaction": together, "transactions for one price change": sent // ROUNDS, "lamports for one price change": sent // ROUNDS * keeper_load.BASE_FEE,
            "compute units for one price change": [min(units), max(units)], "most compute units in one transaction": max(row["units"] for row in life.link.rows[-sent // ROUNDS:]),
            "bytes of one transaction, most": size, "milliseconds for one price change": {"half are faster": round(statistics.median(seconds) * 1000, 1), "fastest": round(min(seconds) * 1000, 1), "slowest": round(max(seconds) * 1000, 1)},
            "processor milliseconds, half are faster": round(statistics.median(processor) * 1000, 1)}, states


def one_is_done(elf, done):
    """Somebody else has settled one of the twelve just before. What happens to the other eleven?"""
    life = keeper_load.market(elf, TRADERS)
    life.wait(4, 2, life.source * 99 // 100)
    life.touch(done)
    before, desk, link = accounts(life), life.desk, life.link
    orders = [*desk.budget, *(desk.crank_instruction(life.feed, side) for side in range(TOGETHER))]
    try:
        link.step("settle many", orders)
        return {"answer": "done", "all twelve are settled": all(not late(life, side) for side in range(TOGETHER))}
    except AssertionError as error:
        if error.args[0][1] != NOTHING_NEW:
            raise
    unchanged = accounts(life) == before
    size, units = keeper_load.settle_many(life, [side for side in range(TOGETHER) if side != done])
    return {"answer": f"refused, {NOTHING_NEW}", "nobody is settled": unchanged, "the other eleven without it": {"bytes": size, "units": units, "all are settled": all(not late(life, side) for side in range(TOGETHER))}}


def late(life, side):
    row = schedules.leg(life, side)
    return row["now"][0] != row["k"]


if __name__ == "__main__":
    elf = m27.known(sys.argv[1], "v3")
    measure(elf, 1)                                                         # once to warm up, not counted
    rows = []
    # Taking turns, so that a slower moment of the machine does not hit only one of them.
    runs = [(together, *measure(elf, together)) for _ in range(3) for together in (1, TOGETHER)]
    same = all(states == runs[0][2] for *_, states in runs)
    print(json.dumps({"schema": "crust/percolator-oracle-m35-batch/v1", "elf_sha256": m24.sha(elf), "runtime": f"Solders LiteSVM {m24.solders.__version__}", "machine": platform.machine(), "python": platform.python_version(),
                      "traders": TRADERS, "price_changes_each": ROUNDS, "before": [row for together, row, _ in runs if together == 1], "after": [row for together, row, _ in runs if together != 1],
                      "the same bytes in all accounts after every price change": same, "if one of the twelve is settled already": {"and it is the first": one_is_done(elf, 0), "and it is the sixth": one_is_done(elf, 5)},
                      "most memory of the whole process, megabytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}, indent=1))
