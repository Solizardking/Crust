#!/usr/bin/env python3
"""Run the faster AMM in Agave 4.5.2's bank and in Crust's own bank, and compare both with the integer model.

    PYTHONPATH=. python benchmarks/amm-arena/fast/bank_replay.py --validator CHECKOUT --agave RUNNER

CHECKOUT is this repository with research/cv17 at or after fa273a5813e1b076dd96bc84606edc78a9f72ddd.
RUNNER is the program built from CHECKOUT/research/cv17/agave. Both banks get the same transactions, in order.
First come the 105 frozen calls on one pool, then random calls on pools of their own. For every
transaction the error, fee, compute units and account bytes must agree. All accounts are made up.
Nothing is signed, and nothing uses a network.
"""
import argparse
import hashlib
import json
import random
import struct
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[2])]
ELF = HERE / "crust_fast_amm.so"
SEED, PER_BLOCK = 45, 50


def error_of(code):
    return None if code == 0 else "InstructionError(0, ProgramFailedToComplete)" if code is None else f"InstructionError(0, Custom({code}))"


def calls(count):
    """(name, pool, state before, tag, a, b, tail), then what the model says: code, state after, numbers."""
    import oracle
    import replay as fast
    state = (0, 0, 0)
    for case in oracle.corpus():
        yield (case["name"], "frozen", state, case["tag"], case["a"], case["b"], b""), (case["code"], tuple(case["state"]), case["numbers"])
        state = tuple(case["state"])
    rng = random.Random(SEED)
    for n in range(count):
        before, tag, a, b, tail = fast.draw(rng)
        ok, code, numbers, after = fast.model(before, tag, a, b)
        yield (f"random {n}", f"random {n}", before, tag, a, b, tail), (0 if ok else code, tuple(after), numbers)


def replay(validator, runner, count):
    rows = list(calls(count))
    sys.path[:0] = [str(validator), str(validator / "sdk" / "python")]
    from crust_sdk.app import AccountMeta, Instruction
    from research.cv14.m1.bank import Account, Transaction
    from research.cv14.m1.replay import SOL, name
    from research.cv14.m4 import ledger, replay as m4
    from research.cv16 import sysvars
    from research.cv17 import clock_reference as clock

    pid, elf = name("crust amm fast"), ELF.read_bytes()
    genesis, blocks, facts = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}, [[]], []
    for at in range(0, len(rows), PER_BLOCK):
        block = []
        for (title, pool, before, tag, a, b, tail), _ in rows[at:at + PER_BLOCK]:
            payer, key = name(f"amm payer {title}"), name(f"amm pool {pool}")
            genesis[payer] = Account(SOL)
            genesis.setdefault(key, Account(SOL, struct.pack("<3Q", *before) + tail, pid))
            data = struct.pack("<3Q", tag, a, b)
            block.append((title, Transaction(payer, (Instruction(pid, (AccountMeta(key, False, True),), data),)), ledger.blockhash(len(blocks) - 1)))
        blocks.append(block)
    chain = clock.Clocked(genesis, {pid: elf})
    pools = {}
    results = []
    for n, block in enumerate(blocks[1:], 1):                   # one transaction at a time, to see each pool after it
        outcomes = []
        for (title, tx, blockhash), ((_, pool, before, _, _, _, tail), (code, after, _)) in zip(block, rows[(n - 1) * PER_BLOCK:]):
            got, key = chain.execute(tx, blockhash), tx.instructions[0].accounts[0].address
            if got.error != error_of(code) or chain.bank.get(key).data != struct.pack("<3Q", *after) + tail or pools.get(pool, before) != before:
                raise AssertionError(f"{title}: Crust's bank says {got}, the model {code}, {after}")
            pools[pool] = after
            outcomes.append(got)
            facts.append({"name": title, "units": got.units, "fee": got.fee})
        digest = chain.end_block(ledger.blockhash(n))
        results.append((outcomes, digest, {k: chain.bank.get(k) for k in m4.keys_of(block)}, sum(a.lamports for a in chain.bank.accounts.values())))
    asked = m4.request(genesis, {pid: elf}, blocks, chain)
    asked["watch"] = [k for k in asked["watch"] if k not in chain.bank.programs]
    asked["sysvars"] = [sysvars.CLOCK, sysvars.RENT]
    for n, block in enumerate(asked["blocks"], 1):
        block["clock"] = clock.clock_of(n)
    compared, end, _ = m4.check(blocks, genesis, results, m4.agave(runner, asked))
    if end != chain.bank.accounts:
        raise AssertionError("the final accounts differ")
    kinds = Counter("accepted" if code == 0 else "abort" if code is None else f"error {code}" for _, (code, _, _) in rows)
    swaps = [fact["units"] for fact in facts[5:105]]
    return {"schema": "crust/amm-arena-fast-banks/v1", "elf_sha256": hashlib.sha256(elf).hexdigest(), "banks": ["Agave 4.5.2", "Crust CV-17"],
            "agave_runner_sha256": hashlib.sha256(Path(runner).read_bytes()).hexdigest(), "transactions": len(rows), "blocks": len(blocks) - 1,
            "results": dict(sorted(kinds.items())), "account_comparisons": compared, "differences": 0,
            "frozen_swap_units": {"mean": sum(swaps) / len(swaps), "min": min(swaps), "max": max(swaps)},
            "logs_compared": False, "signatures_checked": False, "voting": False}


def main():
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--validator", type=Path, required=True)
    options.add_argument("--agave", type=Path, required=True)
    options.add_argument("--calls", type=int, default=2000)
    args = options.parse_args()
    print(json.dumps(replay(args.validator.resolve(), args.agave, args.calls), indent=1))


if __name__ == "__main__":
    main()
