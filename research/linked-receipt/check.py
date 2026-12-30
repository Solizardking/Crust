#!/usr/bin/env python3
"""Check the linked receipt again, without trusting what it says about itself.

    PYTHONPATH=. python research/linked-receipt/check.py [RECEIPT] [--lean LEAN]

The receipt records what three runtimes did with one AMM program, and what the private test market did
at each age of its price. This works everything out again: the AMM with the integer model, the price rule
from the two times. The file must be canonical: one way to write each value, integers as text, no unknown
or missing field. LinkedReceipt.lean does the same again in Lean, from the specification of the proof.
With --lean it also lets Lean check the path theorems, which takes about a minute.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCHEMA = "crust/linked-receipt/v1"
RUNTIMES = ("agave-4.5.2", "crust-cv17", "litesvm-solders-0.29.0")
FILES = ("benchmarks/amm-arena/fast/crust_fast_amm.so", "native/ArenaFast.lean", "native/ArenaFastPaths.lean")
KINDS = ("crank", "reduce", "trade")
MAX = (1 << 64) - 1


class Bad(ValueError):
    """The receipt is not in the one form that is accepted."""


def need(value, message):
    if not value:
        raise Bad(message)


def number(text, top=MAX):
    need(isinstance(text, str) and re.fullmatch(r"0|[1-9][0-9]{0,19}", text) and int(text) <= top, f"not a whole number as text: {text!r}"[:80])
    return int(text)


def digest(text, size=64):
    need(isinstance(text, str) and re.fullmatch(f"[0-9a-f]{{{size}}}", text), "not a lower-case hexadecimal hash")


def named(text):
    need(isinstance(text, str) and re.fullmatch(r"[A-Za-z0-9 ,.:/-]{1,80}", text), "a name with other characters")


def fields(value, *names):
    need(isinstance(value, dict) and sorted(value) == sorted(names), f"expected exactly the fields {', '.join(sorted(names))}")


def array(value, size=None):
    need(isinstance(value, list) and size in (None, len(value)), "a list with another length")
    return value


def canonical(receipt):
    return json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"


def identity(raw):
    """The name of a receipt: a hash that cannot be mistaken for the hash of another kind of file."""
    return hashlib.sha256(SCHEMA.encode() + b"\0" + raw).hexdigest()


def load(raw):
    try:
        receipt = json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise Bad(f"not JSON: {error}") from None
    fields(receipt, "amm", "price", "schema")
    need(receipt["schema"] == SCHEMA, "another schema")
    amm, price = receipt["amm"], receipt["price"]
    fields(amm, "calls", "files", "validator_commit")
    digest(amm["validator_commit"], 40)
    fields(amm["files"], *FILES)
    for value in amm["files"].values():
        digest(value)
    need(array(amm["calls"]), "no calls")
    for call in amm["calls"]:
        fields(call, "before", "data", "log", "name", "seen")
        named(call["name"])
        for value in (*array(call["before"], 3), *array(call["data"], 3)):
            number(value)
        for value in array(call["log"]):
            number(value)
        need(len(call["log"]) in (1, 6) and number(call["log"][0]) <= 4, "a log of another form")
        fields(call["seen"], *RUNTIMES)
        for seen in call["seen"].values():
            need(array(seen, 5)[0] == "abort" or number(seen[0], 255) >= 0, "an unknown error")
            for value in seen[1:]:
                number(value)
    fields(price, "calls", "limit_seconds", "market_commit", "program_sha256")
    digest(price["program_sha256"])
    digest(price["market_commit"], 40)
    number(price["limit_seconds"])
    need(array(price["calls"]), "no calls of the market")
    for call in price["calls"]:
        fields(call, "error", "in_force_from", "kind", "name", "time")
        named(call["name"])
        need(call["kind"] in KINDS, "an unknown kind of call")
        for key in ("error", "in_force_from", "time"):
            number(call[key])
    for calls in (amm["calls"], price["calls"]):
        need(len({call["name"] for call in calls}) == len(calls), "a name twice")
    need(canonical(receipt) == raw, "not the canonical form")
    return receipt


def expected(before, tag, a, b):
    """Error, pool and log of a call: the independent model of the benchmark."""
    sys.path.insert(0, str(ROOT / "benchmarks" / "amm-arena"))
    import oracle
    try:
        code, after, numbers = oracle.process(tuple(before), tag, a, b)
    except oracle.Abort:
        return ["abort", *map(str, before)], ["4"]
    text = 0 if numbers is None else 3 if code else 1 if tag == 0 else 2
    return [str(code), *map(str, after)], [str(text), *map(str, numbers or ())]


def differences(receipt, root=ROOT):
    """Everything in a well-formed receipt that is not so."""
    out = []
    for path, value in receipt["amm"]["files"].items():
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != value:
            out.append(f"{path}: the file here has another hash")
    for call in receipt["amm"]["calls"]:
        after, log = expected([int(v) for v in call["before"]], *(int(v) for v in call["data"]))
        if call["log"] != log:
            out.append(f"{call['name']}: the log says {call['log']}, the model {log}")
        for runtime, seen in call["seen"].items():
            if seen[:4] != after:
                out.append(f"{call['name']}: {runtime} says {seen[:4]}, the model {after}")
        if len({seen[4] for seen in call["seen"].values()}) != 1:
            out.append(f"{call['name']}: the runtimes used different amounts of compute units")
    limit = int(receipt["price"]["limit_seconds"])
    for call in receipt["price"]["calls"]:
        time, start, error = (int(call[k]) for k in ("time", "in_force_from", "error"))
        right = (0,) if start <= time <= start + limit else (21,) if call["kind"] == "reduce" else (27,)
        if error not in right:
            out.append(f"{call['name']}: a {call['kind']} on a price {time - start} seconds old ended with {error}")
    return out


def theorems(lean, root=ROOT, seconds=600):
    """Lets Lean check the path theorems of the program: proved, refuted or unknown."""
    with tempfile.TemporaryDirectory() as folder:
        try:
            for command in (["-o", f"{folder}/ArenaFast.olean", str(root / FILES[1])], [str(root / FILES[2])]):
                run = subprocess.run([lean, "-DwarningAsError=true", *command], env={**os.environ, "LEAN_PATH": folder}, capture_output=True, timeout=seconds)
                if run.returncode:
                    return "refuted" if run.returncode == 1 else "unknown"
        except (OSError, subprocess.TimeoutExpired):
            return "unknown"
    return "proved"


def report(raw, lean=None, root=ROOT):
    receipt = load(raw)
    wrong = differences(receipt, root)
    # The bytes of the program and of the theorems have to belong together before the result of Lean says anything.
    same = lean and not any("another hash" in line for line in wrong) and subprocess.run(
        [sys.executable, "-m", "verify.arena_fast_paths", FILES[0]], cwd=root, env={**os.environ, "PYTHONPATH": str(root)}, capture_output=True).stdout == (root / FILES[2]).read_bytes()
    return {"receipt": identity(raw), "differences": wrong, "amm_calls": len(receipt["amm"]["calls"]), "runtimes": list(RUNTIMES),
            "price_calls": len(receipt["price"]["calls"]), "path_theorems": "not_run" if not lean else theorems(lean, root) if same else "unknown"}


def main():
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("receipt", type=Path, nargs="?", default=HERE / "receipt.json")
    options.add_argument("--lean")
    args = options.parse_args()
    try:
        result = report(args.receipt.read_bytes(), args.lean)
    except Bad as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=1))
    return bool(result["differences"] or result["path_theorems"] in ("refuted", "unknown"))


if __name__ == "__main__":
    raise SystemExit(main())
