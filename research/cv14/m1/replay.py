"""Run the local bank and the pinned reference on the same transactions and compare complete state.

    PYTHONPATH=.:sdk/python python -B -m research.cv14.m1.replay
"""
from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import random
import struct

from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, Instruction, address, address_bytes
from .bank import MAX_DATA, RULES, SCHEMA, Account, Bank, Config, NotObserved, Transaction, describe

HERE = Path(__file__).resolve().parent
SOL = 10**9
RENT = 6960
STEPS, RESTART = 400, 200


def name(text):
    """A repeatable local address. Nobody has a key for it."""
    return address(hashlib.sha256(b"crust cv14 m1 " + text.encode()).digest())


A, B, NEW, PAYER, DATA, PROGRAM = map(name, ("a", "b", "new", "payer", "data", "program"))
START = {PAYER: Account(5 * SOL), A: Account(2 * SOL), B: Account(SOL), DATA: Account(3 * SOL, b"abc", PROGRAM)}


def transfer(source, target, lamports, signed=True):
    return Instruction(SYSTEM_PROGRAM, (AccountMeta(source, signed, True), AccountMeta(target, False, True)),
                       struct.pack("<IQ", 2, lamports))


def create(source, target, lamports, space, owner=PROGRAM, signed=True):
    return Instruction(SYSTEM_PROGRAM, (AccountMeta(source, True, True), AccountMeta(target, signed, True)),
                       struct.pack("<IQQ", 0, lamports, space) + address_bytes(owner))


CASES = {
    "transfer": [transfer(A, B, 5)],
    "the payer sends": [transfer(PAYER, B, 5)],
    "two transfers in order": [transfer(A, B, SOL), transfer(B, A, 3)],
    "to a new wallet": [transfer(A, NEW, SOL)],
    "nothing to a new wallet": [transfer(A, NEW, 0)],
    "to an account with data": [transfer(A, DATA, 9)],
    "to itself": [transfer(A, A, 5)],
    "more than itself holds": [transfer(A, A, 3 * SOL)],
    "a new wallet below the rent minimum": [transfer(A, NEW, 1)],
    "too much": [transfer(A, B, 3 * SOL)],
    "the second transfer fails": [transfer(A, B, 7), transfer(A, B, 3 * SOL)],
    "empty a wallet": [transfer(A, B, 2 * SOL)],
    "empty a wallet and refill it": [transfer(A, B, 2 * SOL), transfer(B, A, SOL)],
    "leave less than the rent minimum": [transfer(A, B, 2 * SOL - 1)],
    "the sender did not sign": [transfer(A, B, 5, signed=False)],
    "the payer empties itself": [transfer(PAYER, B, 5 * SOL - 5000)],
    "the payer forgets the fee": [transfer(PAYER, B, 5 * SOL)],
    "the payer keeps too little": [transfer(PAYER, B, 5 * SOL - 5001)],
    "create": [create(A, NEW, 168 * RENT, 40)],
    "create below the rent minimum": [create(A, NEW, 5, 40)],
    "create without lamports": [create(A, NEW, 0, 8)],
    "create over a used account": [create(A, B, SOL, 4)],
    "create over a used account, not signed": [create(A, B, SOL, 4, signed=False)],
    "create, not signed": [create(A, NEW, SOL, 4, signed=False)],
    "create too large": [create(A, NEW, SOL, MAX_DATA + 1)],
    "create with too little SOL": [create(A, NEW, 3 * SOL, 4)],
    "create, then add SOL": [create(A, NEW, SOL, 8), transfer(PAYER, NEW, 4)],
    "create twice": [create(A, NEW, SOL, 8), create(A, NEW, SOL, 8)],
}
PAYERS = {"no payer account": 0, "a payer below the fee": 9_999, "a payer left below the rent minimum": 10_001,
          "a payer left exactly at the rent minimum": 10_000 + 128 * RENT, "a payer with exactly the fee": 10_000}


def scenarios():
    for title, instructions in CASES.items():
        yield title, START, Transaction(PAYER, tuple(instructions))
    for title, lamports in PAYERS.items():
        yield title, {**START, PAYER: Account(lamports)}, Transaction(PAYER, (transfer(A, B, 5),))


