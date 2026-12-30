"""Finds the newest signed SOL/USD price in a public mainnet transaction, and builds the instructions that hand it to Pyth's programs.

Pyth's own server wants an API key. The same signed message is public anyway: it is part of every transaction that stores the price.
Anybody may hand it on. The programs check the signatures again, so neither this file nor the server it reads from has to be trusted for the price.
Reading asks one public server a few times, waits when that server says it is too much, and then gives up. Nothing here signs or sends.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import urllib.error
import urllib.request

from solders.instruction import AccountMeta, Instruction
from solders.pubkey import Pubkey
from solders.system_program import CreateAccountParams, create_account

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "m23"), str(HERE.parents[2] / "sdk" / "python"), str(HERE.parents[2])]
from evidence import ACCOUNTS, FEED, PRICE, RECEIVER, VERIFIER, base58, discriminator, stored                      # noqa: E402

MAINNET = "https://api.mainnet-beta.solana.com"
PUSH = Pubkey.from_string("pythWSnswVUd12oZpeFP8e9CVaEqJg25g1Vtc2biRsT")
SYSTEM = Pubkey.from_string("11111111111111111111111111111111")
PRICE_KEY, RECEIVER_KEY, VERIFIER_KEY = (Pubkey.from_string(k) for k in (PRICE, RECEIVER, VERIFIER))
TREASURY = Pubkey.find_program_address([b"treasury", b"\0"], RECEIVER_KEY)[0]
READS = {"getAccountInfo", "getSignaturesForAddress", "getTransaction"}
MESSAGE_HEAD = 46                                                       # what the verifier keeps in front of a signed message


def ask(method, *params, url=MAINNET, pause=2):
    if method not in READS:
        raise ValueError("this only reads")
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request(url, body, {"content-type": "application/json", "user-agent": "python"})
    for wait in (True, True, True, False):
        try:
            with urllib.request.urlopen(request, timeout=20) as answer:
                found = json.load(answer)
            break
        except urllib.error.HTTPError as refused:
            if refused.code != 429 or not wait:
                raise
            time.sleep(min(60, int(refused.headers.get("Retry-After") or 0) + 12))              # the server asks for less, so it gets less
    time.sleep(pause)
    if "error" in found:
        raise RuntimeError(f"{method}: {found['error']}")
    return found["result"]


def newest(after=0, max_age=15, patience=300):
    """The signed message of a price that was published after ``after`` and is at most ``max_age`` seconds old now."""
    import base64
    until = time.monotonic() + patience
    while time.monotonic() < until:
        value = ask("getAccountInfo", PRICE, {"encoding": "base64", "commitment": "confirmed"})["value"]
        price, slot = stored(base64.b64decode(value["data"][0]))
        if price["publish_time"] > after and time.time() - price["publish_time"] <= max_age:
            rows = ask("getSignaturesForAddress", PRICE, {"limit": 200, "commitment": "confirmed"}, pause=.6)
            for row in [r for r in rows if r["slot"] == slot and not r["err"]][:3]:
                found = ask("getTransaction", row["signature"], {"encoding": "json", "commitment": "confirmed", "maxSupportedTransactionVersion": 1}, pause=.6)
                parts = signed_parts(found)
                if parts and time.time() - price["publish_time"] <= max_age + 4:                       # not if the server made us wait
                    return {"transaction": row["signature"], "slot": slot, "publish_time": price["publish_time"], **parts}
        else:                                                               # a new price comes about once a minute, so wait for that one
            time.sleep(min(60, max(4, price["publish_time"] + 63 - time.time())))
    raise RuntimeError("no fresh signed price was seen")


def signed_parts(found):
    message, loaded = found["transaction"]["message"], found["meta"].get("loadedAddresses") or {}
    keys = message["accountKeys"] + loaded.get("writable", []) + loaded.get("readonly", [])
    writes = [base58(i["data"]) for i in message["instructions"] if keys[i["programIdIndex"]] == VERIFIER]
    writes = [d for d in writes if d[:8] == discriminator("global", "write_encoded_vaa")]
    posts = [base58(i["data"]) for group in found["meta"]["innerInstructions"] or [] for i in group["instructions"]
             if keys[i["programIdIndex"]] == RECEIVER and PRICE in [keys[n] for n in i["accounts"]]]
    return {"write_encoded_vaa": writes[0].hex(), "post_update": posts[0].hex()} if len(writes) == len(posts) == 1 else None


def store_message(signed, payer, place, lamports):
    """Puts the signed message into a new account of the verifier. ``signed`` is what ``newest`` or M23's capture holds."""
    write = bytes.fromhex(signed["write_encoded_vaa"])
    size = MESSAGE_HEAD + struct.unpack_from("<I", write, 12)[0]
    accounts = [AccountMeta(payer, True, False), AccountMeta(place, False, True)]
    return [create_account(CreateAccountParams(from_pubkey=payer, to_pubkey=place, lamports=lamports, space=size, owner=VERIFIER_KEY)),
            Instruction(VERIFIER_KEY, discriminator("global", "init_encoded_vaa"), accounts), Instruction(VERIFIER_KEY, write, accounts)]


def message_size(signed):
    return MESSAGE_HEAD + struct.unpack_from("<I", bytes.fromhex(signed["write_encoded_vaa"]), 12)[0]


def verify(payer, place):
    return Instruction(VERIFIER_KEY, discriminator("global", "verify_encoded_vaa_v1"),
                       [AccountMeta(payer, True, False), AccountMeta(place, False, True), AccountMeta(Pubkey.from_string(ACCOUNTS["signers"]), False, False)])


def push(signed, payer, place):
    """Pyth's push program: writes the price account that everybody reads, but only with a newer price."""
    post = bytes.fromhex(signed["post_update"])
    keys = [(payer, True, True), (RECEIVER_KEY, False, False), (place, False, False), (Pubkey.from_string(ACCOUNTS["config"]), False, False),
            (TREASURY, False, True), (PRICE_KEY, False, True), (SYSTEM, False, False)]
    return Instruction(PUSH, discriminator("global", "update_price_feed") + post[8:] + struct.pack("<H", 0) + FEED, [AccountMeta(*k) for k in keys])


def close(payer, place):
    """Gives the rent of the message account back."""
    return Instruction(VERIFIER_KEY, discriminator("global", "close_encoded_vaa"), [AccountMeta(payer, True, True), AccountMeta(place, False, True)])


if __name__ == "__main__":
    try:
        print(json.dumps(newest(), indent=1))
    except urllib.error.HTTPError as refused:
        raise SystemExit(f"the public server refused: {refused.code}. Wait and try again later")
