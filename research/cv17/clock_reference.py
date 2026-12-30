"""abort, sol_panic_, and Clock and Rent, run in the CV-16 bank and in Agave 4.5.2's bank.

Each block has its own clock with other numbers, and Rent is the one that Agave's bank holds. First come named cases with the
error that Agave must give, then random programs that ask for both at random addresses. Both banks must agree on the exact
error, fee, compute units, every named account after each block, and the total of all lamports. All accounts are made up.
Nothing is signed, and nothing uses a network.

    python -m research.cv17.clock_reference --agave PATH        # built from the folder agave
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import struct

from crust_sdk.app import AccountMeta, Instruction, address
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain
from research.cv16 import fault_reference as faults, instructions as isa, invoke_reference as calls, sbpf, sysvars
from research.cv16.bank import Bank
from research.cv16.syscalls_reference import DATA, FINISH, START, STACK, call, file, keep

SIZE, HEAP, OLD = 256, sbpf.HEAP, 0xEE                          # bytes of an account, and what the memory held before
TEXT = "crust Größe 你好 ok".encode().ljust(32, b".") + bytes(range(128, 256))
FAILED, EXCEEDED = faults.FAILED, faults.EXCEEDED
ASK = {"clock": ("sol_get_clock_sysvar", 40), "rent": ("sol_get_rent_sysvar", 24)}
RANDOM_PROGRAMS, RUNS, PER_BLOCK, STEPS = 300, 2, 50, 6
RENT = sysvars.rent(m4.CONFIG.rent_per_byte)
#: slot, start of the epoch, epoch, epoch of the leader schedule, time
CLOCKS = [(432_000, 1_700_000_000, 1, 2, 1_800_000_000), (0, 0, 0, 0, 0), ((1 << 64) - 1, -(1 << 63), (1 << 64) - 2, 7, (1 << 63) - 1), (5, -6, 7, 8, -9)]


def clock_of(n):
    """The clock of block ``n``."""
    rng = random.Random(f"crust cv17 clock {n}")
    return CLOCKS[n - 1] if n <= len(CLOCKS) else (*(rng.getrandbits(64) if k in (0, 2, 3) else rng.getrandbits(64) - (1 << 63) for k in range(5)),)


def ask(what, at, to=DATA, size=64):
    """Fills memory, asks for a sysvar there, and shows the memory around it and the result in the account."""
    return [*call("sol_memset_", at, OLD, size), *call(ASK[what][0], at), *keep(0, 31), *call("sol_memcpy_", to, at, size)]


def named():
    """(title, what the program does, error, units or None where only Agave says them)."""
    fails = lambda error=FAILED: f"InstructionError(0, {error})"
    write = faults.WRITE
    for what, (syscall, size) in ASK.items():
        for title, at in (("the stack", STACK + 64), ("the heap", HEAP + 8), ("the first bytes of the stack", STACK), ("the end of the heap", HEAP + sbpf.HEAP_SIZE - 64)):
            yield f"{what} to {title}", ask(what, at), None, None
        yield f"{what} to the last bytes of the heap", [*call(syscall, HEAP + sbpf.HEAP_SIZE - size), *keep(0, 0)], None, None
        for title, at in (("one word too late in the heap", HEAP + sbpf.HEAP_SIZE - size + 8), ("the account", DATA), ("the first byte of the input", sbpf.INPUT), ("far outside", (1 << 64) - 8),
                          ("just before the input", sbpf.INPUT - 8), ("nowhere", 0), ("read-only data", 8), ("the program's own code", sbpf.CODE), ("just before the heap", HEAP - 8),
                          *((f"an address that is {n} too high", STACK + n) for n in (1, 2, 4, 7))):
            yield f"{what} to {title}", [*write, *call(syscall, at), *keep(0, 1)], fails(), None
        price = sbpf.MAX_UNITS - 100 - size
        spend = lambda n: [*write, *call("sol_log_", STACK, n)]
        yield f"{what} with the last unit", [*spend(price - 9), *call(syscall, HEAP)], None, sbpf.MAX_UNITS
        yield f"{what} with one unit too few", [*spend(price - 3), *call(syscall, HEAP)], fails(EXCEEDED), sbpf.MAX_UNITS
        yield f"{what} to a bad address with one unit too few", [*spend(price - 3), *call(syscall, 1)], fails(EXCEEDED), sbpf.MAX_UNITS
        yield f"{what} twice", [*ask(what, STACK), *ask(what, STACK + 512, DATA + 64)], None, None
    yield "rent over a clock", [*call("sol_memset_", STACK, OLD, 64), *call(ASK["clock"][0], STACK), *call(ASK["rent"][0], STACK + 8), *call("sol_memcpy_", DATA, STACK, 64)], None, None
    yield "registers after both", [*((0xB7, r, 0, 0, 100 + r) for r in (0, 6, 7, 8)), *call(ASK["clock"][0], STACK), *call(ASK["rent"][0], HEAP), *(row for r in (0, 6, 7, 8, 9, 10) for row in keep(r, r))], None, None
    yield "abort", [*write, *call("abort")], fails(), None
    yield "abort with numbers", [*write, *call("abort", 1, 2, 3, 4, 5)], fails(), None
    for title, arguments in (("a message", (0, 32, 7, 9)), ("no message", (0, 0, 0, 0)), ("no message at no address", (1 << 63, 0, 0, 0)), ("bytes that are not text", (32, 8, 1, 1)),
                             ("a message that is not there", (len(TEXT), 1, 1, 1)), ("a message in the stack", (STACK, 500, 1, 1))):
        yield f"a panic with {title}", [*write, *call("sol_panic_", *arguments)], fails(), None
    left = sbpf.MAX_UNITS - 5
    yield "a panic that uses every unit", [*write, *call("sol_panic_", STACK, left)], fails(), sbpf.MAX_UNITS
    yield "a panic that costs one unit too much", [*write, *call("sol_panic_", STACK, left + 1)], fails(EXCEEDED), sbpf.MAX_UNITS


def nested():
    """Cases with a program that calls another one: which asks for both, or gives up."""
    def both(q):
        for n, (syscall, size) in enumerate(ASK.values()):
            q.add(call("sol_memset_", HEAP + 64 * n, OLD, 64), call(syscall, HEAP + 64 * n), call("sol_memcpy_", q.at[case.y] + 64 * n, HEAP + 64 * n, 64))
    for kind in ("c", "rust"):
        for title, build, error in (("asks for both", both, None), ("aborts", lambda q: q.add(call("abort")), FAILED), ("panics", lambda q: q.add(call("sol_panic_", HEAP, 5, 1, 2)), FAILED)):
            case = calls.Case(f"cv17 the callee {title}/{kind}")
            case.held[case.y] = Account(SOL, bytes(128), case.b)
            case.lengths[case.y] = 128
            yield case.step(case.metas("x+", "y+", "b"), lambda p: p.add(calls.put(p.at[case.x], 77)).run(case.b, case.metas("y+"), build, kind=kind).add(
                calls.copy(p.at[case.x] + 8, p.at[case.y]))), error and f"InstructionError(0, {error})"


def random_program(n):
    """Mostly good addresses, so that programs get far, and sometimes one that is not."""
    rng, parts = random.Random(f"crust cv17 program {n}"), list(START)
    for step in range(rng.randrange(1, STEPS)):
        what = rng.choice(list(ASK))
        if rng.random() < .1:
            at = rng.choice((DATA, 0, 8, STACK + 3, HEAP + sbpf.HEAP_SIZE - 16, rng.getrandbits(64), rng.getrandbits(36)))
            parts += [*call(ASK[what][0], at), *keep(0, 30)]
        else:
            at = rng.choice((STACK, HEAP)) + 8 * rng.randrange(400)
            parts += [*call("sol_memset_", at - at % 8, rng.getrandbits(8), 64), *call(ASK[what][0], at), *keep(0, 31),
                      *call("sol_memcpy_", DATA + 8 * rng.randrange((SIZE - 72) // 8), at + rng.randrange(8), rng.randrange(57))]
    if rng.random() < .1:
        parts += rng.choice((call("abort"), call("sol_panic_", STACK, rng.randrange(300), 1, 2)))
    return file([[*parts, *FINISH]], TEXT)


def fixtures():
    genesis, elfs, blocks, expected = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}, {}, [[]], {}
    single = list(named())
    elfs |= {name(f"cv17 {title}"): file([[*START, *parts, *FINISH]], TEXT) for title, parts, _, _ in single}
    groups = []
    for again in range(2):                                      # each named case under two clocks
        for at in range(0, len(single), 30):
            rows = []
            for title, _, error, units in single[at:at + 30]:
                title = f"{title}/{again}"
                payer, key, pid = name(f"cv17 payer {title}"), name(f"cv17 data {title}"), name(f"cv17 {title[:-2]}")
                genesis |= {payer: Account(SOL), key: Account(SOL, random.Random(title).randbytes(SIZE), pid)}
                expected[title] = (error, units)
                rows.append((title, Transaction(payer, (Instruction(pid, (AccountMeta(key, False, True),), b""),))))
            groups.append(rows)
    rows = []
    for case, error in nested():
        held, files, tx = case.finish()
        genesis, elfs, expected[case.title] = genesis | held, elfs | files, (error, None)
        rows.append((case.title, tx))
    groups.append(rows)
    payer, rows = name("cv17 random payer"), []
    genesis[payer] = Account(100 * SOL)
    for n in range(RANDOM_PROGRAMS):
        pid = name(f"cv17 random {n}")
        elfs[pid] = random_program(n)
        for run in range(RUNS):
            key = name(f"cv17 random {n}/{run}")
            genesis[key] = Account(SOL, random.Random(key).randbytes(SIZE), pid)
            rows.append((f"random {n}/{run}", Transaction(payer, (Instruction(pid, (AccountMeta(key, False, True),), b""),))))
    random.Random("crust cv17 order").shuffle(rows)             # so that the runs of a program see other clocks
    groups += [rows[at:at + PER_BLOCK] for at in range(0, len(rows), PER_BLOCK)]
    for rows in groups:
        blocks.append([(*row, ledger.blockhash(len(blocks) - 1)) for row in rows])
    return genesis, elfs, blocks, expected


class Clocked(Chain):
    """A line of blocks where each block starts with its own clock. The bank reads it from its state, never from a transaction."""

    def __init__(self, genesis, elfs):
        super().__init__(genesis, m4.CONFIG, {}, ledger.LEADER, ledger.blockhash(0))
        self.bank = Bank(genesis, m4.CONFIG, elfs)
        self.begin(1)

    def begin(self, n):
        self.bank.sysvars = sysvars.checked({sysvars.CLOCK: sysvars.clock(*clock_of(n)), sysvars.RENT: RENT}, m4.CONFIG.rent_per_byte)

    def end_block(self, blockhash):
        digest = super().end_block(blockhash)
        self.begin(self.height + 1)
        return digest


def local(genesis, elfs, blocks, expected):
    """This bank's results, checked against the errors that ``named`` and ``nested`` say."""
    chain = Clocked(genesis, elfs)
    results = m4.run(chain, blocks, only_included=True)
    for block, (outcomes, _, accounts, _) in zip(blocks[1:], results, strict=True):
        for (title, tx, _), outcome in zip(block, outcomes, strict=True):
            error, units = expected.get(title, (outcome.error, None))
            if outcome.error != error or units not in (None, outcome.units):
                raise AssertionError(f"{title}: {outcome}, expected {error}, {units}")
            for key in {a.address for i in tx.instructions for a in i.accounts} - {tx.payer}:
                if outcome.error and accounts[key] != genesis.get(key, chain.bank.held({}, key)):
                    raise AssertionError(f"{title}: {key} changed")
    return chain, results


