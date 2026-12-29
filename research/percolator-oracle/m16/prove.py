"""Proves the rules of gated_observation.crust on its compiled bytes, then removes each check of ``observe``.

    PYTHONPATH=. python3 research/percolator-oracle/m16/prove.py        # needs z3-solver 5.5.0
"""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import re

import z3

from verify.program import prove_program

SOURCE = (Path(__file__).resolve().parent / "gated_observation.crust").read_text(encoding="utf-8")


def without_each_check():
    """(the check, the source without it) for every ``require`` in ``observe`` and ``check_fresh``."""
    start = SOURCE.index("instruction observe(")
    for found in re.finditer(r"    require (.+);\n", SOURCE[start:]):
        yield found[1], SOURCE[:start + found.start()] + SOURCE[start + found.end():]


def still_proved(source):
    """Not the number of counterexamples: on a busy machine the search for one can reach the prover's time limit."""
    return prove_program(source)["status"] == "proved"


def run():
    result = prove_program(SOURCE)
    if result["status"] != "proved" or result["bytes"]["status"] != "proved" or any(r["status"] != "proved" for r in result["rules"]):
        raise SystemExit(json.dumps(result, indent=2, default=str))
    checks, sources = zip(*without_each_check())
    with ProcessPoolExecutor() as pool:
        removed = [{"without": check, "still_proved": holds} for check, holds in zip(checks, pool.map(still_proved, sources))]
    return {"schema": "crust/fictional-gated-observation/v1", "source_sha256": result["source_sha256"], "elf_sha256": result["elf_sha256"],
            "elf_bytes": result["elf_bytes"], "z3_version": z3.get_version_string(), "compiled_byte_check": result["bytes"]["status"],
            "rules_proved": len(result["rules"]), "removed_checks": removed,
            "price_truth_established": False, "clock_truth_established": False, "provider_authenticated": False,
            "live_data": False, "market_integration": False, "percolator_parity": False}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
