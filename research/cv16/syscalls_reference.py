"""Syscalls and read-only data, run in the CV-16 bank and in Agave 4.5.2's bank.

First come programs that each show one rule, then the Hello program that Crust compiles, then random programs that
mix syscalls on the stack, the account and the read-only data. Both banks must agree on status, fee, compute units
and every named account. Log messages are not compared. All accounts are made up. Nothing is signed, and nothing
uses a network.

    python -m research.cv16.syscalls_reference --agave PATH     # the runner from research/cv14/m4/agave
"""
import argparse
import json
import random
import struct
from types import SimpleNamespace

from compiler.sbpf_hello import compile_hello
from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv16 import calls_reference as calls, instructions as isa, ordinary_reference as ordinary, sbpf, syscalls
from research.cv16.bank import Bank

LOAD, STORE, STORE_IMM, MOVE, COPY, ADD, END = 0x79, 0x7B, 0x7A, 0xB7, 0xBF, 0x07, 0x95
DATA = sbpf.INPUT + ordinary.AT             # the account's data
STACK = sbpf.STACK                          # its first bytes belong to the first function
WORDS, RANDOM_PROGRAMS, RUNS, STEPS = 64, 300, 3, 24
TEXT = "crust Größe 你好 ok".encode()
CONSTANTS = TEXT.ljust(32, b".") + bytes(range(256)) + random.Random("crust cv16 constants").randbytes(224)
HELLO = 'fn hello() -> str { "Hello from Crust" }'


def file(functions, constants=None):
    """``calls.link``, with read-only data in the file when there is some."""
    elf = calls.link(functions)
    if constants is None:
        return elf
    code, start = elf[120:], 1 << 32
    head = bytearray(elf[:64])
    struct.pack_into("<H", head, 56, 2)
    parts = ((4, 176, 0, constants), (1, 176 + len(constants), start, code))
    return bytes(head) + b"".join(struct.pack("<IIQQQQQQ", 1, access, at, address, address, len(part), len(part), 8)
                                  for access, at, address, part in parts) + constants + code


def call(what, *arguments):
    """Puts numbers in r1, r2, ... and calls a syscall."""
    return [*((isa.CONSTANT, n, 0, 0, value & ordinary.TOP) for n, value in enumerate(arguments, 1)),
            (isa.CALL, 0, 0, 0, syscalls.identifier(what))]


def keep(register, word):
    """Stores a register in the account. It needs r9, which a syscall does not change."""
    return [(STORE, 9, register, 8 * word, 0)]


def table(at, ranges):
    """Writes (address, length) pairs to memory, for sol_sha256 and sol_log_data."""
    return [row for n, value in enumerate(v for pair in ranges for v in pair)
            for row in ((isa.CONSTANT, 2, 0, 0, value), (isa.CONSTANT, 3, 0, 0, at + 8 * n), (STORE, 3, 2, 0, 0))]


START, FINISH = [(isa.CONSTANT, 9, 0, 0, DATA)], calls.RETURN


