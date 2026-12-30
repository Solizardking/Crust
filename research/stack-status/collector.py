"""Watches the Devnet test market from outside and writes down what it sees. Read only.

It has no key and signs nothing. Every 15 seconds it reads the market, the price account and the network's own clock from one answer, and asks
the node what a trade would get now. It works out nothing from the operator's own log. What it could not see is "unknown", and a time without a
reading is a gap in the coverage. Neither counts as open.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
import sys
import time
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
ORACLE = HERE.parent / "percolator-oracle"
sys.path[:0] = [str(HERE), str(ORACLE / "m27")]
import positions                                                                                                    # noqa: E402
from solders.message import Message                                                                                 # noqa: E402
from solders.pubkey import Pubkey                                                                                   # noqa: E402
from solders.transaction import Transaction                                                                         # noqa: E402

EVERY, KEEP = 15, 8 * 86_400
RIGHTS = {"market": 16, "insurance": 1197, "insurance_operator": 1229, "backing": 1261, "oracle": 1293, "asset": 1541}         # where the market keeps who may change it
WINDOWS = {"1h": 3_600, "24h": 86_400, "72h": 3 * 86_400, "7d": 7 * 86_400}
CLOCK = "SysvarC1ock11111111111111111111111111111111"
LOADER = "BPFLoaderUpgradeab1e11111111111111111111111"
MAX_AGE, MAX_REPLY, FAR_APART = 30, 8 * 1024 * 1024, 150                     # seconds of the recorded rule; bytes; slots
LIMIT, PRICE_TIME, MARKET_BYTES = 1325, 1381, 3082                             # max_staleness_secs and oracle_target_publish_time of the asset (M27's v16_program.rs)
OPEN, STALE, REFUSED, UNKNOWN = "open", "stale", "refused", "unknown"
WHY = {positions.STALE: "the price is older than 30 seconds", positions.LOCKED: "a new price is still taking effect"}
EXPECTED = {
    "genesis": "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG", "program_data": "BSS3nPj7kaG5n9eMAN3e5F5un53ueKbPhcLSNWmrci3E",
    "deployed_slot": 538884985, "elf_sha256": "0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63", "elf_bytes": 1_361_688,
    "upgrade_authority": "EVDV9jkJx3E7U2vfsZkKdYjKv7TFBZGUv7ekZQdjnJCe", "operator_wallet": "8WmanrF7WhxgmchRc18smXyC5cEYneqe2hnkNN2ZdsiN",
    "market_authority": "C5LMFZWbXATSxznjYEHj4q3xqq6kyuTAczAzoF4T8PKK"}


class Unseen(Exception):
    """Something could not be read or is not what it has to be. The reading is unknown."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *rest):
        return None


class Node:
    """One RPC node. Its address may hold a key, so only its name goes into an answer or a log."""

    def __init__(self, name, url, opened=urllib.request.build_opener(NoRedirect).open):
        if not url.startswith("https://"):
            raise SystemExit(f"{name} needs an https address")
        self.name, self.url, self.opened = name, url, opened

    def rpc(self, method, *params, timeout=8):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        try:
            with self.opened(urllib.request.Request(self.url, body, {"content-type": "application/json", "user-agent": "python"}), timeout=timeout) as reply:
                text = reply.read(MAX_REPLY + 1)
            if len(text) > MAX_REPLY:
                raise Unseen("the node's answer is too long")
            answer = json.loads(text)
        except urllib.error.HTTPError as error:
            raise Unseen(f"the node answered HTTP {error.code}") from None
        except (OSError, ValueError):
            raise Unseen("the node did not answer") from None
        if not isinstance(answer, dict) or "result" not in answer:
            raise Unseen("the node refused the question")
        return answer["result"]


class Seen:
    """Stands where positions.Desk wants a link. It holds accounts that were read together and only builds an unsigned transaction."""

    def __init__(self, payer, accounts):
        self.payer, self.accounts, self.built = Public(payer), accounts, None

    def data(self, key):
        return self.accounts[str(key)]

    def step(self, name, instructions, *signers, expect=None):
        self.built = Transaction.new_unsigned(Message(instructions, self.payer.pubkey()))


