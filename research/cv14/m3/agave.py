"""Compare the bank's program runs with a real, freshly started, loopback-only Agave 4.5.2.

    PYTHONPATH=.:sdk/python python -B -m research.cv14.m3.agave --validator PATH --output NEW_FOLDER

It uses M2's local chain: unsigned transactions, simulated only, no other network.
"""
import argparse
import hashlib
import json
from pathlib import Path

from research.cv14.m1.replay import touched
from research.cv14.m2.agave import CONFIG, apart, run
from .bank import Bank
from .cases import random_programs, random_runs, scenarios, sequence, stock
from .replay import hashes


def cases(app, programs):
    """The named cases, the random programs, then every step of the series with the accounts it started from."""
    for title, accounts, tx in (*scenarios(app), *random_runs()):
        yield apart(title, accounts, tx)
    accounts, steps = sequence(app)
    bank = Bank(accounts, CONFIG, programs)
    for n, tx in enumerate(steps, 1):
        yield apart(f"step {n}", {k: bank.get(k) for k in touched(tx)}, tx)
        bank.execute(tx)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--validator", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    app, elf = stock()
    programs = {app.program_id: elf, **random_programs()}
    todo = list(cases(app, programs))
    result = run(args.validator, args.output.resolve(), todo, lambda accounts: Bank(accounts, CONFIG, programs), programs)
    result["named_cases"] = {k: v for k, v in result["named_cases"].items() if not k.startswith("random ")}
    result["random_programs"] = {"programs": len(programs) - 1, "runs": len(list(random_runs()))}
    result["schema"] = "crust/cv14-m3-agave-comparison/v1"
    result["program_elf_sha256"] = hashlib.sha256(elf).hexdigest()
    result["validator_sha256"] = hashlib.sha256(Path(args.validator).expanduser().read_bytes()).hexdigest()
    result["source_sha256"] = hashes("agave.py", "../m2/agave.py")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
