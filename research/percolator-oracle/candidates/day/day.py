"""The reading of `observe.py` for a whole day, on a timetable that is published before it begins.

    python day.py run plan.json rows.jsonl             reads only, no key. Started again after a stop, it goes on with the next planned read
    python day.py finish plan.json rows.jsonl          no network: the complete timetable, in the form that observe.py reads
    python day.py receipt plan.json rows.jsonl         no network: how often, how old, how long without, for the day and for each hour
    python day.py compare plan.json ROWS PLAN ROWS     no network: what two servers said about the same price

A planned read that is not in `rows.jsonl` was not made. It counts as not fresh, whatever the reason was.
"""
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import observe  # noqa: E402

SCHEMA = "crust/percolator-oracle-day-plan/v1"


def planned(path):
    plan = json.loads(Path(path).read_text())
    if plan["schema"] != SCHEMA or plan["accounts"] != observe.WATCHED or plan["every_seconds"] < 10 or plan["network"] != observe.MAINNET:
        raise SystemExit("not a plan for these accounts")
    return plan


def run(plan, rows):
    observe.SERVER, begin, every = plan["server"], plan["begins_unix"], plan["every_seconds"]
    time.sleep(max(0, begin - 20 - time.time()))
    genesis, last = observe.ask("getGenesisHash"), [None] * len(observe.WATCHED)
    if genesis != plan["network"]:
        raise SystemExit("another network")
    done = max((r[0] for r in read_rows(rows)), default=-1)
    with open(rows, "a") as out:
        while (n := max(done + 1, int(-(-(time.time() - begin) // every)))) < plan["planned_reads"]:
            time.sleep(max(0, begin + n * every - time.time()))
            try:
                slot, now, accounts = observe.read()
                row = [n, slot, now, *([a[0], a[1].hex()] if a and a != b else a and "same" for a, b in zip(accounts, last))]
                last = accounts
            except (OSError, ValueError, KeyError, TypeError) as error:
                row = [n, None, f"{type(error).__name__} {getattr(error, 'code', '')}".strip()]
            out.write(json.dumps(row, separators=(",", ":")) + "\n")
            out.flush()
            done = n


def read_rows(path):
    """Every complete line. A line cut off by a stop is not a read."""
    path = Path(path)
    lines = path.read_text().split("\n")[:-1] if path.exists() else []
    return [json.loads(line) for line in lines if line.startswith("[") and line.endswith("]")]


def finish(plan, rows):
    found = {r[0]: r for r in read_rows(rows)}
    if set(found) - set(range(plan["planned_reads"])):
        raise SystemExit("a read that was not planned")
    full = [found.get(n, [n, None, "not made"]) for n in range(plan["planned_reads"])]
    head = {"schema": f"{observe.SCHEMA}-reading/v1", "genesis": plan["network"], "server": plan["server"], "commitment": "confirmed", "accounts": observe.WATCHED, "began_unix": plan["begins_unix"],
            "every_seconds": plan["every_seconds"], "planned_reads": plan["planned_reads"], "columns": ["number", "slot or null", "Clock unix_timestamp, or why there is none", *(f"{s}: [owner, account data], same, or null" for s in observe.WATCHED)], "rows": full}
    return (json.dumps(head, separators=(",", ":")).replace("],[", "],\n[") + "\n").encode()


def longest(good):
    most = now = 0
    for g in good:
        now = 0 if g else now + 1
        most = max(most, now)
    return most


def receipt(plan, rows):
    raw = finish(plan, rows)
    reading, seen = observe.typed_rows(raw)
    fresh = {s: [not isinstance(row.get(s), (str, type(None))) and row[s].fresh for row in seen] for s in observe.WATCHED}
    ages = {s: [row[s].age if not isinstance(row.get(s), (str, type(None))) else None for row in seen] for s in observe.WATCHED}
    both, every, hour = [all(f) for f in zip(*fresh.values())], plan["every_seconds"], 3600 // plan["every_seconds"]
    whys = [r[2] for r in reading["rows"] if r[1] is None]
    return {**observe.receipt(raw), "schema": "crust/percolator-oracle-day/v1", "server": plan["server"], "reads_without_an_answer": {w: whys.count(w) for w in sorted(set(whys))},
            "age_at_most": {s: {f"{p}%": observe.at_most(a, p) for p in (50, 90, 95, 99)} for s, a in ages.items()},
            "longest_without_seconds": {**{s: longest(f) * every for s, f in fresh.items()}, "two fresh prices": longest(both) * every},
            "each_hour": [{"from": h * hour, **{s: sum(f[h * hour:(h + 1) * hour]) for s, f in fresh.items()}, "both": sum(both[h * hour:(h + 1) * hour])} for h in range(-(-len(seen) // hour))]}


def compare(one, two):
    """For every price time that both servers showed: were the account bytes the same?"""
    def told(plan, rows):
        last, out = {}, {}
        for _, slot, _, *accounts in json.loads(finish(plan, rows))["rows"]:
            for source, got in zip(observe.WATCHED, accounts if slot is not None else ()):
                last[source] = last.get(source) if got == "same" else got
                if last[source]:
                    try:
                        price = observe.typed(plan["network"], observe.WATCHED[source], last[source][0], bytes.fromhex(last[source][1]), slot, slot)
                    except observe.Refused:
                        continue
                    out.setdefault((source, price.published), set()).add((price.price, price.confidence))
        return out
    a, b = told(*one), told(*two)
    return {source: {"prices seen at both": len(same := [k for k in a if k in b and k[0] == source]), "different": sum(a[k] != b[k] for k in same)} for source in observe.WATCHED}


if __name__ == "__main__":
    what, *rest = sys.argv[1:] or [""]
    if what not in ("run", "finish", "receipt", "compare") or len(rest) != (4 if what == "compare" else 2):
        raise SystemExit(__doc__)
    plan = planned(rest[0])
    if what == "run":
        run(plan, rest[1])
    elif what == "finish":
        sys.stdout.buffer.write(finish(plan, rest[1]))
    else:
        print(json.dumps(receipt(plan, rest[1]) if what == "receipt" else compare((plan, rest[1]), (planned(rest[2]), rest[3])), indent=1))
