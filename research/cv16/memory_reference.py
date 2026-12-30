"""Loads, stores and syscalls at every edge of a program's memory, in the CV-16 bank and in Agave 4.5.2's bank.

Both banks must agree on the exact error, fee, compute units, every named account after each block, and the total of
all lamports. All accounts are made up. Nothing is signed, and nothing uses a network.

    python -m research.cv16.memory_reference --agave PATH       # the runner from research/cv14/m4/agave
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random

from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv16 import calls_reference as calls, fault_reference as faults, instructions as isa, sbpf, syscalls_reference as reference
from research.cv16.bank import Bank
from research.cv16.syscalls import Fault
from research.cv16.syscalls_reference import CONSTANTS, FINISH, call, file

LIMIT, FAILED = sbpf.MAX_UNITS, "ProgramFailedToComplete"
KINDS = {"own": (True, True), "read-only": (True, False), "foreign": (False, True), "read-only foreign": (False, False), "empty": (True, True)}  # own program, writable
NOTE = b"crust"                                             # instruction data of an odd length, so that padding follows
SIZE = 40                                                   # bytes of data in each account but the empty one
RANDOM_PROGRAMS, RUNS, PER_BLOCK = 250, 2, 50


def accounts(pid, title, size=SIZE):
    """The accounts of one instruction, with the first one named twice, and what they hold."""
    owner, rng = {True: pid, False: name("cv16 memory other owner")}, random.Random(f"crust cv16 memory {title}")
    held = {name(f"cv16 memory {title} {kind}"): Account(SOL if size == SIZE else 100 * SOL, rng.randbytes(0 if kind == "empty" else size if kind == "own" else SIZE), owner[own]) for kind, (own, _) in KINDS.items()}
    metas = [AccountMeta(key, False, writable) for key, (_, writable) in zip(held, KINDS.values())]
    return held, (*metas, metas[0])


def layout():
    """Where the data of each account starts. The addresses are the same for every program here."""
    pid = name("cv16 memory layout")
    held, metas = accounts(pid, "layout")
    regions = sbpf.program_input([(m.address, held[m.address], False, m.writable) for m in metas], NOTE, pid)
    starts = [start for start, memory, _ in regions if isinstance(memory, sbpf.AccountData)]
    return dict(zip(KINDS, starts, strict=True)), regions[-1][0] + len(regions[-1][1])


PLACES, INPUT_END = layout()


def access(what, at, size):
    """One access of ``size`` bytes: 1 or 8 for an instruction, any for a syscall. What it reads goes to the account."""
    if what == "load":
        return [(isa.CONSTANT, 2, 0, 0, at), ({1: 0x71, 8: 0x79}[size], 3, 2, 0, 0), (0x7B, 9, 3, 8, 0)]
    if what == "store":
        return [(isa.CONSTANT, 2, 0, 0, at), ({1: 0x72, 8: 0x7A}[size], 2, 0, 0, 77)]
    if what == "copy from":
        return call("sol_memcpy_", sbpf.STACK, at, size) + [(isa.CONSTANT, 2, 0, 0, sbpf.STACK), (0x79, 3, 2, 0, 0), (0x7B, 9, 3, 8, 0)]
    return call("sol_memset_", at, 77, size)


def program(*parts):
    """Writes to its own account first, so that a fault has something to undo."""
    return file([[(isa.CONSTANT, 9, 0, 0, PLACES["own"]), *faults.WRITE, *(row for part in parts for row in part), *FINISH]], CONSTANTS)


def edges():
    """(where, address, size) on both sides of every edge."""
    for size in (1, 8):
        for kind, start in PLACES.items():
            end = start + (0 if kind == "empty" else SIZE)
            for where, at in (("before", start - size), ("across the start", start - 1), ("first", start), ("last", end - size), ("across the end", end - size + 1),
                              ("after the end", end), ("last of the reserve", end + sbpf.SPARE - size), ("across the reserve", end + sbpf.SPARE - size + 1),
                              ("after the reserve", end + sbpf.SPARE)):
                yield f"{kind}, {where}", at, size
        for part, start, end in (("read-only data", 0, len(CONSTANTS)), ("the stack", sbpf.STACK, sbpf.STACK + sbpf.FRAME * sbpf.DEPTH),
                                 ("the heap", sbpf.HEAP, sbpf.HEAP + sbpf.HEAP_SIZE), ("the input", sbpf.INPUT, INPUT_END)):
            for where, at in (("before", start - size), ("first", start), ("last", end - size), ("across the end", end - size + 1), ("after", end)):
                yield f"{part}, {where}", at & sbpf.U64, size
        yield "the code", sbpf.CODE, size
        yield "far away", 9 << 32, size
        yield "the last address", sbpf.U64, size


def named():
    """(title, program files of the instructions, error, units). What Agave must say, written by hand."""
    own, end = PLACES["own"], PLACES["own"] + SIZE
    def one(title, what, at, error, size=8):
        units = LIMIT if what in ("load", "store") else {"copy from": 16, "fill": 16}[what]
        return title, [program(access(what, at, size))], error and f"InstructionError(0, {error})", units
    for what in ("store", "fill"):
        yield one(f"{what}: a read-only account", what, PLACES["read-only"], "ReadonlyDataModified")
        yield one(f"{what}: an account of another program", what, PLACES["foreign"], "ExternalAccountDataModified")
        yield one(f"{what}: read-only and of another program", what, PLACES["read-only foreign"], "ReadonlyDataModified")
        yield one(f"{what}: past the reserve", what, end + sbpf.SPARE - 7, FAILED)
        yield one(f"{what}: read-only data of the program", what, 0, FAILED)
        yield one(f"{what}: nowhere", what, 9 << 32, FAILED)
    for what in ("load", "copy from"):
        yield one(f"{what}: past the own account", what, end - 7, "InvalidRealloc")
        yield one(f"{what}: past a read-only account", what, PLACES["read-only"] + SIZE, "AccountDataTooSmall")
        yield one(f"{what}: past an account of another program", what, PLACES["foreign"] + SIZE, "AccountDataTooSmall")
        yield one(f"{what}: from before an account into it", what, own - 1, FAILED)
        yield one(f"{what}: the code", what, sbpf.CODE, FAILED)
    top = own + sbpf.LONGEST                # the end of the largest account there can be
    yield "a large account: the last byte it can have", [program(access("store", top - 8, 8))], None, 6
    yield "a large account: one byte more", [program(access("store", top - 7, 8))], "InstructionError(0, InvalidRealloc)", LIMIT
    good, bad, syscall = program(), program(access("store", 0, 8)), program(access("fill", 0, 8))
    yield "a write in an earlier instruction is undone", [good, bad], f"InstructionError(1, {FAILED})", 2 * LIMIT
    yield "a failing syscall keeps what the others could use", [good, syscall, good], f"InstructionError(1, {FAILED})", 4 + 16


def more():
    """(title, program file) for everything else. Its results have no hand-written answer."""
    for where, at, size in edges():
        for what in ("load", "store", "copy from", "fill"):
            yield f"{what} {size}: {where}", program(access(what, at, size))
    own, end = PLACES["own"], PLACES["own"] + SIZE
    for title, parts in {
            "a grown account can be read, and is not kept": [access("store", end, 8), access("load", end, 8), access("load", end + sbpf.SPARE - 8, 8)],
            "another account does not grow": [access("store", end, 8), access("load", PLACES["empty"], 8)],
            "a syscall can grow the account too": [access("fill", end - 4, 5_000), access("load", end + 4_000, 8)],
            "a store across the end": [access("store", end - 4, 8), access("load", end - 4, 8)],
            "the copy decides by its target first": [call("sol_memcpy_", PLACES["read-only"], PLACES["foreign"] + SIZE, 8)],
            "the copy decides by its source next": [call("sol_memcpy_", own, PLACES["foreign"] + SIZE, 8)],
            "the copy grows its target before it reads": [call("sol_memmove_", end, end + 8, 8)],
            "a hash into another account": [call("sol_sha256", 0, 0, PLACES["foreign"])],
            "a hash past the end": [call("sol_sha256", 0, 0, end)],
            "a hash of 20,001 pieces": [call("sol_sha256", 0, 20_001, own)],
            "a hash of 20,000 pieces from nowhere": [call("sol_sha256", 9 << 32, 20_000, own)],
            "a comparison result at an odd place of another account": [call("sol_memcmp_", 0, 1, 1, PLACES["foreign"] + 2)],
            "a comparison result at an odd place": [call("sol_memcmp_", 0, 1, 1, own + 2)],
            "a list past a read-only account at an odd place": [call("sol_log_data", PLACES["read-only"] + SIZE + 1, 1)],
            "a list too long to count": [call("sol_log_data", own, 1 << 63)],
            "where each account is": [access("load", INPUT_END - 8 * (n + 1), 8) + [(0x7B, 9, 3, 8 * n, 0)] for n in range(4)],
            "the first accounts and the program's address": [access("load", INPUT_END - 8 * (n + 1), 8) + [(0x7B, 9, 3, 8 * n - 32, 0)] for n in range(4, 9)],
            "the heap keeps what is stored": [access("store", sbpf.HEAP + 64, 8), access("load", sbpf.HEAP + 64, 8)]}.items():
        yield title, program(*parts)
    for title, elf in reference.outside():
        try:
            if sbpf.isa.refusal(sbpf.load(elf)[0]):
                continue
        except Unsupported:
            continue                        # Agave does not even start these
        yield f"syscalls: {title}", elf
    yield "64 nested calls", calls.link(calls.recursive(64))
    yield "a call by register to outside the code", program([(0xB7, 2, 0, 0, 8), (isa.CALL_REGISTER, 2, 0, 0, 0)])
    for n in range(RANDOM_PROGRAMS):
        rng, spots = random.Random(f"crust cv16 memory program {n}"), list(edges())
        parts = []
        for _ in range(rng.randrange(1, 9)):
            _, at, size = rng.choice(spots[:90]) if rng.randrange(4) else rng.choice(spots)
            parts.append(access(rng.choice(("load", "store", "copy from", "fill")), at + rng.choice((0, 0, 0, -9, -1, 1, 5)) & sbpf.U64, size))
        for run in range(RUNS):
            yield f"random {n}/{run}", program(*parts)


def fixtures():
    """The first accounts, the programs, the blocks, what the named cases must give, and how many cases stop here."""
    stopped, rows, expected, elfs = 0, [], {}, {}
    genesis = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}
    listed = [*((t, files, (error, units)) for t, files, error, units in named()), *((t, [elf], None) for t, elf in more())]
    for title, files, answer in listed:
        payer = name(f"cv16 memory payer {title if answer else ''}")
        instructions, held = [], {payer: Account(100 * SOL)}
        for n, elf in enumerate(files):
            pid = name(f"cv16 memory program {title} {n}")
            mine, metas = accounts(pid, f"{title} {n}", sbpf.LONGEST - 100 if title.startswith("a large account") else SIZE)
            held |= mine
            elfs[pid] = elf
            instructions.append(Instruction(pid, metas, NOTE))
        tx = Transaction(payer, tuple(instructions))
        try:
            Bank(held, m4.CONFIG, {i.program_id: elfs[i.program_id] for i in instructions}).execute(tx)
        except Fault:
            raise
        except Unsupported:                 # it writes to the input around the account data
            stopped += 1
            continue
        genesis |= held
        if answer:
            expected[title] = answer
        rows.append((title, tx))
    blocks = [[]]
    for at in range(0, len(rows), PER_BLOCK):
        blocks.append([(*row, ledger.blockhash(len(blocks) - 1)) for row in rows[at:at + PER_BLOCK]])
    used = {i.program_id for _, tx in rows for i in tx.instructions}
    return genesis, {pid: elf for pid, elf in elfs.items() if pid in used}, blocks, expected, stopped


def replay(runner):
    *parts, stopped = fixtures()
    count, mine = faults.agree(runner, *parts)
    return {"schema": "crust/cv16-memory-reference/v1", "reference": "Agave 4.5.2", "reference_executable_sha256": sha256(Path(runner).read_bytes()).hexdigest(),
            "random_programs": RANDOM_PROGRAMS, "account_comparisons": count, "differences": 0, "unsupported_here": stopped, **mine,
            "signatures_checked": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    print(json.dumps(replay(parser.parse_args().agave), indent=2))
