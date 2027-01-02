"""A price watch that survives a stop, and says exactly what it did not see.

    python watch.py run PLAN LOG                  reads only, no key. Started again after a stop, it goes on with the next planned read
    python watch.py check PLAN LOG                no network: is the log still the one that was written?
    python watch.py report PLAN LOG [UNIX]        no network: the whole report, as of that time. Without one: as of the last line of the log
    python watch.py finish PLAN LOG               no network: the same timetable that ../day/day.py makes

PLAN and the reads in LOG have the form of ../day/day.py, so that its `receipt` reads a LOG of this tool as it is. New here are the marks: one at each start and one after every 60 reads. A
mark holds the SHA-256 of everything above it. Nothing is ever written over. Whoever has one old mark can tell if anything above it was changed later.
"""
import fcntl
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "day"))
import day                                                                   # noqa: E402
from day import observe                                                      # noqa: E402

SCHEMA, WINDOW, MARK_EVERY = "crust/price-watch/v1", 3600, 60
STATES = ("two fresh prices that agree", "two fresh prices, too far apart", *(f"only {s} fresh" for s in observe.WATCHED), "no fresh price", "no answer", "not made", "not due yet")


def plan_sha(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def lines(raw):
    """Every complete line with the place where it begins: a row (list), a mark (dict), or None for a line that a stop cut off."""
    at, out = 0, []
    for line in raw.split(b"\n")[:-1]:
        try:
            got = json.loads(line)
        except ValueError:
            got = None
        out.append((at, got if isinstance(got, (list, dict)) else None))
        at += len(line) + 1
    return out


def check(plan, raw):
    """The rows and marks of an honest log. Anything else stops here."""
    rows, marks, last = [], [], -1
    for at, got in lines(raw):
        if isinstance(got, dict):
            if got.get("sha256") != hashlib.sha256(raw[:at]).hexdigest():
                raise SystemExit(f"something above the mark after read {got.get('after')} was changed")
            if got.get("plan") != plan_sha(plan) or got.get("after") != last:
                raise SystemExit("a mark of another plan, or in another place")
            marks.append(got)
        elif got is not None:
            if not marks or type(got[0]) is not int or not last < got[0] < plan["planned_reads"]:
                raise SystemExit("a read without a start, twice, out of order, or not planned")
            last = got[0]
            rows.append(got)
    return rows, marks


def run(plan, path, read=None, clock=time.time, sleep=time.sleep, name=None, stop=lambda n: False):
    """`read`, `clock`, `sleep` and `stop` are there for the tests."""
    observe.SERVER, begin, every = plan["server"], plan["begins_unix"], plan["every_seconds"]
    sleep(max(0, begin - 20 - clock()))
    if (name or (lambda: observe.ask("getGenesisHash")))() != plan["network"]:
        raise SystemExit("another network")
    with open(path, "ab+") as log:
        try:
            fcntl.flock(log, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit("another watch writes to this file") from None
        log.seek(0)
        raw = log.read()
        torn = len(raw) - (raw.rfind(b"\n") + 1)
        if torn:                                                              # a stop cut the last line off. It stays, and the next one begins on its own line
            log.write(b"\n")
            raw += b"\n"
        rows, _ = check(plan, raw)
        so_far, done = hashlib.sha256(raw), rows[-1][0] if rows else -1

        def put(what):
            line = (json.dumps(what, separators=(",", ":")) + "\n").encode()
            log.write(line)
            log.flush()
            so_far.update(line)

        def mark(kind):
            put({"mark": kind, "after": done, "at": int(clock()), "plan": plan_sha(plan), "sha256": so_far.hexdigest(), **({"cut off bytes": torn} if kind == "start" else {})})
            os.fsync(log.fileno())
        mark("start")
        last, made = [None] * len(observe.WATCHED), 0
        while (n := max(done + 1, int(-(-(clock() - begin) // every)))) < plan["planned_reads"]:
            sleep(max(0, begin + n * every - clock()))
            if stop(n):
                return
            try:
                slot, now, accounts = (read or observe.read)()
                row = [n, slot, now, *([a[0], a[1].hex()] if a and a != b else a and "same" for a, b in zip(accounts, last))]
                last = accounts
            except (OSError, ValueError, KeyError, TypeError) as error:
                row = [n, None, f"{type(error).__name__} {getattr(error, 'code', '')}".strip()]
            put(row)
            done, made = n, made + 1
            if made % MARK_EVERY == 0:
                mark("reads")
        mark("end")


def finish(plan, raw):
    found = {r[0]: r for r in check(plan, raw)[0]}
    full = [found.get(n, [n, None, "not made"]) for n in range(plan["planned_reads"])]
    head = {"schema": f"{observe.SCHEMA}-reading/v1", "genesis": plan["network"], "server": plan["server"], "commitment": "confirmed", "accounts": observe.WATCHED, "began_unix": plan["begins_unix"],
            "every_seconds": plan["every_seconds"], "planned_reads": plan["planned_reads"], "columns": ["number", "slot or null", "Clock unix_timestamp, or why there is none", *(f"{s}: [owner, account data], same, or null" for s in observe.WATCHED)], "rows": full}
    return (json.dumps(head, separators=(",", ":")).replace("],[", "],\n[") + "\n").encode()


def spread(numbers):
    """Of the values that were there, and never of the whole time."""
    return {"values": len(numbers), **{k: round(v, 2) if numbers else None for k, v in (("half", observe.at_most(numbers, 50)), ("95%", observe.at_most(numbers, 95)), ("most", max(numbers)))}} if numbers else \
        {"values": 0, "half": None, "95%": None, "most": None}


def report(plan, raw, at=None):
    """Every planned read is in exactly one state. Percentages are of the reads that were due, and the number that were due stands next to them."""
    rows, marks = check(plan, raw)
    begin, every, planned = plan["begins_unix"], plan["every_seconds"], plan["planned_reads"]
    at = at if at is not None else max([m["at"] for m in marks] + [begin + r[0] * every for r in rows[-1:]], default=begin)
    due = min(planned, max(0, (at - begin) // every + 1))
    if rows and rows[-1][0] >= due:
        raise SystemExit("the log already has reads from after that time")
    _, seen = observe.typed_rows(finish(plan, raw))
    made, ok = {r[0]: r for r in rows}, lambda x: not isinstance(x, (str, type(None)))
    state, apart, width, why = [], {}, {s: {} for s in observe.WATCHED}, {}
    for n, row in enumerate(seen):
        good = {s: row[s] for s in observe.WATCHED if ok(row.get(s))}
        for s, e in good.items():
            if e.confidence is not None:
                width[s][n] = e.confidence * 10_000 / e.price
        fresh = [s for s, e in good.items() if e.fresh]
        if n not in made:
            state.append("not made" if n < due else "not due yet")
        elif made[n][1] is None:
            state.append("no answer")
            why[made[n][2]] = why.get(made[n][2], 0) + 1
        elif len(fresh) == len(observe.WATCHED):
            a, b = (good[s].price for s in observe.WATCHED)
            apart[n] = abs(a - b) * 10_000 / min(a, b)
            state.append(STATES[apart[n] > observe.APART])
        else:
            state.append(f"only {fresh[0]} fresh" if fresh else "no fresh price")

    def part(first, last):
        here, now = state[first:last], max(0, min(due, last) - first)
        n = {s: here.count(s) for s in STATES}
        both = n[STATES[0]] + n[STATES[1]]
        return {"planned": last - first, "due": now, "made": now - n["not made"], "answered": now - n["not made"] - n["no answer"], "states": n,
                "percent of due": {"answered": pct(now - n["not made"] - n["no answer"], now), **{f"{s} fresh": pct(both + n[f"only {s} fresh"], now) for s in observe.WATCHED}, "two fresh prices that agree": pct(n[STATES[0]], now)}}

    def pct(x, of):
        return round(100 * x / of, 1) if of else None
    gaps, first = [], None                                                    # every stretch without two fresh prices that agree
    for n in range(due + 1):
        if n < due and state[n] != STATES[0]:
            first = n if first is None else first
        elif first is not None:
            inside = state[first:n]
            gaps.append({"first": first, "last": n - 1, "seconds": (n - first) * every, "still open": n == due, "states": {s: inside.count(s) for s in STATES if s in inside}})
            first = None
    starts = {m["after"]: m for m in marks if m["mark"] == "start"}
    missed, n = [], 0
    while n < due:
        if n in made:
            n += 1
            continue
        end = next((k for k in range(n, due) if k in made), due)
        missed.append({"first": n, "last": end - 1, "reads": end - n, "why": "the watch was started again after it" if n - 1 in starts and n else "the watch began late" if n == 0 else "the watch has not come back" if end == due else "an earlier read took too long"})
        n = end
    whole = due == planned and bool(marks)
    hour = WINDOW // every
    return {"schema": SCHEMA, "plan_sha256": plan_sha(plan), "log_sha256": hashlib.sha256(raw).hexdigest(), "network": plan["network"], "server": plan["server"], "began_unix": begin, "every_seconds": every, "as_of_unix": at,
            "complete": whole, "result": "THE TIME IS OVER, NOT REVIEWED" if whole else "NOT COMPLETE. These are counts so far, and no result",
            "rules": {"most_age_seconds": observe.MOST_AGE, "most_apart_bps": observe.APART, "sources_needed": len(observe.WATCHED)},
            "all": part(0, planned), "windows": [{"from_unix": begin + k * every, **part(k, min(k + hour, planned))} for k in range(0, planned, hour)],
            "gaps": {"count": len(gaps), "longest_seconds": max((g["seconds"] for g in gaps), default=0), "list": gaps}, "missed": {"reads": sum(m["reads"] for m in missed), "list": missed}, "no_answer": dict(sorted(why.items())),
            "starts": sum(m["mark"] == "start" for m in marks), "marks": len(marks), "last_mark": marks[-1] if marks else None,
            "apart_bps_when_both_fresh": {**spread(list(apart.values())), "over the limit": sum(a > observe.APART for a in apart.values())},
            "confidence_bps": {s: spread(list(w.values())) if w else "this source states none" for s, w in width.items()},
            "what this does not show": ["that the server told the truth: one server was asked, and its bytes are believed", "that a provider signed it: no signature was checked", "that a block with it was final",
                                        "that a program would have received the price in time: this is what an account said, and no delivery"],
            "market_may_open": False}


if __name__ == "__main__":
    what, *rest = sys.argv[1:] or [""]
    if what not in ("run", "check", "report", "finish") or not 2 <= len(rest) <= 2 + (what == "report"):
        raise SystemExit(__doc__)
    plan = day.planned(rest[0])
    if what == "run":
        run(plan, rest[1])
    else:
        raw = Path(rest[1]).read_bytes()
        if what == "check":
            rows, marks = check(plan, raw)
            print(f"{len(rows)} reads, {len(marks)} marks, nothing changed above the last mark (after read {marks[-1]['after']})" if marks else "no marks")
        elif what == "report":
            print(json.dumps(report(plan, raw, int(rest[2]) if rest[2:] else None), indent=1))
        else:
            sys.stdout.buffer.write(finish(plan, raw))