def fixed():
    """(title, functions, read-only data, size of the account): one rule each."""
    def one(title, parts, constants=CONSTANTS, size=8 * WORDS):
        return title, [[*START, *parts, *FINISH]], constants, size

    yield one("every load width from read-only data", [row for n, op in enumerate(isa.LOADS) for k, at in enumerate((0, 7, 33, 503))
                                                      for row in ((isa.CONSTANT, 2, 0, 0, at), (op, 3, 2, 1, 0), *keep(3, 4 * n + k))])
    yield one("the last bytes of read-only data", [(isa.CONSTANT, 2, 0, 0, len(CONSTANTS)), (LOAD, 3, 2, -8, 0), *keep(3, 0)])
    yield one("a file with an empty read-only segment", [(MOVE, 3, 0, 0, 7), *keep(3, 0)], b"")
    for size in (0, 1, 8, 511, 512):
        yield one(f"copy {size} constants", [*call("sol_memcpy_", DATA, 0, size), *keep(0, 63)])
    for size in (2499, 2500, 2749, 2750, 9999, 10_000):         # more than 10 units from 2,750 bytes on
        yield one(f"memory work on {size} bytes", [
            *call("sol_memset_", STACK + 100, 0x1A5, size), *call("sol_memmove_", DATA, STACK + 100, size),
            *call("sol_memcmp_", DATA, STACK + 100, size, STACK), (isa.CONSTANT, 2, 0, 0, STACK), (LOAD, 3, 2, 0, 0), *keep(3, 1)], size=10_240)
    for to, start in ((DATA + 3, DATA), (DATA, DATA + 3), (DATA + 5, DATA + 5), (DATA + 40, DATA), (DATA, DATA + 40)):
        yield one(f"move 40 bytes by {to - start}", call("sol_memmove_", to, start, 40))
    for by in (40, 41, -40):
        yield one(f"copy 40 bytes by {by}", call("sol_memcpy_", DATA + 100 + by, DATA + 100, 40))
    yield one("nothing at no address", [row for what in ("sol_memcpy_", "sol_memmove_", "sol_memset_") for row in call(what, 5, 1 << 63, 0)])
    yield one("compare", [row for n, (at, other, size) in enumerate((
        (32, 32, 256), (32, 33, 4), (33, 32, 4), (32, 287, 1), (287, 32, 1), (40, 296, 200), (32, 5, 0), (0, STACK, 20)))
        for row in (*call("sol_memcmp_", at, other, size, DATA + 200 + 4 * n), *keep(0, 40))])
    yield one("compare into what it compared", call("sol_memcmp_", DATA + 8, 40, 16, DATA + 8))
    yield one("registers after a syscall", [
        *((MOVE, r, 0, 0, 100 + r) for r in (0, 6, 7, 8)), *call("sol_log_64_", 1, 2, 3, ordinary.TOP, 1 << 63), *(row for r in range(11) for row in keep(r, r))])
    for size in (0, 1, len(TEXT), 32):
        yield one(f"log {size} bytes", [*call("sol_log_", 0, size), *keep(0, 0)])
    for size in (100, 101, 300):
        yield one(f"log {size} bytes from the stack", [*call("sol_memset_", STACK, ord("x"), size), *call("sol_log_", STACK, size)])
    yield one("use every unit", call("sol_log_", STACK, sbpf.MAX_UNITS - 6))
    yield one("log an address", [*call("sol_log_pubkey", sbpf.INPUT + 16), *keep(0, 0), *call("sol_log_pubkey", 33)])
    yield one("log the units", [*call("sol_log_compute_units_"), *keep(0, 0)])
    for ranges in ((), ((0, 32),), ((0, 7), (DATA, 300), (5, 0))):
        yield one(f"log {len(ranges)} pieces of data", [*table(STACK, ranges), *call("sol_log_data", STACK, len(ranges)), *keep(0, 0)])
    for ranges in ((), ((0, 32),), ((9, 0),), ((0, 19), (0, 20), (0, 21), (0, 22)), ((3, 500), (DATA + 1, 77), (sbpf.INPUT, 96))):
        yield one(f"hash {[size for _, size in ranges]}", [*table(STACK + 8, ranges), *call("sol_sha256", STACK + 8, len(ranges), DATA + 9), *keep(0, 60)])
    yield one("hash its own result", [*table(DATA, ((DATA, 64),)), *call("sol_sha256", DATA, 1, DATA)])
    yield one("the units that are left", [*call("sol_remaining_compute_units"), *keep(0, 0), *call("sol_sha256", 0, 0, DATA + 64),
                                          *call("sol_remaining_compute_units"), *keep(0, 1)])
    yield one("the height", [*call("sol_get_stack_height"), *keep(0, 0)])
    yield one("a syscall without read-only data", [*call("sol_get_stack_height"), *keep(0, 0)], None)
    yield "syscalls in nested functions", [
        [*START, (MOVE, 6, 0, 0, 5), ("call", 1), *keep(0, 0), *keep(6, 1), *keep(10, 2), *FINISH],
        [(STORE_IMM, 10, 0, -8, 77), (MOVE, 6, 0, 0, 6), *call("sol_get_stack_height"), ("call", 2), (LOAD, 2, 10, -8, 0), (0x0F, 0, 2, 0, 0), (END, 0, 0, 0, 0)],
        [(COPY, 6, 10, 0, 0), (COPY, 1, 10, 0, 0), (ADD, 1, 0, 0, -64), (MOVE, 2, 0, 0, 9), (MOVE, 3, 0, 0, 64), *call("sol_memset_"),
         (LOAD, 0, 10, -8, 0), (END, 0, 0, 0, 0)]], CONSTANTS, 8 * WORDS