class Public:
    def __init__(self, address):
        self.address = Pubkey.from_string(address)

    def pubkey(self):
        return self.address


def at(kind, data, offset):
    return struct.unpack_from(kind, data, offset)[0]


def look(node, names, expected=EXPECTED):
    """One reading: what the accounts say at one slot, and what a trade would get."""
    owners = {"market": names["program"], "feed": names["store"], "long_book": names["program"], "short_book": names["program"]}
    keys = [*(names[name] for name in owners), CLOCK, names["program"], expected["operator_wallet"]]
    begun = time.monotonic()
    try:
        answer = node.rpc("getMultipleAccounts", keys, {"encoding": "base64", "commitment": "confirmed"})
        values, slot = answer["value"], answer["context"]["slot"]
        if len(values) != len(keys):
            raise Unseen("the node left accounts out")
        for name, value in zip(owners, values):
            if value is None or value["owner"] != owners[name]:
                raise Unseen(f"the {name} account is not the recorded one")
        data = {key: base64.b64decode(value["data"][0]) for key, value in zip(keys, values) if value}
        feed, market, clock = data[names["feed"]], data[names["market"]], data[CLOCK]
        if len(feed) != 248 or feed[106:115] != b"SOL / USD" or feed[138] != 8:
            raise Unseen("the price account has another layout")
        if len(market) != MARKET_BYTES:
            raise Unseen("the market account has another layout")
        program = values[len(owners) + 1]
        if program["owner"] != LOADER or data[names["program"]] != b"\2\0\0\0" + bytes(Pubkey.from_string(expected["program_data"])):
            raise Unseen("the program account is not the recorded one")
        now = at("<q", clock, 32)
        found = {"slot": slot, "clock": now, "feed_answer": int.from_bytes(feed[216:232], "little", signed=True), "feed_time": at("<I", feed, 208), "feed_slot": at("<Q", feed, 200),
                 "price": at("<Q", market, 1710), "price_slot": at("<Q", market, 1726), "wallet": values[-1]["lamports"] if values[-1] else 0}
        found["rights"] = {name: str(Pubkey.from_bytes(market[offset:offset + 32])) for name, offset in RIGHTS.items()}
        found["limit"], found["price_time"] = at("<Q", market, LIMIT), at("<q", market, PRICE_TIME)
        found["age"], found["feed_age"], found["lag"] = now - found["price_time"], now - found["feed_time"], max(0, at("<Q", clock, 0) - found["price_slot"])
        if min(found["age"], found["feed_age"]) < 0:
            raise Unseen("the price is dated after the network's clock")

        seen = Seen(expected["operator_wallet"], data)
        traders = [(Public(names[side]), Public(names[f"{side}_book"]), None) for side in ("long", "short")]
        positions.Desk(seen, *(Pubkey.from_string(names[name]) for name in ("program", "market", "mint")), traders).trade("ask", 1)
        asked = node.rpc("simulateTransaction", base64.b64encode(bytes(seen.built)).decode(),
                         {"encoding": "base64", "commitment": "confirmed", "sigVerify": False, "replaceRecentBlockhash": True, "minContextSlot": slot})
        found["trade_slot"], error = asked["context"]["slot"], asked["value"]["err"]
        found["state"], found["code"], found["why"] = verdict(error)
    except Unseen as error:
        return {"state": UNKNOWN, "code": None, "why": str(error), "ms": round(1000 * (time.monotonic() - begun))}
    except (KeyError, IndexError, TypeError, ValueError, struct.error):
        return {"state": UNKNOWN, "code": None, "why": "the node's answer has another form", "ms": round(1000 * (time.monotonic() - begun))}
    found["ms"] = round(1000 * (time.monotonic() - begun))
    return found


