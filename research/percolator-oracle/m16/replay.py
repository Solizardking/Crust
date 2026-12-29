"""Runs the compiled gated_observation program in LiteSVM and compares every result with a separate Python model.

    PYTHONPATH=. python3 research/percolator-oracle/m16/replay.py       # needs solders 0.29.0

All accounts, prices and times are made up, and the keys are fixed test keys. Nothing uses a network.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import struct

import solders
from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import TransactionMetadata

from compiler.program import idl
from compiler.program_sbpf import compile_program

HERE = Path(__file__).resolve().parent
PROGRAM = Pubkey(bytes([61]) * 32)
KEYS = {n: Keypair.from_seed(bytes([62 + i]) * 32) for i, n in enumerate(("payer", "keeper", "publisher", "stranger", "clock", "other_clock", "feed"))}
FEED, OTHER = hashlib.sha256(b"made-up feed").digest(), hashlib.sha256(b"another made-up feed").digest()
SETTINGS = {"decimals": 8, "max_age": 30, "max_step": 500, "max_confidence_bps": 50}
START, STEPS, TOP = 1_000_000, 600, (1 << 64) - 1
# What each check of ``observe`` and ``check_fresh`` refuses, in the order of the file.
OBSERVE = ("publisher", "clock", "feed", "decimals", "not newer", "future", "old", "zero price", "uncertain", "step")
FRESH = ("clock", "feed", "decimals", "future", "old")


def model(state, now, request):
    """The first check that refuses an observation, or None. Python's integers do not wrap, so overflow is separate."""
    signer, clock, feed, decimals, price, confidence, published = request
    if signer != "publisher":
        return "publisher"
    if clock != "clock":
        return "clock"
    if feed != FEED:
        return "feed"
    if decimals != SETTINGS["decimals"]:
        return "decimals"
    if published <= state["published"]:
        return "not newer"
    if published > now:
        return "future"
    if now - published > SETTINGS["max_age"]:
        return "old"
    if price == 0:
        return "zero price"
    if confidence * 10_000 > TOP or price * SETTINGS["max_confidence_bps"] > TOP:
        return "overflow"
    if confidence * 10_000 > price * SETTINGS["max_confidence_bps"]:
        return "uncertain"
    return "step" if abs(price - state["price"]) > SETTINGS["max_step"] else None


class Local:
    """The program, two clocks and one feed in a Solana VM without a network."""

    def __init__(self):
        compiled = compile_program((HERE / "gated_observation.crust").read_text(encoding="utf-8"))
        self.elf, self.spec, self.vm = compiled.elf, idl(compiled.program), LiteSVM()
        self.vm.add_program(PROGRAM, self.elf)
        self.vm.airdrop(KEYS["payer"].pubkey(), 10**10)
        for key, size in (("clock", 48), ("other_clock", 48), ("feed", 8 + 3 * 32 + 7 * 8)):
            self.vm.set_account(KEYS[key].pubkey(), Account(10**8, bytes(size), PROGRAM, False, 0))

    def send(self, what, accounts, *values):
        """Returns None, or the program's error code. ``accounts`` are (name, signs, writable)."""
        self.vm.expire_blockhash()
        tag = next(bytes(i["discriminator"]) for i in self.spec["instructions"] if i["name"] == what)
        data = tag + b"".join(v if isinstance(v, bytes) else struct.pack("<Q", v) for v in values)
        metas = [AccountMeta(KEYS[n].pubkey(), signs, writable) for n, signs, writable in accounts]
        signers = [KEYS["payer"], *(KEYS[n] for n, signs, _ in accounts if signs)]
        hash_ = self.vm.latest_blockhash()
        done = self.vm.send_transaction(Transaction(signers, Message.new_with_blockhash([Instruction(PROGRAM, data, metas)], KEYS["payer"].pubkey(), hash_), hash_))
        if isinstance(done, TransactionMetadata):
            return None
        error = done.err()
        return getattr(getattr(error, "err", None), "code", str(error))

    def feed(self):
        data = self.vm.get_account(KEYS["feed"].pubkey()).data
        return dict(zip(("decimals", "max_age", "max_step", "max_confidence_bps", "price", "confidence", "published"), struct.unpack("<7Q", data[104:160]))), data


