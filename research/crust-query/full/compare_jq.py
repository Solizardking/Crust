#!/usr/bin/env python3
"""Compare CQ with jq on random small filters. A refusal by CQ is fine; another answer is not.

    python3 compare_jq.py --cq /path/to/cq --jq /usr/bin/jq [--runs 3000] [--seed 1]

Exits with 1 if CQ gave a wrong answer or stopped with a signal.
"""
import argparse
from collections import Counter
import json
import random
import subprocess

ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"}
LEAVES = [".", ".a", ".b", ".[0]", ".[]", "1", "0", "null", "true", "false", '"a"', "[]", "{}", "length", "type", "keys", "not", "empty", ".[-1]",
          ".[1:]", ".[:1]", "add", "sort", "reverse", "tojson", "tostring", "min", "max", "last", ".[]?", "flatten", "explode"]
SHAPES = ["({a}|{b})", "({a},{b})", "({a} + {b})", "({a} - {b})", "({a} * {b})", "({a} == {b})", "({a} < {b})", "({a} // {b})",
          "(if {a} then {b} else . end)", "[{a}]", "{{a:{a},b:{b}}}", "(try {a} catch .)", "map({a})", "(reduce {a} as $x (0; [., $x]))",
          "select({a})", "({a} as $x | [$x, {b}])", "({a} and {b})"]


def data(rng, depth=0):
    kind = rng.randrange(9 if depth < 3 else 6)
    if kind < 2:
        return rng.choice([None, True, False])
    if kind < 4:
        return rng.choice([0, 1, 2, 3, -1, 7, 100])
    if kind < 6:
        return rng.choice(["", "a", "ab", "é", "x y", "1"])
    if kind < 8:
        return [data(rng, depth + 1) for _ in range(rng.randrange(4))]
    return {k: data(rng, depth + 1) for k in rng.sample("abc", rng.randrange(4))}


def query(rng, depth=0):
    if depth > 2 or rng.random() < 0.3:
        return rng.choice(LEAVES)
    return rng.choice(SHAPES).format(a=query(rng, depth + 1), b=query(rng, depth + 1))


def run(program, text, value):
    done = subprocess.run([program, "-c", text], input=value.encode(), capture_output=True, env=ENV, timeout=30)
    return done.returncode, done.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cq", required=True)
    parser.add_argument("--jq", required=True)
    parser.add_argument("--runs", type=int, default=3000)
    parser.add_argument("--seed", type=int, default=1)
    options = parser.parse_args()
    rng, counts, bad = random.Random(options.seed), Counter(), []
    for _ in range(options.runs):
        text, value = query(rng), json.dumps(data(rng), ensure_ascii=False)
        (want_code, want), (code, got) = run(options.jq, text, value), run(options.cq, text, value)
        if code < 0:
            kind = "stopped by a signal"
        elif code:
            kind = "refused by both" if want_code else "refused by CQ only"
        elif want_code:
            kind = "wrong: jq reports an error"
        else:
            kind = "same" if got == want else "wrong: other output"
        counts[kind] += 1
        if kind.startswith(("wrong", "stopped")):
            bad.append((len(text) + len(value), text, value, want.decode(), got.decode(errors="replace")))
    shortest = [dict(zip(("filter", "input", "jq", "cq"), b[1:])) for b in sorted(set(bad))[:15]]
    print(json.dumps({"runs": options.runs, "seed": options.seed, "counts": dict(sorted(counts.items())), "shortest": shortest}, indent=2, ensure_ascii=False))
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
