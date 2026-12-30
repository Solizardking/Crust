"""Offline bounded Compute Budget replay. No signatures, network or deployment."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import struct

from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction, describe
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain
from research.cv16 import fault_reference as faults
from research.cv16.compute_budget import Bank, COMPUTE_BUDGET

def limit(n, tail=b""):
    return Instruction(COMPUTE_BUDGET, (), b"\x02" + struct.pack("<I", n) + tail)

def fixtures():
    files = faults.programs()
    genesis = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}
    elfs = {name("cv16 limit ok"): files["ok"]}
    blocks, expected = [[]], {}
    # The ordinary fixture costs four units; a budget builtin costs 150.
    # Use an explicit known limit and test placement without changing fee price.
    for title, n, order, tail, units in (
        ("exact limit", 154, ("budget", "ok"), b"", 154),
        ("late limit applies transaction-wide", 154, ("ok", "budget"), b"", 154),
        ("trailing bytes", 154, ("budget", "ok"), b"\x00", 154),
        ("two programs", 158, ("budget", "ok", "ok"), b"", 158),
        ("capped limit", (1 << 32) - 1, ("budget", "ok"), b"", 154),
        ("budget-only", 150, ("budget",), b"", 150),
    ):
        payer = name("cv16 limit payer " + title)
        genesis[payer] = Account(100 * SOL)
        rows = []
        for i, kind in enumerate(order):
            if kind == "budget":
                rows.append(limit(n, tail))
            else:
                key = name(f"cv16 limit data {title} {i}")
                pid = name("cv16 limit ok")
                genesis[key] = Account(SOL, struct.pack("<2Q", 10, 20), pid)
                rows.append(Instruction(pid, (AccountMeta(key, False, True),), b""))
        blocks.append([(title, Transaction(payer, tuple(rows)), ledger.blockhash(len(blocks)-1))])
        expected[title] = units
    return genesis, elfs, blocks, expected

def local():
    genesis, elfs, blocks, expected = fixtures()
    chain = Chain(genesis, m4.CONFIG, {}, ledger.LEADER, ledger.blockhash(0))
    chain.bank = Bank(genesis, m4.CONFIG, elfs)
    results = m4.run(chain, blocks, only_included=True)
    named = []
    for block, (outcomes, _, _, _) in zip(blocks[1:], results, strict=True):
        title = block[0][0]
        o = outcomes[0]
        if (o.status, o.error, o.units, o.fee) != ("processed", None, expected[title], m4.CONFIG.lamports_per_signature):
            raise AssertionError((title, o))
        named.append({"case": title, **describe(o)})
    return chain, results, named

def replay(runner=None):
    genesis, elfs, blocks, _ = fixtures()
    chain, results, named = local()
    out = {"schema":"crust/cv16-compute-limit-reference/v1",
           "transactions":len(named), "cases":named, "facts_sha256":m4.facts_sha256(results),
           "agave_run":False, "signatures_checked":False, "full_runtime_execution":False, "voting":False}
    if runner:
        count, end, facts = m4.check(blocks, genesis, results, m4.agave(runner, m4.request(genesis, elfs, blocks, chain)))
        if end != chain.bank.accounts or facts != out["facts_sha256"]:
            raise AssertionError("reference differs")
        out.update(agave_run=True, reference="Agave 4.5.2 (runner supplied by operator)",
                   reference_executable_sha256=sha256(Path(runner).read_bytes()).hexdigest(),
                   account_comparisons=count, differences=0)
    return out

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave")
    print(json.dumps(replay(p.parse_args().agave), indent=2))
