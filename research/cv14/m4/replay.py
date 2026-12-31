"""Replay one ledger of consecutive blocks in the local bank and in Agave 4.5.2's bank.

    PYTHONPATH=.:sdk/python python -B -m research.cv14.m4.replay --agave PROGRAM

PROGRAM is built from the folder ``agave``; see README.md. Without it, only the local bank runs.
"""
import argparse
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import tempfile

from crust_sdk.app import address
from research.cv14.m1.bank import ABSENT, Account, Config, describe
from research.cv14.m1.replay import touched
from . import ledger
from .bank import Chain, message

HERE = Path(__file__).resolve().parent
CONFIG = Config(5000, 6960)
RESTARTS = (1, 155, 200)
SLOT_HASHES = "SysvarS1otHashes111111111111111111111111111"      # Agave creates this account in block 1 and mints its rent
SOURCES = ("bank.py", "ledger.py", "replay.py", "../m1/bank.py", "../m1/replay.py", "../m1/rules.crust", "../m2/agave.py", "../m2/bank.py", "../m2/cases.py",
           "../m3/bank.py", "../m3/cases.py", "../m3/sbpf.py", "agave/src/main.rs", "agave/Cargo.toml", "agave/Cargo.lock")


def b64(data):
    return base64.b64encode(data).decode()


def unsigned(raw):
    """A wire transaction with zeros for signatures."""
    return bytes([raw[0]]) + bytes(64 * raw[0]) + raw


def run(chain, blocks, only_included=False):
    """The outcomes of each block, the state after it, and the lamports of all accounts."""
    out = []
    for n in range(chain.height + 1, len(blocks)):
        outcomes = [chain.execute(tx, h) for _, tx, h in blocks[n]]
        if only_included and any(o.status == "rejected" for o in outcomes):
            raise AssertionError(f"block {n} has a transaction that cannot be in a block")
        digest = chain.end_block(ledger.blockhash(n))
        out.append((outcomes, digest, {k: chain.bank.get(k) for k in keys_of(blocks[n])},
                    sum(a.lamports for a in chain.bank.accounts.values())))
    return out


def keys_of(block):
    return sorted({ledger.LEADER}.union(*(touched(tx) for _, tx, _ in block)))


def request(genesis, programs, blocks, chain):
    """What the Agave program reads."""
    return {
        "accounts": {k: [a.lamports, b64(a.data), a.owner, a.executable] for k, a in sorted(genesis.items()) if k != ledger.LEADER},
        "programs": {k: b64(elf) for k, elf in sorted(programs.items())}, "leader": ledger.LEADER, "leader_lamports": ledger.LEADER_LAMPORTS,
        "vote": ledger.VOTE, "stake": ledger.STAKE, "mint": ledger.MINT, "lamports_per_signature": CONFIG.lamports_per_signature,
        "blockhashes": [address(ledger.blockhash(n)) for n in range(len(blocks))], "watch": sorted({*genesis, *ledger.accounts_of(blocks), SLOT_HASHES}),
        "blocks": [{"transactions": [b64(unsigned(message(chain.bank, tx, h))) for _, tx, h in block], "touched": keys_of(block)} for block in blocks[1:]],
    }


def agave(program, asked):
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "ledger.json"
        file.write_text(json.dumps(asked), encoding="utf-8")
        text = subprocess.run([str(Path(program).resolve(strict=True)), str(file)], check=True, capture_output=True, text=True, cwd=tmp, timeout=300).stdout
    return [json.loads(line) for line in text.splitlines()]


def account(raw):
    return ABSENT if raw is None else Account(raw[0], base64.b64decode(raw[1]), raw[2], raw[3])


def outcome(raw):
    """Agave's result in the words of the interface: status, error, fee, units."""
    error, fee, units = raw
    error = error and re.sub(r"InsufficientFundsForRent \{ account_index: (\d+) \}", r"InsufficientFundsForRent(\1)", error)
    return {"status": "rejected" if fee is None else "failed" if error else "processed", "error": error, "fee": fee or 0, "units": units}


def check(blocks, genesis, ours, theirs):
    """Every outcome, every account that a block names, the total of all lamports, and at the end every account."""
    first, *rest, last = theirs
    if first["rent_per_byte"] != CONFIG.rent_per_byte or {k: account(a) for k, a in first["accounts"].items() if a} != genesis:
        raise AssertionError("Agave did not start from the same state")
    end = {k: account(a) for k, a in last["end"].items() if a}
    outside = first["capitalization"] - sum(a.lamports for a in genesis.values()) + end.pop(SLOT_HASHES).lamports
    count = 0
    for n, (got, (outcomes, _, accounts, total)) in enumerate(zip(rest, ours, strict=True), 1):
        for (title, _, _), mine, raw in zip(blocks[n], outcomes, got["results"], strict=True):
            if describe(mine) != outcome(raw):
                raise AssertionError(f"block {n}, {title}: bank {mine}, Agave {raw}")
        for k, a in got["accounts"].items():
            if account(a) != accounts[k]:
                raise AssertionError(f"block {n}: {k}: bank {accounts[k]}, Agave {a}")
        if got["capitalization"] - outside != total:
            raise AssertionError(f"block {n}: total lamports: bank {total}, Agave {got['capitalization'] - outside}")
        count += len(accounts)
    seen = [([outcome(raw) for raw in got["results"]], None, {k: account(a) for k, a in got["accounts"].items()}, got["capitalization"] - outside)
            for got in rest]
    return count, end, facts_sha256(seen)


