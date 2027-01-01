"""Paired end-to-end race: whole processes, same file, same captured output.

    python3 race_native.py --cq /path/cq --jq /usr/bin/jq --rounds 25 > receipt.json

The 100,000-item fixture is byte-identical to the one in ../receipt.json.
Tools without a path are listed as not run, never as losses.
"""
import argparse
import hashlib
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OTHERS = ("jq", "gojq", "jaq", "bjq", "kjq")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(command, want):
    began = time.perf_counter()
    child = subprocess.Popen(command, stdout=subprocess.PIPE)
    output = child.stdout.read()
    _, status, usage = os.wait4(child.pid, 0)
    wall = time.perf_counter() - began
    child.returncode = os.waitstatus_to_exitcode(status)
    child.stdout.close()
    if child.returncode or output != want:
        raise SystemExit(f"{command[0]}: wrong result {output!r}")
    return {"cpu_ms": round(1000 * (usage.ru_utime + usage.ru_stime), 3), "wall_ms": round(1000 * wall, 3)}


def summary(rows):
    out = {}
    for key in ("cpu_ms", "wall_ms"):
        quarters = statistics.quantiles([r[key] for r in rows], n=4)
        out[key] = {"median": round(quarters[1], 3), "q1": round(quarters[0], 3), "q3": round(quarters[2], 3)}
    return {**out, "samples": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cq", required=True, type=Path)
    parser.add_argument("--hybrid-library", type=Path, help="library from ../build.py, for the before/after lane")
    for name in OTHERS:
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--sizes", type=int, nargs="+", default=[1000, 100000, 1000000])
    parser.add_argument("--rounds", type=int, default=25)
    options = parser.parse_args()
    if options.rounds < 15:
        parser.error("final timing needs at least 15 rounds")
    tools = {"cq-native": [str(options.cq.resolve()), "add"]}
    if options.hybrid_library:
        tools["cq-hybrid"] = [sys.executable, str(HERE.parent / "cq.py"), "--library",
                              str(options.hybrid_library.resolve()), "add"]
    for name in OTHERS:
        if getattr(options, name):
            tools[name] = [str(getattr(options, name).resolve()), "add"]
    cpu = next(line.split(":")[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    result = {"schema": "crust/cq-native-race/v1", "query": "add",
              "lane": "specialized: cq-native parses and sums in one pass and supports only this query; jq is a general engine",
              "scope": "flat arrays of nonnegative integers below 2^53; not general jq compatibility",
              "machine": {"cpu": cpu, "cores": os.cpu_count(), "kernel": platform.release()},
              "rounds": options.rounds, "not_run": [n for n in OTHERS if not getattr(options, n)],
              "binaries_sha256": {n: sha(c[0]) for n, c in tools.items() if n != "cq-hybrid"}, "fixtures": []}
    with tempfile.TemporaryDirectory(prefix="cq-race-") as temp:
        for size in options.sizes:
            rng = random.Random(20261225)
            data = [rng.randrange(10000) for _ in range(size)]
            path = Path(temp) / f"{size}.json"
            path.write_text(json.dumps(data, separators=(",", ":")) + "\n")
            want, rows = f"{sum(data)}\n".encode(), {name: [] for name in tools}
            for name in tools:
                run([*tools[name], str(path)], want)  # warm the page cache; not recorded
            for index in range(options.rounds):
                order = list(tools)
                random.Random(index).shuffle(order)
                for name in order:
                    rows[name].append(run([*tools[name], str(path)], want))
            medians = {n: statistics.median(r["cpu_ms"] for r in v) for n, v in rows.items()}
            result["fixtures"].append({
                "items": size, "bytes": path.stat().st_size, "sha256": sha(path), "expected": sum(data),
                "cpu_ratio_to_cq_native": {n: round(m / medians["cq-native"], 1) for n, m in medians.items()},
                "implementations": {n: summary(v) for n, v in rows.items()}})
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
