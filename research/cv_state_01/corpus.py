"""The made-up accounts and transactions of the pilot. Everything here is the same on every run.

The keys come from public text, so anyone can work them out. They exist only on a private chain on 127.0.0.1. Never send anything to them.
"""
from dataclasses import dataclass
import hashlib
from pathlib import Path
import random
import struct

from solders.keypair import Keypair

from compiler.sbpf_hello import compile_hello
from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, App, Instruction, address, address_bytes
from crust_sdk.programs import prove
from research.cv14.m1.bank import Account
from research.cv16.invoke_reference import Case, pay_data
from research.cv17.message import BUDGET

SOL, RENT = 10**9, 6960
RESEARCH = Path(__file__).resolve().parents[1]
SOURCES = {"bin": RESEARCH / "cv11" / "bin.crust", "box": RESEARCH / "cv16" / "box.crust"}
HELLO = 'fn hello() -> str { "Hello from Crust" }'
MEMO, CLOCK = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr", "SysvarC1ock11111111111111111111111111111111"
SERIES, BURST = 120, 5


def key(label):
    return Keypair.from_seed(hashlib.sha256(b"crust cv-state-01 public fixture " + label.encode()).digest())


def at(label):
    return str(key(label).pubkey())


def program(label):
    return address(hashlib.sha256(b"crust cv-state-01 program " + label.encode()).digest())


@dataclass(frozen=True)
class Step:
    title: str
    payer: str                              #: label of the key that pays
    instructions: tuple[Instruction, ...]
    signers: tuple[str, ...] = ()           #: labels of the other keys that sign
    form: str = "legacy"                    #: or "v0"
    blockhash: str = "new"                  #: "new", "unknown", or "again": the exact transaction from the step before
    burst: int = 0                          #: steps with the same number are sent together, so that one block can hold several


def meta(who, signer=False, writable=True):
    return AccountMeta(who, signer, writable)


def pay(source, target, lamports, signed=True):
    return Instruction(SYSTEM_PROGRAM, (meta(source, signed), meta(target)), struct.pack("<IQ", 2, lamports))


def create(source, target, lamports, space, owner, signed=True):
    return Instruction(SYSTEM_PROGRAM, (meta(source, True), meta(target, signed)), struct.pack("<IQQ", 0, lamports, space) + address_bytes(owner))


def apps():
    """Two Crust programs, proved and compiled from source, and their files."""
    out = {}
    for name, source in SOURCES.items():
        build = prove(source)
        out[name] = App(build.idl, program(name)), build.elf
    return out


def mark(app, name):
    return bytes(next(a["discriminator"] for a in app.idl["accounts"] if a["name"] == name))


def calls():
    """A program that calls System to pay, then calls another program that moves lamports between its accounts. Built by hand in CV-16."""
    case = Case("state pilot", {"x": (address(bytes([1]) * 32), SOL, bytes(range(40))), "y": (address(bytes([2]) * 32), SOL, bytes(24))})
    case.payer = at("caller")
    case.a, case.b, case.c = program("caller"), program("called"), program("idle")
    case.keys = {"x": at("call x"), "y": at("call y")}
    case.held = {case.payer: Account(5 * SOL), case.x: Account(SOL, bytes(range(40)), case.a), case.y: Account(SOL, bytes(24), case.b)}
    case.lengths = {k: len(a.data) for k, a in case.held.items()}
    metas = case.metas("payer+!", "x+", "y+", "system", "b")
    case.step(metas, lambda body: body.call(SYSTEM_PROGRAM, case.metas("payer+!", "x+"), pay_data(1_234_567))
              .run(case.b, case.metas("y+"), lambda inner: None))
    held, files, tx = case.finish()
    return held, {k: files[k] for k in (case.a, case.b)}, tx.instructions


