"""Every v3 arithmetic, byte-order and branch instruction, run in the CV-16 bank and in Agave 4.5.2's bank.

Each program applies one instruction to one left operand and many right operands, and stores each result in its
account. Then come random programs that mix instructions. Both banks must agree on status, fee, compute units
and every named account. All accounts are made up. Nothing is signed, and nothing uses a network.

    python -m research.cv16.ordinary_reference --agave PATH     # the runner from research/cv14/m4/agave
"""
import argparse
import hashlib
import json
import random
import struct
from types import SimpleNamespace

from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction, describe
from research.cv14.m1.replay import SOL, name
from research.cv14.m3 import cases as m3
from research.cv14.m4 import ledger, replay as m4
from research.cv16 import instructions as isa
from research.cv16.bank import Bank

TOP = (1 << 64) - 1
LEFT = (0, 1, 7, 255, (1 << 31) - 1, 1 << 31, (1 << 32) - 1, 1 << 32, 0x0123456789ABCDEF, (1 << 63) - 1, 1 << 63, TOP)
RIGHT = (*LEFT, 2, 15, 16, 65535, (1 << 31) + 1, (1 << 33) + 3, TOP - 6, TOP - (1 << 31) + 1)
IMMEDIATE = (0, 1, 2, 7, 15, 255, 65535, (1 << 31) - 1, -(1 << 31), -(1 << 31) + 1, -65536, -7, -1)
COUNTS = {32: (*range(35), 63, 64, 65, (1 << 32) + 3, TOP), 64: (*range(66), 127, 128, (1 << 32) + 3, TOP)}     # shifts
PER_BLOCK, RANDOM_PROGRAMS, RUNS = 100, 200, 3
LOAD, STORE, MOVE, END = 0x79, 0x7B, 0xB7, 0x95
AT = m3.DATA_AT


def assemble(parts):
    """``cases.assemble``, which does not know 32-bit branches: their target is worked out here."""
    starts = [0]
    for op, *_ in parts:
        starts.append(starts[-1] + (2 if op == 0x18 else 1))
    return m3.assemble([(op, dst, src, starts[off] - starts[n] - 1 if op in isa.BRANCH and op & 7 == 6 else off, imm)
                        for n, (op, dst, src, off, imm) in enumerate(parts)])


def rights(op):
    """The right operands an instruction can take: register values, or immediates."""
    if op in (isa.LITTLE, isa.BIG):
        return (16, 32, 64)
    what, bits = isa.ALU.get(op) or isa.BRANCH[op]
    if what == "neg":
        return (0,)
    if what in ("lsh", "rsh", "arsh"):
        return COUNTS[bits] if op & 8 else tuple(range(bits))
    values = RIGHT if op & 8 else IMMEDIATE
    return tuple(v for v in values if v & (1 << bits) - 1) if what in ("div", "mod") else values


def program(op):
    """Stores one result for each right operand. A branch stores 1 when it is taken, or else 0."""
    parts, register = [], bool(op & 8) and op != isa.BIG
    values = rights(op)
    for n, right in enumerate(values):
        parts.append((LOAD, 2, 1, AT, 0))
        if register:
            parts.append((LOAD, 3, 1, AT + 8 + 8 * n, 0))
        source, imm = (3, 0) if register else (0, right)
        if op in isa.BRANCH:
            parts += [(MOVE, 4, 0, 0, 1), (op, 2, source, len(parts) + 3, imm), (MOVE, 4, 0, 0, 0)]
        else:
            parts += [(op, 2, source, 0, imm), (0xBF, 4, 2, 0, 0)]
        parts.append((STORE, 1, 4, AT + 8 + 8 * (len(values) + n), 0))
    return assemble([*parts, (MOVE, 0, 0, 0, 0), (END, 0, 0, 0, 0)])


def data(op, left):
    values = rights(op)
    return struct.pack(f"<{1 + 2 * len(values)}Q", left, *(v & TOP for v in values), *(TOP - 1 for _ in values))


def random_program(n, zeros=False):
    """Random ordinary instructions on eight registers, with forward branches only. Its results are stored at the end.

    With ``zeros`` it can also divide by a register, which could hold a zero.
    """
    rng, regs = random.Random(f"crust cv16 {'fault' if zeros else 'program'} {n}"), range(2, 10)
    parts = [(LOAD, r, 1, AT + 8 * (r - 2), 0) for r in regs]
    end, choices = len(parts) + 60, sorted({*isa.ALU, *isa.BRANCH, isa.LITTLE, isa.BIG})
    while len(parts) < end:
        op, a, b = rng.choice(choices), rng.choice(regs), rng.choice(regs)
        what = (isa.ALU.get(op) or isa.BRANCH.get(op) or (None,))[0]
        if what in ("div", "mod") and op & 8 and not zeros:
            continue
        register = bool(op & 8) and op != isa.BIG
        imm = 0 if register else rng.choice(rights(op))
        parts.append((op, a, b if register else 0, rng.randrange(len(parts) + 1, end + 1) if op in isa.BRANCH else 0, imm))
    parts += [(STORE, 1, r, AT + 8 * (r - 2), 0) for r in regs]
    return assemble([*parts, (MOVE, 0, 0, 0, 0), (END, 0, 0, 0, 0)])


