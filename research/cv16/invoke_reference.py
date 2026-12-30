"""Program addresses and calls from one program to another, in the CV-16 bank and in Agave 4.5.2's bank.

Both banks must agree on the exact error, fee, compute units, every named account after each block, and the total of
all lamports. All accounts are made up. Nothing is signed, and nothing uses a network.

    python -m research.cv16.invoke_reference --agave PATH       # the runner from research/cv14/m4/agave
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import struct

from compiler.pda import find_program_address
from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, Instruction, address, address_bytes
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv16 import fault_reference as faults, instructions as isa, invoke, sbpf
from research.cv16.account_reference import add, lamports, length, owner, put
from research.cv16.bank import Bank
from research.cv16.syscalls_reference import FINISH, call, file

HEAP, SPARE, FAILED = sbpf.HEAP, sbpf.SPARE, "ProgramFailedToComplete"
KINDS = ("c", "rust")
BODY = 24                       # a program picks its body by the number of its accounts: this many for the first one
RANDOM, PER_BLOCK = 700, 50
OTHER = name("cv16 invoke other owner")


def copy(to, source):
    """Eight bytes from one address to another."""
    return [(isa.CONSTANT, 2, 0, 0, source), (0x79, 3, 2, 0, 0), (isa.CONSTANT, 2, 0, 0, to), (0x7B, 2, 3, 0, 0)]


def keep_r0(to):
    return [(isa.CONSTANT, 2, 0, 0, to), (0x7B, 2, 0, 0, 0)]


class Body:
    """What one run of a program does. ``at`` says where the data of each account starts in its input."""

    def __init__(self, case, pid, metas):
        self.case, self.pid, self.metas, self.rows, self.calls = case, pid, metas, [], 0
        self.at, place = {}, sbpf.INPUT + 8
        for meta in metas:
            if meta.address in self.at:
                place += 8
                continue
            size = case.size(meta.address)
            self.at[meta.address] = place + 88
            place += 88 + size + SPARE + -size % 8 + 8

    def add(self, *parts):
        for rows in parts:
            self.rows += rows
        return self

    def call(self, program, metas, data=b"", kind="c", infos=None, seeds=(), sizes=(), change=None, form=None):
        """Builds a call in read-only data, copies it to the heap and makes it. ``change`` alters the parts of the call."""
        base = HEAP + 8 * 1024 * (self.calls % 4)
        self.calls += 1
        parts, blob, places = {}, bytearray(), {}

        def place(what, value):
            blob.extend(bytes(-len(blob) % 8))
            places[what] = base + len(blob)
            blob.extend(value)
            return places[what]
        infos = [m.address for m in metas] if infos is None else infos
        names = {k: self.at[k] - 80 if k in self.at else place(("key", k), address_bytes(k)) for k in dict.fromkeys((*(m.address for m in metas), *infos))}
        lengths = {k: dict(sizes).get(k, self.case.size(k)) for k in infos}
        rows = []
        for n, k in enumerate(infos):
            at = self.at.get(k, base)
            if kind == "c":
                rows.append([names[k], at - 16, lengths[k], at, at - 48, 0])
            else:
                rows.append([names[k], place(("lamports", n), struct.pack("<4Q", 1, 1, 0, at - 16)), place(("data", n), struct.pack("<5Q", 1, 1, 0, at, lengths[k])), at - 48])
        parts = {"program": address_bytes(program), "data": data, "infos": rows, "seeds": [list(s) for s in seeds], "count": len(infos),
                 "metas": [[m.address, m.signer, m.writable] for m in metas], "at": None}
        if change:
            change(parts, places, blob, base)
        listed = place("infos", b"".join(struct.pack("<6Q8x" if kind == "c" else "<4Q16x", *row) for row in parts["infos"]))
        if kind == "c":
            rows = b"".join(struct.pack("<QBB6x", names[k], w, s) for k, s, w in parts["metas"])
        else:
            rows = b"".join(struct.pack("<32sBB", address_bytes(k), s, w) for k, s, w in parts["metas"])
        listing, data_at = place("metas", rows), place("bytes", parts["data"])
        if kind == "c":
            head = struct.pack("<5Q", place("program", parts["program"]), listing, len(parts["metas"]), data_at, len(parts["data"]))
        else:
            head = struct.pack("<6Q32s", listing, 0, len(parts["metas"]), data_at, 0, len(parts["data"]), parts["program"])
        entry, lists = place("head", head), []
        for seeds in parts["seeds"]:
            pairs = b"".join(struct.pack("<QQ", place("seed", s), len(s)) for s in seeds)
            lists.append(struct.pack("<QQ", place("pairs", pairs), len(seeds)))
        signers = place("signers", b"".join(lists))
        start = self.case.store(self.pid, blob)
        if len(blob) > 8 * 1024 and form != "large":
            raise AssertionError("a call that does not fit")
        self.places = places
        self.add(call("sol_memcpy_", base, start, len(blob)), call(f"sol_invoke_signed_{kind}", entry, parts["at"] or listed, parts["count"], signers, len(lists)))
        return self

    def run(self, program, metas, build, **options):
        """Calls another program of the case, which does what ``build`` adds to its body."""
        return self.call(program, self.case.body(program, metas, build), **options)


class Case:
    """One transaction of made-up programs. ``accounts`` maps a short name to (owner, lamports, data)."""

    def __init__(self, title, accounts=None, budget=1):
        self.title = title
        self.a, self.b, self.c, self.last = (name(f"cv16 invoke {title} program {n}") for n in "abcd")
        self.payer = name(f"cv16 invoke {title} payer")
        rng = random.Random(f"crust cv16 invoke {title}")
        self.derived, self.bump = (lambda found: (address(found[0]), bytes([found[1]])))(find_program_address([b"crust"], address_bytes(self.a)))
        kinds = accounts or {"x": (self.a, SOL, rng.randbytes(40)), "y": (self.b, SOL, rng.randbytes(24)), "z": (self.a, SOL, bytes(16)), "r": (self.b, SOL, rng.randbytes(16))}
        self.keys = {k: name(f"cv16 invoke {title} {k}") for k in kinds}
        self.held = {self.payer: Account(1000 * SOL)} | {self.keys[k]: Account(have, data, who) for k, (who, have, data) in kinds.items()}
        self.lengths = {k: len(a.data) for k, a in self.held.items()}
        self.bodies, self.stored, self.steps = {}, {}, []
        self.idle = budget - 1          # instructions that do nothing, for their units

    def __getattr__(self, what):
        if what in self.__dict__.get("keys", ()):
            return self.keys[what]
        raise AttributeError(what)

    def size(self, key):
        return self.lengths.get(key, 0) if key not in (self.a, self.b, self.c, SYSTEM_PROGRAM) else 21 if key == SYSTEM_PROGRAM else 36

    def store(self, pid, blob):
        """Read-only data of a program. Returns its address."""
        held = self.stored.setdefault(pid, bytearray())
        start = len(held)
        held += blob + bytes(-len(blob) % 8)
        return start

    def metas(self, *wanted):
        """``x`` is read-only, ``x+`` writable, ``x!`` a signer and ``x+!`` both."""
        found = []
        for what in wanted:
            short = what.rstrip("+!")
            key = SYSTEM_PROGRAM if short == "system" else getattr(self, short)
            found.append(AccountMeta(key, "!" in what, "+" in what))
        return tuple(found)

    def body(self, pid, metas, build, code=0):
        """Adds a body to a program. Returns its accounts, with the last one repeated so that the program knows which body to run."""
        bodies = self.bodies.setdefault(pid, [])
        n = len(bodies)
        bodies.append(None)
        metas = (*metas, *[metas[-1]] * (BODY + n - len(metas)))
        body = Body(self, pid, metas)
        build(body)
        bodies[n] = body.rows + (FINISH if not code else [(0xB7, 0, 0, 0, code), (isa.EXIT, 0, 0, 0, 0)])
        return metas

    def step(self, metas, build, code=0, pid=None):
        pid = pid or self.a
        self.steps.append(Instruction(pid, self.body(pid, metas, build, code), b""))
        return self

    def system(self, data, metas):
        self.steps.append(Instruction(SYSTEM_PROGRAM, metas, data))

    def finish(self):
        files = {}
        for pid in {self.a, self.b, self.c, *self.bodies, *(self.last,) * bool(self.idle)}:
            bodies = self.bodies.get(pid) or [FINISH]
            starts, at = [], 1 + len(bodies)
            for n, rows in enumerate(bodies):
                starts.append((0x15, 2, 0, at, BODY + n))
                at += len(rows)
            files[pid] = file([[(0x79, 2, 1, 0, 0), *starts, *(row for rows in bodies for row in rows)]], bytes(self.stored.get(pid, b"")) or bytes(8))
        idle = self.idle * [Instruction(self.last, (), b"")]
        return self.held, files, Transaction(self.payer, (*self.steps, *idle))


def pay_data(amount):
    return struct.pack("<IQ", 2, amount)


def create_data(amount, space, who):
    return struct.pack("<IQQ", 0, amount, space) + address_bytes(who)


def seed_table(case, pid, base, seeds):
    """Copies seeds for a syscall to the heap: the rows, and where the list starts."""
    blob, pairs = bytearray(), []
    for s in seeds:
        pairs.append((base + len(blob), len(s)))
        blob += s
    blob += bytes(-len(blob) % 8)
    at = base + len(blob)
    blob += b"".join(struct.pack("<QQ", *p) for p in pairs)
    return call("sol_memcpy_", base, case.store(pid, blob), len(blob)), at


def everywhere(kind):
    """(case, error) for each kind of call. The error is what Agave must say, written by hand."""
    nothing = lambda p: None
    named = lambda title, **options: Case(f"{title}/{kind}", **options)
    fails = lambda error, at=0: f"InstructionError({at}, {error})"
    opts = {"kind": kind}

    case = named("a call that does nothing")
    yield case.step(case.metas("b"), lambda p: p.run(case.b, case.metas("b"), nothing, **opts)), None
    case = named("the height in each program")
    height = lambda to: lambda p: p.add(call("sol_get_stack_height"), keep_r0(p.at[to]))
    yield case.step(case.metas("x+", "y+", "b"), lambda p: height(case.x)(p) or p.run(case.b, case.metas("y+"), height(case.y), **opts).add(call("sol_get_stack_height"), keep_r0(p.at[case.x] + 8))), None
    case = named("the callee sees what the caller wrote, and the caller what the callee wrote")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.add(put(p.at[case.x], 77)).run(
        case.b, case.metas("x", "y+"), lambda q: q.add(copy(q.at[case.y], q.at[case.x])), **opts).add(copy(p.at[case.x] + 8, p.at[case.y]))), None
    case = named("lamports moved by the callee")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.run(case.b, case.metas("x+", "y+"), lambda q: q.add(lamports(q.at[case.y], -5), lamports(q.at[case.x], 5)), **opts).add(
        copy(p.at[case.x], p.at[case.x] - 16), copy(p.at[case.x] + 8, p.at[case.y] - 16))), None
    case = named("lamports moved before the call")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.add(lamports(p.at[case.x], -5), lamports(p.at[case.y], 5)).run(
        case.b, case.metas("x", "y+"), lambda q: q.add(copy(q.at[case.y], q.at[case.x] - 16)), **opts)), None
    case = named("lamports moved before the call, and only one account in it")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.add(lamports(p.at[case.x], -5), lamports(p.at[case.y], 5)).run(case.b, case.metas("y+"), nothing, **opts)), fails("UnbalancedInstruction")
    case = named("lamports half moved in accounts that are not in the call")
    yield case.step(case.metas("x+", "z+", "y+", "b"), lambda p: p.add(lamports(p.at[case.x], -5)).run(case.b, case.metas("y+"), nothing, **opts).add(lamports(p.at[case.z], 5))), None
    case = named("the callee loses lamports")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.run(case.b, case.metas("y+"), lambda q: q.add(lamports(q.at[case.y], -5)), **opts)), fails("UnbalancedInstruction")
    case = named("the caller takes lamports before the call")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.add(lamports(p.at[case.y], -5)).run(case.b, case.metas("y+"), nothing, **opts)), fails("ExternalAccountLamportSpend")
    case = named("the caller changes a read-only account before the call")
    yield case.step(case.metas("x+", "r", "b"), lambda p: p.add(lamports(p.at[case.r], 5)).run(case.b, case.metas("r"), nothing, **opts)), fails("ReadonlyLamportChange")

    # Length
    size = 24
    for title, new, error in (("longer", 64, None), ("shorter", 8, None), ("empty", 0, None), ("as long as it can be", size + SPARE, None), ("too long", size + SPARE + 1, fails("InvalidRealloc"))):
        case = named(f"the callee makes its account {title}")
        yield case.step(case.metas("x+", "y+", "b"), lambda p: p.run(case.b, case.metas("y+"), lambda q: q.add(length(q.at[case.y], new)), **opts).add(
            copy(p.at[case.x], p.at[case.y] - 8), copy(p.at[case.x] + 8, p.places["infos"] + 16 if kind == "c" else p.places["data", 0] + 32))), error
    case = named("the callee makes an account longer, and the caller reads the new part")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.run(case.b, case.metas("y+"), lambda q: q.add(put(q.at[case.y] + 32, 9), length(q.at[case.y], 40)), **opts).add(copy(p.at[case.x], p.at[case.y] + 32))), None
    case = named("the callee makes an account shorter, and the caller reads the old part")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.run(case.b, case.metas("y+"), lambda q: q.add(length(q.at[case.y], 8)), **opts).add(copy(p.at[case.x], p.at[case.y] + 8))), fails("AccountDataTooSmall")
    case = named("a callee makes its own account longer twice")
    grow = lambda new: lambda q: q.add(length(q.at[case.y], new))

    def twice(p, second):
        p.run(case.b, case.metas("y+"), grow(24 + SPARE), **opts)
        case.lengths[case.y] = 24 + SPARE
        p.run(case.b, case.metas("y+"), grow(second), **opts)
        case.lengths[case.y] = 24
    yield case.step(case.metas("x+", "y+", "b"), lambda p: twice(p, 24 + 2 * SPARE)), fails("InvalidRealloc")
    for title, header, info, error in (("in both places", 48, 48, None), ("only in the input", 48, 40, None), ("only in its list", 40, 48, None), ("shorter in both places", 8, 8, None),
                                       ("too long in its list", 40, 41 + SPARE, fails("InvalidRealloc"))):
        case = named(f"the caller changes a length before the call, {title}")

        def build(p):
            p.add(length(p.at[case.x], header))
            case.lengths[case.x] = info if info < 1000 else 40
            metas = case.body(case.b, case.metas("x", "y+"), lambda q: q.add(copy(q.at[case.y], q.at[case.x] - 8)))
            case.lengths[case.x] = 40
            p.call(case.b, metas, sizes={case.x: info}, **opts).add(copy(p.at[case.x], p.at[case.x] - 8))
        yield case.step(case.metas("x+", "y+", "b"), build), error
    case = named("the caller changes the length of an account that it may not change")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.call(case.b, case.body(case.b, case.metas("y+"), nothing), sizes={case.y: 25}, **opts)), fails("ExternalAccountDataModified")
    case = named("the caller changes the length of a read-only account")
    yield case.step(case.metas("x", "b"), lambda p: p.call(case.b, case.body(case.b, case.metas("x"), nothing), sizes={case.x: 25}, **opts)), fails("ReadonlyDataModified")

    # Owner
    case = named("an account given to the callee")
    yield case.step(case.metas("z+", "y+", "b"), lambda p: p.add(owner(p.at[case.z], case.b)).run(case.b, case.metas("z+", "y+"), lambda q: q.add(
        put(q.at[case.z], 9), lamports(q.at[case.z], -5), lamports(q.at[case.y], 5)), **opts)), None
    case = named("the caller writes to an account that it gave away")
    yield case.step(case.metas("z+", "y+", "b"), lambda p: p.add(owner(p.at[case.z], case.b)).run(case.b, case.metas("z", "y+"), nothing, **opts).add(put(p.at[case.z], 9))), fails("ExternalAccountDataModified")
    case = named("the caller writes to an account that it gave away without the call")
    yield case.step(case.metas("z+", "y+", "b"), lambda p: p.add(owner(p.at[case.z], case.b)).run(case.b, case.metas("y+"), nothing, **opts).add(put(p.at[case.z], 9))), fails("ModifiedProgramId")
    case = named("an account with data given to the callee")
    yield case.step(case.metas("x+", "b"), lambda p: p.add(owner(p.at[case.x], case.b)).run(case.b, case.metas("x+"), nothing, **opts)), fails("ModifiedProgramId")
    case = named("the callee gives an account to the caller", accounts={"x": (OTHER, SOL, bytes(8)), "y": (name(f"cv16 invoke the callee gives an account to the caller/{kind} program b"), SOL, bytes(16))})
    yield case.step(case.metas("y+", "b"), lambda p: p.run(case.b, case.metas("y+"), lambda q: q.add(owner(q.at[case.y], case.a)), **opts).add(put(p.at[case.y], 9), put(p.at[case.y] + 16, 9), length(p.at[case.y], 24))), None

    # Rights
    case = named("a signer that did not sign")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.call(case.b, case.metas("y+!"), **opts)), fails("PrivilegeEscalation")
    case = named("a read-only account made writable")
    yield case.step(case.metas("r", "b"), lambda p: p.call(case.b, case.metas("r+"), **opts)), fails("PrivilegeEscalation")
    case = named("a writable account made read-only")
    yield case.step(case.metas("y+", "b"), lambda p: p.run(case.b, case.metas("y"), lambda q: q.add(put(q.at[case.y], 9)), **opts)), fails("ReadonlyDataModified")
    case = named("an account twice, read-only first")
    yield case.step(case.metas("y+", "b"), lambda p: p.run(case.b, case.metas("y", "y+"), lambda q: q.add(put(q.at[case.y], 9)), **opts)), None
    case = named("a signer passed on")
    yield case.step(case.metas("payer+!", "y+", "b"), lambda p: p.run(case.b, case.metas("payer!", "y+"), lambda q: q.add(copy(q.at[case.y], q.at[case.payer] - 88)), **opts)), None
    for title, metas, listed, error in (("a program that the caller does not have", ("y+",), ("y+",), "MissingAccount"), ("an account that the caller does not have", ("y+", "b"), ("y+", "x"), "MissingAccount")):
        case = named(title)
        case.step(case.metas("x+", "b"), nothing)
        yield case.step(case.metas(*metas), lambda p: p.call(case.b, case.metas(*listed), **opts)), fails(error, 1)
    case = named("an account that the transaction does not name")
    yield case.step(case.metas("y+", "b"), lambda p: p.call(case.b, case.metas("y+", "x"), **opts)), fails("MissingAccount")
    case = named("a program that the transaction does not name")
    yield case.step(case.metas("y+"), lambda p: p.call(OTHER, case.metas("y+"), **opts)), fails("MissingAccount")
    case = named("a program that the transaction does not name, and a signer that did not sign")
    yield case.step(case.metas("y+"), lambda p: p.call(OTHER, case.metas("y+!"), **opts)), fails("MissingAccount")
    for title, at, error in (("an empty list", HEAP, None), ("an empty list where the input starts", sbpf.INPUT, fails(FAILED))):
        case = named(title)
        yield case.step(case.metas("y+", "c"), lambda p: p.call(case.c, (), change=lambda c, *_: c.__setitem__("at", at), **opts)), error
    case = named("an account that is not in the list")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: p.call(case.b, case.metas("y+", "x"), infos=[case.y], **opts)), fails("MissingAccount")
    case = named("a wallet called like a program")
    yield case.step(case.metas("payer+!", "y+"), lambda p: p.call(case.payer, case.metas("y+"), **opts)), fails("UnsupportedProgramId")
    case = named("an account of the caller called like a program")
    yield case.step(case.metas("x+", "y+"), lambda p: p.call(case.x, case.metas("y+"), **opts)), fails("UnsupportedProgramId")
    case = named("the native loader")
    yield case.step(case.metas("x+"), lambda p: p.call("NativeLoader1111111111111111111111111111111", case.metas("x+"), **opts)), fails(FAILED)
    case = named("a program passed on, and a program that reads it")
    yield case.step(case.metas("y+", "b", "system", "c"), lambda p: p.run(case.b, case.metas("y+", "c", "system"), lambda q: q.add(
        *(copy(q.at[case.y] + 8 * n, at) for n, at in enumerate((q.at[case.c], q.at[SYSTEM_PROGRAM], q.at[SYSTEM_PROGRAM] - 16)))), **opts)), None

    # The callee fails
    def failing(p, build, code=0):
        return p.call(case.b, case.body(case.b, case.metas("y+"), build, code), **opts)
    case = named("the callee returns an error")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: failing(p.add(put(p.at[case.x], 9)), lambda q: q.add(put(q.at[case.y], 9)), 7)), fails("Custom(7)")
    case = named("the callee divides by zero")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: failing(p, lambda q: q.add([(0xB7, 2, 0, 0, 0), (0x3F, 2, 2, 0, 0)]))), fails(FAILED)
    case = named("a syscall of the callee fails")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: failing(p, lambda q: q.add(call("sol_memcpy_", HEAP, HEAP + 1, 8)))), fails(FAILED)
    case = named("the callee uses all units")
    yield case.step(case.metas("x+", "y+", "b"), lambda p: failing(p, lambda q: q.add(call("sol_log_", HEAP, 250_000)))), fails("ComputationalBudgetExceeded")

    # Depth
    for title, deep, error in (("nine programs deep", 9, None), ("ten programs deep", 10, fails("CallDepth"))):
        case = named(title)

        def nest(level):
            def build(p):
                p.add(add(p.at[case.x], level))
                if level < deep:
                    p.run(case.a, case.metas("x+", "a"), nest(level + 1), **opts)
                p.add(add(p.at[case.x] + 8, level))
            return build
        yield case.step(case.metas("x+", "a"), nest(1)), error
    case = named("a program called again by its callee")
    yield case.step(case.metas("x+", "a", "b"), lambda p: p.run(case.b, case.metas("x+", "a"), lambda q: q.run(case.a, case.metas("x+"), nothing, **opts), **opts)), fails("ReentrancyNotAllowed")
    case = named("a program called again after it ended")
    yield case.step(case.metas("x+", "a", "b", "c"), lambda p: p.run(case.b, case.metas("x+", "c"), lambda q: q.run(case.c, case.metas("x"), nothing, **opts), **opts).run(
        case.b, case.metas("x+"), nothing, **opts).run(case.a, case.metas("x+"), lambda q: q.add(put(q.at[case.x], 9)), **opts)), None
    for title, count, error in (("64 instructions", 63, None), ("65 instructions", 64, fails("MaxInstructionTraceLengthExceeded"))):
        case = named(title)
        def repeat(p):
            metas = case.body(case.b, case.metas("y+"), lambda q: q.add(add(q.at[case.y], 1)))
            for _ in range(count):
                p.call(case.b, metas, **opts)
        yield case.step(case.metas("y+", "b"), repeat), error

    # System
    case = named("a transfer")
    yield case.step(case.metas("payer+!", "y+", "system"), lambda p: p.call(SYSTEM_PROGRAM, case.metas("payer+!", "y+"), pay_data(7), **opts).add(copy(p.at[case.payer] - 16, p.at[case.payer] - 16))), None
    case = named("a transfer that the wallet cannot pay")
    yield case.step(case.metas("payer+!", "y+", "system"), lambda p: p.call(SYSTEM_PROGRAM, case.metas("payer+!", "y+"), pay_data(2000 * SOL), **opts)), fails("Custom(1)")
    case = named("a transfer without the signature")
    yield case.step(case.metas("payer+!", "y+", "system"), lambda p: p.call(SYSTEM_PROGRAM, case.metas("payer+", "y+"), pay_data(7), **opts)), fails("MissingRequiredSignature")
    for title, space, seeds, error in (
            ("an account at a derived address", 24, "own", None), ("the longest account that a call can create", SPARE, "own", None), ("an account too long for a call", SPARE + 1, "own", fails("InvalidRealloc")),
            ("a derived address without its seeds", 24, "none", fails("PrivilegeEscalation")), ("a derived address with other seeds", 24, "other", fails("PrivilegeEscalation"))):
        case = named(title)

        def build(p):
            given = {"own": [(b"crust", case.bump)], "none": [], "other": [other_seeds(case.a)]}[seeds]
            p.call(SYSTEM_PROGRAM, case.metas("payer+!", "derived+!"), create_data(SOL, space, case.a), seeds=given, **opts)
            if not error:
                p.add(put(p.at[case.derived] + 8, 77), copy(p.at[case.derived], p.at[case.derived] - 8))
        yield case.step(case.metas("payer+!", "derived+", "system"), build), error
    case = named("an address derived by another program")
    yield case.step(case.metas("payer+!", "derived+", "b", "system"), lambda p: p.run(case.b, case.metas("payer+!", "derived+", "system"), lambda q: q.call(
        SYSTEM_PROGRAM, case.metas("payer+!", "derived+!"), create_data(SOL, 8, case.b), seeds=[(b"crust", case.bump)], **opts), **opts)), fails(FAILED if invoke.derive((b"crust", case.bump), address_bytes(case.b)) is None else "PrivilegeEscalation")
    case = named("a derived signer passed to the next program")
    yield case.step(case.metas("payer+!", "derived+", "b", "system"), lambda p: p.run(case.b, case.metas("payer+!", "derived+!", "system"), lambda q: q.call(
        SYSTEM_PROGRAM, case.metas("payer+!", "derived+!"), create_data(SOL, 8, case.b), **opts), seeds=[(b"crust", case.bump)], **opts)), None

    # Seeds of signers
    for title, seeds, error in (
            ("16 signers", lambda case: [(b"crust", case.bump)] * 16, None), ("17 signers", lambda case: [(b"crust", case.bump)] * 17, FAILED), ("17 seeds", lambda case: [[b"s"] * 17], "MaxSeedLengthExceeded"),
            ("a seed of 33 bytes", lambda case: [(bytes(33),)], FAILED), ("seeds without an address", lambda case: [no_address(case.a)], FAILED)):
        case = named(title)
        yield case.step(case.metas("y+", "b"), lambda p: p.call(case.b, case.body(case.b, case.metas("y+"), nothing), seeds=seeds(case), **opts)), error and fails(error)

    # Wrong and extreme values
    changes = {
        "a wrong key in the list": (lambda c, q, blob, base: c["infos"][0].__setitem__(0, base + 4096) or blob_key(c, q, blob, base), FAILED),
        "a wrong owner in the list": (lambda c, q, blob, base: c["infos"][0].__setitem__(4 if kind == "c" else 3, base), FAILED),
        "wrong lamports in the list": (lambda c, q, blob, base: c["infos"][0].__setitem__(1, base if kind == "c" else base + 8), FAILED),
        "wrong data in the list": (lambda c, q, blob, base: c["infos"][0].__setitem__(3 if kind == "c" else 2, base if kind == "c" else base + 8), FAILED),
        "a list in the input": (lambda c, q, blob, base: c.__setitem__("at", sbpf.INPUT), FAILED),
        "a list that ends where the input starts": (lambda c, q, blob, base: c.__setitem__("at", sbpf.INPUT - (56 if kind == "c" else 48) * c["count"]), FAILED),
        "a list at an odd address": (lambda c, q, blob, base: c.__setitem__("at", base + 4), FAILED),
        "a signer flag of 2": (lambda c, q, blob, base: c["metas"][0].__setitem__(1, 2), "InvalidArgument"),
        "a writable flag of 2": (lambda c, q, blob, base: c["metas"][0].__setitem__(2, 2), "InvalidArgument"),
        "10,241 bytes of data": (lambda c, q, blob, base: c.__setitem__("data", bytes(10_241)), FAILED),
        "10,240 bytes of data": (lambda c, q, blob, base: c.__setitem__("data", bytes(10_240)), None),
        "255 accounts": (lambda c, q, blob, base: c["metas"].extend([c["metas"][-1]] * (255 - len(c["metas"]))), None),
        "256 accounts": (lambda c, q, blob, base: c["metas"].extend([c["metas"][-1]] * (256 - len(c["metas"]))), FAILED),
    }
    for title, (change, error) in changes.items():
        case = named(title)
        large = "bytes of data" in title or "accounts" in title
        yield case.step(case.metas("x+", "c"), lambda p: p.call(case.c, case.metas("x+"), change=change, form="large" if large else None, **opts)), error and fails(error)
    for count, error in ((255, None), (256, FAILED)):
        case = named(f"a list of {count}")
        yield case.step(case.metas("x+", "c"), lambda p: p.call(case.c, case.metas("x+"), infos=[case.x] * count, form="large", **opts)), error and fails(error)
    for size in (249, 250, 2_499, 2_500):
        case = named(f"units for an account of {size} bytes", accounts={"x": (OTHER, SOL, bytes(size)), "y": (OTHER, SOL, b"")})
        yield case.step(case.metas("x+", "c"), lambda p: p.call(case.c, case.metas("x+"), bytes(size), **opts)), None
    # A program without a body of its own uses four units, and the caller still needs two after the call.
    for left, error in ((945, "ComputationalBudgetExceeded"), (946 + 34 * 24 // 250, "ComputationalBudgetExceeded"), (946 + 34 * 24 // 250 + 80 * 24 // 250 + 2, FAILED), (2_000, None)):
        case = named(f"{left} units left for a call")

        def build(p):
            metas = case.body(case.b, case.metas("y+"), nothing)
            p.add(call("sol_remaining_compute_units"), [(0xBF, 2, 0, 0, 0), (0x07, 2, 0, 0, -(left + 27)), (isa.CONSTANT, 1, 0, 0, sbpf.STACK)], call("sol_log_"))
            p.call(case.b, metas, **opts)
        yield case.step(case.metas("y+", "b"), build), error and fails(error)

    # What programs make longer counts together, also in a call. 80 bytes are left after two new accounts.
    for title, mine, theirs, error in (("80 bytes in two programs", 40, 40, None), ("81 bytes in two programs", 40, 41, "MaxAccountsDataAllocationsExceeded")):
        case = named(f"20 MiB: {title}")
        case.big = [name(f"cv16 invoke {case.title} big {n}") for n in range(2)]
        for key, space in zip(case.big, (sbpf.LONGEST, sbpf.LONGEST - 80)):
            case.system(create_data(100 * SOL, space, OTHER), (AccountMeta(case.payer, True, True), AccountMeta(key, True, True)))

        def build(p):
            p.add(length(p.at[case.x], 40 + mine))
            case.lengths[case.x] = 40 + mine
            metas = case.body(case.b, case.metas("x", "y+"), lambda q: q.add(length(q.at[case.y], 24 + theirs)))
            case.lengths[case.x] = 40
            p.call(case.b, metas, sizes={case.x: 40 + mine}, **opts)
        yield case.step(case.metas("x+", "y+", "b"), build), error and fails(error, 2)


def blob_key(parts, places, blob, base):
    """Puts the right key at another place, so that only the pointer is wrong."""
    blob.extend(bytes(-len(blob) % 8))
    parts["infos"][0][0] = base + len(blob)
    blob.extend(address_bytes(parts["metas"][0][0]))


def other_seeds(pid):
    found = find_program_address([b"other"], address_bytes(pid))
    return b"other", bytes([found[1]])


def no_address(pid):
    return next((b"none", bytes([n])) for n in range(256) if invoke.derive((b"none", bytes([n])), address_bytes(pid)) is None)


def addresses():
    """(case, error) for the two syscalls that derive an address."""
    sets = {"no seeds": [], "one seed": [b"crust"], "an empty seed": [b""], "a seed of 32 bytes": [bytes(32)], "a seed of 33 bytes": [bytes(33)], "15 seeds": [b"s"] * 15, "16 seeds": [b"s"] * 16, "17 seeds": [b"s"] * 17}
    sets |= {f"seed {n}": [bytes([n]), b"many"] for n in range(12)}
    for title, seeds in sets.items():
        bad = len(seeds) > 16 or any(len(s) > 32 for s in seeds)
        for what in ("create", "find"):
            case = Case(f"addresses: {what} with {title}", budget=3)

            def build(p):
                rows, at = seed_table(case, case.a, HEAP, seeds)
                program = case.store(case.a, address_bytes(case.b))
                x = p.at[case.x]
                p.add(rows, call("sol_create_program_address", at, len(seeds), program, x) if what == "create" else call("sol_try_find_program_address", at, len(seeds), program, x, x + 32), keep_r0(p.at[case.z]))
            yield case.step(case.metas("x+", "z+"), build), "InstructionError(0, ProgramFailedToComplete)" if bad else None
    for title, to, last, error in (("next to each other", 0, 32, None), ("overlapping at the end", 0, 31, FAILED), ("the bump first", 1, 0, None), ("the bump at the start", 0, 0, FAILED)):
        case = Case(f"addresses: {title}")

        def build(p):
            rows, at = seed_table(case, case.a, HEAP, [b"crust"])
            p.add(rows, call("sol_try_find_program_address", at, 1, case.store(case.a, address_bytes(case.b)), p.at[case.x] + to, p.at[case.x] + last))
        yield case.step(case.metas("x+"), build), error and f"InstructionError(0, {error})"


def random_case(n):
    """Programs that call each other up to four deep, change accounts, and pass on fewer or more rights than they have."""
    rng, careful = random.Random(f"crust cv16 invoke case {n}"), n % 3 > 0
    ids = [name(f"cv16 invoke random {n} program {k}") for k in "abc"]
    case = Case(f"random {n}", accounts={k: (who, rng.choice((SOL, SOL, 5 * SOL)), bytes(size) if zero else rng.randbytes(size)) for k, who, size, zero in (
        ("x", ids[0], 40, False), ("y", ids[1], 24, False), ("w", ids[2], 13, False), ("z", ids[0], 16, True), ("e", ids[1], 0, True), ("r", ids[2], 48, True))})
    owners = {case.keys[k]: case.held[case.keys[k]].owner for k in case.keys}
    writable = {case.keys[k] for k in case.keys if k != "r"} | {case.payer}
    programs, calls = (case.a, case.b, case.c), [0]

    def work(p, pid, can_write, sizes):
        for _ in range(rng.randrange(3)):
            mine = [k for k in owners if owners[k] == pid and k in p.at and k in can_write]
            others = [k for k in p.at if k in can_write]
            if not mine or not others:
                return
            target = rng.choice(mine) if careful or rng.randrange(10) else rng.choice([k for k in p.at if k in owners])
            size, what = case.lengths[target], rng.randrange(6)
            if what < 2 and size >= 8:
                p.add(put(p.at[target] + rng.randrange(size - 7), rng.getrandbits(64)))
            elif what == 2:
                amount = rng.randrange(1, 1000)
                p.add(lamports(p.at[target], -amount), lamports(p.at[rng.choice(others)], amount + (not careful and rng.randrange(8) == 0)))
            elif what == 3:
                new = rng.choice((size + 8, size + rng.randrange(300), rng.randrange(size + 1)))
                p.add(length(p.at[target], new))
                case.lengths[target] = new
                sizes[target] = new
            elif what == 4 and size >= 8:
                source = rng.choice([k for k in p.at if case.size(k) >= 8])
                p.add(copy(p.at[target], p.at[source] + rng.choice((-16, -8, 0))))
            elif what == 5 and case.lengths[target] < 200 and rng.randrange(3) == 0:
                new = rng.choice(programs)
                p.add(call("sol_memset_", p.at[target], 0, size), owner(p.at[target], new))
                owners[target] = new

    def build(pid, can_write, can_sign, open_programs):
        def body(p):
            sizes = {}
            work(p, pid, can_write, sizes)
            for _ in range(rng.randrange(1, 3) if len(open_programs) == 1 else rng.randrange(3) if len(open_programs) < 5 else 0):
                if calls[0] >= 9:
                    break
                calls[0] += 1
                kind = rng.choice(KINDS)
                if rng.randrange(5) == 0 and case.payer in can_sign & can_write and SYSTEM_PROGRAM in p.at:
                    to = rng.choice([k for k in p.at if k in can_write])
                    p.call(SYSTEM_PROGRAM, (AccountMeta(case.payer, True, True), AccountMeta(to, False, True)), pay_data(rng.randrange(5000)), kind=kind)
                    continue
                allowed = [k for k in programs if k in p.at and (k == pid or k not in open_programs or (not careful and rng.randrange(4) == 0))]
                if not allowed:
                    return
                target = rng.choice(allowed)
                picked = [k for k in p.at if rng.randrange(5) or k in sizes or k in programs]          # a length that changed must be in the call to be seen
                rng.shuffle(picked)
                metas = []
                for k in picked:
                    write, sign = k in can_write and rng.randrange(5) > 0, k in can_sign and rng.randrange(3) > 0
                    if not careful and k not in programs and rng.randrange(40) == 0:
                        write, sign = rng.choice(((True, sign), (write, True)))
                    metas.append(AccountMeta(k, sign, write))
                if not metas:
                    return
                inner = {m.address for m in metas if m.writable}, {m.address for m in metas if m.signer}
                before = dict(case.lengths)
                code = 5 if not careful and rng.randrange(15) == 0 else 0
                padded = case.body(target, tuple(metas), build(target, *inner, [*open_programs, target]), code)
                given = {k: before[k] for k in picked if k in before and (careful or rng.randrange(12))}
                p.call(target, padded, rng.randbytes(rng.choice((0, 1, 8, 300))), kind=kind, infos=[*picked, *([picked[0]] if rng.randrange(6) == 0 else [])], sizes=given)
                sizes.clear()
                work(p, pid, can_write, sizes)
        return body
    first = tuple(AccountMeta(k, k == case.payer, k in writable) for k in (case.payer, *owners, *programs, SYSTEM_PROGRAM))
    for _ in range(rng.choice((1, 1, 2))):
        pid = rng.choice(programs)
        case.step(first, build(pid, set(writable), {case.payer}, [pid]), pid=pid)
    case.idle = 1
    return case


def fixtures():
    """The first accounts, the programs, the blocks, what the named cases must give, and how many cases this bank refuses."""
    genesis, elfs, rows, expected, refused = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}, {}, [], {}, 0
    named = [*(row for kind in KINDS for row in everywhere(kind)), *addresses()]
    for case, *answer in [*named, *((random_case(n),) for n in range(RANDOM))]:
        held, files, tx = case.finish()
        try:
            Bank(held, m4.CONFIG, files).execute(tx)
        except Unsupported:
            if answer:
                raise
            refused += 1
            continue
        genesis |= held
        elfs |= files
        rows.append((case.title, tx))
        if answer:
            expected[case.title] = (answer[0], None)
    blocks = [[]]
    for at in range(0, len(rows), PER_BLOCK):
        blocks.append([(*row, ledger.blockhash(len(blocks) - 1)) for row in rows[at:at + PER_BLOCK]])
    return genesis, elfs, blocks, expected, refused


def replay(runner):
    *made, refused = fixtures()
    count, mine = faults.agree(runner, *made)
    return {"schema": "crust/cv16-invoke-reference/v1", "reference": "Agave 4.5.2", "reference_executable_sha256": sha256(Path(runner).read_bytes()).hexdigest(),
            "random_transactions": RANDOM - refused, "unsupported_here": refused, "account_comparisons": count, "differences": 0, **mine,
            "signatures_checked": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    print(json.dumps(replay(parser.parse_args().agave), indent=2))
