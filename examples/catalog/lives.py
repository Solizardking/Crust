"""Whole lives of example programs in a Solana test VM, each beside a book that was written separately.

    python3 lives.py            print the receipt
    python3 lives.py check      make it again and compare it with lives.json

Every life makes 40 random calls, also wrong ones: zero, far too much, the wrong person. After each call the whole
account has to be what the book says, byte by byte, and a refusal has to come for the book's reason.
The books of the smaller programs are in books.py. For those, the SOL of every person is compared too, some calls come
without the signature or before the account is open, and every reason in the source has to be seen.
No network, no wallet, no real key.
"""
import dataclasses
import hashlib
import json
import multiprocessing
from pathlib import Path
import random
import statistics
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "sdk/python"), str(ROOT / "examples/ticket-reservation/reference")]
import books  # noqa: E402
import ticket_ref  # noqa: E402  by Jarvis-184 for #730
from compiler.program_sbpf import compile_program  # noqa: E402
from crust_sdk.app import address_bytes  # noqa: E402
from crust_sdk.programs import build  # noqa: E402
from crust_sdk.vm import LocalVm  # noqa: E402

LIVES, CALLS, U64 = 150, 40, 2**64 - 1


class Budget:
    """agent_budget in plain whole numbers, written from the words on top of its source."""
    opens = "limit"
    type = "Budget"

    def __init__(self, owner, other, limit):
        self.owner, self.agent, self.limit, self.spent = owner, other, limit, 0

    def call(self, name, signer, amount):
        """None if it happened, otherwise why not."""
        if name == "spend":
            if signer != self.agent:
                return "spend: not the agent"
            if amount < 1:
                return "spend: nothing"
            if self.spent + amount > self.limit:
                return "spend: over the limit"
            self.spent += amount
        else:
            if signer != self.owner:
                return "set_limit: not the owner"
            if amount < self.spent:
                return "set_limit: below what is spent"
            self.limit = amount

    def raw(self, key):
        return key(self.owner) + key(self.agent) + struct.pack("<QQ", self.limit, self.spent)

    calls = {"spend": ("agent", "amount"), "set_limit": ("owner", "limit")}
    likely = {"spend": lambda b, r: r.randrange(0, max(2, (b.limit - b.spent) // r.choice((1, 3, 9)) + 2)), "set_limit": lambda b, r: b.spent + r.randrange(-2, 10**r.randrange(1, 12))}


class Tickets:
    opens = "capacity"
    type = "Event"

    def __init__(self, owner, other, capacity):
        self.book = ticket_ref.Event(owner, capacity)

    def call(self, name, signer, amount):
        return ticket_ref.apply_step(self.book, {"op": name, "signer": signer, "count": amount, "new_capacity": amount})

    def raw(self, key):
        return key(self.book.owner) + struct.pack("<QQQ", self.book.capacity, self.book.held, self.book.confirmed)

    calls = {"hold": (None, "count"), "release_hold": (None, "count"), "confirm": (None, "count"), "cancel": (None, "count"), "resize": ("owner", "new_capacity")}
    likely = {"hold": lambda b, r: r.randrange(0, max(2, (b.book.capacity - b.book.held - b.book.confirmed) // r.choice((1, 3, 9)) + 2)),
              "release_hold": lambda b, r: r.randrange(0, b.book.held // r.choice((1, 3)) + 2), "confirm": lambda b, r: r.randrange(0, b.book.held // r.choice((1, 2)) + 2),
              "cancel": lambda b, r: r.randrange(0, b.book.confirmed // r.choice((1, 3)) + 2), "resize": lambda b, r: b.book.held + b.book.confirmed + r.randrange(-2, 10**r.randrange(1, 12))}


PROGRAMS = {"agent_budget": Budget, "ticket_reservation": Tickets}


def program(name, fast):
    made = build(ROOT / f"examples/programs/{name}.crust")
    return dataclasses.replace(made, elf=compile_program(made.source, "both", fast).elf)


def live(made, book_type, seed, units, reasons):
    """One life. Returns how many calls were taken and refused, and every difference."""
    vm, rng = LocalVm(made), random.Random(f"{made.name} {seed}")
    people = {p: vm.wallet(p) for p in ("owner", "other", "stranger")}
    cell, app = vm.address("the account"), vm.app
    vm._put(cell, 10**9, bytes(app.space(book_type.type)), app.program_id)
    first = rng.choice((0, 1, rng.randrange(1000), rng.randrange(10**12), U64))
    opening = {book_type.opens: first, **({"agent": people["other"]} if issubclass(book_type, Budget) else {})}
    account = next(a["name"] for i in made.idl["instructions"] if i["name"] == "open" for a in i["accounts"] if a["name"] != "owner")
    assert vm.send(app.instruction("open", {account: cell, "owner": people["owner"]}, opening)).ok
    book, tag = book_type("owner", "other", first), vm.data(cell)[:8]
    key, taken, refused, wrong = lambda who: address_bytes(people[who]), 0, 0, []
    for step in range(CALLS):
        what = rng.choice(list(book.calls))
        role, argument = book.calls[what]
        usual = "other" if role == "agent" else "owner"
        signer = usual if rng.random() < 0.9 else rng.choice(("owner", "other", "stranger"))
        amount = book.likely[what](book, rng) if rng.random() < 0.85 else rng.choice((0, 1, U64, U64 - 1, rng.randrange(2**64)))
        amount = min(max(amount, 0), U64)
        why = book.call(what, signer, amount)
        got = vm.send(app.instruction(what, {account: cell, **({role: people[signer]} if role else {})}, {argument: amount}))
        units.setdefault(what, []).append(got.units) if got.ok else None
        taken, refused = taken + (why is None), refused + (why is not None)
        if got.ok != (why is None) or vm.data(cell) != tag + book.raw(key):
            wrong.append([seed, step, what, amount, why, got.error])
        elif why:
            reasons.setdefault(why, set()).add(got.code)
    return taken, refused, wrong


def small_life(made, book_type, seed, units, reasons):
    """The same for a book of books.py."""
    vm, rng = LocalVm(made), random.Random(f"{made.name} {seed}")
    app, book, wrong, taken, refused = vm.app, book_type(random.Random(seed)), [], 0, 0
    for person in books.PEOPLE:
        vm.wallet(person)
    key, tags, given = (lambda who: address_bytes(vm.address(who)) if who else bytes(32)), app._tags, {}
    shape = {i["name"]: i for i in made.idl["instructions"]}

    def cell(name, kind):
        if name not in given:
            given[name] = kind
            vm._put(vm.address("cell " + name), 10**9, bytes(app.space(kind)), app.program_id)
        return vm.address("cell " + name)
    for step in range(CALLS):
        what, who, args = book.start(rng) if step == 0 and rng.random() < 0.95 or rng.random() < 0.02 or (not book.at and rng.random() < 0.7) else book.pick(rng)
        signed = rng.random() > 0.02 or not any(a.get("signer") for a in shape[what]["accounts"])
        why = book.call(what, {**who, **args}, signed)
        accounts = {n: cell(who.get(n, "it"), kind) for n, kind in book.cells.items() if any(a["name"] == n for a in shape[what]["accounts"])}
        accounts |= {n: vm.address(p) for n, p in who.items() if n not in book.cells}
        call = app.instruction(what, accounts, {n: v if type(v) is int else vm.address(v) for n, v in args.items()})
        if not signed:
            call = dataclasses.replace(call, accounts=tuple(dataclasses.replace(a, signer=False) for a in call.accounts))
        got = vm.send(call)
        units.setdefault(what, []).append(got.units) if got.ok else None
        taken, refused = taken + (why is None), refused + (why is not None)
        want = {n: tags[kind] + b"".join(struct.pack("<Q", f) if type(f) is int else key(f) for f in book.at[n]) if n in book.at else bytes(app.space(kind)) for n, kind in given.items()}
        if got.ok != (why is None) or any(vm.data(vm.address("cell " + n)) != raw for n, raw in want.items()) or any(vm.lamports(vm.address(p)) != 10**10 - paid for p, paid in book.paid.items()):
            wrong.append([seed, step, what, args, why, got.error])
        elif why:
            reasons.setdefault(why, set()).add(got.code)
    return taken, refused, wrong


def one(job):
    name, fast, lives = job
    made, units, reasons = program(name, fast), {}, {}
    run, book = (live, PROGRAMS[name]) if name in PROGRAMS else (small_life, books.BOOKS[name])
    rows = [run(made, book, seed, units, reasons) for seed in range(lives)]
    codes = [c for found in reasons.values() for c in found]
    return {
        "program": name, "optimized": fast, "elf_bytes": len(made.elf), "elf_sha256": hashlib.sha256(made.elf).hexdigest(),
        "source_sha256": hashlib.sha256(made.source.encode()).hexdigest(),
        "calls": lives * CALLS, "taken": sum(r[0] for r in rows), "refused": sum(r[1] for r in rows),
        "different": [w for r in rows for w in r[2]], "reasons_to_refuse_seen": len(reasons),
        "reasons_in_the_source_not_seen": sorted(e["msg"] for e in made.idl["errors"] if e["code"] not in codes),
        "each_reason_has_its_own_error_code": all(len(c) == 1 for c in reasons.values()) and len(set(codes)) == len(codes),
        "compute_units": {n: {"lowest": min(u), "middle": int(statistics.median(u)), "highest": max(u)} for n, u in sorted(units.items())}}


def receipt(lives=LIVES, names=(*PROGRAMS, *books.BOOKS)):
    with multiprocessing.get_context("spawn").Pool(3) as pool:
        rows = pool.map(one, [(name, fast, lives) for name in names for fast in (False, True)], chunksize=1)
    return {"schema": "crust/program-lives/v2", "lives_each": lives, "calls_in_a_life": CALLS, "programs": rows}


if __name__ == "__main__":
    made = json.dumps(receipt(), indent=1) + "\n"
    if sys.argv[1:] == ["check"]:
        same = made == (HERE / "lives.json").read_text()
        print("the same receipt" if same else "DIFFERENT")
        raise SystemExit(not same)
    sys.stdout.write(made)
