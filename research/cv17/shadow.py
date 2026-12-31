"""Runs finalized Devnet transactions in the Crust bank, and counts exactly which ones it cannot run yet, and why.

    PYTHONPATH=.:sdk/python python -m research.cv17.shadow --blocks 40 --every 200 > NEW.json

It reads a public server slowly, holds no key, and sends nothing. It is not a validator: the server says which blocks are final and
what each account held before. No other engine is used in place of the Crust bank: what the bank does not support stays unsupported.
"""
import argparse
import base64
from collections import Counter
import json
import struct
import sys
import time
import urllib.error
import urllib.request

from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, Instruction, address
from research.cv14.m1.bank import Account, Config, Transaction, Unsupported
from research.cv16 import instructions as isa, sbpf, syscalls
from research.cv17.syscalls_parity import cv17_syscall_registry
from research.cv16.bank import Bank
from research.cv17 import message
from research.cv17.message import BUDGET, BUILT_IN, SIGNATURE_CHECKS, Unreadable

URL, GENESIS = "https://api.devnet.solana.com", "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
READS = {"getGenesisHash", "getSlot", "getBlocksWithLimit", "getBlock", "getMultipleAccounts", "getMinimumBalanceForRentExemption", "getVersion"}
UPGRADEABLE = "BPFLoaderUpgradeab1e11111111111111111111111"