def cases():
    """(title, program address, program file, account address, account)"""
    for op in sorted({*isa.ALU, *isa.BRANCH, isa.LITTLE, isa.BIG}):
        pid, elf = name(f"cv16 instruction {op:#04x}"), program(op)
        for left in LEFT:
            yield f"{op:#04x} {left:#x}", pid, elf, name(f"cv16 {op:#04x} {left:#x}"), Account(SOL, data(op, left), pid)
    for n in range(RANDOM_PROGRAMS):
        pid, elf, rng = name(f"cv16 random {n}"), random_program(n), random.Random(f"crust cv16 data {n}")
        for run in range(RUNS):
            values = [rng.choice((rng.choice(RIGHT), rng.getrandbits(64))) for _ in range(8)]
            yield f"random {n}/{run}", pid, elf, name(f"cv16 random {n}/{run}"), Account(SOL, struct.pack("<8Q", *values), pid)


def own(listed=None):
    """This bank's answers: the request for Agave, the titles, each outcome, and the named accounts after each block."""
    payer, listed = name("cv16 ordinary payer"), list(cases()) if listed is None else listed
    genesis = {payer: Account(100 * SOL), ledger.LEADER: Account(ledger.LEADER_LAMPORTS), **{key: account for _, _, _, key, account in listed}}
    programs = {pid: elf for _, pid, elf, _, _ in listed}
    bank, blocks, outcomes, states = Bank(genesis, m4.CONFIG, programs), [[]], [], []
    for at in range(0, len(listed), PER_BLOCK):
        block, before = [], ledger.blockhash(len(blocks) - 1)
        for title, pid, _, key, _ in listed[at:at + PER_BLOCK]:
            tx = Transaction(payer, (Instruction(pid, (AccountMeta(key, False, True),), b""),))
            outcome = bank.execute(tx)
            if outcome.status != "processed" or outcome.error:
                raise AssertionError(f"{title}: {outcome}")
            block.append((title, tx, before))
            outcomes.append(describe(outcome))
        states.append({key: bank.get(key) for key in (payer, *(row[3] for row in listed[at:at + PER_BLOCK]))})
        blocks.append(block)
    return m4.request(genesis, programs, blocks, SimpleNamespace(bank=bank)), [row[0] for row in listed], outcomes, states


def digest(outcomes, states):
    """One hash of every outcome and every compared account."""
    total = hashlib.sha256(json.dumps(outcomes, sort_keys=True).encode())
    for state in states:
        for key, account in state.items():
            total.update(key.encode() + account.data + account.lamports.to_bytes(8, "little"))
    return total.hexdigest()


def compare(runner, listed=None):
    """Runs the same transactions in Agave. Returns the titles, outcomes and states, or stops at the first difference."""
    asked, titles, outcomes, states = own(listed)
    rows = m4.agave(runner, asked)
    if len(rows) != len(asked["blocks"]) + 2:
        raise AssertionError("another number of blocks")
    results = [m4.outcome(result) for row in rows[1:-1] for result in row["results"]]
    for title, mine, reference in zip(titles, outcomes, results, strict=True):
        if mine != reference:
            raise AssertionError(f"{title}: {mine} here, {reference} in Agave")
    for row, state in zip(rows[1:-1], states, strict=True):
        for key, account in state.items():
            if m4.account(row["accounts"][key]) != account:
                raise AssertionError(f"another account {key} after block {row['slot']}")
    return titles, outcomes, states


def run(runner):
    titles, outcomes, states = compare(runner)
    forms = {*isa.ALU, *isa.BRANCH, isa.LITTLE, isa.BIG}
    return {"schema": "crust/cv16/ordinary-reference/v1", "reference": "Agave 4.5.2", "instructions": len(forms),
            "operand_pairs": sum(len(rights(op)) for op in forms) * len(LEFT), "random_programs": RANDOM_PROGRAMS,
            "transactions": len(titles), "accounts_compared": sum(map(len, states)), "differences": 0,
            "compared": ["status", "fee", "compute units", "account data, lamports, owner and executable"],
            "result_sha256": digest(outcomes, states),
            "signatures_checked": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    print(json.dumps(run(parser.parse_args().agave), indent=2))
