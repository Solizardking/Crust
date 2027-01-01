"""How many settlements should go in one transaction? The same 48 traders and price changes as M35, with other sizes, and every time kept. In LiteSVM.

    PYTHONPATH=../../.. python batch_sizes.py PATCHED-v3.so > NEW.json

M35 measured one and twelve. Twelve saves the most and has the least room. This measures the sizes between them on the same work, checks that all of them leave
the same bytes, and keeps every single time instead of a middle. Nothing is sent to a network. Run it alone: it takes times.
"""
import json
import os
import platform
import statistics
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "m35")]
import batch                                                                                                        # noqa: E402
from batch import ROUNDS, TRADERS, keeper_load, m24, m27                                                            # noqa: E402

SIZES, TURNS, MOST = (1, 2, 4, 6, 8, 10, 11, 12), 6, 1_400_000


def measure(elf, together):
    """One market: ten price changes, and after each one everybody is settled."""
    life = keeper_load.market(elf, TRADERS)
    life.link.watched = []
    times, units, size, states = [], [], 0, []
    for n in range(ROUNDS):
        life.wait(4, 2, life.source * (101 if n % 2 else 99) // 100)
        before, start = len(life.link.rows), time.perf_counter()
        for first in range(0, TRADERS, together):
            size = max(size, keeper_load.settle_many(life, range(first, min(first + together, TRADERS)))[0])
        times.append(round((time.perf_counter() - start) * 1000, 2))
        units.append([row["units"] for row in life.link.rows[before:]])
        states.append(batch.accounts(life))
    return times, units, size, states


def spread(times):
    times = sorted(times)
    return {"fastest": times[0], "a quarter are faster": times[len(times) // 4], "half are faster": round(statistics.median(times), 2), "three quarters are faster": times[len(times) * 3 // 4], "slowest": times[-1]}


if __name__ == "__main__":
    elf = m27.known(sys.argv[1], "v3")
    measure(elf, 1)                                                         # once to warm up, not counted
    seen = {size: [] for size in SIZES}
    for turn in range(TURNS):
        for size in SIZES if turn % 2 == 0 else reversed(SIZES):            # back and forth, so that a slow minute does not hit one size only
            seen[size].append(measure(elf, size))
    states, rows = seen[1][0][3], []
    for size, runs in seen.items():
        if any(units != runs[0][1] for _, units, _, _ in runs):
            raise SystemExit("the compute units are not the same each time")
        units, times = runs[0][1], [t for run in runs for t in run[0]]
        most = max(u for change in units for u in change)
        rows.append({"settlements in one transaction": size, "transactions for one price change": len(units[0]), "base fee, lamports": len(units[0]) * keeper_load.BASE_FEE,
                     "compute units for one price change, lowest and highest": [min(map(sum, units)), max(map(sum, units))], "most compute units in one transaction": most, "room under the limit, percent": round((MOST - most) / MOST * 100, 1),
                     "bytes of one transaction, most": runs[0][2], "the same bytes in all accounts as one by one": all(run[3] == states for run in runs), "milliseconds for one price change": spread(times), "every time": times})
    print(json.dumps({"schema": "crust/percolator-oracle-m36-batch-sizes/v1", "elf_sha256": m24.sha(elf), "runtime": f"Solders LiteSVM {m24.solders.__version__}", "machine": f"{platform.system()} {platform.machine()}, {os.cpu_count()} cores", "python": platform.python_version(),
                      "traders": TRADERS, "price changes": ROUNDS, "turns": TURNS, "a priority fee": "not measured. It is paid for compute units, and those stay the same", "sizes": rows}, indent=1))
