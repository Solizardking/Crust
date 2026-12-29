"""Function calls and the stack, run in the CV-16 bank and in Agave 4.5.2's bank.

First come programs that each show one rule, then random programs whose functions call each other. Both banks must
agree on status, fee, compute units and every named account. All accounts are made up. Nothing is signed, and
nothing uses a network.

    python -m research.cv16.calls_reference --agave PATH        # the runner from research/cv14/m4/agave
"""
import argparse
import json
import random
import struct

from research.cv14.m1.bank import Account
from research.cv14.m1.replay import SOL, name
from research.cv16 import instructions as isa, ordinary_reference as ordinary, sbpf

LOAD, STORE, STORE_IMM, MOVE, COPY, ADD, ADD_REGISTER, END = 0x79, 0x7B, 0x7A, 0xB7, 0xBF, 0x07, 0x0F, 0x95
AT, WORDS = ordinary.AT, 16
RANDOM_PROGRAMS, RUNS, FUNCTIONS = 300, 3, 5
PATTERN = 0x8182838485868788
RETURN = [(MOVE, 0, 0, 0, 0), (END, 0, 0, 0, 0)]


def link(functions):
    """A program file. ``("call", n)`` calls function n. ``("address", r, n, extra)`` puts its address in register r.

    A branch names a part of its own function. Function 0 is the entry.
    """
    first, starts, slot = [], [], 0
    for parts in functions:
        first.append(len(starts))
        for op, *_ in parts:
            starts.append(slot)
            slot += 2 if op in (isa.CONSTANT, "address") else 1
    out = []
    for f, parts in enumerate(functions):
        for part in parts:
            n = len(out)
            if part[0] == "call":
                out.append((isa.CALL, 0, isa.FUNCTION, n, starts[first[part[1]]] - starts[n] - 1))
            elif part[0] == "address":
                _, register, function, extra = part
                out.append((isa.CONSTANT, register, 0, 0, sbpf.CODE + 8 * starts[first[function]] + extra))
            elif part[0] == isa.CALL_REGISTER:
                out.append((*part[:3], n, 0))
            elif part[0] == isa.JUMP or part[0] in isa.BRANCH:
                out.append((*part[:3], first[f] + part[3], part[4]))
            else:
                out.append(part)
    return ordinary.assemble(out)


def keep(register, word, base=1):
    return STORE, base, register, AT + 8 * word, 0


def sizes(offset):
    """Every store width, each read back with every load width, at one place in the frame."""
    parts, word = [(isa.CONSTANT, 3, 0, 0, PATTERN)], 0
    for store, wide in isa.STORES.items():
        value = (store, 10, 3 if store & 1 else 0, offset, 0 if store & 1 else -123456)
        for load in isa.LOADS:
            parts += [(STORE_IMM, 10, 0, offset, 0x5A5A5A5A), value, (load, 4, 10, offset, 0), (LOAD, 5, 1, AT + 8 * (word % WORDS), 0),
                      (0x67, 5, 0, 0, 3), (0xAF, 5, 4, 0, 0), keep(5, word % WORDS)]
            word += 1
    return [[*parts, *RETURN]]


def recursive(depth):
    """Adds depth, depth - 1, ... 1. Each open function keeps its number in its own frame and in r6."""
    return [[(COPY, 9, 1, 0, 0), (MOVE, 1, 0, 0, depth), ("call", 1), keep(0, 0, 9), keep(10, 1, 9), *RETURN],
            [(COPY, 6, 1, 0, 0), (STORE, 10, 1, -8, 0), (MOVE, 0, 0, 0, 0), (0x15, 1, 0, 8, 1), (ADD, 1, 0, 0, -1), ("call", 1),
             (LOAD, 2, 10, -8, 0), (ADD_REGISTER, 0, 2, 0, 0), (ADD_REGISTER, 0, 6, 0, 0), (END, 0, 0, 0, 0)]]


def fixed():
    """(title, functions): one rule each."""
    for offset in (-8, -9, -13, -64, -4096, 4088):
        yield f"stack sizes at {offset}", sizes(offset)
    for depth in (1, 2, 10, 62, 63):
        yield f"{depth} nested calls", recursive(depth)
    yield "the stack starts empty", [[*(row for n in range(8) for row in ((LOAD, 2, 10, -512 * (n + 1), 0), keep(2, n),
                                                                         (STORE_IMM, 10, 0, -512 * (n + 1), 77))), *RETURN]]
    yield "registers after a call", [
        [(STORE, 10, 1, -8, 0), (COPY, 9, 1, 0, 0), *((MOVE, r, 0, 0, 100 + r) for r in (0, 2, 3, 4, 5, 6, 7, 8)), ("call", 1),
         *(keep(r, r, 9) for r in range(9)), (LOAD, 2, 10, -8, 0), keep(2, 9, 9), keep(10, 10, 9), *RETURN],
        [keep(10, 11), *((MOVE, r, 0, 0, 200 + r) for r in range(10)), (END, 0, 0, 0, 0)]]
    yield "what a finished function leaves on the stack", [
        [("call", 1), (LOAD, 2, 10, 4096 - 16, 0), keep(2, 0), ("call", 2), keep(0, 1), *RETURN],
        [(STORE_IMM, 10, 0, -16, 4321), (END, 0, 0, 0, 0)],
        [(LOAD, 0, 10, -16, 0), (END, 0, 0, 0, 0)]]
    yield "a caller's frame through a pointer", [
        [(STORE_IMM, 10, 0, -24, 5), (COPY, 2, 10, 0, 0), (ADD, 2, 0, 0, -24), ("call", 1), (LOAD, 3, 10, -24, 0), keep(3, 0), *RETURN],
        [(LOAD, 3, 2, 0, 0), (ADD, 3, 0, 0, 37), (STORE, 2, 3, 0, 0), (END, 0, 0, 0, 0)]]
    for extra in (0, 1, 7):
        yield f"a call by register, address + {extra}", [
            [(MOVE, 0, 0, 0, 0), ("address", 6, 2, extra), (isa.CALL_REGISTER, 6, 0, 0, 0), keep(0, 0), ("address", 0, 1, extra),
             (isa.CALL_REGISTER, 0, 0, 0, 0), keep(0, 1), keep(6, 2), *RETURN],
            [(MOVE, 0, 0, 0, 11), (END, 0, 0, 0, 0)], [(MOVE, 0, 0, 0, 22), (MOVE, 6, 0, 0, 1), (END, 0, 0, 0, 0)]]


