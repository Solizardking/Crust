"""Records a public SOL/USD account and the Clock of the same slot from Solana's public server.

    python capture.py --source chainlink-devnet --minutes 10 --output chainlink-devnet.json
    python capture.py --source pyth-mainnet --minutes 10 --output pyth-mainnet.json

One read every two seconds on Devnet and every six on mainnet, both accounts in one answer, so the age is the one that a
program would have seen in that slot. No key is needed. The server is trusted for these bytes. Nothing here signs or sends.
"""
import argparse
import base64
import json
from pathlib import Path
import struct
import time
import urllib.error
import urllib.request

SOURCES = {"chainlink-devnet": ("devnet", "https://api.devnet.solana.com", "HEvSKofvBgfaexv23kMabbYqxasxU3mQ4ibBMEmJWHny", "99B2bTijsU6f1GCT73HmdR7HCFFjGMBcPZY6jZ96ynrR", 2),
           "pyth-mainnet": ("mainnet", "https://api.mainnet-beta.solana.com", "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ", "7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE", 6)}
CLOCK = "SysvarC1ock11111111111111111111111111111111"


def ask(server, method, *params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request(server, body, {"content-type": "application/json", "user-agent": "python"})
    with urllib.request.urlopen(request, timeout=15) as answer:
        found = json.load(answer)
    if "error" in found:
        raise RuntimeError(f"{method}: {found['error']}")
    return found["result"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=SOURCES, required=True)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    network, server, owner, account, pause = SOURCES[args.source]
    genesis, rows, missed, last = ask(server, "getGenesisHash"), [], 0, None
    until = time.monotonic() + 60 * args.minutes
    while time.monotonic() < until:
        started = time.monotonic()
        try:
            found = ask(server, "getMultipleAccounts", [account, CLOCK], {"encoding": "base64", "commitment": "confirmed"})
        except (OSError, urllib.error.HTTPError):
            missed += 1
            time.sleep(5 * pause)
            continue
        feed, clock = found["value"]
        if feed["owner"] != owner:
            raise SystemExit("another owner")
        data = base64.b64decode(feed["data"][0])
        slot, _, _, _, now = struct.unpack("<QqQQq", base64.b64decode(clock["data"][0]))
        rows.append([slot, now, data.hex() if data != last else None])
        last = data
        time.sleep(max(0, pause - (time.monotonic() - started)))
    args.output.write_text(json.dumps({"schema": "crust/percolator-oracle-m28-record/v1", "network": network, "genesis": genesis, "store": owner, "feed": account,
                                       "columns": ["slot", "Clock unix_timestamp", "account data, or null if unchanged"], "missed_reads": missed, "rows": rows}, separators=(",", ":")).replace("],[", "],\n[") + "\n")
    print(len(rows), "reads,", missed, "missed")


if __name__ == "__main__":
    main()