def build():
    """(accounts at the start, program files, addresses that do not exist yet, steps)"""
    ready = apps()
    (stock, stock_elf), (box, box_elf) = ready["bin"], ready["box"]
    hello = program("hello")
    held, files, call = calls()
    files = {**files, stock.program_id: stock_elf, box.program_id: box_elf, hello: compile_hello(HELLO)}
    least = lambda size: (128 + size) * RENT

    def bin_row(amount, lamports=least(16)):
        return Account(lamports, mark(stock, "Bin") + struct.pack("<Q", amount), stock.program_id)

    def box_row(promised, lamports):
        return Account(lamports, mark(box, "Box") + address_bytes(at("owner")) + struct.pack("<Q", promised), box.program_id)
    data = Account(2 * SOL, b"not a program's", program("nobody"))
    start = {**held, **{at(k): Account(n * SOL) for k, n in {"payer": 50, "a": 9, "b": 4, "c": 3, "owner": 2, "spare": 1, "lone": 7, "budget": 5, "memo": 5,
             "allocate": 5, "clock": 5, "newer": 5}.items()},
             at("data"): data, at("poor"): Account(least(0) + 5_000), at("edge"): Account(least(0) + 9_999), at("bin 1"): bin_row(1_000), at("bin 2"): bin_row(500),
             at("bin 3"): bin_row((1 << 64) - 10), at("box 1"): box_row(SOL, 5 * SOL), at("box 2"): box_row(0, 2 * SOL), at("not a bin"): Account(SOL, bytes(16), stock.program_id)}
    absent = [at(k) for k in ("new 1", "new 2", "new 3", "new bin", "nobody", "after budget")]

    def move(source, target, count):
        return stock.instruction("relocate", {"src": at(source), "dst": at(target)}, {"count": count})

    def give(name, target, amount, owner="owner"):
        return box.instruction("pay", {"box": at(name), "owner": at(owner), "to": at(target)}, {"amount": amount})

    def shut(name, owner="owner"):
        return box.instruction("shut", {"box": at(name), "owner": at(owner)}, {})
    a, b, c, new = at("a"), at("b"), at("c"), at("new 1")
    init = stock.instruction("initialize", {"bin": at("new bin")}, {"amount": 77})
    named = [
        Step("a transfer", "payer", (pay(a, b, 5),), ("a",)),
        Step("the same transaction again", "payer", (pay(a, b, 5),), ("a",), blockhash="again"),
        Step("the payer sends", "payer", (pay(at("payer"), b, SOL),)),
        Step("two transfers in order", "payer", (pay(a, b, SOL), pay(b, a, 3)), ("a", "b")),
        Step("to a new wallet", "payer", (pay(a, new, SOL),), ("a",)),
        Step("a new wallet below the rent minimum", "payer", (pay(a, at("nobody"), 1),), ("a",)),
        Step("nothing to a new wallet", "payer", (pay(a, at("nobody"), 0),), ("a",)),
        Step("to an account with data", "payer", (pay(a, at("data"), 9),), ("a",)),
        Step("too much", "payer", (pay(c, b, 30 * SOL),), ("c",)),
        Step("the second transfer fails", "payer", (pay(a, b, 7), pay(a, b, 90 * SOL)), ("a",)),
        Step("the sender did not sign", "payer", (pay(a, b, 5, signed=False),)),
        Step("leave less than the rent minimum", "payer", (pay(c, b, 3 * SOL - 1),), ("c",)),
        Step("empty a wallet", "payer", (pay(c, b, 3 * SOL),), ("c",)),
        Step("a wallet that is gone pays", "c", (pay(c, b, 1),)),
        Step("refill it", "payer", (pay(b, c, 2 * SOL),), ("b",)),
        Step("a payer that does not exist", "nobody", (pay(a, b, 5),), ("a",)),
        Step("a payer left exactly at the rent minimum", "poor", (pay(at("poor"), b, 0),)),
        Step("a payer that cannot go below the rent minimum", "poor", (pay(at("poor"), b, 0),)),
        Step("a payer that a second signature takes below the minimum", "edge", (pay(a, b, 5),), ("a",)),
        Step("a blockhash that no block has", "payer", (pay(a, b, 6),), ("a",), blockhash="unknown"),
        Step("create an account", "payer", (create(a, at("new 2"), least(40), 40, program("nobody")),), ("a", "new 2")),
        Step("create it again", "payer", (create(a, at("new 2"), least(40), 40, program("nobody")),), ("a", "new 2")),
        Step("create below the rent minimum", "payer", (create(a, at("new 3"), 5, 40, program("nobody")),), ("a", "new 3")),
        Step("create without its signature", "payer", (create(a, at("new 3"), SOL, 4, program("nobody"), signed=False),), ("a",)),
        Step("create and fail later", "payer", (create(a, at("new 3"), SOL, 8, program("nobody")), pay(a, b, 90 * SOL)), ("a", "new 3")),
        Step("bin: create and start one", "payer", (create(a, at("new bin"), least(16), 16, stock.program_id), init), ("a", "new bin")),
        Step("bin: start it again", "payer", (init,), ("new bin",) if any(m.signer for m in init.accounts) else ()),
        Step("bin: move", "payer", (move("bin 1", "bin 2", 5),)),
        Step("bin: move to the new one", "payer", (move("bin 1", "new bin", 100),)),
        Step("bin: move nothing", "payer", (move("bin 1", "bin 2", 0),)),
        Step("bin: move too many", "payer", (move("bin 2", "bin 1", 1_000_000),)),
        Step("bin: more than fits", "payer", (move("bin 1", "bin 3", 100),)),
        Step("bin: an account without the mark", "payer", (move("bin 1", "not a bin", 1),)),
        Step("bin: an account of another program", "payer", (move("bin 1", "data", 1),)),
        Step("bin: a move is undone by a later failure", "payer", (move("bin 1", "bin 2", 5), pay(a, b, 90 * SOL)), ("a",)),
        Step("box: pay", "payer", (give("box 1", "b", SOL),), ("owner",)),
        Step("box: pay more than is free", "payer", (give("box 1", "b", 4 * SOL),), ("owner",)),
        Step("box: another owner", "payer", (give("box 1", "b", 1, "a"),), ("a",)),
        Step("box: close", "payer", (shut("box 2"),), ("owner",)),
        Step("box: pay from the closed one", "payer", (give("box 2", "b", 1),), ("owner",)),
        Step("hello: a program that writes to the log", "payer", (Instruction(hello, (), b""),)),
        Step("calls: a program that calls System and another program", "caller", call),
        # The bank does not have these. The reference runs them, and the pilot must say so and not copy the result.
        Step("not supported: a Compute Budget request", "budget", (Instruction(BUDGET, (), b"\2" + struct.pack("<I", 1_000)), pay(at("budget"), at("after budget"), SOL))),
        Step("not supported: a memo, a v0 program", "memo", (Instruction(MEMO, (), b"hello"),)),
        Step("not supported: System allocate", "allocate", (Instruction(SYSTEM_PROGRAM, (meta(at("allocate"), True),), struct.pack("<IQ", 8, 0)),)),
        Step("not supported: the clock as an account", "clock", (Instruction(hello, (meta(CLOCK, writable=False),), b""),)),
        Step("not supported: a version 0 message", "newer", (pay(at("newer"), at("lone"), 3),), form="v0"),
        Step("depends on one that is not supported", "after budget", (pay(at("after budget"), at("budget"), 5),)),
    ]
    return start, files, absent, [*named, *series(move, give)]