def outside():
    """(title, program file). Each of these fails in Agave, and none is taken as a success here."""
    def one(title, *parts, constants=CONSTANTS):
        return title, file([[*START, *parts, *FINISH]], constants)

    yield one("one unit too many", *call("sol_log_", STACK, sbpf.MAX_UNITS - 5))
    yield one("a copy that overlaps", *call("sol_memcpy_", DATA + 39, DATA, 40))
    yield one("a copy onto itself", *call("sol_memcpy_", DATA, DATA, 1))
    yield one("a copy to read-only data", *call("sol_memcpy_", 0, DATA, 1))
    yield one("a store to read-only data", (isa.CONSTANT, 2, 0, 0, 8), (STORE_IMM, 2, 0, 0, 1))
    yield one("a load past read-only data", (isa.CONSTANT, 2, 0, 0, len(CONSTANTS) - 7), (LOAD, 3, 2, 0, 0))
    yield one("a load of data the file does not have", (isa.CONSTANT, 2, 0, 0, 0), (LOAD, 3, 2, 0, 0), constants=None)
    yield one("a load of the program's own code", (isa.CONSTANT, 2, 0, 0, sbpf.CODE), (LOAD, 3, 2, 0, 0))
    yield one("a copy past read-only data", *call("sol_memcpy_", DATA, len(CONSTANTS) - 1, 2))
    yield one("a copy across two parts of the input", *call("sol_memcpy_", STACK, DATA - 1, 2))
    yield one("a move of far too much", *call("sol_memmove_", DATA, STACK, ordinary.TOP))
    yield one("a comparison result at an odd address", *call("sol_memcmp_", 0, 1, 1, STACK + 2))
    yield one("a list at an odd address", *call("sol_sha256", STACK + 4, 1, DATA))
    yield one("a hash to read-only data", *call("sol_sha256", 0, 0, 0))
    yield one("a list of data at an odd address", *call("sol_log_data", STACK + 1, 1))
    yield one("a message that is not UTF-8", *call("sol_log_", 32 + 128, 1))
    yield one("half a letter", *call("sol_log_", 0, 9))
    yield one("an address past read-only data", *call("sol_log_pubkey", len(CONSTANTS) - 31))
    yield one("a syscall that does not exist", (isa.CALL, 0, 0, 0, 1))
    yield one("a syscall with another source", (isa.CALL, 0, 2, 0, syscalls.identifier("sol_get_stack_height")))
    good = file([[*START, *FINISH]], CONSTANTS)
    for title, at, value in (("a segment at another physical address", 64 + 24, 8), ("a code segment at another physical address", 120 + 24, 8),
                             ("read-only data at another address", 64 + 16, 8), ("read-only data at another place", 64 + 8, 184),
                             ("segments with a gap", 120 + 8, 184 + len(CONSTANTS)), ("a segment larger than its bytes", 64 + 40, 520),
                             ("a segment of odd size", 64 + 32, 511)):
        yield title, good[:at] + struct.pack("<Q", value) + good[at + 8:]
    yield "read-only data that can be written", good[:68] + struct.pack("<I", 6) + good[72:]
    yield "a file that ends early", good[:-8]


def refused(runner):
    """Asks Agave for all of ``outside``. Returns how many failed there, and stops if one did not."""
    payer, titles, programs, genesis, block = name("cv16 outside payer"), [], {}, {}, []
    for title, elf in outside():
        pid, key = name(f"cv16 outside {title}"), name(f"cv16 outside data {title}")
        programs[pid], genesis[key] = elf, Account(SOL, bytes(8 * WORDS), pid)
        titles.append(title)
        block.append((title, Transaction(payer, (Instruction(pid, (AccountMeta(key, False, True),), b""),)), ledger.blockhash(0)))
    genesis |= {payer: Account(100 * SOL), ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}
    bank = Bank(genesis, m4.CONFIG, {pid: file([FINISH]) for pid in programs})      # only for the wire format
    rows = m4.agave(runner, m4.request(genesis, programs, [[], block], SimpleNamespace(bank=bank)))
    for title, result in zip(titles, rows[1]["results"], strict=True):
        if m4.outcome(result)["status"] != "failed":
            raise AssertionError(f"{title}: {result}")
    return len(titles)


