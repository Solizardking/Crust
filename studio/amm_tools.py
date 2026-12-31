"""The AMM on Devnet for agents: read the pool, quote, and build an UNSIGNED transaction (stdlib only).

This server has no key and sends nothing. The caller signs with their own wallet and sends the transaction themselves.
The program, the pool and the tokens come from site/amm-pool.json, never from the caller. The node is fixed.
The bytes are the same as those of the swap page (site/amm-chain.js); tests compare the two.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
from pathlib import Path
import re
import struct
import urllib.error
import urllib.parse
import urllib.request

CONFIG = Path(__file__).resolve().parents[1] / "site/amm-pool.json"
PAGE, PUBLIC_NODE = "https://amm.crust.trade/", "https://api.devnet.solana.com"
DEVNET = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
TOKEN, SYSTEM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "1" * 32
ASSOCIATED, BUDGET = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL", "ComputeBudget111111111111111111111111111111"
DECIMALS, FULL, LOCKED, U64 = 6, 1_000_000_000, 1_000, 2**64
FEE_LAMPORTS = 5_000_000                                                        # enough for the fee and for new token accounts
WARNING = ("Solana Devnet and test tokens without value. The program is not audited. Anybody can mint the tokens, so the price "
           "says nothing about real SOL. Never use real funds.")
REASONS = {101: "an account is not the pool's own", 102: "the amount is too small or too large for this pool", 103: "the price is worse than the limit",
           105: "the wallet already has 1,000 of this test token", 1: "the wallet does not have enough tokens"}

_AMOUNT = {"type": "string", "pattern": r"^[0-9]{1,14}(\.[0-9]{1,6})?$", "description": "Decimal text with at most 6 decimals, such as 2.5."}
_WALLET = {"type": "string", "pattern": "^[1-9A-HJ-NP-Za-km-z]{32,44}$", "description": "Public address of the wallet that will sign. Never a private key."}
_PAY = {"type": "string", "enum": ["tSOL", "tUSD"]}
_SLIPPAGE = {"type": "integer", "minimum": 1, "maximum": 500, "description": "How much worse the result may be, in hundredths of a percent. Default 50, which is 0.5%."}


def tools(tool):
    return [
        tool("crust_amm_pool", "Read the Crust AMM pool on Solana Devnet: reserves, price, addresses and, for a wallet, its balances. Test tokens only, not audited.",
             {"wallet": _WALLET}, open_world=True),
        tool("crust_amm_quote", "Quote a swap in the Crust AMM on Devnet: what comes out, the fee, the price impact and the least result at the slippage. Builds nothing.",
             {"pay": _PAY, "amount": _AMOUNT, "slippage_bps": _SLIPPAGE}, ("pay", "amount"), open_world=True),
        tool("crust_amm_build", "Build an UNSIGNED Devnet transaction for the Crust AMM. This server never signs or sends. Sign it with the wallet's own signer and send it to "
             "Devnet within about a minute, or give the user the link to sign in their browser. Actions: test_tokens fills the wallet up to 1,000 of each token; swap needs pay "
             "and amount; add needs pay and amount of one token and takes the matching amount of the other; remove needs amount in shares. Ask the user before you sign for them.",
             {"action": {"type": "string", "enum": ["test_tokens", "swap", "add", "remove"]}, "wallet": _WALLET, "pay": _PAY, "amount": _AMOUNT, "slippage_bps": _SLIPPAGE,
              "min_receive": {**_AMOUNT, "description": "Swap only: refuse to build, and refuse on chain, if less than this comes out. Take it from your quote."}},
             ("action", "wallet"), open_world=True),
    ]


# ---------------------------------------------------------------- addresses

_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_P = 2**255 - 19
_D = -121665 * pow(121666, -1, _P) % _P


def b58decode(text):
    value = 0
    for letter in text:
        digit = _ALPHABET.find(letter)
        if digit < 0:
            raise ValueError("That is not a Solana address.")
        value = value * 58 + digit
    if value >> 256 or b58encode(value.to_bytes(32, "big")) != text:
        raise ValueError("That is not a Solana address.")
    return value.to_bytes(32, "big")


def b58encode(data):
    value, text = int.from_bytes(data, "big"), ""
    while value:
        value, digit = divmod(value, 58)
        text = _ALPHABET[digit] + text
    return "1" * (len(data) - len(data.lstrip(b"\0"))) + text


def on_curve(data):
    y = (int.from_bytes(data, "little") & (1 << 255) - 1) % _P
    x2 = (y * y - 1) * pow(_D * y * y + 1, -1, _P) % _P
    return data[31] >> 7 == 0 if x2 == 0 else pow(x2, (_P - 1) // 2, _P) == 1


def program_address(seeds, program):
    for bump in range(255, -1, -1):
        found = hashlib.sha256(b"".join(seeds) + bytes([bump]) + b58decode(program) + b"ProgramDerivedAddress").digest()
        if not on_curve(found):
            return b58encode(found)
    raise ValueError("No address.")


def token_account(owner, mint):
    return program_address([b58decode(owner), b58decode(TOKEN), b58decode(mint)], ASSOCIATED)


# ------------------------------------------------------------- transactions

def _both(pool, tag, owner, mine, numbers):
    accounts = [(owner, 1, 1)] + [(key, 0, 1) for key in (pool["pool"], pool["vault_x"], pool["vault_y"], pool["shares"], mine["x"], mine["y"], mine["shares"])]
    return pool["program"], accounts + [(TOKEN, 0, 0)], struct.pack("<BQQQ", tag, *numbers)


def _swap(pool, owner, mine, amount, least, side):
    other = "y" if side == "x" else "x"
    accounts = [(owner, 1, 1)] + [(key, 0, 1) for key in (pool["pool"], pool["vault_" + side], pool["vault_" + other], mine[side], mine[other])]
    return pool["program"], accounts + [(TOKEN, 0, 0)], struct.pack("<BQQ", 3, amount, least)


def _open(owner, mint, account):
    return ASSOCIATED, [(owner, 1, 1), (account, 0, 1), (owner, 0, 0), (mint, 0, 0), (SYSTEM, 0, 0), (TOKEN, 0, 0)], b"\1"


def _test_tokens(pool, owner, mint, account):
    return pool["program"], [(owner, 1, 1), (mint, 0, 1), (account, 0, 1), (pool["test_authority"], 0, 0), (TOKEN, 0, 0)], b"\4"


def transaction(payer, instructions, blockhash):
    """One legacy transaction with room for one signature."""
    found = {payer: [1, 1]}
    for program, accounts, _ in instructions:
        for key, signs, writes in [*accounts, (program, 0, 0)]:
            entry = found.setdefault(key, [0, 0])
            entry[0], entry[1] = entry[0] | signs, entry[1] | writes
    keys = sorted(found, key=lambda key: (key != payer, 2 * (not found[key][0]) + (not found[key][1])))
    if sum(signs for signs, _ in found.values()) != 1 or len(keys) > 100:
        raise ValueError("Only one signer.")
    size = lambda n: bytes([n]) if n < 128 else bytes([n & 127 | 128, n >> 7])
    message = bytes([1, 0, sum(not writes for _, writes in found.values())]) + size(len(keys)) + b"".join(map(b58decode, keys)) + b58decode(blockhash) + size(len(instructions))
    for program, accounts, data in instructions:
        message += bytes([keys.index(program)]) + size(len(accounts)) + bytes(keys.index(key) for key, _, _ in accounts) + size(len(data)) + data
    return b"\1" + bytes(64) + message


# ------------------------------------------------------------------ numbers

def quote_swap(amount, reserve_in, reserve_out):
    fee = amount * 3 // 1000
    net = amount - fee
    out = net * reserve_out // (reserve_in + net) if reserve_in + net else 0
    if not 0 < out < reserve_out or reserve_in + amount >= U64:
        raise ValueError("The amount is too small or too large for this pool.")
    return out, fee


def quote_add(max_x, max_y, x, y, supply):
    everything = supply + LOCKED
    shares = min(max_x * everything // x, max_y * everything // y) if x and y else 0
    dx, dy = (-(-shares * x // everything), -(-shares * y // everything)) if shares else (0, 0)
    if not shares or max(x + dx, y + dy, everything + shares) >= U64:
        raise ValueError("The amount is too small or too large for this pool.")
    return dx, dy, shares


def quote_remove(shares, x, y, supply):
    everything = supply + LOCKED
    dx, dy = shares * x // everything, shares * y // everything
    if shares > supply or not dx or not dy:
        raise ValueError("The amount is too small or too large for this pool.")
    return dx, dy


def parse(text, name="amount"):
    if type(text) is not str or not re.fullmatch(r"[0-9]{1,14}(\.[0-9]{1,6})?", text):
        raise ValueError(f"{name} must be decimal text with at most 6 decimals, such as \"2.5\".")
    whole, _, rest = text.partition(".")
    value = int(whole + rest.ljust(DECIMALS, "0"))
    if not 0 < value < U64:
        raise ValueError(f"{name} must be more than zero and fit the token.")
    return value


def show(value):
    text = f"{value // 10**DECIMALS}.{value % 10**DECIMALS:06d}".rstrip("0")
    return text.rstrip(".")


# --------------------------------------------------------------------- node

def rpc(method, params):
    from studio.site_app import helius_url
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request(helius_url("devnet") or PUBLIC_NODE, data=body, headers={"Content-Type": "application/json", "User-Agent": "crust-amm"})
    # The address of the node may hold a key, so no error text of the library is passed on.
    try:
        with urllib.request.urlopen(request, timeout=8) as reply:
            raw = reply.read(1_000_001)
        answer = json.loads(raw) if len(raw) <= 1_000_000 else None
    except urllib.error.HTTPError as error:
        raise ValueError("Devnet's node is busy. Try again in a moment." if error.code == 429 else "Devnet's node did not answer.") from None
    except (OSError, ValueError):
        raise ValueError("Devnet's node did not answer.") from None
    if type(answer) is not dict or "result" not in answer:
        raise ValueError("Devnet's node refused the question.")
    return answer["result"]


def _config():
    pool = json.loads(CONFIG.read_text(encoding="utf-8"))
    if pool.get("schema") != "crust/amm-pool/v1" or pool.get("network") != "devnet" or pool.get("genesis") != DEVNET:
        raise ValueError("The pool is not on Devnet yet.")
    return pool


def _number(account, at):
    return struct.unpack_from("<Q", base64.b64decode(account["data"][0]), at)[0] if account else 0


def _read(pool, wallet=None):
    mine = None
    keys = [pool["pool"], pool["shares"]]
    if wallet is not None:
        if type(wallet) is not str or not on_curve(b58decode(wallet)):
            raise ValueError("wallet must be the public address of a wallet.")
        mine = {"x": token_account(wallet, pool["x"]["mint"]), "y": token_account(wallet, pool["y"]["mint"]), "shares": token_account(wallet, pool["shares"])}
        keys += [mine["x"], mine["y"], mine["shares"], wallet]
    try:
        answer = rpc("getMultipleAccounts", [keys, {"encoding": "base64", "commitment": "confirmed"}])
        value, slot = answer["value"], answer["context"]["slot"]
        data = base64.b64decode(value[0]["data"][0])
        good = (len(value) == len(keys) and value[0]["owner"] == pool["program"] and value[1]["owner"] == TOKEN and len(data) == 192 and data[:8] == b"CRUSTP01"
                and [b58encode(data[at:at + 32]) for at in range(16, 176, 32)] == [pool["x"]["mint"], pool["y"]["mint"], pool["vault_x"], pool["vault_y"], pool["shares"]])
        now = {"x": struct.unpack_from("<Q", data, 176)[0], "y": struct.unpack_from("<Q", data, 184)[0], "supply": _number(value[1], 36), "slot": slot}
        if mine:
            now["has"] = {name: _number(value[at], 64) for at, name in enumerate(("x", "y", "shares"), 2)}
            now["open"] = {name: bool(value[at]) for at, name in enumerate(("x", "y", "shares"), 2)}
            now["lamports"] = value[5]["lamports"] if value[5] else 0
    except (KeyError, IndexError, TypeError, struct.error, binascii.Error):
        good = False
    if not good:
        raise ValueError("The pool is not where it should be. Do not trade.")
    return now, mine


def _side(pool, symbol):
    for side in ("x", "y"):
        if pool[side]["symbol"] == symbol:
            return side, "y" if side == "x" else "x"
    raise ValueError("pay must be tSOL or tUSD.")


def _slippage(args):
    value = args.get("slippage_bps", 50)
    if type(value) is not int or not 1 <= value <= 500:
        raise ValueError("slippage_bps must be a whole number from 1 to 500.")
    return value


# -------------------------------------------------------------------- tools

def pool_state(args):
    pool = _config()
    now, _ = _read(pool, args.get("wallet"))
    sol, usd = _side(pool, "tSOL")
    out = {"network": "devnet", "program": pool["program"], "pool": pool["pool"], "slot": now["slot"], "tokens": {pool[side]["symbol"]: {"mint": pool[side]["mint"], "decimals": DECIMALS, "reserve": show(now[side])} for side in (sol, usd)},
           "price": {"tUSD_per_tSOL": show(now[usd] * 10**DECIMALS // now[sol]) if now[sol] else None}, "fee_percent": "0.3", "shares": show(now["supply"]),
           "who_can_replace_the_program": pool["upgrade_authority"], "page": PAGE, "warning": WARNING}
    if "has" in now:
        out["wallet"] = {"address": args["wallet"], "tSOL": show(now["has"][sol]), "tUSD": show(now["has"][usd]), "shares": show(now["has"]["shares"]), "devnet_sol_lamports": str(now["lamports"])}
    return out


def _plan_swap(args, now, side, other):
    amount = parse(args.get("amount"))
    out, fee = quote_swap(amount, now[side], now[other])
    return amount, out, fee, max(out * (10_000 - _slippage(args)) // 10_000, 1)


def quote(args):
    pool = _config()
    side, other = _side(pool, args["pay"])
    parse(args["amount"]), _slippage(args)
    now, _ = _read(pool)
    amount, out, fee, least = _plan_swap(args, now, side, other)
    net = amount - fee
    impact = (net * now[other] - out * now[side]) * 1_000_000 // (net * now[other])
    return {"network": "devnet", "pay": {"token": pool[side]["symbol"], "amount": show(amount)}, "receive": {"token": pool[other]["symbol"], "amount": show(out)}, "min_receive": show(least),
            "fee": {"token": pool[side]["symbol"], "amount": show(fee)}, "price_impact_percent": f"{impact / 10_000:.4f}", "slot": now["slot"], "note": "A quote is no promise. The price can move before the trade lands.", "warning": WARNING}


def build(args):
    pool, action, wallet = _config(), args["action"], args["wallet"]
    allowed = {"test_tokens": set(), "swap": {"pay", "amount", "slippage_bps", "min_receive"}, "add": {"pay", "amount", "slippage_bps"}, "remove": {"amount", "slippage_bps"}}.get(action if type(action) is str else "")
    if allowed is None:
        raise ValueError("action must be test_tokens, swap, add or remove.")
    if set(args) - allowed - {"action", "wallet"} or (allowed & {"pay", "amount"}) - set(args):
        raise ValueError(f"{action} takes wallet" + "".join(", " + name for name in sorted(allowed)) + ".")
    if allowed:
        parse(args["amount"]), _slippage(args)
    now, mine = _read(pool, wallet)
    has, name = now["has"], lambda side: pool[side]["symbol"] if side in "xy" else "shares"

    def enough(**needs):
        for side, amount in needs.items():
            if amount > has[side]:
                raise ValueError(f"The wallet has {show(has[side])} {name(side)} and needs {show(amount)}." + (" The action test_tokens gives test tokens." if side in "xy" else ""))

    if action == "test_tokens":
        opens = [side for side in "xy" if has[side] < FULL]
        if not opens:
            raise ValueError("The wallet already has 1,000 of each test token.")
        instructions = [_test_tokens(pool, wallet, pool[side]["mint"], mine[side]) for side in opens]
        expect = {"receive": [{"token": name(side), "amount": show(FULL - has[side])} for side in opens]}
    elif action == "swap":
        side, other = _side(pool, args["pay"])
        amount, out, _, least = _plan_swap(args, now, side, other)
        if "min_receive" in args:
            least = parse(args["min_receive"], "min_receive")
            if out < least:
                raise ValueError(f"The price moved: {show(out)} {name(other)} would come out now, less than min_receive. Nothing was built.")
        enough(**{side: amount})
        opens, instructions = [other], [_swap(pool, wallet, mine, amount, least, side)]
        expect = {"pay": [{"token": name(side), "amount": show(amount)}], "receive": [{"token": name(other), "amount": show(out), "at_least": show(least)}]}
    elif action == "add":
        side, other = _side(pool, args["pay"])
        amount = parse(args["amount"])
        want = -(-amount * now[other] // now[side]) if now[side] else 0
        most = want + want * _slippage(args) // 10_000 + 1
        limits = {side: amount, other: most}
        dx, dy, shares = quote_add(limits["x"], limits["y"], now["x"], now["y"], now["supply"])
        enough(x=dx, y=dy)
        if most >= U64:
            raise ValueError("The amount is too small or too large for this pool.")
        least = max(shares * (10_000 - _slippage(args)) // 10_000, 1)
        opens, instructions = ["shares"], [_both(pool, 1, wallet, mine, (limits["x"], limits["y"], least))]
        expect = {"pay": [{"token": name("x"), "amount": show(dx), "at_most": show(limits["x"])}, {"token": name("y"), "amount": show(dy), "at_most": show(limits["y"])}], "receive": [{"token": "shares", "amount": show(shares), "at_least": show(least)}]}
    else:
        shares = parse(args["amount"])
        enough(shares=shares)
        dx, dy = quote_remove(shares, now["x"], now["y"], now["supply"])
        low = lambda value: value * (10_000 - _slippage(args)) // 10_000
        opens, instructions = ["x", "y"], [_both(pool, 2, wallet, mine, (shares, low(dx), low(dy)))]
        expect = {"pay": [{"token": "shares", "amount": show(shares)}], "receive": [{"token": name("x"), "amount": show(dx), "at_least": show(low(dx))}, {"token": name("y"), "amount": show(dy), "at_least": show(low(dy))}]}

    if now["lamports"] < FEE_LAMPORTS:
        raise ValueError("The wallet needs at least 0.005 Devnet SOL for fees. It is free at https://faucet.solana.com.")
    mints = {"x": pool["x"]["mint"], "y": pool["y"]["mint"], "shares": pool["shares"]}
    instructions = [(BUDGET, [], struct.pack("<BI", 2, 250_000))] + [_open(wallet, mints[side], mine[side]) for side in opens if not now["open"][side]] + instructions
    if rpc("getGenesisHash", []) != DEVNET:
        raise ValueError("The node is not on Devnet.")
    try:
        latest = rpc("getLatestBlockhash", [{"commitment": "confirmed"}])["value"]
        made = base64.b64encode(transaction(wallet, instructions, latest["blockhash"])).decode()
        tried = rpc("simulateTransaction", [made, {"encoding": "base64", "sigVerify": False, "commitment": "confirmed"}])["value"]["err"]
        height = int(latest["lastValidBlockHeight"])
    except (KeyError, TypeError):
        raise ValueError("Devnet's node gave an answer that makes no sense.") from None
    if tried:
        detail = tried.get("InstructionError") if type(tried) is dict else None
        code = detail[1].get("Custom") if type(detail) is list and len(detail) == 2 and type(detail[1]) is dict else None
        raise ValueError("Devnet would refuse this: " + REASONS.get(code, "the trade does not go through") + ". Nothing was built.")
    out = {"network": "devnet", "action": action, "wallet": wallet, "signed": False, "sent": False, "transaction_base64": made, "last_valid_block_height": height, "expect": expect,
           "programs": sorted({program for program, _, _ in instructions}), "limits_are_checked_on_chain": action != "test_tokens",
           "next": ["Check that the network is Devnet and that the amounts are what your user wants.", "Sign transaction_base64 with the wallet's own signer. It is a legacy transaction with one signature.",
                    f"Send it to {PUBLIC_NODE} with sendTransaction and encoding base64, within about a minute.", "Confirm it at that node with getSignatureStatuses. Do not send the signature here: it looks like a private key, so this server refuses it. crust_amm_pool with your wallet shows the new balances."], "warning": WARNING}
    if action == "swap":
        out["sign_in_browser"] = PAGE + "?" + urllib.parse.urlencode({"pay": args["pay"], "amount": args["amount"]})
    return out


def call(name, args):
    return {"crust_amm_pool": pool_state, "crust_amm_quote": quote, "crust_amm_build": build}[name](args)