def agree(runner, genesis, elfs, blocks, expected):
    """Compares both banks. Returns how many accounts, and the summary. Stops at the first difference."""
    chain, results = local(genesis, elfs, blocks, expected)
    asked = m4.request(genesis, elfs, blocks, chain)
    asked["watch"] = [k for k in asked["watch"] if k not in chain.bank.programs]
    asked["sysvars"] = [sysvars.CLOCK, sysvars.RENT]
    for n, block in enumerate(asked["blocks"], 1):
        block["clock"] = clock_of(n)
    rows = m4.agave(runner, asked)
    for n, row in enumerate(rows[1:-1], 1):
        held = {k: m4.account(a).data for k, a in row["sysvars"].items()}
        if held != {sysvars.CLOCK: sysvars.clock(*clock_of(n)), sysvars.RENT: RENT}:
            raise AssertionError(f"block {n}: Agave's Clock or Rent account holds something else")
    count, end, facts = m4.check(blocks, genesis, results, rows)
    mine = faults.summary(blocks, expected, results)
    if facts != mine["facts_sha256"] or end != chain.bank.accounts:
        raise AssertionError("the final accounts differ")
    return count, mine


def replay(runner):
    genesis, elfs, blocks, expected = fixtures()
    count, mine = agree(runner, genesis, elfs, blocks, expected)
    return {"schema": "crust/cv17-clock-reference/v1", "reference": "Agave 4.5.2", "reference_executable_sha256": sha256(Path(runner).read_bytes()).hexdigest(),
            "system_calls": ["abort", "sol_panic_", *(syscall for syscall, _ in ASK.values())], "blocks_with_their_own_clock": len(blocks) - 1,
            "random_programs": RANDOM_PROGRAMS, "account_comparisons": count, "differences": 0, **mine,
            "signatures_checked": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    print(json.dumps(replay(parser.parse_args().agave), indent=2))
