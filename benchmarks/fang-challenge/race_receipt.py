"""Makes the receipt of a race from the lines that race.py wrote. It runs no engine. See RACE.md.

    python3 benchmarks/fang-challenge/race_receipt.py --upstream RATTLESNAKE --files DIR --logs DIR --rows rows.txt --bin DIR --crust FILE --out receipts/NAME.json
"""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import statistics

import race
from crust_mistakes import LATER
from crust_fast import NOT_CHECKED
from crust_receipt import HERE
from verify_upstream import require, sha256_file, verify

WHY_NOT = [
    "Crust knows only the two programs of this window and stops at anything else; Fang and Agave are general engines",
    "Fang ran without its proved checker (RS_CHECKED=0), because Rattle was not built here. By the authors' own measurement the checker costs nothing that can be seen",
    "Crust reads the state of the start on its clock and compares the accounts at the end on it; for Fang and Agave both lie outside",
    "with all blocks at hand, Crust does each step for the whole window before the next step; the others keep to blocks, up to 64 ahead",
]


def summary(rows):
    """Of the runs of one engine."""
    seconds = sorted(r["seconds"] for r in rows)
    return {"rounds": len(rows), "setting": rows[0]["setting"], "median_seconds": statistics.median(seconds), "least": seconds[0], "most": seconds[-1],
            "median_seconds_from_start_to_exit": statistics.median(r["seconds_from_start_to_exit"] for r in rows), "most_peak_mb": max(r["peak_mb"] for r in rows)}


def compare(rows):
    """Summaries, and for each pair of engines the ratios within the rounds. Every counted run has to be right."""
    require(rows and all(r["right"] and r["exit"] == 0 for r in rows), "a round that failed or came to another result")
    by = {e: {re.fullmatch(r"(?:alone-)?race-(\d+)-\w+", r["name"])[1]: r for r in rows if r["engine"] == e} for e in race.TRIED}
    require(len({frozenset(b) for b in by.values()}) == 1 and sum(map(len, by.values())) == len(rows), "an engine without all rounds")
    require(all(len({json.dumps(r["setting"]) for r in b.values()}) == 1 for b in by.values()), "an engine with two settings")
    ratios = {}
    for slow, fast in (("agave", "crust"), ("fang", "crust"), ("agave", "fang")):
        each = sorted(by[slow][n]["seconds"] / by[fast][n]["seconds"] for n in by[slow])
        ratios[f"{slow} / {fast}"] = {"median": round(statistics.median(each), 2), "least": round(each[0], 2), "most": round(each[-1], 2)}
    return {e: summary(list(b.values())) for e, b in by.items()}, ratios


def mistakes(logs, engine, before=""):
    found = {}
    for what in ("signature", "transaction", "entry", "order", "certificate", "bankhash", "account"):
        text = (logs / f"{before}mistake-{engine}-{what}.txt").read_text("utf-8")
        said = re.findall(r"^WRONG (.*)$", text, re.M)
        require(len(said) == 1 and "RIGHT" not in text, f"{engine} did not refuse: {what}")
        found[what] = said[0]
    return found


def later(logs, engine, before):
    """What the engine says to the two mistakes that only the rules about earlier blocks and the limits of a block catch."""
    found = {}
    for n, what in enumerate(LATER):
        text = (logs / f"{before}mistake-{engine}-later-{n}.txt").read_text("utf-8")
        said = re.findall(r"^(?:WRONG|refused:) (.*)$", text, re.M)
        require(len(said) == 1 and "RIGHT" not in text and "all agree" not in text, f"{engine} did not refuse: {what}")
        found[what] = said[0]
    return found


def processor():
    return next(line.split(":", 1)[1].strip() for line in open("/proc/cpuinfo") if line.startswith("model name"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("upstream", "files", "logs", "rows", "bin", "crust", "out"):
        p.add_argument(f"--{name}", type=Path, required=True)
    o = p.parse_args()
    checked = verify(o.upstream, o.files / "small", o.rows, "small")
    lanes = {}
    for name, alone in (("all blocks at hand", False), ("one block at a time", True)):
        o.one_by_one = alone
        engines, ratios = compare(race.runs(o, "race"))
        lanes[name] = {
            "engines": engines, "ratios_within_rounds": ratios, "all_runs": {k: race.runs(o, k) for k in ("tune", "warm-up", "race")},
            "refused_mistakes": {e: ({} if e == "crust" else mistakes(o.logs, e, "alone-" * alone)) | later(o.logs, e, "alone-" * alone) for e in race.TRIED},
        }
    own = json.loads((HERE / "receipts/crust-fast-one-by-one-small-x86_64.json").read_text("utf-8"))
    program = sha256_file(o.crust)
    result = {
        "schema": "crust/fang-race/v2", "status": "author-reported; no independent review yet",
        "scope": "Crust, Fang without its proved checker, and stock Agave 4.5.1 on the pinned synthetic 60 blocks, in turns on one machine",
        "upstream_commit": checked["upstream_commit"], "corpus_artifacts_byte_identical": checked["verified_corpus_artifacts"], "agave_rows_sha256": checked["candidate_rows_sha256"],
        "every_counted_run": {"bank_hashes": race.BLOCKS, "swaps": race.SWAPS, "compute_units": race.UNITS, "accounts_as_the_formula_says": race.ACCOUNTS},
        "comparable": False, "why_not_comparable": WHY_NOT, "not_checked_by_crust": NOT_CHECKED,
        "lanes": lanes,
        "one_block_at_a_time": "a block is read only after the hash of the one before is compared: ONE_BY_ONE=1 for Fang and Agave, --one-by-one for Crust",
        "clock": "each engine's own: Fang and Agave from asking for the first block to the last hash compared, Crust from the start of the program to all accounts compared",
        "programs_sha256": {"crust": program, "fang": sha256_file(o.bin / "fang"), "agave": sha256_file(o.bin / "agave")},
        "crust_program_is_the_one_of_the_receipt_before": program == own["engine"]["binary_sha256"], "crust_sources_sha256": own["engine"]["sources_sha256"],
        "fang_checker": "not built, not linked, RS_CHECKED=0", "graphics_card": False,
        "host": {"architecture": platform.machine(), "processor": processor(), "processors": os.cpu_count(), "kind": "shared cloud VM", "kernel": platform.release()},
        "network_used": False, "consensus_or_voting": False,
    }
    o.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({n: [l["engines"], l["ratios_within_rounds"]] for n, l in lanes.items()}, indent=1))


if __name__ == "__main__":
    main()
