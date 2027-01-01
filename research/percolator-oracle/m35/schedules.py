"""One market story, settled in many different ways, in the exact program files. All made up.

    PYTHONPATH=../../.. python schedules.py PATCHED-v3.so PATCHED-v0.so UPSTREAM-v0.so > NEW.json

Four traders open positions, and then the price moves and funding flows for a while. Every story is played several times, and each time other traders are
settled at other moments. All numbers come from the program's own accounts: the indexes at each settlement, and what each trader got in the end. Then the
definitions of ``Schedules.lean`` have to come to the same result from those indexes. Nothing uses a network, and the tokens are test tokens.
"""
import argparse
from collections import Counter
import hashlib
from itertools import permutations
import json
from multiprocessing import Pool
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "m34"))
import economics                                                                                                    # noqa: E402
from economics import Different, ONE, m24, m27                                                                      # noqa: E402
import lives                                                                                                        # noqa: E402

SCHEMA = "crust/percolator-oracle-m35-schedules/v1"
TRADERS, WAYS = economics.TRADERS, ("never before the end", "after every change", "sometimes", "sometimes", "each trader at a different pace", "one trader all the time")
PLAN = (("feed", "M27 v3"), ("feed", "M27 v0"), ("mark", "upstream v0"))
NOTHING_NEW = 22                                 # the refusal when a settlement would change nothing
A_BASIS, K_SNAP, F_SNAP = (lives.LEG + at for at in (30, 46, 62))                                # in a portfolio account
ELFS = {}


def leg(life, side):
    """What the program keeps about one position, and the market's two indexes for that side now."""
    data = life.link.data(life.desk.traders[side][1].pubkey())
    number = lambda at: int.from_bytes(data[at:at + 16], "little", signed=True)
    row = life.stored(side)
    name = "long" if row["position"] > 0 else "short"
    return {"size": abs(row["position"]), "side": 1 if row["position"] > 0 else -1, "d": number(A_BASIS) * ONE, "k": number(K_SNAP), "f": number(F_SNAP), "has": row["capital"] + row["gain"],
            "now": (life.field(f"asset.k_{name}", True), life.field(f"asset.f_{name}_num", True))}