def run():
    local = Local()
    first = 6000                            # the compiler numbers the checks from here, in file order
    source = (HERE / "gated_observation.crust").read_text(encoding="utf-8")
    before = {what: source[:source.index(f"instruction {what}(")].count("    require ") for what in ("tick", "observe", "check_fresh")}

    def code(what, names, reason):
        return None if reason is None else 2 if reason == "overflow" else first + before[what] + names.index(reason)
    rng, now, refused, accepted = random.Random("crust percolator m16"), START, Counter(), Counter()
    state = {"price": 60_000, "confidence": 100, "published": START - 5}

    def expect(what, got, want):
        if got != want:
            raise AssertionError(f"{what}: {got}, expected {want}")
    for clock in ("clock", "other_clock"):
        expect("open_clock", local.send("open_clock", [(clock, True, True), ("keeper", True, False)], START), None)
    expect("open_feed", local.send("open_feed", [("feed", True, True), ("clock", False, False), ("publisher", True, False)], FEED,
                                   *SETTINGS.values(), *state.values()), None)
    trail = []
    for step in range(STEPS):
        if step % 3 == 0:                   # time
            who, to = rng.choice(("keeper", "keeper", "keeper", "stranger")), now + rng.choice((0, 1, 5, 12, 40, -1))
            reason = "keeper" if who != "keeper" else "backwards" if to < now else None
            expect("tick", local.send("tick", [("clock", False, True), (who, True, False)], to), code("tick", ("keeper", "backwards"), reason))
            now = now if reason else to
            (refused if reason else accepted)[f"tick: {reason or 'accepted'}"] += 1
        elif step % 3 == 1:                 # an ordinary observation, with at most one unusual value
            price = state["price"] + rng.randrange(-SETTINGS["max_step"], SETTINGS["max_step"] + 1)
            request = ["publisher", "clock", FEED, 8, price, rng.randrange(price * 50 // 10_000 + 1), max(state["published"] + 1, now - rng.randrange(31))]
            unusual = rng.randrange(14)
            if unusual < 12:
                at, value = ((0, "stranger"), (1, "other_clock"), (2, OTHER), (3, 6), (6, state["published"]), (6, now + 1), (6, max(state["published"] + 1, now - 31)),
                             (4, 0), (5, price * 50 // 10_000 + 1), (4, state["price"] + SETTINGS["max_step"] + 1), (5, TOP), (4, TOP))[unusual]
                request[at] = value
            reason = model(state, now, request)
            who, clock, *values = request
            expect("observe", local.send("observe", [("feed", False, True), (clock, False, False), (who, True, False)], *values), code("observe", OBSERVE, reason))
            if reason is None:
                state = dict(zip(state, request[4:]))
            (refused if reason else accepted)[f"observe: {reason or 'accepted'}"] += 1
        else:                               # a reader
            clock, feed, decimals = rng.choice((("clock", FEED, 8),) * 5 + (("other_clock", FEED, 8), ("clock", OTHER, 8), ("clock", FEED, 9)))
            reason = ("clock" if clock != "clock" else "feed" if feed != FEED else "decimals" if decimals != 8 else
                      "old" if now - state["published"] > SETTINGS["max_age"] else None)
            expect("check_fresh", local.send("check_fresh", [("feed", False, False), (clock, False, False)], feed, decimals), code("check_fresh", FRESH, reason))
            (refused if reason else accepted)[f"check_fresh: {reason or 'accepted'}"] += 1
        stored, raw = local.feed()
        if stored != {**SETTINGS, **state} or raw[8:104] != bytes(KEYS["publisher"].pubkey()) + bytes(KEYS["clock"].pubkey()) + FEED:
            raise AssertionError(f"another record after step {step}: {stored}")
        trail.append((now, *state.values()))
    return {"schema": "crust/fictional-gated-observation-runtime/v1", "runtime": f"Solders LiteSVM {solders.__version__}",
            "elf_sha256": hashlib.sha256(local.elf).hexdigest(), "steps": STEPS, "accepted": dict(sorted(accepted.items())), "refused": dict(sorted(refused.items())),
            "record_comparisons": len(trail), "differences": 0, "result_sha256": hashlib.sha256(json.dumps(trail).encode()).hexdigest(),
            "provider_authenticated": False, "live_data": False, "market_integration": False, "percolator_parity": False, "agave_execution": False}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
