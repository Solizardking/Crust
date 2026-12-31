"""An agent that trades through the Crust MCP server with its own wallet, on Devnet.

    python agent.py --key KEY.json swap tSOL 2.5
    python agent.py --key KEY.json test_tokens | add tSOL 10 | remove 5

The server gives an unsigned transaction. This program does not trust it. It builds every instruction that its own order allows, with its
own accounts, compares, and signs only if they are the same. For the limits it reads the pool from Devnet itself and accepts no result
more than 1% worse. The key never leaves this machine. Use a wallet that holds nothing of value.
--server is https://crust.trade/mcp, which needs a sign-in: put an access token in CRUST_MCP_TOKEN. A Studio on this machine needs none.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import struct
import time
import urllib.request

from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.transaction import Transaction

import client

NODE, DEVNET = "https://api.devnet.solana.com", "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
POOL = client.Pool(*map(Pubkey.from_string, ("86LfvsGXLBti1bwoscppZg2Nn4CfPTGvZPbuNgepxTC3", "7E3cmmvCHfi63xTBFRkr276U7bUCG7WWVig3e9tPHyTq", "3Tvmc4nXrPq1nZ8MdAADLMKpHgVt9ECdogi8dP5wiZQM")))
SOL_IS_X = str(POOL.x) == "7E3cmmvCHfi63xTBFRkr276U7bUCG7WWVig3e9tPHyTq"
BUDGET, LOCKED = "ComputeBudget111111111111111111111111111111", 1_000
ACTIONS = ("test_tokens", "swap", "add", "remove")
units = lambda text: int(text.partition(".")[0] + text.partition(".")[2].ljust(6, "0"))


def post(url, message, token=None):
    headers = {"content-type": "application/json", "accept": "application/json, text/event-stream", "user-agent": "crust-amm-agent"}
    if token:
        headers["authorization"] = "Bearer " + token
    with urllib.request.urlopen(urllib.request.Request(url, json.dumps({"jsonrpc": "2.0", "id": 1, **message}).encode(), headers), timeout=30) as reply:
        answer = json.load(reply)
    if "error" in answer:
        raise SystemExit(json.dumps(answer["error"])[:500])
    return answer["result"]


def tool(args, name, **arguments):
    result = post(args.server, {"method": "tools/call", "params": {"name": name, "arguments": arguments}}, os.environ.get("CRUST_MCP_TOKEN"))
    if result["isError"]:
        raise SystemExit(result["content"][0]["text"])
    return result["structuredContent"]


def state():
    """The pool as Devnet's node gives it: x, y and all shares."""
    pool, shares = (base64.b64decode(one["data"][0]) for one in post(NODE, {"method": "getMultipleAccounts", "params": [[str(POOL.key), str(POOL.shares)], {"encoding": "base64", "commitment": "confirmed"}]})["value"])
    return *client.reserves(pool), struct.unpack_from("<Q", shares, 36)[0] + LOCKED


def allowed(me, action, pay, amount, numbers, now):
    """The one instruction this order allows, with the server's limits if they are good enough."""
    x, y, shares = now
    good = lambda least, fair: least >= fair * 99 // 100
    if action == "swap" and len(numbers) == 2:
        x_to_y = (pay == "tSOL") == SOL_IS_X
        (into, out), net = (x, y) if x_to_y else (y, x), amount - amount * 3 // 1000
        return good(numbers[1], net * out // (into + net)) and POOL.swap(me, amount, numbers[1], x_to_y)
    if action == "remove" and len(numbers) == 3:
        return good(numbers[1], amount * x // shares) and good(numbers[2], amount * y // shares) and POOL.remove(me, amount, *numbers[1:])
    if action == "add" and len(numbers) == 3:
        mine, (paid, other) = (0, (x, y)) if (pay == "tSOL") == SOL_IS_X else (1, (y, x))
        fair = numbers[mine] == amount and numbers[1 - mine] <= amount * other * 101 // (paid * 100) + 2
        return fair and good(numbers[2], amount * shares // paid) and POOL.add(me, *numbers)


def check(transaction, me, action, pay=None, amount=None, now=None):
    """Compare every instruction with those this agent builds itself. What the server says about them does not count."""
    message, orders = transaction.message, 0
    keys = message.account_keys
    if keys[0] != me or message.header.num_required_signatures != 1:
        raise SystemExit("refused: another wallet pays or signs")
    same = lambda one, want: bool(want) and (keys[one.program_id_index], bytes(one.data), [keys[at] for at in one.accounts]) == (want.program_id, bytes(want.data), [meta.pubkey for meta in want.accounts])
    for one in message.instructions:
        data = bytes(one.data)
        if str(keys[one.program_id_index]) == BUDGET and data[:1] == b"\2" and len(data) == 5:
            continue                                                                                                # a limit on computing, which costs nothing
        if any(same(one, client.open_account(me, me, mint)) for mint in (POOL.x, POOL.y, POOL.shares)):
            continue
        orders += 1
        if action == "test_tokens":
            fine = any(same(one, client.test_tokens(POOL.program, me, mint)) for mint in (POOL.x, POOL.y))
        else:
            fine = len(data) % 8 == 1 and same(one, allowed(me, action, pay, amount, struct.unpack(f"<{len(data) // 8}Q", data[1:]), now))
        if not fine:
            raise SystemExit("refused: the transaction is not this order")
    if not 1 <= orders <= (2 if action == "test_tokens" else 1):
        raise SystemExit("refused: not one order")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--server", default="https://crust.trade/mcp")
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("rest", nargs="*")
    args = parser.parse_args()
    wallet = Keypair.from_bytes(bytes(json.loads(args.key.read_text())))
    me, order = str(wallet.pubkey()), {}
    if args.action != "test_tokens":
        order = dict(zip(("amount",) if args.action == "remove" else ("pay", "amount"), args.rest, strict=True))
    if args.action == "swap":
        order["min_receive"] = tool(args, "crust_amm_quote", **order)["min_receive"]
    built = tool(args, "crust_amm_build", action=args.action, wallet=me, **order)
    unsigned = Transaction.from_bytes(base64.b64decode(built["transaction_base64"]))
    if post(NODE, {"method": "getGenesisHash"}) != DEVNET:
        raise SystemExit("refused: not Devnet")
    check(unsigned, wallet.pubkey(), args.action, order.get("pay"), units(order["amount"]) if order else None, state() if order else None)
    signed = Transaction([wallet], unsigned.message, unsigned.message.recent_blockhash)
    signature = post(NODE, {"method": "sendTransaction", "params": [base64.b64encode(bytes(signed)).decode(), {"encoding": "base64", "preflightCommitment": "confirmed"}]})
    for _ in range(30):
        time.sleep(1.5)
        found = post(NODE, {"method": "getSignatureStatuses", "params": [[signature]]})["value"][0]
        status = "not seen" if not found else "failed" if found["err"] else found["confirmationStatus"]
        if status in ("confirmed", "finalized", "failed"):
            break
    print(json.dumps({"action": args.action, "expected": built["expect"], "status": status, "explorer": f"https://explorer.solana.com/tx/{signature}?cluster=devnet"}))
    raise SystemExit(status not in ("confirmed", "finalized"))


if __name__ == "__main__":
    main()
