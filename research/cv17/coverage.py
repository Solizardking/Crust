"""What does the joined CV-17 bank (`old_programs.OldProgramBank`) still lack for real Devnet transactions? It counts, it runs none of them.

    PYTHONPATH=.:sdk/python python -m research.cv17.coverage --again research/cv17/coverage-receipt.json > NEW.json      reads Devnet, about three minutes

`shadow.py` asks the same of the older CV-16 bank. This one asks the bank with everything that the later steps added. It also looks at programs that are called by other
programs, which a block lists next to each transaction. A transaction counts as open to us only if nothing at all is missing but the accounts from before the block.
That is a count of what is implemented. It does not say that the result would be right. Nothing here signs, sends or votes.
"""
import argparse
import base64
from collections import Counter
import hashlib
import json
import struct
import sys

from crust_sdk.app import SYSTEM_PROGRAM, Instruction, address
from research.cv14.m1.bank import Unsupported
from research.cv16 import instructions as isa, sbpf, syscalls, sysvars
from research.cv17 import message, sbpf_v0
from research.cv17.compute_budget import COMPUTE_BUDGET, parse_budget
from research.cv17.message import SIGNATURE_CHECKS, Unreadable
from research.cv17.old_programs import table as system_calls
from research.cv17.shadow import GENESIS, UPGRADEABLE, ask, names

SCHEMA = "crust/cv17-devnet-coverage/v1"
SYSTEM = {0: "CreateAccount", 1: "Assign", 2: "Transfer", 3: "CreateAccountWithSeed", 4: "AdvanceNonceAccount", 5: "WithdrawNonceAccount", 6: "InitializeNonceAccount",
          7: "AuthorizeNonceAccount", 8: "Allocate", 9: "AllocateWithSeed", 10: "AssignWithSeed", 11: "TransferWithSeed", 12: "UpgradeNonceAccount"}
SYSTEM_SIZES = {0: 52, 2: 12, 8: 12}                                    # the instructions that the bank has, with their exact length
INCINERATOR = "1nc1nerator11111111111111111111111111111111"
NATIVE = "NativeLoader1111111111111111111111111111111"


def program(found, table):
    """(file version, what is missing to run this file). ``found`` is the owner and the bytes, or None."""
    if not found or found[1][:4] != b"\x7fELF":
        return "none", {"a program without a file"}
    raw = found[1]
    version, known = struct.unpack_from("<I", raw, 48)[0], {syscalls.identifier(name): name for name in syscalls.NAMES}
    try:
        if version == 0:
            lacks = {f"system call {name}" for name in names(raw) if syscalls.identifier(name) not in table}
            if lacks:
                return "v0", lacks
            sbpf_v0.load_v0(raw, syscall_table=table)
            return "v0", set()
        if version != 3:
            return f"v{version}", {f"file version v{version}"}
        code = sbpf.load(raw)[0]
        if why := isa.refusal(code, syscalls=True):
            return "v3", {f"v3 file: {why}"}
    except Unsupported as why:
        return f"v{version}", {f"v{version} file: {why}"}
    lacks, at = set(), 0
    while at < len(code):
        if code[at] == isa.CALL and code[at + 1] >> 4 != isa.FUNCTION:
            call = struct.unpack_from("<I", code, at + 4)[0]
            if call not in table:
                lacks.add(f"system call {known.get(call, 'with no known name')}")
        at += 16 if code[at] == isa.CONSTANT else 8
    return "v3", lacks


def step(key, data, programs):
    """What is missing for one instruction, whether the transaction or another program gives it."""
    if key == SYSTEM_PROGRAM:
        kind = struct.unpack_from("<I", data)[0] if len(data) >= 4 else None
        return set() if SYSTEM_SIZES.get(kind) == len(data) else {f"System {SYSTEM.get(kind, 'instruction of another kind')}"}
    if key == COMPUTE_BUDGET:
        return set()
    if key in SIGNATURE_CHECKS:
        return {"signature check programs"}
    if key in programs:
        return programs[key][1]
    return {f"built-in program {key}"}


def missing(tx, meta, programs):
    """Everything that is missing for a transaction. An empty set: only the accounts from before the block."""
    loaded = meta.get("loadedAddresses") or {}
    keys = [*tx.keys, *loaded.get("writable", []), *loaded.get("readonly", [])]
    out = {f"version {tx.version} messages"} if str(tx.version) not in ("legacy", "0") else set()
    plain = [Instruction(keys[i.program], tuple(i.accounts), bytes(i.data)) for i in tx.instructions]
    try:
        parse_budget(plain)
    except Unsupported as why:
        out.add(f"Compute Budget: {why}")
    for i in plain:
        if i.program_id == COMPUTE_BUDGET and i.data[:1] == b"\1" and i.data[1:5] != struct.pack("<I", sbpf.HEAP_SIZE):
            out.add("more heap than 32 KiB")                            # the bank reads this instruction, but its programs still get 32 KiB
        for key in {keys[a] for a in i.accounts}:
            if key == INCINERATOR:
                out.add("the incinerator")
            elif key.endswith("1" * 16) and key not in (SYSTEM_PROGRAM, sysvars.CLOCK, sysvars.RENT):
                out.add(f"runtime account {key}")
        out |= step(i.program_id, i.data, programs)
    for group in meta.get("innerInstructions") or []:
        for i in group["instructions"]:
            out |= step(keys[i["programIdIndex"]], base58(i["data"]), programs)
    return out


