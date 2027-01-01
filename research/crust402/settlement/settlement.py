"""The step after a payment: does a finalized transfer really belong to this invoice, and may the service hand over? Only looks, never pays.

    python settlement.py demo                  # one story, in words
    python settlement.py record > NEW.json     # the same random runs here and in Lean, compared line by line (needs Lean 4.36.0)

There is no key, no signature, no network and no way to send in this file. All names and amounts are made up.
"""
import argparse
from collections import Counter
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SCHEMA, LABEL = "crust/crust402-settlement/v1", "simulated, test only"
REASONS = ("done", "another network", "another service than the one that was allowed", "another asset", "an invoice for nothing", "more than one invoice may be", "this invoice number was used before",
           "this transfer belongs to another invoice", "more than the permission has left", "the transfer does not fit the invoice, failed, or is not final", "this invoice is closed or already paid", "no such invoice",
           "looked on another network", "the transaction can still arrive", "already delivered", "not paid yet, or released")
RUNS, EVENTS = 400, 40
WAITING, SETTLED, DELIVERED, RELEASED = STAGES = ("waiting", "settled", "delivered", "released")


@dataclass(frozen=True)
class Rules:
    network: int
    service: int
    asset: int
    most: int                   # for one invoice


@dataclass(frozen=True)
class Invoice:
    id: int
    network: int
    payer: int
    service: int
    asset: int
    amount: int
    resource: int
    transfer: int               # the ID that the one right transaction will have, known before anybody signs
    last_height: int


@dataclass(frozen=True)
class Evidence:
    network: int
    transfer: int
    payer: int
    service: int
    asset: int
    amount: int
    final: bool
    failed: bool


class Service:
    def __init__(self, rules, left):
        self.rules, self.left, self.rows = rules, left, []      # a row is [invoice, stage]

    def numbers(self):
        return (self.left, sum(i.amount for i, stage in self.rows if stage != RELEASED), *(sum(stage == s for _, stage in self.rows) for s in STAGES))

    def find(self, **want):
        (name, value), = want.items()
        return next((row for row in self.rows if getattr(row[0], name) == value), None)

    def reserve(self, i):
        r = self.rules
        for reason, wrong in enumerate((i.network != r.network, i.service != r.service, i.asset != r.asset, i.amount == 0, i.amount > r.most, self.find(id=i.id), self.find(transfer=i.transfer), i.amount > self.left), 1):
            if wrong:
                return reason
        self.left -= i.amount
        self.rows.append([i, WAITING])
        return 0

    def look(self, e):
        row = self.find(transfer=e.transfer)
        if row is None:
            return 11
        i, stage = row
        if stage != WAITING:
            return 10
        if (e.network, e.payer, e.service, e.asset, e.amount, e.final, e.failed) != (i.network, i.payer, i.service, i.asset, i.amount, True, False):
            return 9
        row[1] = SETTLED
        return 0

    def absent(self, network, id, height):
        row = self.find(id=id)
        if row is None:
            return 11
        if row[1] != WAITING:
            return 10
        if network != row[0].network:
            return 12
        if height <= row[0].last_height:
            return 13
        row[1], self.left = RELEASED, self.left + row[0].amount
        return 0

    def deliver(self, id):
        row = self.find(id=id)
        if row is None:
            return 11
        if row[1] != SETTLED:
            return 14 if row[1] == DELIVERED else 15
        row[1] = DELIVERED
        return 0


def made_up_run(n):
    """Rules, a permission and events. Most of them nearly fit, so that every reason comes up."""
    rng = random.Random(f"settlement {n}")
    unit = rng.choice((1, 100, 10_000, 1 << 62))
    rules, left, made, events = Rules(1, 7, 9, rng.randrange(4, 12) * unit), rng.randrange(8, 40) * unit, [], []
    mirror = Service(rules, left)           # only to ask mostly about invoices that were taken
    near = lambda right, *wrong: rng.choice(wrong) if rng.random() < .05 else right
    for at in range(EVENTS):
        kind = rng.choice(("reserve", "look", "look", "absent", "deliver"))
        if kind == "reserve" or not made:
            old = rng.choice(made) if made else None
            new = Invoice(near(at + 1, old.id if old else 1), near(1, 2), rng.randrange(50, 53), near(7, 8), near(9, 5), rng.choice((0, *range(1, 10), *range(1, 10), 13)) * unit, rng.randrange(1, 50),
                          near(1_000 + at, old.transfer if old else 1_000), at * 2 + rng.randrange(1, 30))
            if mirror.reserve(new) == 0 or rng.random() < .1:
                made.append(new)
            events.append(("reserve", new))
            continue
        i = rng.choice(made[-4:])
        if kind == "look":
            events.append(("look", Evidence(near(i.network, 2, 1), near(i.transfer, 7), near(i.payer, 50, 51), near(i.service, 8, 7), near(i.asset, 5, 9), near(i.amount, i.amount + 1, max(0, i.amount - 1)), near(True, False), near(False, True))))
        elif kind == "absent":
            events.append(("absent", near(i.network, 2, 1), near(i.id, 99), at * 2 + rng.choice((0, 0, 30))))
        else:
            events.append(("deliver", near(i.id, 99)))
    return rules, left, events


