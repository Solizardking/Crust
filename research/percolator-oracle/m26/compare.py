"""Shows that the sBPF v3 file of the wrapper does what the v0 file of M24 did, byte for byte.

    python compare.py PATH/TO/v3/percolator_prog.so [--seed 26] [--runs 600]

It uses M24's model and its LiteSVM comparison unchanged, with the new file. Then it repeats the 27 transactions of M24's Agave run: the same
errors and the same account bytes. Only the compute units may differ, and they are reported.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("m24_compare", HERE.parent / "m24" / "compare.py")
m24 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m24)
V3 = {"sha256": "ac0907b074dc992508bb04e1efafd10f2ef2c84891cddbb385e1908539b7627a", "bytes": 1_354_568, "sbpf": 3,
      "tools": "cargo-build-sbf 4.6.0, platform tools v1.58, --arch v3, the wrapper's own Cargo.lock"}


def known(path):
    elf = Path(path).read_bytes()
    if (m24.sha(elf), len(elf), elf[48]) != (V3["sha256"], V3["bytes"], 3):
        raise SystemExit(f"not the v3 file of this milestone: {m24.sha(elf)}")
    return elf


def repeat(elf, receipt):
    """M24's own ``repeat``, but the units are collected and not compared."""
    seen = []
    rows = [dict(tx) for tx in receipt["transactions"]]
    for tx in rows:
        tx["units"] = Any(seen)
    m24.repeat(elf, {**receipt, "transactions": rows})
    return [{"name": tx["name"], "v0_units": tx["units"], "v3_units": units} for tx, units in zip(receipt["transactions"], seen, strict=True)]


class Any(int):
    """Equal to every number, and keeps the numbers it was compared with."""
    def __new__(cls, seen):
        made = super().__new__(cls, 0)
        made.seen = seen
        return made

    def __eq__(self, other):
        self.seen.append(other)
        return True

    __hash__ = None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("elf")
    parser.add_argument("--seed", type=int, default=26)
    parser.add_argument("--runs", type=int, default=600)
    args = parser.parse_args()
    elf = known(args.elf)
    units = repeat(elf, json.loads((HERE.parent / "m24" / "agave-receipt.json").read_text()))
    print(json.dumps({"schema": "crust/percolator-oracle-m26-v3/v1", "elf": V3, "runtime": f"Solders LiteSVM {m24.solders.__version__}", "seed": args.seed,
                      "m24_transactions_repeated": len(units), "units": units, "random": m24.random_runs(elf, args.runs, 60, args.seed)}, indent=1))


if __name__ == "__main__":
    main()
