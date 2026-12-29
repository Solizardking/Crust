"""Race a program against the five contenders on the cases it answers correctly.

    KOVA_REPO=/path/to/kova python3 enter.py --kova /path/to/kova --cq /path/to/cq --repeats 5 > receipt.json

Contenders are built by Kova's harness from its pins. Inputs, answers and timing come from it too:
user plus system CPU time, one CPU, output discarded, programs taking turns. This is a partial race.
It gives no 38-case score, and it says so.
"""
import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from statistics import geometric_mean, median

import run_race  # noqa: F401  (adds the harness to sys.path)
from build_vs_run import builds, checks, measure
from scoreboard_inputs import digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kova", required=True, type=Path)
    parser.add_argument("--cq", required=True, type=Path)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--time", nargs="+", default=None, metavar="NAME", help="time only these contenders; jq still checks answers")
    options = parser.parse_args()
    builds.KOVA = options.kova.resolve()
    builds.CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=builds.CACHE) as name:
        work, programs = Path(name), {"cq": [str(options.cq.resolve())]}
        stdout = os.dup(1)
        os.dup2(2, 1)  # build chatter goes to stderr
        for contender in [n for n in builds.SUITES["kjq"] if not options.time or n in ("jq", *options.time)]:
            builds.prepare(work, contender)
            programs[contender], _ = builds.build(work, contender)
        with checks.one_cpu():
            cases = checks.filters(work)
            want = {k: checks.answer(programs["jq"], c) for k, c in cases.items() if k != "defs"}
            entered = [k for k in want if checks.answer(programs["cq"], cases[k]) == want[k]]
            for key in entered:
                for contender, command in programs.items():
                    got = checks.answer(command, cases[key])
                    # gojq keeps no key order, so the harness also lets it match `jq -S`.
                    assert got == want[key] or (contender == "gojq" and got == checks.answer([*programs["jq"], "-S"], cases[key])), \
                        (contender, key)
            times, names = {k: {} for k in entered}, [n for n in programs if n == "cq" or not options.time or n in options.time]
            for row in times.values():
                row.update({n: [] for n in names})
            for _ in range(options.repeats):
                for key in entered:
                    for contender in names:
                        run = measure.timed_run("kjq", programs[contender], cases[key], None)
                        times[key][contender].append(round(run["seconds"], 5))
                    names = names[1:] + names[:1]
        if options.time:
            programs = {n: c for n, c in programs.items() if n in ("cq", *options.time)}
        sha = {n: digest(c[0]) for n, c in programs.items()}
        os.dup2(stdout, 1)
    medians = {k: {n: median(v) for n, v in row.items()} for k, row in times.items()}
    print(json.dumps({
        "schema": "crust/cq-race38-partial/v1", "date": datetime.now(timezone.utc).date().isoformat(),
        "scope": f"partial: CQ answers {len(entered)} of {len(cases)} cases, so it has no score in the full race",
        "cpu": next(line.split(":")[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                    if line.startswith("model name")),
        "repeats": options.repeats, "cases_total": len(cases), "cq_correct": entered,
        "median_cpu_seconds": medians,
        "geometric_mean_of_entered_cases": {n: round(geometric_mean(medians[k][n] for k in entered), 5) for n in programs},
        "samples": times, "binaries_sha256": sha}, indent=2))


if __name__ == "__main__":
    main()
