"""Compares what ``crust_replay.py`` found with the rows of stock Agave 4.5.1 and writes a receipt. See M1-CRUST.md.

    python3 benchmarks/fang-challenge/crust_receipt.py --upstream RATTLESNAKE --corpus small --agave rows.txt --replay replay.json --mistakes mistakes.json

``--agave`` is the list that ``run_agave.sh`` made; its hash has to be the one in the receipt of M1-AGAVE.md. Anything unexpected stops it.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess

from verify_upstream import PIN_PATH, require, sha256_file, verify

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ENGINE = ("benchmarks/fang-challenge/crust_bls.py", "benchmarks/fang-challenge/crust_corpus.py", "benchmarks/fang-challenge/crust_engine.py",
          "benchmarks/fang-challenge/crust_mistakes.py", "benchmarks/fang-challenge/crust_replay.py", "benchmarks/fang-challenge/crust_state.py",
          "research/cv14/m1/bank.py", "research/cv16/bank.py", "research/cv16/instructions.py", "research/cv16/invoke.py", "research/cv16/sbpf.py",
          "research/cv16/syscalls.py", "research/cv17/block_replay.py", "research/cv17/clock_account.py", "research/cv17/compute_budget.py",
          "research/cv17/message.py", "research/cv17/sbpf_v0.py", "research/cv17/syscalls_parity.py", "sdk/python/crust_sdk/app.py")
NOT_CHECKED = [
    "the shreds of the blocks, and so the block identifiers that headers and certificates name",
    "whether a swap was already in a block before the window (the status cache of the parent)",
    "the limits of compute units and of writes per account in a block",
    "the leader schedule: the leader of each slot comes from the index of the corpus",
    "that the corpus lists every account that these blocks touch: one that it does not list counts as one that does not exist",
    "an epoch boundary, failed transactions, other programs, and any block that is not of this synthetic window",
]


def receipt(upstream, corpus, agave, replay, mistakes):
    pin = json.loads(PIN_PATH.read_text("utf-8"))["profiles"]["small"]
    reference = json.loads((HERE / "receipts/m1-agave-4.5.1-small-x86_64.json").read_text("utf-8"))
    checked = verify(upstream, corpus, agave, "small")
    require(checked["candidate_rows_sha256"] == reference["rows_sha256"], "not the rows of the recorded Agave run")
    rows = [line.split() for line in agave.read_text("utf-8").splitlines()]
    blocks = replay["blocks"]
    own = [[str(b["slot"]), b["bank_hash"], str(b["units"])] for b in blocks]
    require(own == rows and len(rows) == pin["blocks"], "another slot, bank hash or number of units than Agave")
    require(all(b["bank_hash"] == b["footer_bank_hash"] and b["units"] == b["recorded_units"] and b["blockhash_matches"] for b in blocks), "a block disagrees with the corpus")
    require(sum(b["swaps"] for b in blocks) == pin["transactions"] == sum(b["signatures"] for b in blocks), "another number of swaps")
    require(sum(b["units"] for b in blocks) == pin["expected_total_cu"] and replay["accounts_in_books"] == pin["accounts"], "other totals")
    require(mistakes.pop("nothing changed", "") is None and len(mistakes) >= 13 and all(mistakes.values()), "a mistake that was accepted")
    return {
        "schema": "crust/fang-m1-crust-replay/v1",
        "scope": "Crust's own reader, signature checks, interpreters and bank rules on the pinned synthetic 60 blocks, compared with stock Agave 4.5.1",
        "status": "author-reported; no independent review yet",
        "upstream_commit": checked["upstream_commit"], "corpus_artifacts_byte_identical": checked["verified_corpus_artifacts"],
        "agave_rows_sha256": checked["candidate_rows_sha256"], "blocks_same_bank_hash_and_cu_as_agave": len(rows),
        "swaps_executed": pin["transactions"], "failed_swaps": 0, "ed25519_signatures_checked": pin["transactions"],
        "bls_certificates_checked": replay["certificates"], "compute_units": pin["expected_total_cu"], "accounts_as_the_formula_says": replay["accounts_in_books"],
        "refused_mistakes": mistakes, "not_checked": NOT_CHECKED,
        "engine": {"language": "Python " + platform.python_version(), "ed25519": "solders", "sources_sha256": {name: sha256_file(ROOT / name) for name in ENGINE},
                   "base_commit": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()},
        "host": {"architecture": platform.machine(), "processors": os.cpu_count(), "kind": "shared cloud VM", "workers": replay["jobs"]},
        "seconds_of_this_run": replay["seconds"], "timing_is_a_benchmark": False, "comparable": False,
        "crust_executed": True, "fang_executed": False, "network_used": False, "consensus_or_voting": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("upstream", "corpus", "agave", "replay", "mistakes"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(receipt(args.upstream, args.corpus, args.agave, json.loads(args.replay.read_text()), json.loads(args.mistakes.read_text())), indent=1))
