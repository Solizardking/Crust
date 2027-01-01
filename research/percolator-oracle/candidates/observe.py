"""Reads the public SOL/USD accounts of Pyth and Chainlink on mainnet on a fixed timetable, and works out how often each was fresh.

    python observe.py record --minutes 60 --every 10 --output reading.json      reads only, from Solana's public server, no key
    python observe.py receipt reading.json > receipt.json                       no network
    python observe.py chart reading.json > chart.json                           no network: price and age of each read, for a page

The timetable is fixed before the first read. A read that fails, or is late by a whole step, stays in the table as missing and counts as not fresh.
Every age is the chain's own Clock, read in the same answer as the price, less the time that the price states. The server is trusted for the bytes.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "readiness"))
from evidence import ACCOUNTS, MAINNET, MOST_AGE, Refused, typed                                                    # noqa: E402

SERVER, CLOCK = "https://api.mainnet-beta.solana.com", "SysvarC1ock11111111111111111111111111111111"
WATCHED = {source: account for (network, account), (source, _, _) in ACCOUNTS.items() if network == MAINNET}
SCHEMA = "crust/percolator-oracle-candidates"
APART = 50                                                              # two prices may differ by this many hundredths of a percent, as in M30


def ask(method, *params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    with urllib.request.urlopen(urllib.request.Request(SERVER, body, {"content-type": "application/json", "user-agent": "python"}), timeout=8) as answer:
        found = json.load(answer)
    if "error" in found:
        raise OSError(found["error"].get("code"))
    return found["result"]


def read():
    found = ask("getMultipleAccounts", [*WATCHED.values(), CLOCK], {"encoding": "base64", "commitment": "confirmed"})["value"]
    accounts = [(a["owner"], base64.b64decode(a["data"][0])) if a else None for a in found]
    slot, _, _, _, now = struct.unpack("<QqQQq", accounts[-1][1])
    return slot, now, accounts[:-1]


def record(minutes, every):
    genesis, steps, rows, last = ask("getGenesisHash"), round(minutes * 60 / every), [], [None] * len(WATCHED)
    start, began = time.monotonic(), int(time.time())
    for n in range(steps):
        time.sleep(max(0, start + n * every - time.monotonic()))
        if time.monotonic() > start + (n + 1) * every:
            rows.append([n, None, "late"])
            continue
        try:
            slot, now, accounts = read()
        except (OSError, ValueError, KeyError, TypeError) as error:
            rows.append([n, None, f"{type(error).__name__} {getattr(error, 'code', '')}".strip()])
            continue
        rows.append([n, slot, now, *([a[0], a[1].hex()] if a and a != b else a and "same" for a, b in zip(accounts, last))])
        last = accounts
    return {"schema": f"{SCHEMA}-reading/v1", "genesis": genesis, "server": SERVER, "commitment": "confirmed", "accounts": WATCHED, "began_unix": began, "every_seconds": every,
            "planned_reads": steps, "columns": ["number", "slot or null", "Clock unix_timestamp, or why there is none", *(f"{s}: [owner, account data], same, or null" for s in WATCHED)], "rows": rows}


def at_most(ages, part):
    """The age that this part of the planned reads did not exceed. None if that read is missing."""
    ages = sorted(ages, key=lambda a: (a is None, a))
    return ages[max(0, -(-len(ages) * part // 100) - 1)]


def typed_rows(raw):
    """The reading, and for every planned read the typed price of each source, or why there is none."""
    reading = json.loads(raw)
    if reading["schema"] != f"{SCHEMA}-reading/v1" or reading["accounts"] != WATCHED or [r[0] for r in reading["rows"]] != list(range(reading["planned_reads"])):
        raise SystemExit("not a complete timetable of these accounts")
    last, seen = {s: None for s in WATCHED}, []
    for number, slot, now, *accounts in reading["rows"]:
        row = {}
        if slot is not None:
            for source, got in zip(WATCHED, accounts):
                last[source] = last[source] if got == "same" else got
                if last[source]:
                    try:
                        row[source] = typed(reading["genesis"], WATCHED[source], last[source][0], bytes.fromhex(last[source][1]), slot, now)
                    except Refused as why:
                        row[source] = str(why)
        seen.append(row)
    return reading, seen


def chart(raw):
    reading, seen = typed_rows(raw)
    points = [[n, *(None if isinstance(row.get(s), (str, type(None))) else [row[s].price, row[s].age] for s in WATCHED)] for n, row in enumerate(seen)]
    return {"schema": f"{SCHEMA}-chart/v1", "reading_sha256": hashlib.sha256(raw).hexdigest(), "began": reading["began_unix"], "every": reading["every_seconds"], "planned": reading["planned_reads"], "decimals": 8,
            "sources": [{"name": s.capitalize(), "account": WATCHED[s], "fresh": sum(p[1 + i] is not None and 0 <= p[1 + i][1] <= MOST_AGE for p in points)} for i, s in enumerate(WATCHED)], "rows": points}


def receipt(raw):
    reading, seen = typed_rows(raw)
    good = lambda row, source: not isinstance(row.get(source), (str, type(None)))
    out, planned = {}, reading["planned_reads"]
    for source in WATCHED:
        found = [row[source] for row in seen if good(row, source)]
        ages = [row[source].age if good(row, source) else None for row in seen]
        times = sorted({e.published for e in found})
        out[source] = {"planned": planned, "answered": len(found), "missing": planned - len(found), "fresh": sum(e.fresh for e in found), "fresh_percent_of_planned": round(100 * sum(e.fresh for e in found) / planned, 1),
                       "age": {"half": at_most(ages, 50), "nine of ten": at_most(ages, 90), "oldest": max((e.age for e in found), default=None)}, "different_times_seen": len(times),
                       "longest_step_between_times": max((b - a for a, b in zip(times, times[1:])), default=None), "states_confidence": bool(found) and all(e.confidence is not None for e in found),
                       "widest_confidence_bps": max((e.confidence * 10_000 / e.price for e in found), default=None) if found and found[0].confidence is not None else None}
        if out[source]["widest_confidence_bps"]:
            out[source]["widest_confidence_bps"] = round(out[source]["widest_confidence_bps"], 2)
    both = [row for row in seen if all(good(row, s) for s in WATCHED)]
    apart = [abs(a.price - b.price) * 10_000 / min(a.price, b.price) for a, b in (tuple(row.values()) for row in both)]
    rows = [r for r in reading["rows"] if r[1] is not None]
    return {"schema": f"{SCHEMA}-receipt/v1", "reading_sha256": hashlib.sha256(raw).hexdigest(), "network": "mainnet, read only", "slots": [rows[0][1], rows[-1][1]], "clock": [rows[0][2], rows[-1][2]],
            "planned": planned, "every_seconds": reading["every_seconds"], "most_age_seconds": MOST_AGE, "sources": out,
            "both_fresh": sum(row[a].fresh and row[b].fresh for row in both for a, b in [tuple(WATCHED)]), "one_or_more_fresh": sum(any(good(row, s) and row[s].fresh for s in WATCHED) for row in seen),
            "apart": {"limit_bps": APART, "compared": len(apart), "over_the_limit": sum(a > APART for a in apart), "most_bps": round(max(apart), 2) if apart else None},
            "market_would_be_open": False, "why_closed": "two fresh sources are needed in every reading, one server is not enough, and no reviewer has signed"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("record", "receipt", "chart"))
    parser.add_argument("reading", nargs="?", type=Path)
    parser.add_argument("--minutes", type=float, default=60)
    parser.add_argument("--every", type=float, default=10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.what == "record":
        args.output.write_text(json.dumps(record(args.minutes, args.every), separators=(",", ":")).replace("],[", "],\n[") + "\n")
    else:
        raw = args.reading.read_bytes()
        print(json.dumps(receipt(raw), indent=1) if args.what == "receipt" else json.dumps(chart(raw), separators=(",", ":")))
