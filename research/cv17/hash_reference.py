"""sol_keccak256 and sol_sha512, run in the Crust bank and in Agave 4.5.2's bank.

First come named cases with the error that Agave must give, then random programs that hash pieces of random places and lengths. Both
banks must agree on the exact error, fee, compute units, every named account after each block, and the total of all lamports.
All accounts are made up. Nothing is signed, and nothing uses a network.

    python -m research.cv17.hash_reference --agave PATH         # built from the folder agave
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random

from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain
from research.cv16 import fault_reference as faults, sbpf, syscalls
from research.cv16.syscalls_reference import CONSTANTS, DATA, FINISH, START, STACK, call, file, keep, table
from research.cv17 import hash_calls

SIZE, HEAP = 1024, sbpf.HEAP
FAILED, EXCEEDED = (f"InstructionError(0, {error})" for error in (faults.FAILED, faults.EXCEEDED))
RANDOM_PROGRAMS, PER_BLOCK = 600, 50
#: lengths around the blocks in which each hash reads its input
LENGTHS = (0, 1, 19, 20, 21, 22, 64, 111, 112, 127, 128, 129, 135, 136, 137, 271, 272, 273, 500)


def named(syscall, length):
    """(title, what the program does, error, units or None where only Agave says them)."""
    def hashed(ranges, to=DATA, at=STACK + 8):
        return [*table(at, ranges), *call(syscall, at, len(ranges), to), *keep(0, 127)]
    at = lambda parts: [*faults.WRITE, *parts, *keep(0, 1)]
    yield "nothing", hashed(()), None, None
    yield "nothing, from a list at no address", [*call(syscall, 1 << 63, 0, DATA), *keep(0, 127)], None, None
    yield "an empty piece at no address", hashed(((1 << 63, 0),)), None, None
    for size in LENGTHS:
        yield f"{size} bytes", hashed(((3, size),)), None, None
    yield "one piece in many", hashed(((0, 100), (100, 1), (101, 0), (101, 200), (301, 7))), None, None
    yield "the same bytes in one piece", hashed(((0, 308),)), None, None
    yield "pieces of four places", hashed(((5, 33), (STACK, 90), (DATA + 1, 300), (HEAP, 500))), None, None
    yield "its own result", [*hashed(((DATA, length),)), *hashed(((DATA, length),))], None, None
    yield "its own list", hashed(((STACK + 8, 16),)), None, None
    yield "to an odd address", hashed(((0, 9),), DATA + 7), None, None
    yield "over its own list", [*hashed(((0, 9),), STACK + 8), *call("sol_memcpy_", DATA, STACK, 128)], None, None
    yield "to the last bytes of the account", hashed(((0, 9),), DATA + SIZE - length), None, None
    yield "into the room behind the account", hashed(((0, 9),), DATA + SIZE - length + 1), None, None
    yield "one byte past that room", at(hashed(((0, 9),), DATA + SIZE + 10_240 - length + 1)), FAILED, None
    for title, to in (("read-only data", 0), ("the code", sbpf.CODE), ("nowhere", 1 << 63)):
        yield f"to {title}", at(hashed(((0, 9),), to)), FAILED, None
    for title, piece in (("read-only data", (len(CONSTANTS) - 8, 9)), ("the room behind the account", (DATA + SIZE + 10_240 - 8, 9)), ("the end of all numbers", ((1 << 64) - 4, 8))):
        yield f"a piece past {title}", at(hashed(((0, 9), piece))), FAILED, None
    yield "a piece of far too much", at(hashed(((0, (1 << 64) - 1),))), FAILED, None
    yield "a list at an odd address", at(call(syscall, STACK + 4, 1, DATA)), FAILED, None
    yield "a list past the heap", at(call(syscall, HEAP + sbpf.HEAP_SIZE - 16, 2, DATA)), FAILED, None
    yield "20,000 pieces, but no such list", at(call(syscall, 0, 20_000, DATA)), FAILED, None
    yield "20,001 pieces", at(call(syscall, 0, 20_001, DATA)), FAILED, None
    yield "20,001 pieces without any units", at([*call("sol_log_", STACK, sbpf.MAX_UNITS - 15), *call(syscall, 0, 20_001, DATA)]), FAILED, None
    yield "a bad list and a bad result", at(call(syscall, STACK + 4, 1, 0)), FAILED, None
    yield "2,000 empty pieces", [*call(syscall, HEAP, 2_000, DATA), *keep(0, 127)], None, None
    for cost, title, ranges in ((85 + 10, "a short piece", ((0, 20),)), (85 + 11, "a longer piece", ((0, 22),)), (85 + 10 + 10, "two pieces", ((0, 1), (0, 2))), (85, "nothing", ())):
        steps = [*faults.WRITE, *table(STACK + 8, ranges), *call("sol_log_", STACK, 0), *call(syscall, STACK + 8, len(ranges), DATA)]
        rest = sbpf.MAX_UNITS - len(START) - len(steps) - len(FINISH) - cost
        for what, units, error in (("the last units", rest, None), ("one unit too few to finish", rest + 1, FAILED), ("one unit too few", rest + len(FINISH) + 1, EXCEEDED)):
            yield f"{title} with {what}", [*faults.WRITE, *table(STACK + 8, ranges), *call("sol_log_", STACK, units), *call(syscall, STACK + 8, len(ranges), DATA)], error, sbpf.MAX_UNITS


def random_program(n):
    """Mostly good places, so that programs get far, and sometimes one that is not."""
    rng, parts = random.Random(f"crust cv17 hash {n}"), list(START)
    for _ in range(rng.randrange(1, 5)):
        places = [(0, len(CONSTANTS)), (DATA, SIZE), (STACK, 4096), (HEAP, sbpf.HEAP_SIZE)]
        ranges = []
        for _ in range(rng.randrange(5)):
            start, room = rng.choice(places)
            skip = rng.randrange(room)
            ranges.append((start + skip, rng.randrange(min(room - skip, rng.choice((20, 150, 3000))) + 1)))
        if rng.random() < .04:
            ranges.append((rng.getrandbits(rng.choice((9, 36, 64))), rng.getrandbits(rng.choice((4, 64)))))
        syscall, (_, length) = rng.choice(list(hash_calls.CALLS.items()))
        to = rng.choice((DATA + rng.randrange(SIZE - length), STACK + rng.randrange(3000), HEAP + rng.randrange(3000)))
        at = HEAP + 8 * rng.randrange(3000)
        parts += [*table(at, ranges), *call(syscall, at, len(ranges), to if rng.random() > .03 else rng.getrandbits(36)),
                  *keep(0, rng.randrange(SIZE // 8)), *call("sol_memmove_", DATA + rng.randrange(SIZE - 64), to, 64)]
    return file([[*parts, *FINISH]], CONSTANTS)


def fixtures():
    genesis, elfs, expected, rows = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}, {}, {}, []
    programs = [(f"{syscall}: {title}", file([[*START, *parts, *FINISH]], CONSTANTS), error, units)
                for syscall, (_, length) in hash_calls.CALLS.items() for title, parts, error, units in named(syscall, length)]
    expected = {title: (error, units) for title, _, error, units in programs}
    programs += [(f"random {n}", random_program(n), None, None) for n in range(RANDOM_PROGRAMS)]
    for title, elf, _, _ in programs:
        payer, key, pid = (name(f"cv17 hash {what} {title}") for what in ("payer", "data", "program"))
        elfs[pid] = elf
        genesis |= {payer: Account(SOL), key: Account(SOL, random.Random(title).randbytes(SIZE), pid)}
        rows.append((title, Transaction(payer, (Instruction(pid, (AccountMeta(key, False, True),), b""),))))
    blocks = [[]]
    for at in range(0, len(rows), PER_BLOCK):
        blocks.append([(*row, ledger.blockhash(len(blocks) - 1)) for row in rows[at:at + PER_BLOCK]])
    return genesis, elfs, blocks, expected


def local(genesis, elfs, blocks, expected, bank=hash_calls.HashBank):
    """This bank's results, checked against the errors that ``named`` says."""
    chain = Chain(genesis, m4.CONFIG, {}, ledger.LEADER, ledger.blockhash(0))
    chain.bank = bank(genesis, m4.CONFIG, elfs)
    results = m4.run(chain, blocks, only_included=True)
    for block, (outcomes, *_) in zip(blocks[1:], results, strict=True):
        for (title, _, _), outcome in zip(block, outcomes, strict=True):
            error, units = expected.get(title, (outcome.error, None))
            if outcome.error != error or units not in (None, outcome.units):
                raise AssertionError(f"{title}: {outcome}, expected {error}, {units}")
    return chain, results


def replay(runner):
    genesis, elfs, blocks, expected = fixtures()
    chain, results = local(genesis, elfs, blocks, expected)
    asked = m4.request(genesis, elfs, blocks, chain)
    asked["watch"] = [k for k in asked["watch"] if k not in chain.bank.programs]
    asked["sysvars"] = []
    for block in asked["blocks"]:
        block["clock"] = [5, 0, 0, 0, 0]
    count, end, facts = m4.check(blocks, genesis, results, m4.agave(runner, asked))
    mine = faults.summary(blocks, expected, results)
    if facts != mine["facts_sha256"] or end != chain.bank.accounts:
        raise AssertionError("the final accounts differ")
    return {"schema": "crust/cv17-hash-reference/v1", "reference": "Agave 4.5.2", "reference_executable_sha256": sha256(Path(runner).read_bytes()).hexdigest(),
            "system_calls": list(hash_calls.CALLS), "named_cases": len(expected), "random_programs": RANDOM_PROGRAMS, "account_comparisons": count, "differences": 0,
            **mine, "signatures_checked": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    print(json.dumps(replay(parser.parse_args().agave), indent=2))
