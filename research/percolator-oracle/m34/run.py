"""Runs every story of this milestone and prints the receipt. About a minute on four cores.

    PYTHONPATH=../../.. python run.py PATCHED-v3.so PATCHED-v0.so UPSTREAM-v0.so > NEW.json

Three exact program files: the two of M27, with the price pause that our test market has, and the unchanged upstream one of M24. M27 refuses every trade
without a price report, so the stories whose price follows a mark run in the upstream file only.
"""
import argparse
from collections import Counter
import hashlib
import json
from multiprocessing import Pool
import platform

import economics
import liquidation
import two
from economics import Different, m24, m27

SCHEMA = "crust/percolator-oracle-m34-economics/v2"                                       # v2 counts runs, different stories and closed markets apart
STORIES = {"feed": lambda elf, seed: economics.live(elf, seed, "feed"), "mark": lambda elf, seed: economics.live(elf, seed, "mark"),
           "liquidation": liquidation.live, "two": two.live}
PLAN = (("feed", "M27 v3", 120), ("feed", "M27 v0", 120), ("mark", "upstream v0", 120), ("liquidation", "M27 v3", 120), ("liquidation", "M27 v0", 120), ("two", "upstream v0", 120))
ENDS = {"feed": "every trader is paid out and the market account is closed", "mark": "every trader is paid out and the market account is closed",
        "liquidation": "the last liquidation, with the market still open", "two": "the last trade, with the market still open"}
ELFS = {}


def known(paths):
    """The three program files, or nothing if one is another file."""
    upstream = open(paths[2], "rb").read()
    if m24.sha(upstream) not in m24.model.ELFS:
        raise SystemExit(f"not the upstream file of M24: {m24.sha(upstream)}")
    ELFS.update({"M27 v3": m27.known(paths[0], "v3"), "M27 v0": m27.known(paths[1], "v0"), "upstream v0": upstream})


def work(job):
    story, program, first, last = job
    out = []
    for n in range(first, last):
        try:
            out.append(STORIES[story](ELFS[program], f"34:{story}:{n}"))
        except (Different, AssertionError) as error:
            raise RuntimeError(f"{story} life {n} in {program}: {str(error)[:900]}") from None
    return story, program, first, out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("elf", nargs=3)
    parser.add_argument("--lives", type=int, help="only so many of each")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    known(args.elf)
    plan = [(story, program, args.lives or lives) for story, program, lives in PLAN]
    with Pool(args.workers) as pool:                # forked, so that every worker has the program files
        done = pool.map(work, [(story, program, n, min(lives, n + 10)) for story, program, lives in plan for n in range(0, lives, 10)], chunksize=1)
    rows = []
    for story, program, lives in plan:
        results = [life for s, p, _, lot in sorted(done, key=lambda d: d[2]) if (s, p) == (story, program) for life in lot]
        answers, counts, sums = (sum((life[k] for life in results), Counter()) for k in ("answers", "counts", "sums"))
        table = {}
        for (name, answer), times in sorted(answers.items()):
            table.setdefault(name, {})[answer] = times
        rows.append({"story": story, "program": program, "runs": len(results), "ends with": ENDS[story], "markets closed": counts["markets closed"], "different": 0, "steps": sum(life["steps"] for life in results),
                     "comparisons": counts.pop("checks"), "what happened": dict(sorted(counts.items())), "sums": dict(sorted(sums.items())), "steps by name and answer": table,
                     "most units in one step": max(life["units"] for life in results), "most left by rounding": max(life["left"] for life in results),
                     "least left by rounding": min(life["left"] for life in results),
                     "states_sha256": hashlib.sha256("".join(life["states"] for life in results).encode()).hexdigest()})
    print(json.dumps({"schema": SCHEMA, "programs": {name: {"sha256": m24.sha(elf), "bytes": len(elf)} for name, elf in ELFS.items()},
                      "runtime": f"Solders LiteSVM {m24.solders.__version__}", "machine": platform.machine(), "python": platform.python_version(), "lifetime_slots": economics.LIFETIME,
                      "totals": {"runs": sum(r["runs"] for r in rows), "different stories": sum({r["story"]: r["runs"] for r in rows}.values()), "runs that closed their market": sum(r["markets closed"] for r in rows),
                                 "steps": sum(r["steps"] for r in rows), "comparisons": sum(r["comparisons"] for r in rows), "different": sum(r["different"] for r in rows)}, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
