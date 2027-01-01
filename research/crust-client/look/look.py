"""One look at public Devnet data: what a server told us, what we worked out again, and what nobody has shown.

    python look.py record recording.json             reads only, no key. Three of our own test tokens and one block
    python look.py check recording.json              no network: the receipt
    python look.py screen recording.json             no network: the same as a table for people
    python look.py compare [--mainnet] [--accounts N]  reads only: our decoder beside the server's own. Keeps no address

Accounts are decoded by crustDAS, transactions are checked by the observer. Nothing here makes an answer of a server more than an answer of a server.
"""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research/crust-das")]
from crust_das.decoders import classify_account                                                                    # noqa: E402
from crust_das.schema import SPL_TOKEN_2022_PROGRAM_ID as TOKEN_2022, SPL_TOKEN_PROGRAM_ID as TOKEN                  # noqa: E402
from research.observer import observer                                                                       # noqa: E402

DEVNET, MAINNET = "https://api.devnet.solana.com", "https://api.mainnet-beta.solana.com"
GENESIS = {DEVNET: "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG", MAINNET: "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d"}
OURS = {"85TQxujeGmmsjSWNsufxiexSP8pXrKgoFJB2dUNHjhka": "test dollars of our Percolator market", "7E3cmmvCHfi63xTBFRkr276U7bUCG7WWVig3e9tPHyTq": "first test token of our swap pool",
        "3Tvmc4nXrPq1nZ8MdAADLMKpHgVt9ECdogi8dP5wiZQM": "second test token of our swap pool"}
WRAPPED_SOL = "So11111111111111111111111111111111111111112"
NEVER = "Nobody has shown that this is in a finalized block. The server says so."