def verdict(error):
    if error is None:
        return OPEN, None, None
    what = error.get("InstructionError", [None, None])[1] if isinstance(error, dict) else None
    code = what.get("Custom") if isinstance(what, dict) else None
    if code is None:
        return UNKNOWN, None, "the network could not try a trade"               # an empty fee wallet or a full block says nothing about the market
    return STALE if code == positions.STALE else REFUSED, code, WHY.get(code, f"the program answered error {code}")


def compare(one, two):
    """Do two nodes tell the same story? Only facts of the same slot can disagree."""
    if UNKNOWN in (one["state"], two["state"]):
        return "unknown", "one node could not be read"
    if one["feed_slot"] == two["feed_slot"] and (one["feed_answer"], one["feed_time"]) != (two["feed_answer"], two["feed_time"]):
        return "disagree", "two prices for one slot"
    if one["price_slot"] == two["price_slot"] and one["price"] != two["price"]:
        return "disagree", "two market prices for one slot"
    if abs(one["slot"] - two["slot"]) > FAR_APART:
        return "unknown", "the nodes are too far apart to compare"
    return "agree", None


def deployment(node, names, expected=EXPECTED):
    """Reads the whole program back and compares it with what was tested."""
    out = {"checked_at": int(time.time()), "node": node.name}
    try:
        genesis = node.rpc("getGenesisHash")
        answer = node.rpc("getAccountInfo", expected["program_data"], {"encoding": "base64", "commitment": "finalized"}, timeout=40)
        value = answer["value"]
        data = base64.b64decode(value["data"][0])
        if value["owner"] != LOADER or data[:4] != b"\3\0\0\0" or data[12] not in (0, 1):
            raise Unseen("the program data has another form")
        elf = data[45:]
        seen = {"genesis": genesis, "deployed_slot": at("<Q", data, 4), "upgrade_authority": str(Pubkey.from_bytes(data[13:45])) if data[12] else None,
                "elf_sha256": hashlib.sha256(elf).hexdigest(), "elf_bytes": len(elf)}
        out |= {"slot": answer["context"]["slot"], "seen": seen, "matches": {name: seen[name] == expected[name] for name in seen}}
        out["status"] = "match" if all(out["matches"].values()) else "changed"
    except Unseen as error:
        out |= {"status": "unknown", "why": str(error)}
    except (KeyError, IndexError, TypeError, ValueError, struct.error):
        out |= {"status": "unknown", "why": "the node's answer has another form"}
    return out


def operator(node, expected=EXPECTED):
    """The operator's last transactions, as the chain has them. Many fail by design: a crank with nothing to do is refused."""
    try:
        rows = node.rpc("getSignaturesForAddress", expected["operator_wallet"], {"limit": 100, "commitment": "confirmed"})
        good = [row["blockTime"] for row in rows if row["err"] is None and row["blockTime"]]
        return {"checked_at": int(time.time()), "last_success": max(good, default=None), "transactions": len(rows), "failed": sum(row["err"] is not None for row in rows)}
    except (Unseen, KeyError, TypeError):
        return None


class Book:
    """The readings of the last eight days in one file."""

    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS seen(tick INTEGER PRIMARY KEY, state TEXT NOT NULL, code INTEGER, age INTEGER, lag INTEGER, wallet INTEGER, ms INTEGER, price INTEGER) STRICT")
        self.db.commit()

    def add(self, tick, found):
        self.db.execute("INSERT OR IGNORE INTO seen VALUES(?,?,?,?,?,?,?,?)", (tick, found["state"], found["code"], *(found.get(name) for name in ("age", "lag", "wallet", "ms", "price"))))
        self.db.execute("DELETE FROM seen WHERE tick < ?", (tick - KEEP,))
        self.db.commit()

    def rows(self, since):
        return self.db.execute("SELECT tick, state, code, age, lag, wallet, ms, price FROM seen WHERE tick > ? ORDER BY tick", (since,)).fetchall()

    def first(self):
        return self.db.execute("SELECT min(tick) FROM seen").fetchone()[0]


