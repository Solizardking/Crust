"""Crust402 as a local simulation: a quote, a spending permission, a payment, a receipt, a delivery. Nothing here is a payment.

    python crust402.py demo                  # one story, in words
    python crust402.py record > NEW.json     # the same random runs here and in Lean, compared line by line (needs Lean 4.36.0)

Every name is made up, every amount is a number in this process, and there is no key, no signature and no network in this file.
"""
import argparse
from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
NATIVE, U64 = HERE.parents[1] / "native", 1 << 64
SCHEMA, LABEL, NETWORK = "crust/crust402-receipt/v1", "simulated, test only", "crust402:simulation"
REASONS = ("done", "the payer did not agree", "the permission has expired", "the quote has expired", "another service than the one that was allowed", "another asset",
           "a quote for nothing", "another amount than the quote", "more than one payment may be", "this quote or this transfer was used before", "more than the permission has left",
           "the payer has too little", "a number that does not fit", "no receipt for exactly this quote", "already delivered")
RUNS, EVENTS = 400, 40


@dataclass(frozen=True)
class Quote:
    id: int
    service: int
    asset: int
    amount: int
    resource: int
    expires: int


@dataclass(frozen=True)
class Permission:
    service: int
    asset: int
    most: int                   # for one payment
    expires: int


@dataclass(frozen=True)
class Request:
    quote: Quote
    pay_to: int
    asset: int
    paid: int
    transfer: int
    now: int
    agreed: bool


@dataclass(frozen=True)
class Receipt:
    quote: Quote
    paid: int
    transfer: int
    time: int


@dataclass
class State:
    source: int
    destination: int
    remaining: int              # what the permission still allows in total
    nonce: int = 0
    receipts: list = field(default_factory=list)
    delivered: list = field(default_factory=list)

    def numbers(self):
        return self.source, self.destination, self.remaining, self.nonce, len(self.receipts), len(self.delivered)


def why(p, s, r):
    """The number of the first reason against this payment, or 0. The same order as in Crust402.lean."""
    q = r.quote
    if not r.agreed:
        return 1
    if p.expires <= r.now:
        return 2
    if q.expires <= r.now:
        return 3
    if q.service != p.service or r.pay_to != q.service:
        return 4
    if q.asset != p.asset or r.asset != q.asset:
        return 5
    if q.amount == 0:
        return 6
    if r.paid != q.amount:
        return 7
    if p.most < r.paid:
        return 8
    if any(x.quote.id == q.id or x.transfer == r.transfer for x in s.receipts):
        return 9
    if s.remaining < r.paid:
        return 10
    if s.source < r.paid:
        return 11
    if s.destination + r.paid >= U64 or s.nonce + 1 >= U64:
        return 12
    return 0


def pay(p, s, r):
    reason = why(p, s, r)
    if reason == 0:
        s.source, s.destination, s.remaining, s.nonce = s.source - r.paid, s.destination + r.paid, s.remaining - r.paid, s.nonce + 1
        s.receipts.append(Receipt(r.quote, r.paid, r.transfer, r.now))
    return reason


def deliver(s, quote):
    """The service hands over only what this receipt is for, and once."""
    reason = 13 if all(x.quote != quote for x in s.receipts) else 14 if quote in s.delivered else 0
    if reason == 0:
        s.delivered.append(quote)
    return reason


# -- random runs, here and in Lean

def made_up_run(n):
    """A permission, a start, and events. Most of them nearly fit, so that every reason comes up."""
    rng = random.Random(f"crust402 {n}")
    large = rng.random() < .1
    unit = (1 << 62) if large else rng.choice((1, 100, 10_000))
    p = Permission(7, 9, rng.randrange(1, 12) * unit, rng.choice((60, 1_000, 1_000)))
    start = (rng.randrange(40) * unit, (U64 - rng.randrange(1, 4) * unit) if large else 0, rng.randrange(30) * unit)
    quotes, events = [], []
    for at in range(EVENTS):
        new = Quote(len(quotes) + 1, rng.choice((7,) * 15 + (8,)), rng.choice((9,) * 15 + (5,)), rng.choice((0,) + tuple(range(1, 14)) * 2) * unit, rng.randrange(1, 50), at * 2 + rng.choice((1, 20, 50, 1_000)))
        if not quotes or rng.random() < .5:
            quotes.append(new)
        q = rng.choice(quotes[-4:])
        if rng.random() < .35:
            fake = Quote(q.id, q.service, q.asset, q.amount, q.resource + 1, q.expires)         # the receipt is for another thing
            events.append(("deliver", fake if rng.random() < .2 else q))
            continue
        near = lambda right, *wrong: rng.choice(wrong) if rng.random() < .04 else right
        events.append(("pay", Request(q, near(q.service, 8, 7), near(q.asset, 5, 9), near(q.amount, q.amount + 1, max(0, q.amount - 1)), near(1_000 * n + at, 1_000 * n + max(0, at - 1)), at * 2, near(True, False))))
    return p, start, events


