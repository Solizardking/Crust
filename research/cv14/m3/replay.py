"""Run programs in the local bank and in LiteSVM, and compare complete state.

    PYTHONPATH=.:sdk/python python -B -m research.cv14.m3.replay
"""
from collections import Counter
import hashlib
import json
from pathlib import Path

from research.cv14.m1.bank import Config, describe
from research.cv14.m1.reference import SOLDERS, Reference, key
from research.cv14.m1.replay import RENT, compare, touched
from .bank import Bank
from .cases import STOCK, random_programs, random_runs, scenarios, sequence, stock

HERE = Path(__file__).resolve().parent
CONFIG = Config(5000, RENT)
SOURCES = ("bank.py", "sbpf.py", "cases.py", "../m1/bank.py", "../m1/rules.crust", "../m2/bank.py", "../../cv11/bin.crust")
RESTART = 150


def hashes(*more):
    return {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in (*SOURCES, *more)}


def pair(accounts, programs):
    accounts = {k: a for k, a in accounts.items() if a.lamports}
    reference = Reference(accounts)
    for k, elf in programs.items():
        reference.vm.add_program(key(k), elf)
    return Bank(accounts, CONFIG, programs), reference


def report():
    app, elf = stock()
    programs, others, named, seen = {app.program_id: elf}, random_programs(), {}, Counter()
    for title, accounts, tx in scenarios(app):
        named[title] = describe(compare(*pair(accounts, programs), tx, set(accounts) | touched(tx)))
    for title, accounts, tx in random_runs():
        used = {i.program_id: others[i.program_id] for i in tx.instructions}
        seen[compare(*pair(accounts, used), tx, set(accounts)).status] += 1

    accounts, steps = sequence(app)
    keys = set(accounts).union(*map(touched, steps))
    (bank, reference), digests, outcomes = pair(accounts, programs), [], Counter()
    for n, tx in enumerate(steps, 1):
        outcomes[compare(bank, reference, tx, keys).status] += 1
        digests.append(bank.digest())
        if n == RESTART:
            saved = json.dumps(bank.snapshot())
    again = Bank.restore(json.loads(saved))
    for tx, want in zip(steps[RESTART:], digests[RESTART:], strict=True):
        again.execute(tx)
        if again.digest() != want:
            raise AssertionError("the restored bank took another path")
    return {
        "schema": "crust/cv14-m3-program-comparison/v1", "interface": Bank.schema, "config": vars(CONFIG),
        "reference": {"name": "LiteSVM", "solders": SOLDERS}, "source_sha256": hashes("replay.py", "../m1/reference.py"),
        "program": {"source": STOCK.name, "elf_sha256": hashlib.sha256(elf).hexdigest(), "bytes": len(elf)},
        "compared_fields": ["status", "error", "fee", "units", "lamports", "data", "owner", "executable"],
        "cases": named, "random_programs": {"programs": len(others), "runs": sum(seen.values()), "outcomes": dict(sorted(seen.items())),
                                            "elf_sha256": hashlib.sha256(b"".join(others.values())).hexdigest()},
        "sequence": {"transactions": len(steps), "accounts_compared_after_each": len(keys), "outcomes": dict(sorted(outcomes.items())),
                     "restored_after": RESTART, "restored_run_matches": True, "final_state_sha256": digests[-1]},
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