def base58(text):
    """The bytes of an inner instruction."""
    number = 0
    for letter in text:
        number = number * 58 + "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz".index(letter)
    return bytes(len(text) - len(text.lstrip("1"))) + (number.to_bytes((number.bit_length() + 7) // 8, "big") if number else b"")


def order(rows):
    """Which missing piece to build next: always the one that opens most transactions, and if none opens any alone, the one that most still need."""
    left, out, opened = [set(r) for r in rows if r], [], sum(not r for r in rows)
    while left:
        alone, needed = Counter(next(iter(r)) for r in left if len(r) == 1), Counter(x for r in left for x in r)
        best = min(needed, key=lambda x: (-alone[x], -needed[x], x))
        left = [r for r in (r - {best} for r in left) if r]
        now = len(rows) - len(left)
        out.append({"build": best, "needed_by": needed[best], "open_after_it": now, "newly_open": now - opened})
        opened = now
    return out


def summary(blocks, files):
    table = system_calls()
    native = {key for key, found in files.items() if found and found[0] == NATIVE}
    programs = {key: program(found, table) for key, found in files.items() if key not in native and key != SYSTEM_PROGRAM}
    rows, unread = [], 0
    for block in blocks:
        for row in block["transactions"]:
            try:
                tx = message.parse(base64.b64decode(row["transaction"][0], validate=True))
            except (Unreadable, ValueError):
                unread += 1
                rows.append({"a message that is not readable"})
                continue
            rows.append(missing(tx, row["meta"], programs))
    needed = Counter(x for r in rows for x in r)
    return {"transactions": len(rows), "only_the_accounts_are_missing": sum(not r for r in rows), "something_else_is_missing": sum(bool(r) for r in rows), "not_readable": unread,
            "run_with_the_right_result": "NOT RUN: a block does not hold the accounts from before it", "missing_for": dict(sorted(needed.items(), key=lambda x: (-x[1], x[0]))), "build_order": order(rows),
            "system_calls": {"in_the_bank": len(table), "in_agave": len(syscalls.NAMES)},
            "programs": {key: {"file": version, "sha256": hashlib.sha256(files[key][1]).hexdigest() if files[key] else None, "missing": sorted(lacks)} for key, (version, lacks) in sorted(programs.items())}}


def read_files(keys, files):
    """Reads what these programs are on Devnet today. It can differ from what they were in the block."""
    keys, how = sorted(set(keys) - files.keys()), {"encoding": "base64", "commitment": "finalized"}
    for at in range(0, len(keys), 50):
        for key, v in zip(keys[at:at + 50], ask("getMultipleAccounts", keys[at:at + 50], how)["value"], strict=True):
            files[key] = (v["owner"], base64.b64decode(v["data"][0])) if v else None
    places = [(key, address(files[key][1][4:36])) for key in keys if files[key] and files[key][0] == UPGRADEABLE and files[key][1][:4] == b"\2\0\0\0"]
    for at in range(0, len(places), 4):
        for (key, _), v in zip(places[at:at + 4], ask("getMultipleAccounts", [p for _, p in places[at:at + 4]], how)["value"], strict=True):
            files[key] = (UPGRADEABLE, base64.b64decode(v["data"][0])[45:]) if v else None


def used(block):
    out = set()
    for row in block["transactions"]:
        try:
            tx = message.parse(base64.b64decode(row["transaction"][0]))
        except Unreadable:
            continue
        loaded = row["meta"].get("loadedAddresses") or {}
        keys = [*tx.keys, *loaded.get("writable", []), *loaded.get("readonly", [])]
        out |= set(tx.programs()) | {keys[i["programIdIndex"]] for g in row["meta"].get("innerInstructions") or [] for i in g["instructions"]}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--again", required=True, help="a receipt of this module or of shadow.py: its blocks are read once more")
    args = parser.parse_args()
    with open(args.again, encoding="utf-8") as file:
        wanted = json.load(file)["blocks"]
    if ask("getGenesisHash") != GENESIS:
        raise SystemExit("this is not Devnet")
    blocks, files = [], {}
    for n, was in enumerate(wanted):
        got = ask("getBlock", was["slot"], {"encoding": "base64", "transactionDetails": "full", "rewards": False, "commitment": "finalized", "maxSupportedTransactionVersion": 1}, pause=1.2)
        if got["blockhash"] != was["blockhash"]:
            raise SystemExit(f"slot {was['slot']} holds another block than before")
        blocks.append({"slot": was["slot"], "blockhash": was["blockhash"], "transactions": got["transactions"]})
        print(f"{n + 1}/{len(wanted)}", file=sys.stderr, flush=True)
    read_files(set().union(*map(used, blocks)), files)
    print(json.dumps(receipt(blocks, files), indent=1))


def receipt(blocks, files):
    return {"schema": SCHEMA, "cluster": "devnet", "genesis": GENESIS, "votes": False, "signs": False, "blocks": [{"slot": b["slot"], "blockhash": b["blockhash"], "transactions": len(b["transactions"])} for b in blocks],
            **summary(blocks, files)}


if __name__ == "__main__":
    main()
