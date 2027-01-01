"""Negative controls: each broken variant must be refused, and the original proved.

    PYTHONPATH=sdk/python python3 check_broken.py

Exit code 0 means the original proved and every variant was refused for the
reason it was written to break.
"""
from pathlib import Path

from crust_sdk import NotProved, prove

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE / "pool_accounting.crust"

# Each variant removes or changes one guard, so one family of rules must fail.
VARIANTS = {
    "broken_reserves_drained.crust": ("always x > 0 && y > 0", "withdraw"),
    "broken_open_without_minimum.crust": ("always x > 0 && y > 0", "open"),
    "broken_dilution_round_up.crust": ("ensure pool.shares * old(pool.x)", "deposit"),
}


def rules_broken(receipt):
    return [r for r in receipt["rules"] if r.get("status") != "proved"]


def run():
    original = prove(ORIGINAL)
    print(f"original      PROVED   {len(original.receipt['rules'])} rules, {len(original.elf)} bytes")
    failures = []
    for name, (needle, instruction) in VARIANTS.items():
        try:
            build = prove(HERE / name)
        except NotProved as broken:
            broken_rules = rules_broken(broken.receipt)
            text = " | ".join(f'{r.get("instruction")}: {r.get("rule")}' for r in broken_rules)
            hit = any(needle in str(r.get("rule", "")) for r in broken_rules)
            print(f"{name:38} REFUSED  {len(broken_rules)} rule(s) broken, mentions {instruction}: {hit}")
            if not hit:
                print(f"  unexpected: {text}")
                failures.append(name)
        else:
            print(f"{name:38} PROVED   <- unexpected, this variant should be refused")
            failures.append(name)
    print()
    print("negative controls behave as intended" if not failures else f"UNEXPECTED: {failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(run())
