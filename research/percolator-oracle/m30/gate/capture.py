"""Records Pyth's and Chainlink's public SOL/USD accounts on mainnet, and the Clock of the same slot, from Solana's public server.

    python capture.py --minutes 10 --output mainnet.json

One read every six seconds with all three accounts in one answer, so the ages are those a program would have seen in that slot.
No key is needed. One server is trusted for these bytes. Nothing here signs or sends.
"""
import argparse
import base64
import json
from pathlib import Path
import struct
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources_model import CHAINLINK, PYTH                                                  # noqa: E402

SERVER, CLOCK = "https://api.mainnet-beta.solana.com", "SysvarC1ock11111111111111111111111111111111"


def ask(method, *params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request(SERVER, body, {"content-type": "application/json", "user-agent": "python"})
    with urllib.request.urlopen(request, timeout=15) as answer:
        found = json.load(answer)
    if "error" in found:
        raise RuntimeError(f"{method}: {found['error']}")
    return found["result"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    genesis, rows, missed, last = ask("getGenesisHash"), [], 0, [None, None]
    until = time.monotonic() + 60 * args.minutes
    while time.monotonic() < until:
        started = time.monotonic()
        try:
            *feeds, clock = ask("getMultipleAccounts", [PYTH[0], CHAINLINK[0], CLOCK], {"encoding": "base64", "commitment": "confirmed"})["value"]
        except (OSError, urllib.error.HTTPError, RuntimeError):
            missed += 1
            time.sleep(20)
            continue
        if [feed["owner"] for feed in feeds] != [PYTH[1], CHAINLINK[1]]:
            raise SystemExit("another owner")
        data = [base64.b64decode(feed["data"][0]).hex() for feed in feeds]
        slot, _, _, _, now = struct.unpack("<QqQQq", base64.b64decode(clock["data"][0]))
        rows.append([slot, now, *(new if new != old else None for new, old in zip(data, last))])
        last = data
        time.sleep(max(0, 6 - (time.monotonic() - started)))
    args.output.write_text(json.dumps({"schema": "crust/percolator-oracle-m30-record/v1", "network": "mainnet", "genesis": genesis, "server": SERVER,
                                       "accounts": {"pyth": PYTH, "chainlink": CHAINLINK}, "columns": ["slot", "Clock unix_timestamp", "pyth data, or null if unchanged", "chainlink data, or null if unchanged"],
                                       "missed_reads": missed, "rows": rows}, separators=(",", ":")).replace("],[", "],\n[") + "\n")
    print(len(rows), "reads,", missed, "missed")


if __name__ == "__main__":
    main()
