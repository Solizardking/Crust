"""Records one stored SOL/USD price and the transaction that wrote it, from a public Solana RPC server. Read-only.

    PYTHONPATH=.:sdk/python python research/percolator-oracle/m23/capture.py > NEW.json

It reads all accounts in one request, so that they belong to one finalized slot. It keeps only what evidence.py needs.
What it prints is what one server said. evidence.py says which parts can be checked without trusting it.
"""
import base64
from datetime import datetime, timezone
import hashlib
import json
import struct
import time
import urllib.request

from evidence import ACCOUNTS, PRICE, RECEIVER, VERIFIER, base58

URL = "https://api.mainnet-beta.solana.com"
PROGRAMS = {"receiver": "96QrNCjmh32H9quY9DX4NEH81nECVsbkATBDZeoVbvLV", "verifier": "CmumsQAU6TvqW2VLFVySBjQYKqKDeUPMBVdrxJ2YoK1", "pro": "Bvr6VWREUEvwef1VoFJm6sjL4tXmg35N9rbW3YttkMhb"}


def ask(method, *params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    with urllib.request.urlopen(urllib.request.Request(URL, body, {"content-type": "application/json", "user-agent": "python"}), timeout=30) as answer:
        time.sleep(0.7)         # this server is shared
        return json.load(answer)["result"]


def account(value):
    return {"owner": value["owner"], "data": base64.b64decode(value["data"][0]).hex()}


def write_of(price):
    """The transaction that wrote this price: its place on the chain, the signed message and the update."""
    posted, before = struct.unpack_from("<Q", price, 125)[0], {}
    for _ in range(5):
        rows = ask("getSignaturesForAddress", PRICE, {"limit": 1000, "commitment": "finalized", **before})
        for row in rows:
            if row["slot"] != posted or row["err"]:
                continue
            found = ask("getTransaction", row["signature"], {"encoding": "json", "commitment": "finalized", "maxSupportedTransactionVersion": 1})
            message, loaded = found["transaction"]["message"], found["meta"].get("loadedAddresses") or {}
            keys = message["accountKeys"] + loaded.get("writable", []) + loaded.get("readonly", [])
            inner = [i for group in found["meta"]["innerInstructions"] for i in group["instructions"]]
            posts = [i for i in inner if keys[i["programIdIndex"]] == RECEIVER and PRICE in [keys[n] for n in i["accounts"]]]
            writes = [base58(i["data"]) for i in message["instructions"] if keys[i["programIdIndex"]] == VERIFIER]
            writes = [d for d in writes if d[:8] == hashlib.sha256(b"global:write_encoded_vaa").digest()[:8]]
            if len(posts) == 1 and len(writes) == 1:
                return {"signature": row["signature"], "slot": row["slot"], "write_encoded_vaa": writes[0].hex(), "post_update": base58(posts[0]["data"]).hex()}
        if not rows or rows[-1]["slot"] < posted:
            break
        before = {"before": rows[-1]["signature"]}
    raise SystemExit("the transaction that wrote this price was not found")


def capture():
    read = ask("getMultipleAccounts", list(ACCOUNTS.values()), {"encoding": "base64", "commitment": "finalized"})
    accounts = {name: account(value) for name, value in zip(ACCOUNTS, read["value"], strict=True)}
    builds = {}
    for name, key in PROGRAMS.items():
        data = base64.b64decode(ask("getAccountInfo", key, {"encoding": "base64", "commitment": "finalized"})["value"]["data"][0])
        builds[name] = {"address": key, "head": data[:45].hex(), "bytes": len(data) - 45, "sha256": hashlib.sha256(data[45:]).hexdigest()}
    return {"schema": "crust/percolator-m23-capture/v1", "server": URL, "commitment": "finalized", "slot": read["context"]["slot"],
            "read_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "accounts": accounts, "programs": builds,
            "write": write_of(bytes.fromhex(accounts["price"]["data"]))}


if __name__ == "__main__":
    print(json.dumps(capture(), indent=2))
