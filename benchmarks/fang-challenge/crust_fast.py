"""Runs the compiled replay in ``fast/`` over and over, compares every run with stock Agave 4.5.1, and writes a receipt. See CRUST-FAST.md.

    python3 benchmarks/fang-challenge/crust_fast.py --binary crust-fang-replay --upstream RATTLESNAKE --corpus small --agave rows.txt --agave-costs costs.txt --scratch DIR

Every run is in the receipt, also a slow one. Anything unexpected stops it. The binary is hashed, but only the person who built it knows
that it comes from these sources.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess

import crust_mistakes
from crust_receipt import HERE, ROOT
from verify_upstream import PIN_PATH, require, sha256_file, verify

SOURCES = ("Cargo.lock", "Cargo.toml", "src/bank.rs", "src/corpus.rs", "src/main.rs", "src/sig.rs", "src/state.rs", "src/vm.rs")


NOT_CHECKED = [
    "the shreds of the blocks, and so the block identifiers that headers and certificates name; the corpus does not hold them",
    "the leader schedule: the leader of each slot comes from the index of the corpus, as it does for Fang and Agave in this benchmark",
    "that the corpus lists every account that these blocks touch: one that it does not list counts as one that does not exist",
    "how many bytes of entries a block may have",
    "an epoch boundary, failed transactions, other programs, and any block that is not of this synthetic window",
]


def once(binary, corpus, out, jobs, blocks=None, plain=False, alone=False):
    more = ["--plain-signatures"] * plain + ["--one-by-one"] * alone + (["--blocks", str(blocks)] if blocks else [])
    ran = subprocess.run([binary, corpus, "--jobs", str(jobs), "--out", out, *more], capture_output=True, text=True)
    found = json.loads(out.read_text())
    out.unlink()
    require((ran.returncode == 0) == found["result"]["all_agree"], "an exit code that does not fit")
    return found


def refusal(binary, plain, alone):
    """What stands in for the Python replay when the planted mistakes are tried."""
    def of(folder):
        try:
            found = once(binary, folder, folder.with_suffix(".json"), 1, 1, plain, alone)["result"]
        finally:
            crust_mistakes.shutil.rmtree(folder)
        if "refused" in found:
            return found["refused"]
        block, = found["blocks"]
        return None if block["bank_hash"] == block["footer_bank_hash"] else "another bank hash"
    return of


def receipt(binary, upstream, corpus, agave, agave_costs, scratch, rounds):
    pin = json.loads(PIN_PATH.read_text("utf-8"))["profiles"]["small"]
    reference = json.loads((HERE / "receipts/m1-agave-4.5.1-small-x86_64.json").read_text("utf-8"))
    checked = verify(upstream, corpus, agave, "small")
    require(checked["candidate_rows_sha256"] == reference["rows_sha256"], "not the rows of the recorded Agave run")
    rows = [line.split() for line in agave.read_text("utf-8").splitlines()]
    said = []
    for plain, alone in ((False, False), (True, False), (False, True)):
        crust_mistakes._refusal = refusal(binary, plain, alone)
        said.append(crust_mistakes.run(corpus, scratch, more=crust_mistakes.LATER))
    mistakes, _, one_by_one = said
    require(mistakes == said[1], "another reason with the other way to check signatures")
    require(one_by_one.pop("nothing changed", "") is None and one_by_one.keys() == mistakes.keys() - {"nothing changed"} and all(one_by_one.values()), "a mistake that was accepted block by block")
    require(mistakes.pop("nothing changed", "") is None and len(mistakes) >= 15 and all(mistakes.values()), "a mistake that was accepted")

    runs, first = [], None
    every = os.cpu_count()
    # Each way in turn, so that a slow minute of the machine hits both
    for jobs, plain, alone in [(every, False, False), (every, False, True), (every, True, False)] * rounds + [(1, False, False), (1, False, True)]:
        found = once(binary, corpus, scratch / "run.json", jobs, plain=plain, alone=alone)
        require(found["one_by_one"] == alone and found["eight_lanes"] != plain and found["signatures_asked_again"] == 0, "signatures that were not checked in the way that was asked for")
        first = first or found["result"]
        require(found["result"] == first, "a run with another result")                  # whatever the number of threads and the way to check signatures
        steps, before = {}, 0
        for what, at in found["seconds_until"]:
            steps[what], before = round(at - before, 3), at
        runs.append({"threads": jobs, "blocks": "one by one" if alone else "together", "signatures": "one by one, ed25519-dalek" if plain else "eight lanes", "seconds": round(found["seconds"], 3), "steps": steps})
        print(runs[-1], flush=True)
    blocks = first["blocks"]
    require([[str(b["slot"]), b["bank_hash"], str(b["units"])] for b in blocks] == rows and len(rows) == pin["blocks"], "another slot, bank hash or number of units than Agave")
    require(all(b["bank_hash"] == b["footer_bank_hash"] and b["units"] == b["recorded_units"] and b["blockhash_matches"] for b in blocks), "a block disagrees with the corpus")
    require(sum(b["swaps"] for b in blocks) == pin["transactions"] == sum(b["signatures"] for b in blocks), "another number of swaps")
    require(sum(b["units"] for b in blocks) == pin["expected_total_cu"] and first["accounts_in_books"] == pin["accounts"], "other totals")
    costs = [line.split()[1:5] for line in agave_costs.read_text("utf-8").splitlines() if line.startswith("COST ")]
    require([[str(b[k]) for k in ("slot", "cost", "costliest_account", "swaps")] for b in blocks] == costs, "another cost of a block than Agave")
    limits = {re.search(r"account_cost: (\d+), block_cost: (\d+)", line).groups() for line in agave_costs.read_text("utf-8").splitlines() if line.startswith("COST ")}
    require(limits == {(str(first["most_cost_of_an_account"]), str(first["most_cost_of_a_block"]))}, "other limits than Agave")
    def spread(kind, order):
        found = [r["seconds"] for r in runs if r["threads"] == every and r["signatures"].startswith(kind) and r["blocks"] == order]
        return {"median": statistics.median(found), "least": min(found), "most": max(found)}
    return {
        "schema": "crust/fang-fast-replay/v3",
        "scope": "Crust's compiled reader, interpreter and bank rules on the pinned synthetic 60 blocks, compared with stock Agave 4.5.1",
        "status": "author-reported; no independent review yet",
        "upstream_commit": checked["upstream_commit"], "corpus_artifacts_byte_identical": checked["verified_corpus_artifacts"],
        "agave_rows_sha256": checked["candidate_rows_sha256"], "blocks_same_bank_hash_and_cu_as_agave": len(rows),
        "swaps_executed": pin["transactions"], "failed_swaps": 0, "ed25519_signatures_checked": pin["transactions"],
        "bls_certificates_checked": first["certificates"], "compute_units": pin["expected_total_cu"], "accounts_as_the_formula_says": first["accounts_in_books"],
        "cost_of_every_block_and_its_costliest_account_as_agave_counts_them": True, "agave_costs_sha256": sha256_file(agave_costs),
        "most_cost_of_a_block": first["most_cost_of_a_block"], "most_cost_of_an_account": first["most_cost_of_an_account"],
        "cost_of_blocks": [min(b["cost"] for b in blocks), max(b["cost"] for b in blocks)],
        "refused_mistakes": mistakes, "refused_mistakes_one_by_one": one_by_one, "not_checked": NOT_CHECKED,
        "engine": {"language": "Rust, interpreter, no machine code made at run time", "compiler": subprocess.run(["rustc", "--version"], capture_output=True, text=True, check=True).stdout.strip(),
                   "binary_sha256": sha256_file(binary), "sources_sha256": {f"benchmarks/fang-challenge/fast/{n}": sha256_file(HERE / "fast" / n) for n in SOURCES},
                   "base_commit": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()},
        "host": {"architecture": platform.machine(), "processors": os.cpu_count(), "kind": "shared cloud VM"},
        "all_runs": runs, "seconds_with_all_threads": {"blocks together": spread("eight", "together"), "blocks one by one": spread("eight", "one by one"), "blocks together, plain signatures": spread("one", "together")},
        "timed": "the whole program: reading the files, every check, all swaps and all hashes",
        "timing_is_a_benchmark": False, "comparable": False,
        "crust_executed": True, "fang_executed": False, "network_used": False, "consensus_or_voting": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("binary", "upstream", "corpus", "agave", "agave-costs", "scratch"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.scratch.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(receipt(args.binary.resolve(), args.upstream, args.corpus.resolve(), args.agave, args.agave_costs, args.scratch.resolve(), args.rounds), indent=1) + "\n")
