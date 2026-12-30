#!/usr/bin/env python3
"""Make the linked receipt: run the AMM in three runtimes and take the price story of the market from M27.

    PYTHONPATH=. python research/linked-receipt/make.py --validator CHECKOUT --agave RUNNER --market CHECKOUT --output NEW.json

--validator is a checkout of #1253 and RUNNER the program built from its research/cv17/agave. --market is a checkout
of #1255. Needs solders 0.29.0. All pools are made up. Nothing is signed for a network, and nothing uses one.
"""
import argparse
import hashlib
import importlib.util
import json
import random
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARENA = ROOT / "benchmarks" / "amm-arena"
sys.path[:0] = [str(HERE), str(ROOT), str(ARENA)]
import check  # noqa: E402

RANDOM_CALLS, SEED, PER_BLOCK = 395, 1, 50
TEXTS = {"pool initialized: reserve x, reserve y": 1, "swap: in, out, reserve in, reserve out": 2,
         "slippage: would receive": 3, "mul_div: result does not fit 64 bits": 4}


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def commit(folder):
    if subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=folder, check=True, capture_output=True).stdout:
        raise SystemExit(f"{folder} has changes that are not committed")
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


def cases(fast):
    """The 105 frozen calls, each on a pool that starts in the right state, then random ones."""
    import oracle
    state = (0, 0, 0)
    for case in oracle.corpus():
        yield case["name"], state, (case["tag"], case["a"], case["b"])
        state = tuple(case["state"])
    rng = random.Random(SEED)
    for n in range(RANDOM_CALLS):
        before, tag, a, b, _ = fast.draw(rng)
        yield f"random {n}", before, (tag, a, b)


def words(raw):
    return [str(v) for v in struct.unpack("<3Q", raw)]


def litesvm(rows, elf, fast):
    import replay
    vm = replay.Harness(elf)
    for _, before, data in rows:
        (ok, code, numbers, pool, _, texts), got = fast.one(vm, before, *data, b"")
        text = TEXTS[texts[0].removeprefix("Program log: ")] if texts else 0
        yield ["0" if ok else "abort" if code is None else str(code), *words(pool), str(got["cu"])], [str(text), *map(str, numbers or ())]


def banks(rows, elf, validator, runner):
    """The same calls in Crust's bank and in Agave's. Each has its own pool, so that the state after it can be seen."""
    sys.path[:0] = [str(validator), str(validator / "sdk" / "python")]
    from crust_sdk.app import AccountMeta, Instruction
    from research.cv14.m1.bank import Account, Transaction
    from research.cv14.m1.replay import SOL, name
    from research.cv14.m4 import ledger, replay as m4
    from research.cv16 import sysvars
    from research.cv17 import clock_reference as clock

    pid = name("crust linked receipt amm")
    genesis, blocks = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}, [[]]
    for at in range(0, len(rows), PER_BLOCK):
        block = []
        for title, before, data in rows[at:at + PER_BLOCK]:
            payer, pool = name(f"linked payer {title}"), name(f"linked pool {title}")
            genesis |= {payer: Account(SOL), pool: Account(SOL, struct.pack("<3Q", *before), pid)}
            block.append((title, Transaction(payer, (Instruction(pid, (AccountMeta(pool, False, True),), struct.pack("<3Q", *data)),)), ledger.blockhash(len(blocks) - 1)))
        blocks.append(block)
    chain = clock.Clocked(genesis, {pid: elf})
    ours = m4.run(chain, blocks, only_included=True)
    asked = m4.request(genesis, {pid: elf}, blocks, chain)
    asked["watch"] = [k for k in asked["watch"] if k not in chain.bank.programs]
    asked["sysvars"] = [sysvars.CLOCK, sysvars.RENT]
    for n, block in enumerate(asked["blocks"], 1):
        block["clock"] = clock.clock_of(n)
    theirs = m4.agave(runner, asked)[1:-1]

    def short(error, units, pool):
        code = "0" if error is None else "abort" if "ProgramFailedToComplete" in error else error.removeprefix("InstructionError(0, Custom(").removesuffix("))")
        return [code, *words(pool.data), str(units)]
    for block, (outcomes, _, accounts, _), row in zip(blocks[1:], ours, theirs, strict=True):
        for (_, tx, _), mine, raw in zip(block, outcomes, row["results"], strict=True):
            pool = tx.instructions[0].accounts[0].address
            error, _, units = raw
            yield short(error, units, m4.account(row["accounts"][pool])), short(mine.error, mine.units, accounts[pool])


def prices(market):
    """Each call of the private market that needs a price, with the time of the price that was in force."""
    run = json.loads((market / "research/percolator-oracle/m27/rehearsal.json").read_text(encoding="utf-8"))
    first, second = (run["signed_prices"][k]["publish_time"] for k in ("first", "second"))
    calls, start = [], first
    for tx in run["transactions"]:
        name = tx["name"]
        if name.startswith("new price in force"):
            start = second
        kind = "reduce" if name.endswith("reduce alone") else "crank" if name.endswith(": crank") else \
            "trade" if name.endswith(("buy more", "sell some")) or name in ("open 10 units", "close all") else None
        if kind:
            calls.append({"name": name, "kind": kind, "time": str(tx["unix_time"]), "in_force_from": str(start), "error": str(tx["error"] or 0)})
    return {"calls": calls, "limit_seconds": "30", "market_commit": commit(market), "program_sha256": run["elf"]["sha256"]}


def main():
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("validator", "agave", "market", "output"):
        options.add_argument(f"--{name}", type=Path, required=True)
    args = options.parse_args()
    fast = module("arena_fast_replay", ARENA / "fast" / "replay.py")
    elf, rows = (ROOT / check.FILES[0]).read_bytes(), list(cases(fast))
    calls = []
    for (name, before, data), (light, log), (agave, crust) in zip(rows, litesvm(rows, elf, fast), banks(rows, elf, args.validator.resolve(), args.agave), strict=True):
        calls.append({"name": name, "before": [*map(str, before)], "data": [*map(str, data)], "log": log, "seen": dict(zip(check.RUNTIMES, (agave, crust, light)))})
    receipt = {"schema": check.SCHEMA, "price": prices(args.market.resolve()),
               "amm": {"calls": calls, "validator_commit": commit(args.validator), "files": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in check.FILES}}}
    raw = check.canonical(receipt)
    print(json.dumps(check.report(raw), indent=1))
    with args.output.open("xb") as file:
        file.write(raw)


if __name__ == "__main__":
    main()