def sequence():
    """One fixed series of ordinary transactions, each starting from the state the last one left."""
    rng = random.Random("crust cv14 m1")
    wallets = [name(f"wallet {n}") for n in range(8)]
    accounts = {w: Account(rng.randrange(1, 50) * SOL // 10) for w in wallets}
    made = 0

    def one():
        nonlocal made
        source, target = rng.sample(wallets, 2)
        if rng.random() < 0.15:
            made += 1
            space = rng.choice((0, 8, 48, 200))
            return create(source, name(f"made {made}"), (128 + space) * RENT + rng.choice((-1, 0, 0, 0, 5)), space)
        amount = rng.choice((0, 1, 5000, SOL // 1000, SOL // 10, SOL, 4 * SOL))
        return transfer(source, target, amount, signed=rng.random() > 0.05)
    steps = [Transaction(rng.choice(wallets), tuple(one() for _ in range(rng.choice((1, 1, 2, 3))))) for _ in range(STEPS)]
    return accounts, steps


def touched(tx):
    return {tx.payer, *(a.address for i in tx.instructions for a in i.accounts)}


def compare(bank, reference, tx, keys):
    """Both run ``tx``. The outcome and every field of every account in ``keys`` must be equal."""
    ours, theirs = bank.execute(tx), reference.execute(tx)
    if ours != theirs:
        raise AssertionError(f"outcome: bank {ours}, reference {theirs}")
    for k in sorted(keys):
        if bank.get(k) != reference.get(k):
            raise AssertionError(f"{k}: bank {bank.get(k)}, reference {reference.get(k)}")
    return ours


def captures(config):
    """The owner's two local Agave 4.5.2 captures. They hold balances only, so the rest is an assumption."""
    projection = (HERE.parent / "projection.json").read_bytes()
    rows, out = json.loads(projection)["rows"], []
    units = json.loads((HERE.parents[1] / "cv13/m2/projection.json").read_bytes())
    for row in rows:
        payer, target, program = row["account_ids"]
        observed = {name(k): Account(n, None, None, None) for k, n in zip((payer, target), row["pre"])}
        try:
            Bank(observed, config)
            raise AssertionError("a capture without owners must not run as it is")
        except NotObserved:
            pass
        assumed = {k: replace(a, data=b"", owner=SYSTEM_PROGRAM, executable=False) for k, a in observed.items()}
        bank = Bank(assumed, config)
        outcome = bank.execute(Transaction(name(payer), (transfer(name(payer), name(target), row["amount"]),)))
        want = {name(k): n for k, n in zip((payer, target), row["post"])}
        if outcome.fee != row["fee"] or {k: bank.get(k).lamports for k in want} != want:
            raise AssertionError(f"slot {row['slot']}: {outcome}")
        reported = units["reported_agave_cu"] if units["slot"] == row["slot"] else None
        if reported not in (None, outcome.units):
            raise AssertionError(f"slot {row['slot']}: {outcome.units} units, not {reported}")
        out.append({"slot": row["slot"], "captures_sha256": row["captures_sha256"],
                    "observed": ["lamports", "fee"] + ["units"] * (reported is not None),
                    "assumed": ["data", "owner", "executable"], "calculated_equals_observed": True,
                    "not_calculated": [program]})
    return {"projection_sha256": hashlib.sha256(projection).hexdigest(), "rows": out}


def report():
    from .reference import SOLDERS, Reference
    config = Reference({}).config
    if config != Config(5000, RENT):
        raise AssertionError(f"the reference has other settings: {config}")
    named = {}
    for title, accounts, tx in scenarios():
        present = {k: a for k, a in accounts.items() if a.lamports}
        named[title] = describe(compare(Bank(accounts, config), Reference(present), tx, set(accounts) | touched(tx)))

    accounts, steps = sequence()
    keys = set(accounts).union(*map(touched, steps))
    bank, reference, saved, digests = Bank(accounts, config), Reference(accounts), None, []
    seen = Counter()
    for n, tx in enumerate(steps, 1):
        seen[compare(bank, reference, tx, keys).status] += 1
        digests.append(bank.digest())
        if n == RESTART:
            saved = json.dumps(bank.snapshot())
    again = Bank.restore(json.loads(saved))
    for tx, want in zip(steps[RESTART:], digests[RESTART:], strict=True):
        again.execute(tx)
        if again.digest() != want:
            raise AssertionError("the restored bank took another path")
    source = lambda file: hashlib.sha256((HERE / file).read_bytes()).hexdigest()
    return {
        "schema": "crust/cv14-m1-local-bank-comparison/v1", "interface": SCHEMA, "config": vars(config),
        "source_sha256": {f: source(f) for f in ("bank.py", "reference.py", "replay.py", RULES.name)},
        "reference": {"name": "LiteSVM", "solders": SOLDERS, "independent_of_bank": True},
        "compared_fields": ["status", "error", "fee", "units", "lamports", "data", "owner", "executable"],
        "not_compared": ["rent_epoch", "logs", "fee distribution"],
        "cases": named,
        "sequence": {"transactions": len(steps), "accounts_compared_after_each": len(keys), "outcomes": dict(sorted(seen.items())),
                     "restored_after": RESTART, "restored_run_matches": True, "final_state_sha256": digests[-1]},
        "agave_4.5.2_captures": captures(config),
        "verification": {"signatures": "not checked", "blockhash_age": "not checked", "consensus": "not present"},
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