def ask(server, method, *params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for wait in (2, 6, 15, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(server, body, {"content-type": "application/json", "user-agent": "python"}), timeout=40) as answer:
                got = json.load(answer)
            if got.get("error", {}).get("code") in (-32007, -32009):                                                  # no block in this slot
                return None
            if "error" in got:
                raise SystemExit(f"{method}: {got['error'].get('message', '')[:120]}")
            time.sleep(0.6)
            return got["result"]
        except urllib.error.HTTPError as error:
            if error.code != 429 or wait is None:
                raise
            time.sleep(wait)


def on(server):
    if ask(server, "getGenesisHash") != GENESIS[server]:
        raise SystemExit("another network")


# -- the recording
def record():
    on(DEVNET)
    final, tokens = {"encoding": "base64", "commitment": "finalized"}, []
    one = lambda got: {"slot": got["context"]["slot"], "owner": got["value"]["owner"], "data": got["value"]["data"][0]}
    for mint in OURS:
        before = one(ask(DEVNET, "getAccountInfo", mint, final))
        got = ask(DEVNET, "getProgramAccounts", before["owner"], {**final, "withContext": True, "filters": [{"dataSize": 165}, {"memcmp": {"offset": 0, "bytes": mint}}]})
        tokens.append({"mint": mint, "before": before, "holders": {"slot": got["context"]["slot"], "accounts": sorted([a["pubkey"], a["account"]["owner"], a["account"]["data"][0]] for a in got["value"])},
                       "after": one(ask(DEVNET, "getAccountInfo", mint, final))})
    slot = ask(DEVNET, "getSlot", {"commitment": "finalized"})
    while True:
        block = ask(DEVNET, "getBlock", slot, {**final, "transactionDetails": "full", "rewards": False, "maxSupportedTransactionVersion": 1})
        if block and block["transactions"] and not any(has_memo(t) for t in block["transactions"]):             # no words of other people in a recording
            break
        slot -= 1
    return {"schema": "crust/client-look-recording/v1", "genesis": GENESIS[DEVNET], "server": DEVNET, "commitment": "finalized", "taken_unix": int(time.time()), "tokens": tokens, "block": {"slot": slot, **block}}


def has_memo(transaction):
    return any(line.startswith("Program Memo") for line in transaction["meta"].get("logMessages") or [])


# -- what follows from it
def say(supply, found):
    """The same as `Holders.say` in Holders.lean: may we say that these are all holders?"""
    if len({address for address, _ in found}) != len(found):
        return "unknown"
    have = sum(amount for _, amount in found)
    return "impossible" if have > supply else "everybody" if have == supply else f"at most {supply - have}"


def holders(token):
    """The verdict about one list of holders, and the numbers that it comes from."""
    mint = token["mint"]
    kind, fields, why = classify_account(mint, token["before"]["owner"], base64.b64decode(token["before"]["data"]), False)
    out = {"mint": mint, "listed": len(token["holders"]["accounts"]), "slots": [token["before"]["slot"], token["holders"]["slot"], token["after"]["slot"]]}
    if kind != "spl_mint":
        return {**out, "verdict": "unknown", "why": why or "not a mint"}, None
    if token["before"]["owner"] != TOKEN or mint == WRAPPED_SOL:
        return {**out, "verdict": "unknown", "why": "here the supply is not the sum of the visible balances"}, None
    if (token["before"]["owner"], token["before"]["data"]) != (token["after"]["owner"], token["after"]["data"]) or out["slots"] != sorted(out["slots"]):
        return {**out, "verdict": "unknown", "why": "the mint changed while we looked"}, None
    found = []
    for address, owner, data in token["holders"]["accounts"]:
        kind, account, why = classify_account(address, owner, base64.b64decode(data), False)
        if kind != "spl_token_account" or owner != TOKEN or account["mint"] != mint:
            return {**out, "verdict": "unknown", "why": "the list has something that is not an account of this mint"}, None
        found.append((int.from_bytes(observer.unbase58(address), "big"), account["amount"]))
    supply = fields["supply"]
    return {**out, "supply": str(supply), "listed_together": str(sum(a for _, a in found)), "verdict": say(supply, found), "why": "the supply is the sum of all balances, and each account was counted once"}, (supply, found)


def check(raw):
    recording = json.loads(raw)
    if recording["schema"] != "crust/client-look-recording/v1" or recording["genesis"] != GENESIS[DEVNET]:
        raise SystemExit("not such a recording")
    rows = []
    for token in recording["tokens"]:
        verdict, _ = holders(token)
        rows.append({"what": f"Holders, {OURS.get(token['mint'], 'a token')}", "status": {"unknown": "unsupported", "impossible": "refused"}.get(verdict["verdict"], "recomputed"), **verdict})
    block = recording["block"]
    seen, _, problems = observer.check(block, None, set())
    rows.append({"what": "Transactions of one block", "status": "recomputed" if not problems else "refused", "slot": block["slot"], "transactions": seen["transactions"], "signatures_valid": seen["signatures_valid"],
                 "signatures_invalid": seen["signatures_invalid"], "fees_add_up": seen["balances_add_up"], "problems": problems, "why": "each signature was checked over the exact message",
                 "not_known": "whether the server left a transaction out, and whether a blockhash was recent"})
    rows.append({"what": "Result and place of that block", "status": "observed", "slot": block["slot"], "blockhash": block["blockhash"], "why": "only the server says it"})
    rows.append({"what": "Finality", "status": "unsupported", "why": "a certificate with the stakes of that epoch is needed, and this server gives none"})
    return {"schema": "crust/client-look/v1", "network": "devnet, read only", "recording_sha256": hashlib.sha256(raw).hexdigest(), "server": recording["server"], "commitment_told": recording["commitment"],
            "taken_unix": recording["taken_unix"], "status_words": {"observed": "a server said it", "recomputed": "worked out here again from the server's bytes", "refused": "the bytes contradict themselves", "unsupported": "we cannot say"},
            "proof": "Holders.lean, about lists of numbers. It assumes that the bytes are the chain's own.", "final": False, "final_why": NEVER, "rows": rows}


def screen(receipt):
    when = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(receipt["taken_unix"]))
    lines = [f"Devnet, read only, recorded {when} from {receipt['server'].split('//')[1]}. Not live.", ""]
    for row in receipt["rows"]:
        if "verdict" in row:
            n = row["listed"]
            text = {"everybody": f"all {n} holders are here", "impossible": "the list holds more than the supply", "unknown": row["why"]}.get(row["verdict"], f"{n} listed. One that is missing holds {row['verdict']}")
        elif "transactions" in row:
            text = f"{row['signatures_valid']} signatures of {row['transactions']} transactions are valid, {row['signatures_invalid']} are not"
        else:
            text = row["why"]
        lines.append(f"{row['status']:<12} {row['what']:<52} {text}")
    return "\n".join([*lines, "", *(f"{k:<12} {v}" for k, v in receipt["status_words"].items()), "", receipt["final_why"]])


