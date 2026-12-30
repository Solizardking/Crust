"""Transactions that the virtual machine stops: a division by zero, and running out of units.

Both banks must agree on the exact error, fee, compute units, every named account after each block, and the total of
all lamports. All accounts are made up. Nothing is signed, and nothing uses a network.

    python -m research.cv16.fault_reference --agave PATH        # the runner from research/cv14/m4/agave
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import struct

from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction, describe
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain
from research.cv16 import instructions as isa, ordinary_reference as ordinary, sbpf
from research.cv16.bank import Bank
from research.cv16.syscalls_reference import DATA, FINISH, START, call, file, keep

LIMIT, SYSTEM, TRANSFER = sbpf.MAX_UNITS, 3_000, 150        # units: added by a program or a System instruction, and used by a transfer
FAILED, EXCEEDED = "ProgramFailedToComplete", "ComputationalBudgetExceeded"
WRITE = [(0x7A, 9, 0, 0, 41)]                               # stores 41 in the first eight bytes of the account
DIVIDE = {"div32": 0x3C, "mod32": 0x9C, "div64": 0x3F, "mod64": 0x9F}
RANDOM_PROGRAMS, RUNS, PER_BLOCK = 200, 3, 100


def divide(op, divisor):
    return [*WRITE, (0xB7, 2, 0, 0, 7), (isa.CONSTANT, 3, 0, 0, divisor), (op, 2, 3, 0, 0), *keep(2, 1)]


def spend(total):
    """A program that succeeds and uses exactly this many units: it writes 41 and logs zeros from the stack."""
    return [*WRITE, *call("sol_log_", sbpf.STACK, total - 7)]


def programs():
    """Each program works on its own account of 16 bytes."""
    rows = {"ok": WRITE, "units left": [*WRITE, *call("sol_remaining_compute_units"), *keep(0, 1)],
            "endless": [*WRITE, (0x05, 0, 0, 2, 0)], "straight": [*WRITE, *[(0x07, 9, 0, 0, 0)] * 300]}
    rows |= {f"{title} by {divisor:#x}": divide(op, divisor) for title, op in DIVIDE.items() for divisor in (0, 1 << 32, 7)}
    rows |= {f"spend {n}": spend(n) for n in (LIMIT - TRANSFER, LIMIT - TRANSFER + 1, LIMIT - 100, LIMIT - 1, LIMIT, LIMIT + 1, 250_000)}
    return {title: file([[*START, *parts, *FINISH]]) for title, parts in rows.items()}


def cases():
    """(title, instructions, error, units). An instruction names a program, or is "transfer" of one SOL. All of them name what Agave must say."""
    def fails(at, error=FAILED):
        return f"InstructionError({at}, {error})"
    rows = []
    for title, op in DIVIDE.items():
        rows += [(f"{title} by zero", [f"{title} by 0x0"], fails(0), LIMIT), (f"{title} by seven", [f"{title} by 0x7"], None, 8),
                 # The 32-bit forms see a zero here. The 64-bit forms do not.
                 (f"{title} by 1 << 32", [f"{title} by 0x100000000"], *((fails(0), LIMIT) if op & 7 == 4 else (None, 8)))]
    zero = "div64 by 0x0"
    return rows + [
        ("a write before the fault", ["ok", zero], fails(1), 2 * LIMIT),
        ("nothing runs after the fault", [zero, "ok"], fails(0), 2 * LIMIT),
        ("a transfer before the fault", ["transfer", zero], fails(1), LIMIT + SYSTEM),
        ("a transfer after the fault", [zero, "transfer"], fails(0), LIMIT + SYSTEM),
        ("the last unit", [f"spend {LIMIT}"], None, LIMIT),
        ("one unit too few", [f"spend {LIMIT + 1}"], fails(0), LIMIT),
        ("a syscall that costs too much", ["spend 250000"], fails(0, EXCEEDED), LIMIT),
        ("a loop that never ends", ["endless"], fails(0), LIMIT),
        ("one instruction uses the units of two", ["spend 250000", "ok"], None, 250_004),
        ("the second instruction finds too few left", ["spend 250000", f"spend {LIMIT - 100}"], fails(1, EXCEEDED), 2 * LIMIT),
        ("both use everything", [f"spend {LIMIT}", f"spend {LIMIT}"], None, 2 * LIMIT),
        ("one unit left for the second", [f"spend {LIMIT}", f"spend {LIMIT - 1}", "ok", "straight"], None, 2 * LIMIT + 307),
        ("a loop takes what the others left", ["ok", "endless", "ok"], fails(1), 3 * LIMIT),
        ("nothing is left for the second", ["spend 250000", "endless"], fails(1), 2 * LIMIT),
        ("the units that the program sees", ["ok", "transfer", "units left"], None, 4 + TRANSFER + 106),
        ("seven programs use the most a transaction can", [f"spend {LIMIT}"] * 7, None, 7 * LIMIT),
        ("an eighth program finds nothing", [f"spend {LIMIT}"] * 7 + ["ok"], fails(7), 7 * LIMIT),
        ("a transfer finds nothing", [f"spend {LIMIT}"] * 7 + ["transfer"], fails(7, EXCEEDED), 7 * LIMIT),
        ("a transfer finds one unit too few", [f"spend {LIMIT}"] * 6 + [f"spend {LIMIT - TRANSFER + 1}", "transfer"], fails(7, EXCEEDED), 7 * LIMIT),
        ("a transfer finds just enough", [f"spend {LIMIT}"] * 6 + [f"spend {LIMIT - TRANSFER}", "transfer"], None, 7 * LIMIT)]


def fixtures():
    """The first accounts, the programs, the blocks and what each titled case must give."""
    files = programs()
    genesis, elfs, blocks, expected = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}, {name(f"cv16 fault {t}"): elf for t, elf in files.items()}, [[]], {}
    for title, kinds, error, units in cases():
        payer, wallet = name(f"cv16 fault payer {title}"), name(f"cv16 fault wallet {title}")
        genesis |= {payer: Account(100 * SOL), wallet: Account(SOL)}
        rows = []
        for n, kind in enumerate(kinds):
            if kind == "transfer":
                rows.append(Instruction(SYSTEM_PROGRAM, (AccountMeta(payer, True, True), AccountMeta(wallet, False, True)), struct.pack("<IQ", 2, SOL)))
                continue
            pid, key = name(f"cv16 fault {kind}"), name(f"cv16 fault data {title} {n}")
            genesis[key] = Account(SOL, struct.pack("<2Q", 10 + n, 20 + n), pid)
            rows.append(Instruction(pid, (AccountMeta(key, False, True),), b""))
        expected[title] = (error, units)
        blocks.append([(title, Transaction(payer, tuple(rows)), ledger.blockhash(len(blocks) - 1))])
    rows, payer = [], name("cv16 fault random payer")
    genesis[payer] = Account(100 * SOL)
    for n in range(RANDOM_PROGRAMS):
        pid, rng = name(f"cv16 fault random {n}"), random.Random(f"crust cv16 fault data {n}")
        elfs[pid] = ordinary.random_program(n, zeros=True)
        for run in range(RUNS):
            key, words = name(f"cv16 fault random {n}/{run}"), [rng.choice((0, 1 << 32, rng.choice(ordinary.RIGHT), rng.getrandbits(64))) for _ in range(8)]
            genesis[key] = Account(SOL, struct.pack("<8Q", *words), pid)
            rows.append((f"random {n}/{run}", Transaction(payer, (Instruction(pid, (AccountMeta(key, False, True),), b""),))))
    for at in range(0, len(rows), PER_BLOCK):
        blocks.append([(*row, ledger.blockhash(len(blocks) - 1)) for row in rows[at:at + PER_BLOCK]])
    return genesis, elfs, blocks, expected


def local(genesis, elfs, blocks, expected):
    """This bank's results, checked against what ``cases`` says: error, fee, units unless they are None, and no trace of a failed transaction but the fee."""
    chain = Chain(genesis, m4.CONFIG, {}, ledger.LEADER, ledger.blockhash(0))
    chain.bank = Bank(genesis, m4.CONFIG, elfs)
    results = m4.run(chain, blocks, only_included=True)
    for block, (outcomes, _, accounts, _) in zip(blocks[1:], results, strict=True):
        for (title, tx, _), outcome in zip(block, outcomes, strict=True):
            fee = m4.CONFIG.lamports_per_signature * len({tx.payer, *(a.address for i in tx.instructions for a in i.accounts if a.signer)})
            if title in expected and (outcome.error, outcome.units if expected[title][1] is not None else None, outcome.fee) != (*expected[title], fee):
                raise AssertionError(f"{title}: {outcome}, expected {expected[title]}")
            if title in expected and outcome.error and accounts[tx.payer].lamports != genesis[tx.payer].lamports - fee:
                raise AssertionError(f"{title}: the payer lost more or less than the fee")
            for key in {a.address for i in tx.instructions for a in i.accounts} - {tx.payer}:
                if outcome.error and accounts[key] != genesis.get(key, chain.bank.held({}, key)):
                    raise AssertionError(f"{title}: {key} changed")
    return chain, results