def act(p, s, event):
    kind, what = event
    return deliver(s, what) if kind == "deliver" else pay(p, s, what)


def lines(run, acting=act):
    """What this file says: the reason and the state after every event."""
    p, start, events = run
    s = State(*start)
    return [f"{acting(p, s, event)} " + " ".join(map(str, s.numbers())) for event in events]


def asked(run):
    """The same run as numbers, for Replay.lean."""
    p, start, events = run
    one = lambda q: f"{q.id} {q.service} {q.asset} {q.amount} {q.resource} {q.expires}"
    yield f"2 {p.service} {p.asset} {p.most} {p.expires} " + " ".join(map(str, start))
    for kind, r in events:
        yield f"0 {one(r)}" if kind == "deliver" else f"1 {r.pay_to} {r.asset} {r.paid} {r.transfer} {r.now} {int(r.agreed)} {one(r.quote)}"


def lean(runs, program="lean"):
    """Checks the theorems, then lets Lean itself walk through the runs. Returns (what Lean printed for each event, theorem names with their axioms)."""
    with tempfile.TemporaryDirectory() as folder:
        def call(*args, **more):
            done = subprocess.run([shutil.which(program), "-DwarningAsError=true", *args], env={**os.environ, "LEAN_PATH": folder}, cwd=Path(args[-1]).parent, capture_output=True, text=True, timeout=300, **more)
            if done.returncode:
                raise RuntimeError(f"Lean refuses {args[-1]}: {(done.stdout + done.stderr)[-900:]}")
            return done.stdout
        for name in ("X402Settlement", "PaymentPolicy"):
            call("-o", f"{folder}/{name}.olean", str(NATIVE / f"{name}.lean"))
        said = call("-o", f"{folder}/Crust402.olean", str(HERE / "Crust402.lean"))
        out = call("--run", str(HERE / "Replay.lean"), input="".join(line + "\n" for run in runs for line in asked(run)))
    axioms = {line.split("'")[1].rsplit(".", 1)[1]: sorted(line.split("[")[1].rstrip("]").split(", ")) for line in said.splitlines() if "depends on axioms" in line}
    return out.splitlines(), axioms


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def record():
    runs = [made_up_run(n) for n in range(RUNS)]
    mine = [line for run in runs for line in lines(run)]
    theirs, axioms = lean(runs)
    if mine != theirs:
        raise SystemExit(f"different at event {next(n for n, (a, b) in enumerate(zip(mine, theirs)) if a != b)}")
    seen = Counter(int(line.split()[0]) for line in mine)
    version = subprocess.run(["lean", "--version"], capture_output=True, text=True, check=True).stdout.split(",")[0].split()[-1]
    return {"schema": SCHEMA, "label": LABEL, "checker": f"Lean {version}", "machine": platform.machine(), "python": platform.python_version(),
            "files": {name: digest(path) for name, path in (("research/crust402/Crust402.lean", HERE / "Crust402.lean"), ("research/crust402/Replay.lean", HERE / "Replay.lean"),
                      ("native/X402Settlement.lean", NATIVE / "X402Settlement.lean"), ("native/PaymentPolicy.lean", NATIVE / "PaymentPolicy.lean"))},
            "theorems": axioms, "runs": len(runs), "events": len(mine), "different": 0, "answers": {REASONS[k]: n for k, n in sorted(seen.items())},
            "events_sha256": sha256("\n".join(mine).encode()).hexdigest(), "money": "none", "signatures": "none", "network": "none"}


# -- one story, in the shape of the public x402 messages

NAMES = {7: "made-up-service", 9: "TEST", 3: "made-up-payer"}


