"""One small, made-up life of a market, in the exact M27 program inside this process. The terminal shows it step by step.

    python story.py --m34 FOLDER/research/percolator-oracle/m34 --elf PATH/TO/patched-v3.so > story.json

`--m34` is the folder of pull request 1440, which is not merged. After every step all numbers of the program must equal the separate book of that
folder, or this stops. Test tokens in one process: no network, no wallet, no real price.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys

ONE, NAMES = 1_000_000, ("Ada", "Ben")
FEE, ACCOUNT_FEE, MOVE, FUNDING = 5, 0, 1_000, 3_000    # as on Devnet, but for the fee: hundredths of a percent, per slot, per slot, in parts of 10^9
DEPOSITS = [1_000 * ONE, 1_500 * ONE, 100 * ONE, 100 * ONE]


def tell(life):
    steps = []

    def step(what, why=""):
        life.check(what)
        program, book = [life.stored(side) for side in (0, 1)], life.book
        steps.append({"what": what, "why": why, "slot": life.slot, "price": str(life.price), "vault": str(life.field("market.vault")), "fees": str(life.field("market.insurance")),
                      "traders": [{k: str(v) for k, v in row.items()} for row in program],
                      "book": [{"capital": str(r["capital"]), "gain": str(sum(r["gains"].values())), "position": str(r["position"])} for r in book.rows[:2]]})

    def settle():
        for side in life.book.late(life.price):
            life.touch(side)

    step("Ada and Ben put in test dollars", "1,000 and 1,500. Two others put in 100 each and only wait, so the vault holds $200 more.")
    life.trade(0, 1, 10 * ONE)
    step("Ada buys 10 SOL from Ben", "Both pay the fee of 0.05%. The whole value of a position must be covered by money, so nobody can owe more than they put in on the way to a price of zero.")
    life.wait(5, 2, 61 * 10**8)
    step("The price goes to $61", "Nothing is booked yet. Until both accounts are settled, nobody can make a position bigger.")
    settle()
    step("Both accounts are settled", "Ben's loss leaves his money at once. Ada's gain is not money yet.")
    life.trade(1, 0, 4 * ONE)
    step("Ada sells 4 SOL back to Ben", "Both positions get smaller, and both pay the fee.")
    life.wait(8, 4, 595 * 10**7)
    settle()
    step("The price goes to $59.50, and both are settled", "Now Ada loses, and Ben gains.")
    life.trade(1, 0, 6 * ONE)
    step("Ada sells the last 6 SOL to Ben", "Nobody has a position any more.")
    for side in (0, 1):
        if any(life.book.rows[side]["gains"].values()):
            life.take_gain(side)
    step("What was gained becomes money", "The losers had paid it in, so it is there in full.")
    for side in range(4):
        life.withdraw(side, life.book.rows[side]["capital"])
    step("Everybody takes their money out", "Each gets exactly what the separate book says.")
    return steps


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--m34", type=Path, required=True)
    parser.add_argument("--elf", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.m34))
    import economics
    elf = args.elf.read_bytes()
    life = economics.Life(elf, DEPOSITS, 60 * 10**8, "feed", FEE, ACCOUNT_FEE, MOVE, FUNDING)
    steps = tell(life)
    print(json.dumps({"schema": "crust/terminal-story/v1", "label": "local test run, made up", "network": "none", "program": {"name": "M27 v3", "sha256": hashlib.sha256(elf).hexdigest(), "bytes": len(elf)},
                      "runtime": "Solders LiteSVM 0.29.0", "machine": platform.machine(), "rules": {"fee_bps": FEE, "covered": "the whole value of a position"}, "traders": NAMES,
                      "program_steps": len(life.link.rows), "most_compute_units": max(r["units"] for r in life.link.rows), "different": 0, "rounding_left_over": str(life.dust), "steps": steps}, indent=1))


if __name__ == "__main__":
    main()