def summary(blocks, expected, results):
    outcomes = [o for block, *_ in results for o in block]
    named = [{"case": title, **describe(o)} for (title, _, _), o in zip((row for block in blocks[1:] for row in block), outcomes, strict=True) if title in expected]
    return {"transactions": len(outcomes), "failed": sum(o.status == "failed" for o in outcomes), "facts_sha256": m4.facts_sha256(results), "cases": named}


def agree(runner, genesis, elfs, blocks, expected):
    """Compares both banks. Returns how many accounts, and the summary. Stops at the first difference."""
    chain, results = local(genesis, elfs, blocks, expected)
    asked = m4.request(genesis, elfs, blocks, chain)
    asked["watch"] = [k for k in asked["watch"] if k not in chain.bank.programs]        # they never change, and each block compares the ones it names
    count, end, facts = m4.check(blocks, genesis, results, m4.agave(runner, asked))
    mine = summary(blocks, expected, results)
    if facts != mine["facts_sha256"] or end != chain.bank.accounts:
        raise AssertionError("the final accounts differ")
    return count, mine


def replay(runner):
    count, mine = agree(runner, *fixtures())
    return {"schema": "crust/cv16-fault-reference/v1", "reference": "Agave 4.5.2", "reference_executable_sha256": sha256(Path(runner).read_bytes()).hexdigest(),
            "random_programs": RANDOM_PROGRAMS, "account_comparisons": count, "differences": 0, **mine,
            "signatures_checked": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    print(json.dumps(replay(parser.parse_args().agave), indent=2))