def as_x402(quote):
    """The quote as a `PaymentRequired` object of x402 version 2. The network does not exist, so that nobody can pay this by mistake."""
    return {"x402Version": 2, "error": "This is a simulation. Do not pay.", "resource": {"url": f"https://example.invalid/report/{quote.resource}", "description": "A made-up report", "mimeType": "application/json"},
            "accepts": [{"scheme": "exact", "network": NETWORK, "amount": str(quote.amount), "asset": NAMES[quote.asset], "payTo": NAMES[quote.service], "maxTimeoutSeconds": quote.expires,
                         "extra": {"quoteId": str(quote.id), "simulated": True}}], "extensions": {}}


def from_x402(message):
    """Back again. Only what `as_x402` writes: anything else is refused and not guessed."""
    def need(there, what):
        if not there:
            raise ValueError(what)
    need(type(message) is dict and set(message) == {"x402Version", "error", "resource", "accepts", "extensions"} and message["x402Version"] == 2 and message["extensions"] == {}, "not this kind of message")
    need(type(message["accepts"]) is list and len(message["accepts"]) == 1, "not exactly one way to pay")
    one, keys = message["accepts"][0], {v: k for k, v in NAMES.items()}
    need(set(one) == {"scheme", "network", "amount", "asset", "payTo", "maxTimeoutSeconds", "extra"} and one["scheme"] == "exact", "another scheme")
    need(one["network"] == NETWORK and one["extra"].get("simulated") is True, "not a simulation")
    number = lambda text: int(text) if type(text) is str and text.isascii() and text.isdigit() and str(int(text)) == text and int(text) < U64 else need(False, "not a number")
    need(one["asset"] in keys and one["payTo"] in keys and type(one["maxTimeoutSeconds"]) is int and one["maxTimeoutSeconds"] >= 0, "an unknown name or time")
    return Quote(number(one["extra"].get("quoteId")), keys[one["payTo"]], keys[one["asset"]], number(one["amount"]), number(message["resource"]["url"].rsplit("/", 1)[1]), one["maxTimeoutSeconds"])


def view(receipt):
    """A receipt for people."""
    q = receipt.quote
    return {"label": LABEL, "quote": str(q.id), "service": NAMES[q.service], "asset": NAMES[q.asset], "price": str(q.amount), "paid": str(receipt.paid), "for": f"report {q.resource}", "transfer": str(receipt.transfer),
            "time": receipt.time, "proves": "the simulation accepted this payment for exactly this quote", "does_not_prove": "that anybody paid, signed or received anything"}


def story():
    """(what happens, in words, and the state after it) for one made-up payer with 5,000 TEST who allows 1,000 in all and 600 at once."""
    p, s = Permission(7, 9, 600, 200), State(5_000, 0, 1_000)
    first, second, dear = Quote(1, 7, 9, 250, 42, 100), Quote(2, 7, 9, 900, 43, 100), Quote(3, 7, 9, 600, 44, 100)
    ask = lambda q, transfer, **other: Request(**{"quote": q, "pay_to": q.service, "asset": q.asset, "paid": q.amount, "transfer": transfer, "now": 10, "agreed": True} | other)
    for words, event in (("The service is asked for report 42 before it was paid", ("deliver", first)), ("Pay 250, but the payer did not agree", ("pay", ask(first, 500, agreed=False))), ("Pay 250 for report 42", ("pay", ask(first, 501))),
                         ("Hand over report 42", ("deliver", first)), ("Hand over report 42 once more", ("deliver", first)), ("Pay for the same quote again", ("pay", ask(first, 502))), ("Pay 900 for report 43", ("pay", ask(second, 503))),
                         ("Pay 600 for report 44", ("pay", ask(dear, 504))), ("Pay 250 for report 45", ("pay", ask(Quote(4, 7, 9, 250, 45, 100), 505)))):
        reason = act(p, s, event)
        yield words, reason, s.numbers(), list(s.receipts)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("demo", "record"))
    if parser.parse_args().what == "record":
        return print(json.dumps(record(), indent=1))
    print(f"Everything here is {LABEL}. No money, no key, no network.\n\nThe quote, as an x402 message:\n{json.dumps(as_x402(Quote(1, 7, 9, 250, 42, 100)), indent=1)}\n\nThe payer has 5,000 TEST, allows 600 at once and 1,000 in all.\n")
    for words, reason, (payer, service, left, *_), receipts in story():
        print(f"{'done   ' if reason == 0 else 'refused'}  {words}{'' if reason == 0 else ': ' + REASONS[reason]}\n         payer {payer:,}  service {service:,}  permission left {left:,}")
    print(f"\nThe first receipt:\n{json.dumps(view(receipts[0]), indent=1)}")


if __name__ == "__main__":
    main()