def lines(run, kind=Service):
    """What this file says: the reason and the numbers after every event."""
    rules, left, events = run
    s = kind(rules, left)
    return [f"{getattr(s, name)(*what)} " + " ".join(map(str, s.numbers())) for name, *what in events]


def asked(run):
    """The same run as numbers, for Replay.lean."""
    rules, left, events = run
    numbers = lambda x: " ".join(str(int(v)) for v in (vars(x).values() if hasattr(x, "__dict__") else [x]))
    yield f"9 {numbers(rules)} {left}"
    for name, *what in events:
        yield f"{('reserve', 'look', 'absent', 'deliver').index(name)} " + " ".join(map(numbers, what))


def lean(runs):
    """Checks the theorems, then lets Lean itself walk through the runs. Returns (what Lean printed for each event, theorem names with their axioms)."""
    with tempfile.TemporaryDirectory() as folder:
        def call(*args, **more):
            done = subprocess.run(["lean", "-DwarningAsError=true", *args], env={**os.environ, "LEAN_PATH": folder}, cwd=HERE, capture_output=True, text=True, timeout=300, **more)
            if done.returncode:
                raise RuntimeError(f"Lean refuses {args[-1]}: {(done.stdout + done.stderr)[-900:]}")
            return done.stdout
        said = call("-o", f"{folder}/Settlement.olean", "Settlement.lean")
        out = call("--run", "Replay.lean", input="".join(line + "\n" for run in runs for line in asked(run)))
    axioms = {line.split("'")[1].rsplit(".", 1)[1]: sorted(line.split("[")[1].rstrip("]").split(", ")) if "[" in line else [] for line in said.splitlines() if " axioms" in line}
    return out.splitlines(), axioms


def record():
    runs = [made_up_run(n) for n in range(RUNS)]
    mine = [line for run in runs for line in lines(run)]
    theirs, axioms = lean(runs)
    if mine != theirs:
        raise SystemExit(f"different at event {next(n for n, (a, b) in enumerate(zip(mine, theirs)) if a != b)}")
    seen = Counter(int(line.split()[0]) for line in mine)
    version = subprocess.run(["lean", "--version"], capture_output=True, text=True, check=True).stdout.split(",")[0].split()[-1]
    return {"schema": SCHEMA, "label": LABEL, "checker": f"Lean {version}", "machine": platform.machine(), "python": platform.python_version(),
            "files": {name: sha256((HERE / name).read_bytes()).hexdigest() for name in ("Settlement.lean", "Replay.lean", "settlement.py")},
            "theorems": axioms, "runs": RUNS, "events": len(mine), "different": 0, "answers_sha256": sha256("\n".join(mine).encode()).hexdigest(),
            "reasons": {REASONS[n]: seen[n] for n in range(len(REASONS))},
            "not_run": ["a payment on any network", "a signature check", "another person's repeat", "ARM64", "hosted CI"]}


def demo():
    s = Service(Rules(1, 7, 9, 600), 1_000)
    bill = Invoice(1, 1, 5, 7, 9, 250, 42, 111, 1_000)
    seen = Evidence(1, 111, 5, 7, 9, 250, True, False)
    other = replace(bill, id=2, transfer=222)
    for words, reason in (("An invoice for 250", s.reserve(bill)), ("Hand over now", s.deliver(1)), ("The transfer is there but not final", s.look(replace(seen, final=False))), ("It paid 251", s.look(replace(seen, amount=251))),
                          ("It is final and exact", s.look(seen)), ("Hand over", s.deliver(1)), ("Hand over again", s.deliver(1)), ("A second invoice", s.reserve(other)), ("The first transfer again", s.look(seen)),
                          ("Nothing came by height 1,000", s.absent(1, 2, 1_000)), ("Nothing came by height 1,001", s.absent(1, 2, 1_001)), ("Hand over the second", s.deliver(2))):
        print(f"{words}: {REASONS[reason]}")
    print(f"{LABEL}. Left in the permission: {s.left}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=("demo", "record"))
    if parser.parse_args().what == "demo":
        demo()
    else:
        json.dump(record(), sys.stdout, indent=1)
        print()
