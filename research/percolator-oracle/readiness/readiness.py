"""What each price source and market has shown, worked out again from recorded bytes and receipts. Offline.

    python readiness.py            prints the table, and fails if readiness.json says something else
    python readiness.py --write    writes readiness.json

No result is typed in by hand except the ones in `OPEN`, and those can only be NOT RUN or UNKNOWN.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from evidence import CHAINLINK_STORE, DEVNET, MAINNET, MOST_AGE, PYTH_STORE, typed

HERE = Path(__file__).resolve().parent
ORACLE = HERE.parent
DAY = 24 * 3600
# Needed before a market may use a source, and not something that a recording can show.
OPEN = {
    "A program checks the provider's signatures in our own run": "NOT RUN",
    "The account is proven to be in a finalized block": "NOT RUN",
    "Two separate servers give the same bytes": "NOT RUN",
    "We may use this price in a product": "UNKNOWN",
    "Somebody outside the project has reviewed it": "NOT RUN",
}


def rows(path, key):
    """The accounts of a recording, filled in where it says 'unchanged'."""
    held, out = {}, []
    for slot, clock, *data in path["rows"]:
        for name, new in zip(key, data):
            held[name] = new or held[name]
        out.append((slot, clock, {name: bytes.fromhex(held[name]) for name in key}))
    return out


def source(name, network, reads, span, missed, others):
    ages = sorted(e.age for e in reads)
    fresh = sum(e.fresh for e in reads)
    stated = [e for e in reads if e.confidence is not None]
    return {
        "name": name, "network": network, "reads": len(reads), "missed_reads": missed, "seconds": span, "age_seconds": {"least": ages[0], "middle": ages[len(ages) // 2], "most": ages[-1]},
        "checks": {
            "Account, owner, layout and feed are the expected ones": "PASS",
            f"Every reading is at most {MOST_AGE} seconds old": "PASS" if fresh == len(reads) and not missed else "FAIL",
            "The source states how sure it is": "PASS" if len(stated) == len(reads) else "FAIL",
            "Recorded for at least 24 hours": "PASS" if span >= DAY else "NOT RUN",
            **others,
        },
        "fresh_reads": fresh,
    }


def build():
    load = lambda p: json.loads((ORACLE / p).read_text())
    files = {p: sha256((ORACLE / p).read_bytes()).hexdigest() for p in (
        "m28/pyth-mainnet.json", "m28/chainlink-devnet.json", "m30/gate/mainnet.json", "m30/gate/receipt.json", "m30/gate/agave-receipt.json", "readiness/devnet-24h.json")}
    sources = []
    for path, network, parts in (
        ("m28/pyth-mainnet.json", "mainnet", {"pyth": PYTH_STORE}), ("m28/chainlink-devnet.json", "devnet", {"chainlink": CHAINLINK_STORE}),
        ("m30/gate/mainnet.json", "mainnet", {"pyth": PYTH_STORE, "chainlink": CHAINLINK_STORE})):
        got = load(path)
        assert got["genesis"] == {"mainnet": MAINNET, "devnet": DEVNET}[network]
        # Each recording says which accounts it read and who owned them. `typed` refuses any that it does not know.
        where = {n: tuple(got["accounts"][n]) for n in parts} if "accounts" in got else {n: (got["feed"], got["store"]) for n in parts}
        seen = rows(got, list(parts))
        for n in parts:
            reads = [typed(got["genesis"], *where[n], data[n], slot, clock) for slot, clock, data in seen]
            sources.append(source(f"{n.capitalize()} SOL/USD", network, reads, seen[-1][1] - seen[0][1], got["missed_reads"], OPEN) | {"recording": path})
    gate, agave, live = load("m30/gate/receipt.json"), load("m30/gate/agave-receipt.json"), load("readiness/devnet-24h.json")
    day, last = live["windows"]["24h"], live["market"]
    assert live["schema"] == "crust/stack-status/v1" and live["deployment"]["status"] == "match" and day["scheduled"] * live["service"]["every_seconds"] == DAY
    recorded = gate["recorded_mainnet"]
    markets = [
        {
            "name": "Percolator SOL/USD, Devnet, test tokens", "source": "Chainlink alone", "status": "RUNS AS A TEST",
            "checks": {
                "The program on the chain is the tested file": "PASS" if all(live["deployment"]["matches"].values()) else "FAIL",
                f"Refuses a price older than {last['price_age_limit_seconds']} seconds": "PASS" if last["price_age_limit_seconds"] == MOST_AGE else "FAIL",
                "Watched for 24 hours without a missing reading": "PASS" if day["full"] and not day["missing"] else "FAIL",
                "Open at 99% of those readings or more": "PASS" if day["open"] * 100 >= day["scheduled"] * 99 else "FAIL",
                "Two sources must agree": "FAIL", "The source states how sure it is": "PASS" if last["source"]["confidence"] else "FAIL",
                "A second watcher saw the same": "PASS" if live["nodes"]["agreement"] == "same" else "NOT RUN",
                "Outages and restarts on purpose, on Devnet": "NOT RUN", "Somebody outside the project has reviewed it": "NOT RUN",
            },
            "day": {k: day[k] for k in ("from", "to", "scheduled", "sampled", "missing", "open", "stale", "refused", "unknown", "longest_not_open_seconds", "price_age_seconds", "operator_fees_lamports")},
        },
        {
            "name": "Percolator SOL/USD, mainnet", "source": "Pyth and Chainlink together", "status": "UNAVAILABLE",
            "checks": {
                "The gate answers like a separate model": "PASS" if not gate["differences"] and not agave["differences"] else "FAIL",
                f"Both sources at most {MOST_AGE} seconds old at each reading": "PASS" if recorded["reads_with_both_at_most_30"] == recorded["reads"] else "FAIL",
                "The gate decides the price of a market": "PASS" if gate["market_integration"] else "FAIL",
                **OPEN,
            },
            "recorded": {k: recorded[k] for k in ("reads", "seconds", "reads_with_both_at_most_30", "prices_accepted", "most_apart_bps")},
        },
    ]
    for m in markets:
        # A market with anything open is not available for real money, whatever else it shows.
        m["real_money"] = "NO-GO" if set(m["checks"].values()) != {"PASS"} or "test tokens" in m["name"] else "NEEDS THE OWNER"
    return {"schema": "crust/oracle-readiness/v1", "most_age_seconds": MOST_AGE, "files": files, "sources": sources, "markets": markets}


def table(got):
    out = []
    for kind in ("sources", "markets"):
        for s in got[kind]:
            head = f"{s['name']}, {s['network']} ({s['recording']})" if kind == "sources" else f"{s['name']}: {s['status']}, real money {s['real_money']}"
            out += [head, *(f"  {v:8} {k}" for k, v in s["checks"].items())]
            if kind == "sources":
                out.append(f"  {s['fresh_reads']} of {s['reads']} readings were fresh, in {s['seconds']} seconds. The oldest was {s['age_seconds']['most']} seconds old.")
    return "\n".join(out)


if __name__ == "__main__":
    now = build()
    text = json.dumps(now, indent=1) + "\n"
    if "--write" in sys.argv[1:]:
        (HERE / "readiness.json").write_text(text)
    print(table(now))
    sys.exit((HERE / "readiness.json").read_text() != text)