def random_program(n):
    """Syscalls on random valid ranges, with a branch over some of them. The results stay in the account."""
    rng, parts = random.Random(f"crust cv16 syscalls {n}"), list(START)

    def place(size, store=False, aligned=1):
        """A range of this size in the read-only data, the account or the stack."""
        start, room = rng.choice(((DATA, 8 * WORDS - 64), (STACK, 9000), *(() if store else ((0, len(CONSTANTS)),))))
        return start + rng.randrange(0, max(1, room - size + 1), aligned)

    def length():
        return rng.choice((0, 1, 7, 8, rng.randrange(65), rng.randrange(300)))
    for step in range(STEPS):
        what, size, word = rng.randrange(10), length(), rng.randrange(WORDS - 8, WORDS)
        if what == 0:
            row = call("sol_memmove_", place(size, True), place(size), size)
        elif what == 1:
            to, start = place(size, True), place(size)
            row = call("sol_memmove_" if abs(to - start) < size else "sol_memcpy_", to, start, size)
        elif what == 2:
            row = call("sol_memset_", place(size, True), rng.getrandbits(64), size)
        elif what == 3:
            row = call("sol_memcmp_", place(size), place(size), size, place(4, True, 4))
        elif what in (4, 5):
            ranges = [(place(s), s) for s in (length() for _ in range(rng.randrange(5)))]
            at = STACK + 8 * rng.randrange(1000)
            row = [*table(at, ranges), *(call("sol_sha256", at, len(ranges), place(32, True)) if what == 4 else call("sol_log_data", at, len(ranges)))]
        elif what == 6:
            row = rng.choice((call("sol_log_", 0, len(TEXT)), call("sol_log_pubkey", place(32)), call("sol_log_compute_units_"),
                              call("sol_log_64_", *(rng.getrandbits(64) for _ in range(5)))))
        elif what == 7:
            row = call(rng.choice(("sol_remaining_compute_units", "sol_get_stack_height")))
        elif what == 8:
            row = [(isa.CONSTANT, 2, 0, 0, place(8)), (rng.choice(sorted(isa.LOADS)), 0, 2, 0, 0)]
        else:
            row = [(isa.CONSTANT, 2, 0, 0, place(8)), (LOAD, 0, 2, 0, 0), (0x45, 0, 0, None, rng.getrandbits(3)), (MOVE, 0, 0, 0, step), *call("sol_log_compute_units_")]
            row[2] = (*row[2][:3], len(parts) + len(row), row[2][4])
        parts += [*row, *keep(0, word)]
    return file([[*parts, *call("sol_memcpy_", DATA + 8 * WORDS - 64, STACK + 64 * (n % 100), 32), *FINISH]], CONSTANTS)


def cases():
    """(title, program address, program file, account address, account)"""
    rules = [(title, file(functions, constants), size) for title, functions, constants, size in fixed()]
    for title, elf, size in [*rules, ("the Hello program", compile_hello(HELLO), 8)]:
        pid = name(f"cv16 syscalls {title}")
        for run in range(2):
            data = random.Random(f"crust cv16 syscalls {title}/{run}").randbytes(size)
            yield f"{title}/{run}", pid, elf, name(f"cv16 syscalls {title}/{run}"), Account(SOL, data, pid)
    for n in range(RANDOM_PROGRAMS):
        pid, elf, rng = name(f"cv16 random syscalls {n}"), random_program(n), random.Random(f"crust cv16 syscalls data {n}")
        for run in range(RUNS):
            yield f"random syscalls {n}/{run}", pid, elf, name(f"cv16 random syscalls {n}/{run}"), Account(SOL, rng.randbytes(8 * WORDS), pid)


def run(runner):
    titles, outcomes, states = ordinary.compare(runner, list(cases()))
    return {"schema": "crust/cv16/syscalls-reference/v1", "reference": "Agave 4.5.2", "syscalls": sum(f.__module__ == syscalls.__name__ for f in syscalls.RUN.values()), "rules": sum(1 for _ in fixed()),
            "compiled_by_crust": 1, "random_programs": RANDOM_PROGRAMS, "transactions": len(titles), "accounts_compared": sum(map(len, states)), "differences": 0,
            "compared": ["status", "fee", "compute units", "account data, lamports, owner and executable"], "not_compared": ["log messages"],
            "result_sha256": ordinary.digest(outcomes, states), "fail_in_agave_and_stop_here": refused(runner),
            "signatures_checked": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    print(json.dumps(run(parser.parse_args().agave), indent=2))