# -- our decoder beside the server's
PAIRS = {"spl_mint": {"supply": "supply", "decimals": "decimals", "mint_authority": "mintAuthority", "freeze_authority": "freezeAuthority", "is_initialized": "isInitialized"},
         "spl_token_account": {"mint": "mint", "owner": "owner", "state": "state", "delegate": "delegate", "close_authority": "closeAuthority"}}


def differences(fields, parsed):
    """Names of the fields that our decoder and the server read differently."""
    kind, info = ("spl_mint" if fields["kind"] == "mint" else "spl_token_account"), parsed["info"]
    if {"mint": "spl_mint", "account": "spl_token_account"}.get(parsed["type"]) != kind:
        return ["type"]
    out = [ours for ours, theirs in PAIRS[kind].items() if (str(fields[ours]) if ours == "supply" else fields[ours]) != info.get(theirs)]
    if kind == "spl_token_account":
        out += ["public_amount"] * (str(fields["public_amount"]) != info["tokenAmount"]["amount"]) + ["is_native"] * ((fields["is_native"] is not None) != info["isNative"])
        out += ["delegated_amount"] * (str(fields["delegated_amount"]) != info.get("delegatedAmount", {"amount": "0"})["amount"])
    names = {"".join(c for c in name.lower() if c.isalnum()) for name in [*fields["extensions"], *(e["name"] for e in fields["unsupported_extensions"])]}
    theirs = {"".join(c for c in e["extension"].lower() if c.isalnum()) for e in info.get("extensions", [])}
    return out + ["extensions"] * (len(names) != len(theirs))


def compare(server, wanted):
    on(server)
    keys, slot, count, examples = set(), ask(server, "getSlot", {"commitment": "finalized"}), Counter(), Counter()
    first = slot
    while len(keys) < wanted and first - slot < 400:
        block = ask(server, "getBlock", slot, {"encoding": "json", "commitment": "finalized", "transactionDetails": "accounts", "rewards": False, "maxSupportedTransactionVersion": 1}) if server == MAINNET or slot % 3 == 0 else None
        for t in (block or {}).get("transactions", []):
            names = [a["pubkey"] for a in t["transaction"]["accountKeys"]]
            for balance in (t["meta"]["preTokenBalances"] or []) + (t["meta"]["postTokenBalances"] or []):
                keys |= {names[balance["accountIndex"]], balance["mint"]}
        slot -= 1
    keys = sorted(keys)[:wanted]
    for at in range(0, len(keys), 100):
        some = keys[at:at + 100]
        raw, told, again = (ask(server, "getMultipleAccounts", some, {"encoding": e, "commitment": "finalized"})["value"] for e in ("base64", "jsonParsed", "base64"))
        for key, a, p, b in zip(some, raw, told, again):
            if a is None or p is None or a["owner"] not in (TOKEN, TOKEN_2022):
                count["gone, or not a token account"] += 1
            elif a["data"] != (b or {}).get("data"):
                count["changed while we looked"] += 1
            elif not isinstance(p["data"], dict):
                count["the server could not read it"] += 1
            else:
                kind, fields, why = classify_account(key, a["owner"], base64.b64decode(a["data"][0]), False)
                name = f"{'Token' if a['owner'] == TOKEN else 'Token-2022'} {p['data']['parsed']['type']}"
                count[name] += 1
                if fields is None:
                    count[f"{name}, we refuse it"] += 1
                    examples[why[:60]] += 1
                else:
                    for field in differences(fields, p["data"]["parsed"]):
                        count[f"{name}, {field} is different"] += 1
                    for extension in fields["unsupported_extensions"]:
                        examples[f"extension {extension['name']} is named, not read"] += 1
    return {"schema": "crust/client-look-compare/v1", "network": "mainnet" if server == MAINNET else "devnet", "taken_unix": int(time.time()), "slots": [slot + 1, first], "asked": len(keys), "compared": {k: count[k] for k in sorted(count)},
            "not_read": {k: examples[k] for k in sorted(examples)}, "addresses_kept": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("record", "check", "screen", "compare"))
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--mainnet", action="store_true")
    parser.add_argument("--accounts", type=int, default=1000)
    args = parser.parse_args()
    if args.what == "record":
        args.file.write_text(json.dumps(record(), indent=1) + "\n")
    elif args.what == "compare":
        print(json.dumps(compare(MAINNET if args.mainnet else DEVNET, args.accounts), indent=1))
    else:
        receipt = check(args.file.read_bytes())
        print(json.dumps(receipt, indent=1) if args.what == "check" else screen(receipt))
