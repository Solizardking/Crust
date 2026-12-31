"""The most that the keeper's wallet can have paid today, for the move to the durable fee journal. It only reads Devnet.

    python carry_bound.py --first URL --second URL

Stop the old keeper first, and only then start this. It waits until every blockhash that the old keeper can have used is too old, so
nothing that it sent can still land. Then it asks two providers for all of today's finalized signatures of the wallet.

A transaction of the old keeper has one signature and no priority fee, so it costs 5,000 lamports. All signatures together, those of
strangers too, are therefore an upper bound. The balance must agree: it may not have fallen by more. The URLs are never printed.
Without a reason to refuse, the exit status is 0. That allows nothing yet: the owner decides about the move.
"""
import argparse
from datetime import datetime, timezone
import json
import sys
import time
import urllib.request

GENESIS = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
WALLET = "8WmanrF7WhxgmchRc18smXyC5cEYneqe2hnkNN2ZdsiN"
FEE, CAP, HASH_AGE, WAIT = 5_000, 400_000_000, 151, 600                     # lamports, lamports, blocks, seconds


class Unknown(Exception):
    """A provider did not say what this needs. Then there is no bound."""


def day_of(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).date().isoformat()


def provider(url):
    def ask(method, *params):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        for wait in (1, 3, 8, None):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, body, {"content-type": "application/json", "user-agent": "python"}), timeout=20) as reply:
                    answer = json.load(reply)
                if "result" in answer:
                    return answer["result"]
            except (OSError, ValueError):
                pass
            if wait is not None:
                time.sleep(wait)
        raise Unknown(f"no answer to {method}")                              # without the address, which can hold a key
    return ask


def paid(ask, signature):
    """What the wallet had before and after this transaction, and whether it paid the fee."""
    found = ask("getTransaction", signature, {"commitment": "finalized", "encoding": "json", "maxSupportedTransactionVersion": 0})
    try:
        keys, meta = found["transaction"]["message"]["accountKeys"], found["meta"]
        at = keys.index(WALLET)
        return meta["preBalances"][at], meta["postBalances"][at], at == 0
    except (TypeError, KeyError, ValueError, IndexError):
        raise Unknown("a transaction without its accounts or balances") from None


def capture(ask, day):
    """Today's finalized signatures, newest first, with the time and slot of each."""
    rows, before = [], None
    while True:
        page = ask("getSignaturesForAddress", WALLET, {"limit": 1000, "commitment": "finalized", **({"before": before} if before else {})})
        for row in page:
            if type(row.get("blockTime")) is not int:
                raise Unknown("a signature without a time")
            if day_of(row["blockTime"]) < day:
                return rows
            rows.append((row["signature"], row["blockTime"], row["slot"]))
        if len(page) < 1000:
            raise Unknown("the history ends before the day began")
        before = page[-1]["signature"]


def bound(asks, clock=time.time, sleep=time.sleep):
    begun, day = clock(), day_of(clock())
    for ask in asks:
        if ask("getGenesisHash") != GENESIS:
            raise Unknown("this is not Devnet")
    top = max(ask("getBlockHeight", {"commitment": "processed"}) for ask in asks)
    slot = min(ask("getSlot", {"commitment": "processed"}) for ask in asks)
    while min(ask("getBlockHeight", {"commitment": "finalized"}) for ask in asks) <= top + HASH_AGE:
        if clock() - begun > WAIT:
            raise Unknown("the old blockhashes did not expire in time")
        sleep(5)
    found = [capture(ask, day) for ask in asks]
    reasons = []
    if len(asks) < 2:
        reasons.append("only one provider was asked")
    if any(rows != found[0] for rows in found[1:]):
        reasons.append("the providers do not have the same signatures")
    rows, ask = max(found, key=len), asks[0]
    if any(paid(ask, signature)[2] for signature, _, at in rows if at > slot):
        reasons.append("the old keeper still sends")
    most, fallen = FEE * len(rows), 0
    if rows:
        fallen = paid(ask, rows[-1][0])[0] - paid(ask, rows[0][0])[1]
    if fallen > most:
        reasons.append("the balance fell by more than these fees")
    if most > CAP:
        reasons.append("more than the cap of a day")
    if day_of(clock()) != day:
        reasons.append("the UTC day changed: start again")
    return {"wallet": WALLET, "utc_day": day, "signatures": len(rows), "carry_in_lamports": most, "balance_fell_by_lamports": fallen,
            "refused_because": reasons, "migration_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--first", required=True)
    parser.add_argument("--second", help="another operator's archive. Without it the answer is a refusal")
    args = parser.parse_args()
    if args.first == args.second:
        parser.error("two different providers are needed")
    try:
        result = bound([provider(url) for url in (args.first, args.second) if url])
    except Unknown as error:
        sys.exit(f"NO-GO: {error}")
    print(json.dumps(result, indent=1))
    sys.exit(bool(result["refused_because"]))


if __name__ == "__main__":
    main()