def percentile(values, share):
    """The nearest-rank percentile: always one of the values."""
    return sorted(values)[max(0, -(-len(values) * share // 100) - 1)] if values else None


def window(rows, now, seconds, first):
    """What happened in the last ``seconds``. The share of open readings and the coverage stay apart."""
    start = max(now - seconds, (first or now) - EVERY)
    rows = [row for row in rows if start < row[0] <= now]
    count = {state: sum(row[1] == state for row in rows) for state in (OPEN, STALE, REFUSED, UNKNOWN)}
    known = len(rows) - count[UNKNOWN]
    expected = (now - start) // EVERY
    gap, shut, longest, last = 0, None, 0, start
    for row in rows:
        gap, last = max(gap, row[0] - last - EVERY), row[0]
        if row[1] in (STALE, REFUSED):
            shut = shut if shut is not None else row[0]
            longest = max(longest, row[0] - shut + EVERY)
        elif row[1] == OPEN:
            shut = None
    burned = sum(max(0, a[5] - b[5]) for a, b in zip(rows, rows[1:]) if a[5] is not None and b[5] is not None)
    ages, waits = ([row[i] for row in rows if row[i] is not None] for i in (3, 6))
    return {"from": start, "to": now, "full": now - seconds >= (first or now) - EVERY, "scheduled": expected, "sampled": len(rows), "missing": expected - len(rows), **count,
            "open_share": round(100 * count[OPEN] / known, 2) if known else None, "coverage": round(100 * known / expected, 2) if expected else None,
            "longest_gap_seconds": max(gap, now - last), "longest_not_open_seconds": longest,
            "price_age_seconds": {f"p{share}": percentile(ages, share) for share in (50, 95, 99)}, "read_ms": {f"p{share}": percentile(waits, share) for share in (50, 95, 99)},
            "operator_fees_lamports": str(burned)}


def alerts(now, rows, found, deployed, agreement, hour):
    """Short sentences about what needs a person. They only appear on the page: this service writes to nobody."""
    out = []
    say = lambda level, text: out.append({"level": level, "text": text})
    if deployed and deployed["status"] == "changed":
        say("bad", "The deployed program, its owner or the network is not the recorded one: " + ", ".join(name for name, same in deployed["matches"].items() if not same))
    if agreement[0] == "disagree":
        say("bad", f"Two nodes disagree: {agreement[1]}")
    if found.get("limit", MAX_AGE) != MAX_AGE:
        say("bad", f"The market's age limit is {found['limit']} seconds and not the recorded {MAX_AGE}")
    if set(found.get("rights", {}).values()) - {EXPECTED["market_authority"]}:
        say("warn", "The market has another administrator than the recorded one")
    known = [row for row in rows if row[1] != UNKNOWN]
    if now - (known[-1][0] if known else rows[0][0] if rows else now) > 600:
        say("warn", "No usable reading for more than 10 minutes")
    shut = next((i for i, row in enumerate(reversed(known)) if row[1] == OPEN), len(known)) * EVERY
    if shut >= 300:
        say("warn", f"The market has not been open for {shut // 60} minutes")
    burned, spent = int(hour["operator_fees_lamports"]), hour["to"] - hour["from"]
    if found.get("wallet") is not None:
        days = found["wallet"] / (burned / spent * 86_400) if burned and spent >= 1_800 else None
        if found["wallet"] < 10_000_000 or (days is not None and days < 2):
            say("warn", "The operator's fee wallet needs Devnet SOL" + (f": about {days:.1f} days are left" if days is not None else ""))
    return out


def nodes_from(environment):
    found = [Node("api.devnet.solana.com", "https://api.devnet.solana.com")]
    if environment.get("STACK_RPC_2"):
        found.append(Node(environment.get("STACK_RPC_2_NAME") or "second node", environment["STACK_RPC_2"]))
    return found


def recorded():
    return json.loads((ORACLE / "m28" / "keeper" / "market.json").read_text())