def play(elf, seed, kind, way):
    """The story ``seed``, settled the way ``way``. What happens in the market does not depend on the way."""
    pick, when = random.Random(f"35:{kind}:{seed}"), random.Random(f"35:{kind}:{seed}:{way}")
    move, funding = 1000 if kind == "feed" else pick.choice((1, 5, 20)), pick.choice((100, 3_000, 10_000))
    life = economics.Life(elf, [10**8 * ONE] * TRADERS, pick.randrange(20 * 10**8, 300 * 10**8), kind, 0, 0, move, funding)
    # Some stories begin in a market that has moved before.
    for _ in range(pick.choice((0, 2))):
        life.wait(4, 4, life.source * pick.randrange(960, 1042) // 1000 if kind == "feed" else None)
    for _ in range(pick.randrange(2, 6)):
        buyer, seller = pick.sample(range(TRADERS), 2)
        life.trade(buyer, seller, pick.choice((pick.randrange(1, 1000), pick.randrange(1, 10**7), pick.randrange(10**7, 10**10))))
    begin = [leg(life, side) for side in range(TRADERS)]
    who = [side for side in range(TRADERS) if begin[side]["size"]]
    moments, again = {side: [] for side in who}, Counter()

    def settle(side):
        row = leg(life, side)
        now = row["now"]
        if now[0] == row["k"] and 0 <= row["size"] * (now[1] - row["f"]) < row["d"]:
            # ``nothing_new`` in Lean: less than one atom of funding waits, and the price is the same. Then the program only renews its look at the account,
            # or refuses if that is new as well.
            before = life.stored(side)
            if kind == "feed":
                current = life.current(side)
                life.desk.crank("settle again", life.feed, side=side, expect=NOTHING_NEW if current else None)
                again["refused" if current else "done, nothing changed"] += 1
                after = leg(life, side)
                if (before, row["k"], row["f"]) != (life.stored(side), after["k"], after["f"]):
                    raise Different("something changed", before, life.stored(side))
            return
        life.touch(side)
        moments[side].append(now)

    pace = {"never before the end": [0] * 4, "after every change": [1] * 4, "sometimes": [0.4] * 4, "each trader at a different pace": [0, 0.15, 0.5, 1], "one trader all the time": [1, 0, 0, 0]}[WAYS[way]]
    for _ in range(pick.randrange(6, 30)):
        slots = pick.choice((1, 2, 3, 7, 11) if kind == "feed" else (1, 2, 3, 4, 9, 24))
        if kind == "feed":
            life.wait(slots, pick.randrange(1, 25), life.source * pick.randrange(960, 1042) // 1000)
        else:
            life.wait(slots, slots, life.mark * pick.randrange(970, 1031) // 1000 if pick.random() < 0.5 else None)
        order = [side for side in who if when.random() < pace[side]]
        when.shuffle(order)
        for side in order:
            settle(side)
    market = [life.field(name, True) for name in ("asset.k_long", "asset.k_short", "asset.f_long_num", "asset.f_short_num")]
    last = list(who)
    when.shuffle(last)
    for side in last:
        settle(side)
    life.check("the end")
    rows = []
    for side in who:
        a, b = begin[side], leg(life, side)
        if (a["size"], a["side"], a["d"]) != (b["size"], b["side"], b["d"]):
            raise Different("the position changed", a, b)
        rows.append({"side": a["side"], "size": a["size"], "d": a["d"], "k": a["k"], "f": a["f"], "moments": moments[side], "last": b["now"], "got": b["has"] - a["has"], "k_end": b["k"], "f_end": b["f"]})
    return {"market": market, "rows": rows, "steps": len(life.link.rows), "again": again}


# ---- the same rule once more, and rules that are wrong on purpose

def up(number, part):
    return -(-number // part)


def toward_zero(number, part):
    return number // part if number >= 0 else -(-number // part)


def rule(row, funding_waits=True, price_waits=False, floor=lambda n, d: n // d, together=False, step=up):
    size, d, k, f, got = row["size"], row["d"], row["k"], row["f"], 0
    for now_k, now_f in row["moments"]:
        if together:
            got, k, f = got + floor(size * (now_k - k + now_f - f), d), now_k, now_f
            continue
        price, funding = floor(size * (now_k - k), d), floor(size * (now_f - f), d)
        got, k = got + price + funding, k + step(price * d, size) if price_waits else now_k
        f = f + step(funding * d, size) if funding_waits else now_f
    return got, k, f


WRONG = {"what is too small for funding is lost": {"funding_waits": False}, "what is too small for the price waits too": {"price_waits": True}, "rounded toward zero": {"floor": toward_zero},
         "rounded up": {"floor": up}, "price and funding rounded together": {"together": True}, "the funding index stops too early": {"step": lambda n, d: n // d}}


def lean(rows):
    """What ``Schedules.lean`` says, with its proofs checked first. Nothing is compared if the file is not accepted."""
    program = shutil.which("lean")
    if not program:
        raise SystemExit("lean is not installed, NOT RUN")
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        for name in ("Schedules.lean", "Replay.lean"):
            shutil.copy(HERE / name, folder / name)
        checked = subprocess.run([program, "-DwarningAsError=true", "-o", "Schedules.olean", "Schedules.lean"], cwd=folder, capture_output=True, text=True)
        if checked.returncode or "sorryAx" in checked.stdout:
            raise SystemExit(checked.stdout + checked.stderr)
        lines = "".join(" ".join(map(str, [row["d"], row["size"], row["k"], row["f"], *(n for moment in row["moments"] for n in moment)])) + "\n" for row in rows)
        ran = subprocess.run([program, "--run", "Replay.lean"], cwd=folder, input=lines, capture_output=True, text=True, env=os.environ | {"LEAN_PATH": str(folder)}, check=True)
    return [tuple(map(int, line.split())) for line in ran.stdout.splitlines()], [line for line in checked.stdout.splitlines() if line]


def dust(row):
    """The bound of ``little_is_left`` for one account."""
    return row["d"] - 1 + len(row["moments"]) * (row["d"] - 1 + row["size"] - 1)


def work(job):
    kind, program, story = job
    try:
        return kind, program, story, [play(ELFS[program], story, kind, way) for way in range(len(WAYS))]
    except (Different, AssertionError) as error:
        raise RuntimeError(f"{kind} story {story} in {program}: {str(error)[:900]}") from None


def receipt(done):
    rows = [row for *_, ways in done for way in ways for row in way["rows"]]
    answers, axioms = lean(rows)
    if len(answers) != len(rows):
        raise Different("Lean answered", len(answers), "of", len(rows))
    same = [answer == (row["got"], row["k_end"], row["f_end"]) == rule(row) for answer, row in zip(answers, rows)]
    table = []
    for kind, program in PLAN:
        mine = [ways for k, p, _, ways in done if (k, p) == (kind, program)]
        for ways in mine:
            if any(way["market"] != ways[0]["market"] for way in ways):
                raise Different("the market itself went another way", [way["market"] for way in ways])
            # The theorem's premise: what the long side has in an index, the short side has the other way around.
            if ways[0]["market"][0] != -ways[0]["market"][1] or ways[0]["market"][2] != -ways[0]["market"][3]:
                raise Different("the two sides are not each other's opposite", ways[0]["market"])
        totals = [sum(row["got"] for row in way["rows"]) for ways in mine for way in ways]
        spread, later = Counter(), 0
        for ways in mine:
            for accounts in zip(*(way["rows"] for way in ways)):
                got = [row["got"] for row in accounts]
                spread[max(got) - min(got)] += 1
                for a, b in permutations(accounts, 2):
                    later += 1
                    if b["got"] > a["got"] + len(a["moments"]) + 1:
                        raise Different("two schedules differ by more than the theorem allows", a, b)
        for ways in mine:
            for way in ways:
                # ``everybody``: all positions were opened at the same indexes, and this is what rounding took from all traders together.
                taken = sum(row["size"] * (row["last"][0] - row["k"] + row["last"][1] - row["f"]) - row["d"] * row["got"] for row in way["rows"])
                if not 0 <= taken <= sum(dust(row) for row in way["rows"]):
                    raise Different("rounding took another amount than the theorem allows", taken)
        if max(totals) > 0:
            raise Different("a schedule made money", max(totals))
        table.append({"market": kind, "program": program, "stories": len(mine), "times played": len(totals), "steps": sum(way["steps"] for ways in mine for way in ways),
                      "accounts": sum(len(way["rows"]) for ways in mine for way in ways), "settlements": sum(len(row["moments"]) for ways in mine for way in ways for row in way["rows"]),
                      "nothing new to settle": dict(sorted(sum((way["again"] for ways in mine for way in ways), Counter()).items())), "two ways compared": later, "atoms between the best and the worst way, and for how many traders": {str(k): spread[k] for k in sorted(spread)},
                      "all traders together, atoms": {"most": max(totals), "least": min(totals)},
                      "results_sha256": hashlib.sha256(json.dumps(mine, sort_keys=True).encode()).hexdigest()})
    return {"schema": SCHEMA, "programs": {name: {"sha256": m24.sha(elf), "bytes": len(elf)} for name, elf in ELFS.items()}, "runtime": f"Solders LiteSVM {m24.solders.__version__}",
            "machine": platform.machine(), "python": platform.python_version(), "ways": list(WAYS), "rows": table,
            "lean": {"source_sha256": hashlib.sha256((HERE / "Schedules.lean").read_bytes()).hexdigest(), "axioms": axioms,
                     "accounts computed": len(rows), "same as the program": sum(same), "different": len(same) - sum(same)},
            "wrong rules, and for how many accounts they differ": {name: {"money": sum(rule(row, **change)[0] != row["got"] for row in rows), "money or indexes": sum(rule(row, **change) != (row["got"], row["k_end"], row["f_end"]) for row in rows)}
                                                                    for name, change in WRONG.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("elf", nargs=3)
    parser.add_argument("--stories", type=int, default=60)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    import run
    run.known(args.elf)
    ELFS.update(run.ELFS)
    with Pool(args.workers) as pool:
        done = pool.map(work, [(kind, program, story) for kind, program in PLAN for story in range(args.stories)], chunksize=1)
    print(json.dumps(receipt(done), indent=1))


if __name__ == "__main__":
    main()