def facts_sha256(results):
    """One hash over all outcomes, accounts and totals. The same for the local bank and for Agave if they agree."""
    rows = [[[describe(o) if hasattr(o, "status") else o for o in outcomes],
             [[k, a.lamports, hashlib.sha256(a.data).hexdigest(), a.owner, a.executable] for k, a in sorted(accounts.items())], total]
            for outcomes, _, accounts, total in results]
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def included(blocks, results):
    """The ledger as a validator would store it: without the transactions that were rejected."""
    return [blocks[0], *([t for t, o in zip(block, outcomes, strict=True) if o.status != "rejected"]
                         for block, (outcomes, *_) in zip(blocks[1:], results, strict=True))]


def local():
    genesis, programs, blocks = ledger.build()

    def fresh():
        return Chain(genesis, CONFIG, programs, ledger.LEADER, ledger.blockhash(0))
    chain = fresh()
    results = run(chain, blocks)
    stored = included(blocks, results)
    second = run(fresh(), stored, only_included=True)
    if [(r[1], r[3]) for r in second] != [(r[1], r[3]) for r in results]:
        raise AssertionError("the stored blocks lead to another state")
    for n in RESTARTS:
        part = fresh()
        run(part, stored[:n + 1])
        part = Chain.restore(json.loads(json.dumps(part.snapshot())))
        if [r[1] for r in run(part, stored, only_included=True)] != [r[1] for r in results[n:]]:
            raise AssertionError(f"a restart after block {n} leads to another state")
    return genesis, programs, blocks, stored, chain, results


def report(program=None):
    genesis, programs, blocks, stored, chain, results = local()
    seen = Counter(o.status for outcomes, *_ in results for o in outcomes)
    states = hashlib.sha256("".join(r[1] for r in results).encode()).hexdigest()
    named = {title: {"block": n, **describe(o)} for n, (block, (outcomes, *_)) in enumerate(zip(blocks[1:], results), 1)
             for (title, _, _), o in zip(block, outcomes) if not title.startswith(("m1 step", "m3 step", "random "))}
    out = {
        "schema": "crust/cv14-m4-block-replay/v1", "config": vars(CONFIG), "source_sha256": {
            f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in SOURCES},
        "ledger": {"blocks": len(results), "genesis_accounts": len(genesis), "programs": len(programs), "offered": sum(map(len, blocks)),
                   "stored": sum(map(len, stored)), "outcomes": dict(sorted(seen.items()))},
        "bank": {"every_state_sha256": states, "facts_sha256": facts_sha256(results), "final_state_sha256": results[-1][1], "stored_blocks_match": True, "restarted_after": list(RESTARTS),
                 "restarts_match": True},
        "cases": named,
        "platform": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}",
        "review": "author only, no independent review",
        "not_checked": ["signatures", "proof of history", "bank hash", "consensus"],
    }
    if program:
        with ThreadPoolExecutor(3) as pool:
            runs = list(pool.map(lambda b: agave(program, request(genesis, programs, b, chain)), (blocks, blocks, stored)))
        if runs[0] != runs[1]:
            raise AssertionError("two runs of Agave differ")
        count, end, facts = check(blocks, genesis, results, runs[0])
        check(stored, genesis, run(Chain(genesis, CONFIG, programs, ledger.LEADER, ledger.blockhash(0)), stored), runs[2])
        if end != chain.bank.accounts:
            raise AssertionError("the final accounts differ")
        hashes = [[line.get("bank_hash") for line in r] for r in runs]
        if hashes[0] != hashes[2]:
            raise AssertionError("Agave's bank hash depends on rejected transactions")
        out["agave"] = {"solana_runtime": "4.5.2", "facts_sha256": facts, "outcomes_match": True, "accounts_compared_after_blocks": count, "total_lamports_match_after_every_block": True,
                        "final_accounts_compared": len(end), "same_twice": True, "same_from_stored_blocks": True,
                        "every_bank_hash_sha256": hashlib.sha256("".join(filter(None, hashes[0])).encode()).hexdigest(), "final_bank_hash": hashes[0][-2]}
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", metavar="PROGRAM")
    print(json.dumps(report(parser.parse_args().agave), indent=2, sort_keys=True))
