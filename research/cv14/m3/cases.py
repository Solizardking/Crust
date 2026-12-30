"""Transactions that run programs: the CV-11 stock program, and small random programs."""
from pathlib import Path
import random
import struct

from crust_sdk.app import AccountMeta, Instruction
from crust_sdk.programs import prove
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import A, B, NEW, PAYER, RENT, SOL, START, create, name, transfer

STOCK = Path(__file__).resolve().parents[2] / "cv11" / "bin.crust"
SIZE = 16                           # a Bin: its mark and one u64
ENOUGH = (128 + SIZE) * RENT
TOP = (1 << 64) - 1
STEPS, RANDOM_PROGRAMS, RUNS = 300, 60, 2


def stock():
    """The program's address, its file and its instructions."""
    from crust_sdk.app import App
    build = prove(STOCK)
    program = name("stock program")
    return App(build.idl, program), build.elf


def bin_account(app, amount, lamports=ENOUGH):
    """A Bin as the program writes it, with the mark from the IDL."""
    mark = bytes(next(a["discriminator"] for a in app.idl["accounts"] if a["name"] == "Bin"))
    return Account(lamports, mark + struct.pack("<Q", amount), app.program_id)


def change(ins, **parts):
    return Instruction(parts.get("program_id", ins.program_id), parts.get("accounts", ins.accounts), parts.get("data", ins.data))


def scenarios(app):
    """(title, accounts, transaction) for the stock program."""
    x, y, program = name("bin x"), name("bin y"), app.program_id
    base = {**START, x: bin_account(app, 40), y: bin_account(app, 2)}
    empty = Account(ENOUGH, bytes(SIZE), program)

    def move(count, src=x, dst=y):
        return app.instruction("relocate", {"src": src, "dst": dst}, {"count": count})

    def init(amount, target=NEW):
        return app.instruction("initialize", {"bin": target}, {"amount": amount})
    first = move(5)

    def flags(ins, at, signer, writable):
        accounts = list(ins.accounts)
        accounts[at] = AccountMeta(accounts[at].address, signer, writable)
        return change(ins, accounts=tuple(accounts))
    mark = base[x].data[:8]
    cases = {
        "move": ({}, [first]),
        "move all": ({}, [move(40)]),
        "move nothing": ({}, [move(0)]),
        "move too many": ({}, [move(41)]),
        "move the largest number": ({}, [move(TOP)]),
        "move past the largest number": ({y: bin_account(app, TOP - 4)}, [first]),
        "move up to the largest number": ({y: bin_account(app, TOP - 5)}, [first]),
        "move there and back": ({}, [first, move(6, y, x)]),
        "the same bin twice": ({}, [move(5, x, x)]),
        "the second move fails": ({}, [first, move(36)]),
        "a transfer is undone when a move fails": ({}, [transfer(A, B, 7), move(41)]),
        "a move is undone when a transfer fails": ({}, [first, transfer(A, B, 3 * SOL)]),
        "SOL to a bin, then move": ({}, [transfer(A, x, 9), first]),
        "source read-only": ({}, [flags(first, 0, False, False)]),
        "target read-only": ({}, [flags(first, 1, False, False)]),
        "source also signs": ({}, [flags(first, 0, True, True)]),
        "source of another program": ({x: Account(ENOUGH, base[x].data, name("other"))}, [first]),
        "target is a wallet": ({}, [move(5, x, B)]),
        "source without lamports": ({x: Account(0)}, [first]),
        "source one byte short": ({x: Account(ENOUGH, base[x].data[:-1], program)}, [first]),
        "source one byte long": ({x: Account(SOL, base[x].data + b"\0", program)}, [first]),
        "source without a mark": ({x: empty}, [first]),
        "source with another mark": ({x: Account(ENOUGH, bytes([mark[0] ^ 1]) + base[x].data[1:], program)}, [first]),
        "data one byte short": ({}, [change(first, data=first.data[:-1])]),
        "data one byte long": ({}, [change(first, data=first.data + b"\0")]),
        "no data": ({}, [change(first, data=b"")]),
        "an unknown instruction": ({}, [change(first, data=bytes(8) + first.data[8:])]),
        "no accounts": ({}, [change(first, accounts=())]),
        "one account": ({}, [change(first, accounts=first.accounts[:1])]),
        "three accounts": ({}, [change(first, accounts=first.accounts + (AccountMeta(B, False, False),))]),
        "initialize": ({NEW: empty}, [init(77)]),
        "initialize with the largest number": ({NEW: empty}, [init(TOP)]),
        "initialize, not signed": ({NEW: empty}, [flags(init(77), 0, False, True)]),
        "initialize read-only": ({NEW: empty}, [flags(init(77), 0, True, False)]),
        "initialize a used bin": ({}, [init(77, x)]),
        "initialize twice": ({NEW: empty}, [init(77), init(78)]),
        "initialize a wallet": ({}, [init(77, B)]),
        "create and initialize": ({}, [create(A, NEW, ENOUGH, SIZE, program), init(77)]),
        "create, initialize and move": ({}, [create(A, NEW, ENOUGH, SIZE, program), init(77), move(7, NEW, x)]),
        "create below the rent minimum and initialize": ({}, [create(A, NEW, ENOUGH - 1, SIZE, program), init(77)]),
        "create too small and initialize": ({}, [create(A, NEW, ENOUGH, SIZE - 1, program), init(77)]),
        "a payer below the fee": ({PAYER: Account(4999)}, [first]),
    }
    for title, (accounts, instructions) in cases.items():
        yield title, {**base, **accounts}, Transaction(PAYER, tuple(instructions))