def random_functions(n):
    """Random functions with forward branches. Each one calls only later functions, so every program ends."""
    rng, functions = random.Random(f"crust cv16 calls {n}"), []
    choices = sorted({*isa.ALU, *isa.BRANCH, isa.LITTLE, isa.BIG})
    for f in range(FUNCTIONS):
        start = [(STORE, 10, 1, -8, 0), *((LOAD, r, 1, AT + 8 * r, 0) for r in (0, 2, 3, 4, 5, 6, 7, 8, 9))] if f == 0 else []
        parts, end = list(start), len(start) + 40
        while len(parts) < end:
            what, a, b = rng.random(), rng.randrange(10), rng.randrange(10)
            slot = -rng.randrange(16, 80)
            if what < 0.08 and f + 1 < FUNCTIONS:
                parts.append(("call", rng.randrange(f + 1, FUNCTIONS)))
            elif what < 0.14 and f + 1 < FUNCTIONS and len(parts) + 1 < end:
                parts += [("address", a, rng.randrange(f + 1, FUNCTIONS), 0), (isa.CALL_REGISTER, a, 0, 0, 0)]
            elif what < 0.30:
                op = rng.choice(sorted(isa.STORES))
                parts.append((op, 10, b if op & 1 else 0, slot, 0 if op & 1 else rng.choice(ordinary.IMMEDIATE)))
            elif what < 0.46:
                parts.append((rng.choice(sorted(isa.LOADS)), a, 10, slot, 0))
            else:
                op = rng.choice(choices)
                kind = (isa.ALU.get(op) or isa.BRANCH.get(op) or (None,))[0]
                if kind in ("div", "mod") and op & 8:
                    continue                                # the register could hold a zero
                register = bool(op & 8) and op != isa.BIG
                parts.append((op, a, b if register else 0, end if op in isa.BRANCH else 0, 0 if register else rng.choice(ordinary.rights(op))))
        # A branch goes to any later part except the call half of an "address" pair, whose register it would skip.
        calls = {i for i, part in enumerate(parts) if part[0] == isa.CALL_REGISTER}
        for i, part in enumerate(parts):
            if part[0] in isa.BRANCH:
                parts[i] = (*part[:3], rng.choice([t for t in range(i + 1, end + 1) if t not in calls]), part[4])
        if f == 0:
            parts += [(STORE, 10, 2, -16, 0), (LOAD, 2, 10, -8, 0), *(keep(r, r, 2) for r in (0, 1, 3, 4, 5, 6, 7, 8, 9)),
                      (LOAD, 3, 10, -16, 0), keep(3, 2, 2), (MOVE, 0, 0, 0, 0)]
        functions.append([*parts, (END, 0, 0, 0, 0)])
    return functions


def cases():
    """(title, program address, program file, account address, account)"""
    for title, functions in fixed():
        pid, elf = name(f"cv16 calls {title}"), link(functions)
        for run in range(2):                # the second run must not see the first one's stack
            yield f"{title}/{run}", pid, elf, name(f"cv16 calls {title}/{run}"), Account(SOL, struct.pack(f"<{WORDS}Q", *range(WORDS)), pid)
    for n in range(RANDOM_PROGRAMS):
        pid, elf, rng = name(f"cv16 random calls {n}"), link(random_functions(n)), random.Random(f"crust cv16 calls data {n}")
        for run in range(RUNS):
            words = [rng.choice((rng.choice(ordinary.RIGHT), rng.getrandbits(64))) for _ in range(WORDS)]
            yield f"random calls {n}/{run}", pid, elf, name(f"cv16 random calls {n}/{run}"), Account(SOL, struct.pack(f"<{WORDS}Q", *words), pid)


def run(runner):
    titles, outcomes, states = ordinary.compare(runner, list(cases()))
    return {"schema": "crust/cv16/calls-reference/v1", "reference": "Agave 4.5.2", "rules": sum(1 for _ in fixed()),
            "random_programs": RANDOM_PROGRAMS, "transactions": len(titles), "accounts_compared": sum(map(len, states)), "differences": 0,
            "compared": ["status", "fee", "compute units", "account data, lamports, owner and executable"],
            "result_sha256": ordinary.digest(outcomes, states),
            "signatures_checked": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    print(json.dumps(run(parser.parse_args().agave), indent=2))
