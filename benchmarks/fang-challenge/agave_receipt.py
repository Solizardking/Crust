"""Reads what stock Agave 4.5.1 said about the pinned 60 blocks and writes a receipt. It runs nothing. See M1-AGAVE.md.

    python -B agave_receipt.py --upstream RATTLESNAKE --corpus small --logs LOGS --program bin/agave > receipts/NAME.json

LOGS holds rows.txt and recorded.txt of the run that wrote the hashes down, round-N.txt of the runs that compared them, mistake-NAME.txt of
the planted mistakes, and good.txt and forged.txt. Anything that is missing or unexpected stops it.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import statistics

from verify_upstream import PIN_PATH, require, sha256_file, verify

MISTAKES = {"signature": "the chain of hashes is broken", "transaction": "signatures: SignatureFailure", "entry": "the chain of hashes is broken",
            "order": "the chain of hashes is broken", "certificate": "InvalidRewardCerts", "bankhash": "bank hash: the footer says", "account": "bank hash: the footer says"}


def finished(text, blocks, swaps, accounts, compared, units=None):
    """A run that came to its end: milliseconds and memory. Every swap has worked and every account holds what the formula says."""
    require("WRONG" not in text, "the run found a mistake")
    require(f"BOOKS {accounts} accounts hold exactly what the list says" in text, "the accounts were not compared")
    said = f"RIGHT {blocks} bank hashes and the compute units of every block are those of the window; " if compared else f"RECORDED {blocks} bank hashes; "
    require(f"{said}{swaps} transactions, 0 of them failed" in text, "the blocks were not compared" if compared else "the blocks were not recorded")
    found = re.findall(r"^RESULT (.*)$", text, re.M)
    require(len(found) == 1, "not one result")
    result = json.loads(found[0])
    require((result["engine"], result["blocks"]) == ("agave", blocks) and units in (None, result["compute_units"]), "another engine or other work")
    return {"milliseconds": result["ms"], "most_memory_mb": result["most_memory_mb"]}


def refused(text, reason):
    """A run that stopped at the planted mistake and for the reason that belongs to it."""
    lines = re.findall(r"^WRONG (.*)$", text, re.M)
    require(len(lines) == 1 and reason in lines[0] and "BOOKS" not in text and "RIGHT" not in text, "the mistake was not refused as expected")
    return lines[0]


def receipt(upstream, corpus, logs, program):
    pin = json.loads(PIN_PATH.read_text("utf-8"))["profiles"]["small"]
    size = pin["blocks"], pin["transactions"], pin["accounts"]
    checked = verify(upstream, corpus, logs / "rows.txt", "small")
    read = lambda name: (logs / f"{name}.txt").read_text("utf-8")                                                   # noqa: E731
    names = sorted((p.stem for p in logs.glob("round-*.txt")), key=lambda name: int(name[6:]))
    require(len(names) >= 4, "fewer than four compared rounds")
    rounds = [finished(read("recorded"), *size, False, pin["expected_total_cu"])] + [finished(read(name), *size, True, pin["expected_total_cu"]) for name in names]
    finished(read("good"), 3, 52500, pin["accounts"], False)
    times = [r["milliseconds"] for r in rounds]
    return {
        "schema": "crust/fang-m1-agave-reference/v1",
        "scope": "stock Agave 4.5.1 from the pinned upstream replay program, on the pinned synthetic 60 blocks. No Crust code and no Fang code ran",
        "upstream_commit": checked["upstream_commit"], "corpus_artifacts_byte_identical": checked["verified_corpus_artifacts"],
        "blocks_same_state_hash_and_cu": checked["state_cu_rows_match"], "transactions": pin["transactions"], "failed_transactions": 0,
        "compute_units": pin["expected_total_cu"], "accounts_as_the_formula_says": pin["accounts"], "rows_sha256": checked["candidate_rows_sha256"],
        "program_sha256": sha256_file(program),
        "refused_mistakes": {**{name: refused(read(f"mistake-{name}"), reason) for name, reason in MISTAKES.items()},
                             "forged signature that every hash fits": refused(read("forged"), MISTAKES["transaction"])},
        "host": {"architecture": platform.machine(), "processors": os.cpu_count(), "kind": "shared cloud VM", "agave_threads": 3, "signature_threads": 3},
        "rounds": rounds, "median_milliseconds": statistics.median(times), "spread_milliseconds": [min(times), max(times)],
        "crust_executed": False, "fang_executed": False, "comparable": False, "network_used": False, "consensus_or_voting": False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("upstream", "corpus", "logs", "program"):
        p.add_argument(f"--{name}", required=True, type=Path)
    print(json.dumps(receipt(**vars(p.parse_args())), indent=1))


if __name__ == "__main__":
    main()