def sequence(app):
    """Moves, transfers and new bins in one fixed series, each from the state the last one left."""
    rng = random.Random("crust cv14 m3")
    wallets, bins = [name(f"m3 wallet {n}") for n in range(4)], [name(f"m3 bin {n}") for n in range(6)]
    accounts = {**{w: Account(20 * SOL) for w in wallets}, **{b: bin_account(app, 100 * n) for n, b in enumerate(bins)}}
    steps = []

    def one():
        what = rng.random()
        if what < 0.15:
            bins.append(name(f"m3 made {len(bins)}"))
            return [create(rng.choice(wallets), bins[-1], ENOUGH, SIZE, app.program_id),
                    app.instruction("initialize", {"bin": bins[-1]}, {"amount": rng.randrange(200)})]
        if what < 0.35:
            return [transfer(rng.choice(wallets), rng.choice(wallets + bins), rng.choice((0, 1, 5000, SOL)))]
        src, dst = rng.sample(bins, 2)
        return [app.instruction("relocate", {"src": src, "dst": dst}, {"count": rng.choice((0, 1, 7, 50, 120, 10**6))})]
    for _ in range(STEPS):
        steps.append(Transaction(rng.choice(wallets), tuple(i for _ in range(rng.choice((1, 1, 2))) for i in one())))
    return accounts, steps


# Random programs. Each reads eight numbers from its account, works on them, and writes them back.

def assemble(parts):
    """An SBPF v3 file. A jump names the part it goes to, so it never lands inside a 64-bit constant."""
    starts, at = [], 0
    for op, *_ in parts:
        starts.append(at)
        at += 2 if op == 0x18 else 1
    code = b""
    for n, (op, dst, src, off, imm) in enumerate(parts):
        if op & 7 == 5 and op != 0x95:
            off = starts[off] - starts[n] - 1
        code += struct.pack("<BBhI", op, dst | src << 4, off, imm & 0xFFFFFFFF)
        if op == 0x18:
            code += struct.pack("<II", 0, imm >> 32 & 0xFFFFFFFF)
    start = 1 << 32
    head = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01" + bytes(9), 3, 247, 1, start, 64, 0, 3, 64, 56, 1, 0, 0, 0)
    return head + struct.pack("<IIQQQQQQ", 1, 1, 120, start, start, len(code), len(code), 8) + code


DATA_AT = 8 + 88                    # where the first account's data starts in the input


def random_program(n):
    rng, parts, regs = random.Random(f"crust cv14 m3 program {n}"), [], range(2, 10)
    parts += [(0x79, r, 1, DATA_AT + 8 * (r - 2), 0) for r in regs]
    end = len(parts) + 40
    while len(parts) < end:
        a, b, imm = rng.choice(regs), rng.choice(regs), rng.choice((0, 1, -1, 7, 255, -(1 << 31), (1 << 31) - 1, rng.randrange(-9999, 9999)))
        kind = rng.randrange(6)
        if kind == 0:
            parts.append((rng.choice((0x07, 0xB7)), a, 0, 0, imm))
        elif kind == 1:
            parts.append((rng.choice((0x0F, 0x1F, 0xBF)), a, b, 0, 0))
        elif kind == 2:
            parts.append((0x18, a, 0, 0, rng.choice((TOP, 1 << 63, rng.getrandbits(64)))))
        elif kind == 3:
            op, size = rng.choice(((0x71, 1), (0x69, 2), (0x61, 4), (0x79, 8)))
            parts.append((op, a, 1, DATA_AT + rng.randrange(65 - size), 0))
        elif kind == 4:
            op, size = rng.choice(((0x72, 1), (0x6A, 2), (0x62, 4), (0x7A, 8), (0x73, 1), (0x6B, 2), (0x63, 4), (0x7B, 8)))
            source = b if op & 1 else 0
            parts.append((op, 1, source, DATA_AT + rng.randrange(65 - size), 0 if source else imm))
        else:
            op = rng.choice((0x05, 0x10, 0x50, 0x20, 0x30, 0xA0, 0xB0))
            target = rng.randrange(len(parts) + 1, end + 1)
            if op == 0x05:
                parts.append((op, 0, 0, target, 0))
            elif rng.random() < 0.5:
                parts.append((op | 5, a, 0, target, imm))
            else:
                parts.append((op | 13, a, b, target, 0))
    parts += [(0x7B, 1, r, DATA_AT + 8 * (r - 2), 0) for r in regs]
    return assemble(parts + [(0xB7, 0, 0, 0, 7 if rng.random() < 0.15 else 0), (0x95, 0, 0, 0, 0)])


def random_programs():
    return {name(f"random program {n}"): random_program(n) for n in range(RANDOM_PROGRAMS)}


def random_runs():
    for n in range(RANDOM_PROGRAMS):
        program = name(f"random program {n}")
        for run in range(RUNS):
            rng = random.Random(f"crust cv14 m3 run {n} {run}")
            words = [rng.choice((0, 1, 5, 1 << 31, 1 << 63, TOP, rng.getrandbits(64))) for _ in range(8)]
            target = name(f"random data {n} {run}")
            yield (f"random {n}.{run}", {**START, target: Account(SOL, struct.pack("<8Q", *words), program)},
                   Transaction(PAYER, (Instruction(program, (AccountMeta(target, False, True),), b""),)))