def series(move, give):
    """Random ordinary steps over the same accounts, so that later ones depend on earlier ones. Some of them fail."""
    rng, out = random.Random("crust cv-state-01 series"), []
    wallets, bins = ("a", "b", "c", "owner", "spare"), ("bin 1", "bin 2", "new bin")
    for n in range(1, SERIES + 1):
        parts, signers = [], set()
        for _ in range(rng.choice((1, 1, 1, 2, 3))):
            kind = rng.random()
            if kind < .5:
                source, target = rng.sample(wallets, 2)
                parts.append(pay(at(source), at(target), 90 * SOL if rng.random() < .1 else rng.randrange(1, SOL // 4)))
                signers.add(source)
            elif kind < .85:
                source, target = rng.sample(bins, 2)
                parts.append(move(source, target, rng.choice((0, 5_000)) if rng.random() < .15 else rng.randrange(1, 20)))
            else:
                parts.append(give("box 1", rng.choice(("a", "b", "spare")), 4 * SOL if rng.random() < .2 else rng.randrange(1, SOL // 10)))
                signers.add("owner")
        payer = rng.choice(("payer", "payer", "a", "b"))
        out.append(Step(f"series {n}", payer, tuple(parts), tuple(sorted(signers - {payer})), burst=1 + (n - 1) // BURST))
    return out
