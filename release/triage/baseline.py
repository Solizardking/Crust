#!/usr/bin/env python3
"""Runs the test files under research/ and tests/, one process per file and without a network but loopback, and writes down what each one said.

    python3 release/triage/baseline.py TREE OUT.json [--jobs 4] [--only PREFIX ...]       (Linux; TREE is a clean clone of one commit)

A file that did not pass is listed with its last line, and a test that was skipped is counted as skipped. Nothing is retried.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time


#: Sets the loopback device to up (SIOCSIFFLAGS, IFF_UP) in the new network namespace, then becomes the test.
LOOPBACK = "import fcntl,os,socket,struct,sys; fcntl.ioctl(socket.socket(), 0x8914, struct.pack('16sH14x', b'lo', 1)); os.execvp(sys.argv[1], sys.argv[1:])"


def run(tree, file, limit):
    folder = file.parent
    how = [".".join((*folder.parts, file.stem))] if re.search(r"from (research)?\.", (tree / file).read_text()) else ["discover", "-s", str(folder), "-p", file.name]
    # A file without a TestCase is written for pytest.
    tool = "unittest" if "TestCase" in (tree / file).read_text() else "pytest"
    how = how if tool == "unittest" else ["-q", "-p", "no:cacheprovider", str(file)]
    start = time.monotonic()
    env = {**os.environ, "PYTHONPATH": ".:sdk/python:" + os.environ.get("PYTHONPATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        got = subprocess.run(["unshare", "-rn", sys.executable, "-c", LOOPBACK, sys.executable, "-B", "-m", tool, *how], cwd=tree, env=env, capture_output=True, text=True, timeout=limit)
        if tool == "pytest":
            got.stderr = re.sub(r"(?m)^(?:=+ )?(?:(\d+) failed, )?(\d+) passed.*$", r"Ran \2 tests\n\nOK", got.stdout) if not got.returncode else got.stdout + got.stderr
        said = got.stderr.strip().splitlines() or ["said nothing"]
        ran, last = re.search(r"^Ran (\d+) tests?", got.stderr, re.M), said[-1]
        count = lambda word: int(m[1]) if (m := re.search(rf"{word}=(\d+)", last)) else 0  # noqa: E731
        tests, skipped = int(ran[1]) if ran else 0, count("skipped")
        # A file where nothing ran, or everything was skipped, did not pass.
        result = "failed" if got.returncode or not ran else "not run" if tests == skipped else "passed"
        why = [] if result == "passed" else sorted({re.sub(r"/\S*/", "", x)[:160] for x in said if re.match(r"(\w+\.)*\w*(Error|Exception|Refused|SkipTest)\b|(unittest|FAIL|ERROR)\b", x)})[:6]
    except subprocess.TimeoutExpired:
        tests, skipped, result, why = 0, 0, "not finished", [f"stopped after {limit} s"]
    return {"file": str(file), "result": result, "tests": tests, "skipped": skipped, "seconds": round(time.monotonic() - start, 1), "why": why}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tree", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--limit", type=int, default=900)
    parser.add_argument("--only", nargs="*", default=["research/", "tests/"])
    args = parser.parse_args()
    files = sorted(f.relative_to(args.tree) for p in ("test_*.py", "test.py") for top in ("research", "tests") for f in (args.tree / top).rglob(p) if str(f.relative_to(args.tree)).startswith(tuple(args.only)))
    with ThreadPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(lambda f: run(args.tree, f, args.limit), files))
    count = {r: sum(x["result"] == r for x in rows) for r in ("passed", "failed", "not run", "not finished")}
    args.out.write_text(json.dumps({"format": "crust/offline-baseline/v1", "commit": args.commit, "machine": f"{platform.system()} {platform.machine()}", "python": platform.python_version(), "network": "loopback only: unshare -n",
                                    "files": count, "tests": sum(x["tests"] for x in rows), "skipped": sum(x["skipped"] for x in rows), "rows": rows}, indent=1) + "\n")
    print(count, sum(x["tests"] for x in rows), "tests")


if __name__ == "__main__":
    main()
