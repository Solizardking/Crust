"""Programs that change the lamports, owner and length of accounts, in the CV-16 bank and in Agave 4.5.2's bank.

Both banks must agree on the exact error, fee, compute units, every named account after each block, and the total of
all lamports. All accounts are made up. Nothing is signed, and nothing uses a network.

    python -m research.cv16.account_reference --agave PATH      # the runner from research/cv14/m4/agave
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import struct

from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, App, Instruction, address_bytes
from crust_sdk.programs import prove
from research.cv14.m1.bank import ABSENT, Account, Transaction
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv16 import fault_reference as faults, instructions as isa, sbpf
from research.cv16.bank import Bank
from research.cv16.syscalls_reference import FINISH, call, file

LIMIT, CREATE, TRANSFER, SPARE = sbpf.MAX_UNITS, 150, 150, sbpf.SPARE
#: name: (owned by the first program, writable, bytes of data, whether they are zero)
KINDS = {"own": (True, True, 40, False), "zeros": (True, True, 40, True), "empty": (True, True, 0, True), "odd": (True, True, 13, False),
         "read-only": (True, False, 40, True), "foreign": (False, True, 40, True), "read-only foreign": (False, False, 40, True)}
OTHER = name("cv16 changes other owner")
RANDOM, PER_BLOCK = 600, 50


def put(at, value):
    return [(isa.CONSTANT, 2, 0, 0, at), (isa.CONSTANT, 3, 0, 0, value & sbpf.U64), (0x7B, 2, 3, 0, 0)]


def add(at, value):
    return [(isa.CONSTANT, 2, 0, 0, at), (0x79, 3, 2, 0, 0), (isa.CONSTANT, 4, 0, 0, value & sbpf.U64), (0x0F, 3, 4, 0, 0), (0x7B, 2, 3, 0, 0)]


# ``at`` is where the data of an account starts. These three fields end there.
def lamports(at, change):
    return add(at - 16, change)


def length(at, value):
    return put(at - 8, value)


def owner(at, key):
    return [row for n, word in enumerate(struct.unpack("<4Q", address_bytes(key))) for row in put(at - 48 + 8 * n, word)]


def minimum(size):
    return (128 + size) * m4.CONFIG.rent_per_byte


class Case:
    """One transaction, built step by step, because an address depends on what the steps before it did."""

    def __init__(self, title, balance=lambda kind, size: SOL):
        rng = random.Random(f"crust cv16 changes {title}")
        self.title, self.payer = title, name(f"cv16 changes payer {title}")
        self.programs = [name(f"cv16 changes program {title} {n}") for n in range(2)]
        self.keys = {kind: name(f"cv16 changes {title} {kind}") for kind in KINDS}
        self.held = {self.payer: Account(100 * SOL)}
        for kind, (mine, _, size, zero) in KINDS.items():
            self.held[self.keys[kind]] = Account(balance(kind, size), bytes(size) if zero else rng.randbytes(size), self.programs[0] if mine else OTHER)
        own = AccountMeta(self.keys["own"], False, True)
        self.metas = [own, *(AccountMeta(self.keys[kind], False, KINDS[kind][1]) for kind in KINDS if kind != "own"), AccountMeta(self.payer, True, True), own]
        self.bank, self.work, self.error = Bank(self.held, m4.CONFIG, {}), dict(self.held), None
        self.bank.begin(0, 0)
        self.steps, self.bodies = [], {pid: [] for pid in self.programs}

    def places(self, who=0):
        """Where the data of each account starts, if that program runs now."""
        regions = sbpf.program_input([(m.address, self.work.get(m.address, ABSENT), m.signer, m.writable) for m in self.metas], b"", self.programs[who])
        return dict(zip((*KINDS, "payer"), (start for start, _, _ in regions[1::2]), strict=True))

    def elf(self, program):
        """The program has one body for each of its steps. It chooses by the number of accounts, the first word of the input."""
        bodies = self.bodies[program]
        if len(bodies) == 1:
            return file([bodies[0]])
        starts, at = [], 1 + len(bodies)                # a jump names the row it goes to
        for n, body in enumerate(bodies):
            starts.append((0x15, 2, 0, at, len(self.metas) + n))
            at += len(body)
        return file([[(0x79, 2, 1, 0, 0), *starts, *(row for body in bodies for row in body)]])

    def run(self, rows, who=0, code=None):
        """An instruction of one of the two programs. It runs these rows and returns 0, or ``code``."""
        program = self.programs[who]
        self.bodies[program].append([*rows, *(FINISH if code is None else [(0xB7, 0, 0, 0, code), (isa.EXIT, 0, 0, 0, 0)])])
        self.bank.files[program] = self.elf(program)
        self.add(Instruction(program, (*self.metas, *[self.metas[-1]] * (len(self.bodies[program]) - 1)), b""))

    def add(self, ins):
        self.steps.append(ins)
        if self.error is None:
            self.bank.left = sbpf.MAX_UNITS
            signers = {m.address for i in self.steps for m in i.accounts if m.signer}
            self.error = self.bank._run(self.work, ins, signers, {m.address for m in self.metas if m.writable})[1]

    def finish(self):
        return self.held, {pid: self.elf(pid) for pid, bodies in self.bodies.items() if bodies}, Transaction(self.payer, tuple(self.steps))

    def index(self, kind):
        """The place of a writable account in the message: after the payer, by address."""
        return 1 + sorted((self.keys[k] for k in KINDS if KINDS[k][1]), key=address_bytes).index(self.keys[kind])


def named():
    """(case, error, units). What Agave must say, written by hand. Each row of a program costs one unit."""
    def one(title, build, error=None, code=None, **options):
        case = Case(title, **options)
        rows = build(case.places())
        case.run(rows, code=code)
        return case, error and f"InstructionError(0, {error})", len(rows) + 2
    move = lambda a, b, n: lambda at: lamports(at[a], -n) + lamports(at[b], n)
    yield one("lamports to an account of the same program", move("own", "zeros", 5))
    yield one("lamports to an account of another program", move("own", "foreign", 5))
    yield one("lamports to the payer", move("own", "payer", 5))
    yield one("lamports from another program's account", move("foreign", "own", 5), "ExternalAccountLamportSpend")
    yield one("lamports from the payer", move("payer", "own", 5), "ExternalAccountLamportSpend")
    yield one("lamports from a read-only account", move("read-only", "own", 5), "ReadonlyLamportChange")
    yield one("lamports to a read-only account", move("own", "read-only foreign", 5), "ReadonlyLamportChange")
    yield one("lamports from a read-only account of another program", move("read-only foreign", "own", 5), "ExternalAccountLamportSpend")
    yield one("lamports from nothing", lambda at: lamports(at["own"], 5), "UnbalancedInstruction")
    yield one("lamports lost", lambda at: lamports(at["own"], -5), "UnbalancedInstruction")
    yield one("the most lamports", lambda at: put(at["own"] - 16, sbpf.U64), "UnbalancedInstruction")
    yield one("a program that returns an error first", lambda at: lamports(at["own"], 5), "Custom(7)", code=7)
    yield one("a closed account", move("own", "foreign", SOL))
    case, _, units = one("too little for the rent", move("own", "foreign", SOL - minimum(40) + 1))
    yield case, f"InsufficientFundsForRent({case.index('own')})", units
    yield one("just enough for the rent", move("own", "foreign", SOL - minimum(40)))
    yield one("8 bytes longer", lambda at: length(at["own"], 48))
    yield one("10,240 bytes longer", lambda at: length(at["own"], 40 + SPARE))
    yield one("10,241 bytes longer", lambda at: length(at["own"], 41 + SPARE), "InvalidRealloc")
    yield one("no data left", lambda at: length(at["own"], 0))
    yield one("a read-only account longer", lambda at: length(at["read-only"], 48), "ReadonlyDataModified")
    yield one("another program's account longer", lambda at: length(at["foreign"], 48), "ExternalAccountDataModified")
    yield one("another program's account shorter", lambda at: length(at["foreign"], 8), "ExternalAccountDataModified")
    yield one("another program's read-only account much longer", lambda at: length(at["read-only foreign"], 41 + SPARE), "InvalidRealloc")
    yield one("a write past the end that is kept", lambda at: put(at["own"] + 48, 77) + length(at["own"], 60))
    yield one("a write past the end that is not kept", lambda at: put(at["own"] + 48, 77) + length(at["own"], 50))
    case = Case("too little for the longer data", balance=lambda kind, size: minimum(size))
    rows = length(case.places()["own"], 41)
    case.run(rows)
    yield case, f"InsufficientFundsForRent({case.index('own')})", len(rows) + 2
    yield one("an account without data given away", lambda at: owner(at["empty"], OTHER))
    yield one("an account of zeros given away", lambda at: owner(at["zeros"], OTHER))
    yield one("an account with data given away", lambda at: owner(at["own"], OTHER), "ModifiedProgramId")
    yield one("an account emptied and given away", lambda at: length(at["own"], 0) + owner(at["own"], OTHER))
    yield one("another program's account taken", lambda at: owner(at["foreign"], SYSTEM_PROGRAM), "ModifiedProgramId")
    yield one("a read-only account given away", lambda at: owner(at["read-only"], OTHER), "ModifiedProgramId")
    yield one("lamports are checked before the length", lambda at: length(at["own"], 41 + SPARE) + lamports(at["own"], 5) + lamports(at["read-only"], 1), "InvalidRealloc")
    yield one("the length is checked before the owner", lambda at: owner(at["foreign"], SYSTEM_PROGRAM) + length(at["foreign"], 8), "ExternalAccountDataModified")
    yield one("the balance of an account is checked before its length", lambda at: length(at["read-only"], 8) + lamports(at["read-only"], 1), "ReadonlyLamportChange")
    yield one("the first account decides", lambda at: lamports(at["foreign"], -1) + owner(at["own"], OTHER), "ModifiedProgramId")
    yield one("an account error comes before the total", lambda at: lamports(at["own"], 1) + length(at["foreign"], 8), "ExternalAccountDataModified")
    yield one("the rest of the input changes nothing", lambda at: put(sbpf.INPUT, 1) + put(at["own"] - 88, 0) + put(at["own"] - 80, 7) + put(at["payer"] + SPARE, 9) + put(at["payer"] + SPARE + 24, 9))
    # Two steps. A program with two steps spends one unit to read the number of accounts, and one for each comparison.
    case = Case("given to the next program")
    first = owner(case.places()["zeros"], case.programs[1])
    case.run(first)
    second = put(case.places(1)["zeros"], 9) + lamports(case.places(1)["zeros"], -5) + lamports(case.places(1)["own"], 5)
    case.run(second, who=1)
    yield case, None, len(first) + len(second) + 4
    case = Case("a write after giving it away")
    case.run(first := owner(case.places()["zeros"], OTHER))
    case.run(put(case.places()["zeros"], 9))
    yield case, "InstructionError(1, ExternalAccountDataModified)", 2 * LIMIT
    case = Case("lamports back in the next instruction")
    case.run(first := lamports(case.places()["own"], -SOL) + lamports(case.places()["zeros"], SOL))
    case.run(second := lamports(case.places()["own"], SOL) + lamports(case.places()["zeros"], -SOL))
    yield case, None, len(first) + 2 + 2 + len(second) + 2 + 3
    case = Case("the total is checked after each instruction")
    case.run(first := lamports(case.places()["own"], -5))
    case.run(lamports(case.places()["own"], 5))
    yield case, "InstructionError(0, UnbalancedInstruction)", len(first) + 2 + 2
    case = Case("longer twice")
    for n in (1, 2):
        case.run(length(case.places()["own"], 40 + n * SPARE))
    yield case, None, 2 * (3 + 2) + 2 + 3
    for title, empty, answer in (("created again with its old data", False, "InstructionError(1, Custom(0))"), ("created again after it was given back", True, None)):
        case = Case(title)
        at, key = case.places(), case.keys["own"]
        first = lamports(at["own"], -SOL) + lamports(at["zeros"], SOL) + (length(at["own"], 0) + owner(at["own"], SYSTEM_PROGRAM) if empty else [])
        case.run(first)
        case.add(Instruction(SYSTEM_PROGRAM, (AccountMeta(case.payer, True, True), AccountMeta(key, True, True)), struct.pack("<IQQ", 0, SOL, 16) + address_bytes(OTHER)))
        yield case, answer, len(first) + 2 + CREATE
    case = Case("lamports sent to a closed account")
    case.run(first := lamports(case.places()["own"], -SOL) + lamports(case.places()["zeros"], SOL))
    case.add(Instruction(SYSTEM_PROGRAM, (AccountMeta(case.payer, True, True), AccountMeta(case.keys["own"], False, True)), struct.pack("<IQ", 2, SOL)))
    yield case, None, len(first) + 2 + TRANSFER

    # All accounts of a transaction together can become 20 MiB longer. Two of 10 MiB replace two of 40 bytes, so 80 bytes are left.
    move_out = lambda at, kinds: [row for kind in kinds for row in lamports(at[kind], -SOL) + lamports(at["payer"], SOL) + length(at[kind], 0) + owner(at[kind], SYSTEM_PROGRAM)]
    too_much = "InstructionError(3, MaxAccountsDataAllocationsExceeded)"
    for title, last, answer in (
            ("the last 80 bytes", lambda at: length(at["empty"], 80), None), ("one byte more than 80", lambda at: length(at["empty"], 81), too_much),
            ("one byte more in a read-only account", lambda at: length(at["read-only"], 121), too_much),
            ("a read-only account within the 80 bytes", lambda at: length(at["read-only"], 120), "InstructionError(3, ReadonlyDataModified)"),
            ("a write to the last 8 of the 80 bytes", lambda at: put(at["empty"] + 72, 9) + length(at["empty"], 80), None),
            ("a write after the 80 bytes", lambda at: put(at["empty"] + 73, 9), "InstructionError(3, InvalidRealloc)"),
            ("a write that takes the 80 bytes from an earlier account", lambda at: put(at["empty"], 9) + length(at["empty"], 8) + length(at["odd"], 13 + 72), None),
            ("a write that takes the 80 bytes from a later account", lambda at: put(at["odd"] + 16, 9) + length(at["odd"], 24) + length(at["empty"], 8), too_much),
            ("shorter first makes room", lambda at: length(at["zeros"], 0) + length(at["empty"], SPARE), None),
            ("shorter later makes no room", lambda at: length(at["odd"], 0) + length(at["empty"], 81), too_much)):
        case = Case(f"20 MiB: {title}")
        case.run(first := move_out(case.places(), ("own", "zeros")))
        for kind in ("own", "zeros"):
            case.add(Instruction(SYSTEM_PROGRAM, (AccountMeta(case.payer, True, True), AccountMeta(case.keys[kind], True, True)),
                                 struct.pack("<IQQ", 0, 1, sbpf.LONGEST) + address_bytes(case.programs[0])))
        at = case.places()
        case.run(rows := last(at) + [row for kind in ("own", "zeros") for row in lamports(at[kind], -1) + lamports(at["payer"], 1)])        # both are gone in the end
        yield case, answer, 2 * LIMIT + 2 * faults.SYSTEM if "InvalidRealloc" in str(answer) else len(first) + 2 + 2 + 2 * CREATE + len(rows) + 2 + 3
    case = Case("20 MiB: a third account of 10 MiB")
    case.run(first := move_out(case.places(), ("own", "zeros", "empty")))
    for kind in ("own", "zeros", "empty"):
        case.add(Instruction(SYSTEM_PROGRAM, (AccountMeta(case.payer, True, True), AccountMeta(case.keys[kind], True, True)),
                             struct.pack("<IQQ", 0, 1, sbpf.LONGEST) + address_bytes(case.programs[0])))
    yield case, too_much, len(first) + 2 + 3 * CREATE


def random_case(n):
    """One to three instructions of two programs. Every second case is careful: it only does what a program may do.

    Balances are close to what the rent asks for, so a careful case can still fail for the rent.
    """
    rng, careful = random.Random(f"crust cv16 changes case {n}"), n % 2 == 1
    case = Case(f"random {n}", balance=lambda kind, size: minimum(size) + rng.choice((0, 1, 7, SOL, SOL)))
    for _ in range(rng.randrange(1, 4)):
        who = 1 if rng.randrange(4) == 0 else 0
        at, rows = case.places(who), []
        state = {kind: case.work.get(key, ABSENT) for kind, key in {**case.keys, "payer": case.payer}.items()}
        mine = [k for k in KINDS if state[k].owner == case.programs[who] and KINDS[k][1]]
        if careful and not mine:
            continue
        given = set()
        for _ in range(rng.randrange(1, 5)):
            target = rng.choice(mine) if mine and (careful or rng.randrange(12)) else rng.choice(list(at))
            if target in given:
                continue
            have, size = state[target].lamports, len(state[target].data)
            what, spare = rng.randrange(8), max(0, have - minimum(size))
            if what < 3:
                writable = [k for k in at if not k.startswith("read-only")]
                amount = rng.choice((0, spare // 4, spare // 4, spare // 8) if careful else (1, spare, spare, spare + 1, have, max(0, have - 1), rng.randrange(have + 1)))
                to = rng.choice(writable if careful or rng.randrange(6) else list(at))
                rows += lamports(at[target], -amount) + lamports(at[to], amount + (not careful and rng.randrange(20) == 0))
            elif what < 5:
                longer = rng.choice((size + 1, size + 8, size + rng.randrange(SPARE), size + SPARE))
                shorter = rng.randrange(size + 1)
                if careful:
                    rows += length(at[target], longer if spare > SOL // 2 else shorter)
                else:
                    rows += length(at[target], rng.choice((0, size, longer, longer, shorter, size + SPARE + 1, 1 << 40)))
            elif what < 6:
                rows += put(at[target] + rng.choice((0, 0, size, size + 3, rng.randrange(SPARE))), rng.choice((0, 9)))
            else:
                if careful or rng.randrange(3):
                    rows += call("sol_memset_", at[target], 0, size)
                    given.add(target)           # a later write would leave data that is not zero
                rows += (length(at[target], size) if careful else []) + owner(at[target], rng.choice((SYSTEM_PROGRAM, OTHER, *case.programs)))
        case.run(rows, who, code=5 if not careful and rng.randrange(12) == 0 else None)
        if case.error:
            break
    if not case.steps:
        case.run([])
    return case


def compiled():
    """(title, accounts, program, transaction, error) for box.crust, which Crust proves and compiles."""
    build, pid = prove(Path(__file__).with_name("box.crust")), name("cv16 changes box program")
    app, mark = App(build.idl, pid), bytes(build.idl["accounts"][0]["discriminator"])
    least = minimum(48)
    for title, instructions, error in (
            ("pay", [("pay", 7)], None), ("pay nothing", [("pay", 0)], None), ("pay all that is free", [("pay", 900)], None),
            ("pay one too many", [("pay", 901)], "InstructionError(0, Custom("), ("pay more than there is", [("pay", sbpf.U64)], "InstructionError(0, Custom("),
            ("shut", [("shut",)], None), ("pay and shut", [("pay", 7), ("shut",)], None), ("shut and pay", [("shut",), ("pay", 7)], "InstructionError(1, Custom("),
            ("shut twice", [("shut",), ("shut",)], "InstructionError(1, Custom(")):
        payer, box, to = (name(f"cv16 changes box {title} {what}") for what in ("owner", "box", "to"))
        held = {payer: Account(100 * SOL), to: Account(SOL), box: Account(least + 1_000, mark + address_bytes(payer) + struct.pack("<Q", 100), pid)}
        steps = [app.instruction("pay", {"box": box, "owner": payer, "to": to}, {"amount": row[1]}) if row[0] == "pay" else app.instruction("shut", {"box": box, "owner": payer})
                 for row in instructions]
        yield f"box: {title}", held, {pid: build.elf}, Transaction(payer, tuple(steps)), error


def fixtures():
    """The first accounts, the programs, the blocks and what the named cases must give."""
    genesis, elfs, rows, expected = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}, {}, [], {}
    for case, *answer in [*named(), *((random_case(n),) for n in range(RANDOM))]:
        held, files, tx = case.finish()
        genesis |= held
        elfs |= files
        rows.append((case.title, tx))
        if answer:
            expected[case.title] = tuple(answer)
    for title, held, files, tx, error in compiled():
        genesis |= held
        elfs |= files
        found = Bank(held, m4.CONFIG, files).execute(tx).error
        if found is not error and not (error and str(found).startswith(error)):
            raise AssertionError(f"{title}: {found}")
        rows.append((title, tx))
    blocks = [[]]
    for at in range(0, len(rows), PER_BLOCK):
        blocks.append([(*row, ledger.blockhash(len(blocks) - 1)) for row in rows[at:at + PER_BLOCK]])
    return genesis, elfs, blocks, expected


def replay(runner):
    count, mine = faults.agree(runner, *fixtures())
    return {"schema": "crust/cv16-account-reference/v1", "reference": "Agave 4.5.2", "reference_executable_sha256": sha256(Path(runner).read_bytes()).hexdigest(),
            "random_transactions": RANDOM, "transactions_of_a_proved_crust_program": len(list(compiled())), "account_comparisons": count, "differences": 0, **mine,
            "signatures_checked": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    print(json.dumps(replay(parser.parse_args().agave), indent=2))
