"""How long the command line takes, one run after another on a quiet machine. Prints JSON.

    python release/triage/timing.py NAME=TREE [NAME=TREE ...]

With more trees, every round runs each of them once and the order turns, so a slow minute hits all of them. Cold: the folder of compiled Python files is new
for that run. Warm: it is filled. The disk cache of the system is warm in both. Nothing is thrown away.
"""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

PROGRAM = "examples/programs/piggy_bank.crust"
COMMANDS = {
    "crust --version": (["--version"], 20), "crust --help": (["--help"], 20), "crust check": (["check", PROGRAM], 15),
    "crust program, compile only": (["program", PROGRAM, "--no-proof", "--out-dir", "{out}"], 10),
    "crust program, with all proofs": (["program", PROGRAM, "--out-dir", "{out}"], 3),
}
COLD = 4


def once(tree, arguments, cache):
    with tempfile.TemporaryDirectory() as new:
        call = [sys.executable, "-m", "crustcli", *(a.replace("{out}", new) for a in arguments)]
        start = time.perf_counter()
        got = subprocess.run(call, cwd=tree, env=os.environ | {"PYTHONPATH": f"{tree}:{tree}/sdk/python", "PYTHONPYCACHEPREFIX": str(cache)}, capture_output=True)
        took = time.perf_counter() - start
    if got.returncode:
        sys.exit(f"{' '.join(call)} ended with {got.returncode}: {got.stderr.decode()[-500:]}")
    return round(took * 1000, 1)


def summary(times):
    s = sorted(times)
    return {"runs": len(s), "least_ms": s[0], "p50_ms": s[len(s) // 2], "p95_ms": s[min(len(s) - 1, round(len(s) * 0.95))], "most_ms": s[-1]}


def main(names):
    trees = {n: str(Path(p).resolve()) for n, p in (a.split("=", 1) for a in names)}
    got = {n: {c: {"cold": [], "warm": []} for c in COMMANDS} for n in trees}
    with tempfile.TemporaryDirectory() as caches:
        for command, (arguments, runs) in COMMANDS.items():
            for turn in range(COLD if runs > 4 else 2):
                for n in list(trees)[turn % len(trees):] + list(trees)[:turn % len(trees)]:
                    got[n][command]["cold"].append(once(trees[n], arguments, tempfile.mkdtemp(dir=caches)))
            for n in trees:
                once(trees[n], arguments, Path(caches) / n)
            for turn in range(runs):
                for n in list(trees)[turn % len(trees):] + list(trees)[:turn % len(trees)]:
                    got[n][command]["warm"].append(once(trees[n], arguments, Path(caches) / n))
    print(json.dumps({
        "python": sys.version.split()[0], "cores": os.cpu_count(), "load_at_the_end": round(os.getloadavg()[0], 2),
        "most_memory_of_one_process_mib": round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024),
        "commits": {n: subprocess.run(["git", "-C", p, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip() for n, p in trees.items()},
        "times": {n: {c: {k: summary(v) for k, v in kinds.items()} for c, kinds in commands.items()} for n, commands in got.items()},
    }, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