def ask(method, *params, pause=1.6):
    if method not in READS:
        raise ValueError("this only reads")
    request = urllib.request.Request(URL, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                     {"Content-Type": "application/json", "User-Agent": "crust-observer"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                answer = json.load(reply)
            break
        except urllib.error.HTTPError as refused:
            if refused.code != 429 or attempt == 4:
                raise
            time.sleep(min(60, int(refused.headers.get("Retry-After") or 0) + 10))
    time.sleep(pause)
    if "error" in answer:
        raise RuntimeError(f"{method}: {answer['error']}")
    return answer["result"]


# -- which programs could run

def program_file(raw):
    """The version of a program file, the system calls it names, and why the Crust interpreter would not run it."""
    if raw[:4] != b"\x7fELF" or len(raw) < 64:
        return "none", [], "no program file"
    flags = struct.unpack_from("<I", raw, 48)[0]
    if flags != 3:
        return f"v{flags}", names(raw), f"file version v{flags}"
    try:
        code, _, _ = sbpf.load(raw)
        why = isa.refusal(code, syscalls=True)
    except Unsupported as refused:
        return "v3", [], f"v3, but {refused}"
    if why:
        return "v3", [], f"v3, but {why}"
    called, known = set(), {syscalls.identifier(name): name for name in syscalls.NAMES}
    at = 0
    while at < len(code):
        if code[at] == isa.CALL and code[at + 1] >> 4 != isa.FUNCTION:
            called.add(known.get(struct.unpack_from("<I", code, at + 4)[0], "an unknown one"))
        at += 16 if code[at] == isa.CONSTANT else 8
    lacks = {name for name in called if syscalls.identifier(name) not in cv17_syscall_registry()}
    return "v3", sorted(called), "v3, with system calls that are not there yet" if lacks else ""


def names(raw):
    """The system calls that a v0, v1 or v2 file asks the loader for: the names without a value in its dynamic symbols."""
    try:
        start, size, count = struct.unpack_from("<Q", raw, 40)[0], *struct.unpack_from("<HH", raw, 58)
        parts = [struct.unpack_from("<IIQQQQIIQQ", raw, start + size * n) for n in range(count)]
        found = set()
        for _, kind, _, _, offset, length, link, _, _, _ in parts:
            if kind == 11:
                texts = parts[link][4]
                for at in range(offset, offset + length, 24):
                    name, info, _, section, _, _ = struct.unpack_from("<IBBHQQ", raw, at)
                    if name and not section:
                        found.add(raw[texts + name:raw.index(b"\0", texts + name)].decode("ascii"))
        return sorted(found)
    except (struct.error, IndexError, ValueError, UnicodeDecodeError):
        return ["not readable"]


def look_up(programs):
    """What each program is on Devnet today. It can differ from what it was in the block."""
    out, programs = {}, sorted(programs)
    for at in range(0, len(programs), 50):
        for key, value in zip(programs[at:at + 50], ask("getMultipleAccounts", programs[at:at + 50], {"encoding": "base64", "commitment": "finalized"})["value"], strict=True):
            out[key] = (value["owner"], base64.b64decode(value["data"][0])) if value else ("", b"")
    places = {key: address(data[4:36]) for key, (owner, data) in out.items() if owner == UPGRADEABLE and data[:4] == b"\2\0\0\0"}
    keys = sorted(places)
    for at in range(0, len(keys), 4):
        for key, value in zip(keys[at:at + 4], ask("getMultipleAccounts", [places[k] for k in keys[at:at + 4]], {"encoding": "base64", "commitment": "finalized"})["value"], strict=True):
            out[key] = (UPGRADEABLE, base64.b64decode(value["data"][0])[45:] if value else b"")
    return {key: program_file(data) for key, (_, data) in out.items()}


# -- one transaction

def missing(tx, programs):
    """Everything that the Crust bank lacks for this transaction, not only the first thing."""
    out = set()
    if tx.version != "legacy":
        out.add(f"version {tx.version} messages")
    if tx.tables:
        out.add("lookup tables")
    for key in set(tx.programs()):
        if key == BUDGET:
            out.add("Compute Budget instructions")
        elif key in SIGNATURE_CHECKS:
            out.add("signature check programs")
        elif key in BUILT_IN - {SYSTEM_PROGRAM}:
            out.add("other built-in programs")
        elif key != SYSTEM_PROGRAM:
            why = programs.get(key, ("", [], "a program that was not read"))[2]
            out.add(f"programs: {why}" if why else "programs: their accounts' data is not in a block")
    return out


def execute(tx, meta, config):
    """The Crust bank's own answer for a transaction of System instructions, or Unsupported.

    A block says how many lamports each account held before, but not its owner or data. Here they count as plain wallets. If one is
    not, the answers differ, and that is reported as a difference.
    """
    held = {key: Account(lamports) for key, lamports in zip(tx.keys, meta["preBalances"], strict=True) if key not in BUILT_IN and lamports}
    bank = Bank(held, config, {})
    outcome = bank.execute(Transaction(tx.keys[0], tuple(Instruction(tx.keys[i.program], tuple(
        AccountMeta(tx.keys[a], a < tx.signers, tx.writable(a)) for a in i.accounts), i.data) for i in tx.instructions)))
    after = [meta["preBalances"][n] if key in BUILT_IN else bank.get(key).lamports for n, key in enumerate(tx.keys)]
    return outcome, after


def failure(err):
    """The server's form of an error in the bank's words."""
    if err is None or isinstance(err, str):
        return err
    (kind, what), = err.items()
    if kind != "InstructionError":
        return f"{kind}({what['account_index']})" if isinstance(what, dict) else kind
    index, inner = what
    return f"InstructionError({index}, {inner if isinstance(inner, str) else '{}({})'.format(*next(iter(inner.items())))})"


def judge(row, programs, config):
    """("same", "different" or "unsupported", the reasons) for one transaction, and whether its fee is the one that was charged."""
    meta = row["meta"]
    try:
        tx = message.parse(base64.b64decode(row["transaction"][0], validate=True))
    except (Unreadable, ValueError) as why:
        return "unsupported", [f"not readable: {why}"], None
    fee = message.fee(tx) == meta["fee"]
    lacks = missing(tx, programs)
    if lacks:
        return "unsupported", sorted(lacks), fee
    try:
        outcome, after = execute(tx, meta, config)
    except Unsupported as why:
        return "unsupported", [f"System: {why}"], fee
    pairs = {"error": (outcome.error, failure(meta["err"])), "fee": (outcome.fee, meta["fee"]), "units": (outcome.units, meta["computeUnitsConsumed"]),
             "lamports": (after, meta["postBalances"])}
    wrong = [name for name, (ours, theirs) in pairs.items() if ours != theirs]
    return "different" if wrong else "same", wrong, fee


def summary(blocks, programs, config):
    results, fees, reasons, alone, wrong, versions = Counter(), Counter(), Counter(), Counter(), [], Counter()
    for block in blocks:
        for n, row in enumerate(block["transactions"]):
            result, why, fee = judge(row, programs, config)
            results[result] += 1
            fees["not read" if fee is None else "same" if fee else "different"] += 1
            if fee is False or result == "different":
                wrong.append({"slot": block["slot"], "transaction": n, "what": why if result == "different" else ["fee"]})
            if result == "unsupported":
                reasons.update(why)
                if len(why) == 1:
                    alone.update(why)
    used, calls = Counter(), Counter()
    for block in blocks:
        for row in block["transactions"]:
            try:
                found = set(message.parse(base64.b64decode(row["transaction"][0])).programs())
            except Unreadable:
                continue
            used.update(found & programs.keys())
    for key in used:
        versions[programs[key][0]] += 1
        calls.update(programs[key][1])
    return {"transactions": sum(results.values()), "crust_bank": {k: results[k] for k in ("same", "different", "unsupported")}, "fees": {k: fees[k] for k in ("same", "different", "not read")},
            "differences": wrong, "missing_for": dict(reasons.most_common()), "the_only_thing_missing_for": dict(alone.most_common()),
            "programs": {"count": len(used), "file_versions": dict(versions.most_common()), "programs_that_name_a_system_call": dict(calls.most_common()),
                         "system_calls_not_there_yet": {k: n for k, n in calls.most_common() if k not in syscalls.NAMES or syscalls.identifier(k) not in cv17_syscall_registry()}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--blocks", type=int, default=40)
    parser.add_argument("--every", type=int, default=200, help="slots between two blocks")
    parser.add_argument("--again", help="an earlier receipt: reads its blocks once more")
    args = parser.parse_args()
    before = json.load(open(args.again, encoding="utf-8")) if args.again else {}
    again = before.get("shadow", before).get("blocks", [])
    if ask("getGenesisHash") != GENESIS:
        raise SystemExit("this is not Devnet")
    newest, blocks = ask("getSlot", {"commitment": "finalized"}) - 10, []
    for n in range(len(again) or args.blocks):
        slot = again[n]["slot"] if again else ask("getBlocksWithLimit", newest - n * args.every, 1, {"commitment": "finalized"}, pause=.8)[0]
        block = ask("getBlock", slot, {"encoding": "base64", "transactionDetails": "full", "rewards": False, "commitment": "finalized", "maxSupportedTransactionVersion": 1})
        if again and block["blockhash"] != again[n]["blockhash"]:
            raise SystemExit(f"slot {slot} holds another block than before")
        blocks.append({"slot": slot, "blockhash": block["blockhash"], "transactions": block["transactions"]})
        print(f"{n + 1}/{len(again) or args.blocks}: slot {slot}, {len(block['transactions'])} transactions", file=sys.stderr, flush=True)
    seen = set()
    for block in blocks:
        for row in block["transactions"]:
            try:
                seen.update(message.parse(base64.b64decode(row["transaction"][0])).programs())
            except Unreadable:
                pass
    programs = look_up(seen - BUILT_IN - SIGNATURE_CHECKS)
    rent = ask("getMinimumBalanceForRentExemption", 0)
    if rent % 128:
        raise SystemExit("a rent that this bank does not know")
    config = Config(message.PER_SIGNATURE, rent // 128)
    print(json.dumps({"schema": "crust/cv17-devnet-shadow/v1", "cluster": "devnet", "genesis": GENESIS, "server_version": ask("getVersion")["solana-core"], "votes": False, "signs": False,
                      "rent_per_byte": rent // 128, "blocks": [{"slot": b["slot"], "blockhash": b["blockhash"], "transactions": len(b["transactions"])} for b in blocks],
                      **summary(blocks, programs, config)}, indent=1))


if __name__ == "__main__":
    main()
