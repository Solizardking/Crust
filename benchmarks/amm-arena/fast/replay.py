#!/usr/bin/env python3
"""Compare the faster AMM (sbpf-arena-amm-fast) with the published one, call by call.

    PYTHONPATH=. python benchmarks/amm-arena/fast/replay.py [--calls N] [--seed N]

Needs solders 0.29.0. Local VM and synthetic pools: no network, no real account.

1. The frozen 105 calls and 19 fixtures of ../replay.py, on both programs.
2. Random calls, many of them close to the limits of the fast paths. Success, error
   code, logged text and numbers, all pool bytes and lamports must be the same in both
   programs and in the independent integer model (../oracle.py).
3. Compute units for pools of several sizes. This includes the sizes that gain nothing.
"""
import argparse
import hashlib
import json
import random
import statistics
import struct
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[2])]

import oracle  # noqa: E402
import replay  # noqa: E402
from compiler.sbpf_arena_amm import compile_arena_amm  # noqa: E402
from compiler.sbpf_arena_fast import compile_arena_amm_fast  # noqa: E402

MAX = (1 << 64) - 1
EDGES = [0, 1, 2, 5, 999, 1000, 1001, 2**40 - 1, 2**40, 2**42, 2**43 - 1, 2**43, 2**54 - 1, 2**54, 2**63, MAX - 1, MAX]
SIZES = [("small: 2e9 / 1e8", 2 * 10**9, 10**8, .1), ("SOL/USDC, 2,000 SOL: 2e12 / 3e11", 2 * 10**12, 3 * 10**11, .1),
         ("4e12 / 4e12", 4 * 10**12, 4 * 10**12, .1), ("80 SOL / 1e15 tokens", 8 * 10**10, 10**15, .1),
         ("8,000 SOL / 1e15 tokens", 8 * 10**12, 10**15, .05), ("SOL/USDC, 50,000 SOL: 5e13 / 7e12", 5 * 10**13, 7 * 10**12, .02),
         ("1e15 tokens / 80 SOL", 10**15, 8 * 10**10, .05), ("2^60 / 2^60", 2**60, 2**60, .1)]


def word(rng):
    kind = rng.randrange(8)
    if kind == 0:
        return rng.choice(EDGES)
    if kind == 1:
        return max(0, min(MAX, (1 << rng.randrange(64)) + rng.randrange(-2, 3)))
    return rng.getrandbits(rng.randrange(1, 65))


def model(state, tag, a, b):
    try:
        code, new, numbers = oracle.process(state, tag, a, b)
        return code == 0, None if code == 0 else code, numbers, new
    except oracle.Abort:
        return False, None, None, state


def draw(rng):
    flag, x, y = rng.choice([1, 1, 1, 1, 1, 0, 9]), word(rng), word(rng)
    if rng.random() < .5:                             # rin + a + rout next to a limit
        bits = rng.choice([43, 43, 40, 64])
        amount = rng.randrange(1, 2**bits // 3)
        x = rng.randrange(1, 2**bits - amount)
        y = max(0, min(MAX, 2**bits - amount - x + rng.randrange(-2, 3)))
    else:
        amount = word(rng)
    tag = rng.choice([1, 2, 1, 2, 1, 2, 0, 3, MAX])
    if tag == 2:
        x, y = y, x
    numbers = model((flag, x, y), tag, amount, 0)[2]
    quote = numbers[1] if numbers else 0
    least = rng.choice([0, 0, quote, min(MAX, quote + 1), max(0, quote - 1), word(rng)])
    return (flag, x, y), tag, amount, least, rng.randbytes(rng.choice([0] * 6 + [1, 7, 8, 9, 40]))


def one(vm, state, tag, a, b, tail):
    vm.set_pool(struct.pack("<3Q", *state) + tail)
    got = vm.call(tag, a, b)
    account = vm.vm.get_account(vm.pool)
    texts = [line for line in got["logs"] if line.startswith("Program log: ")]
    return (got["ok"], got["code"], got["numbers"], bytes(account.data), account.lamports, texts), got


def random_calls(programs, calls, seed):
    rng, seen, differences = random.Random(seed), Counter(), []
    for _ in range(calls):
        state, tag, a, b, tail = draw(rng)
        ok, code, numbers, new = model(state, tag, a, b)
        results = [one(vm, state, tag, a, b, tail)[0] for vm in programs]
        want = (ok, code, numbers, struct.pack("<3Q", *new) + tail)
        if any(r[:4] != want for r in results) or results[0] != results[1]:
            differences.append({"state": state, "tag": tag, "a": a, "b": b, "tail": tail.hex()})
        seen["accepted" if ok else "abort" if code is None else f"error {code}"] += 1
    return {"seed": seed, "calls": calls, "results": dict(sorted(seen.items())), "differences": differences}


def sizes(programs):
    rows = []
    for name, x, y, share in SIZES:
        rng, row = random.Random(5), {"pool (in / out)": name}
        amounts = [1 + int(rng.random() * share * x) for _ in range(100)]
        for label, vm in zip(("published", "fast"), programs):
            units = []
            for a in amounts:
                _, got = one(vm, (1, x, y), 1, a, 0, b"")
                if not got["ok"]:
                    raise SystemExit(f"{name}: a swap failed")
                units.append(got["cu"] - got["log_cu"])
            row[label] = {"mean": round(statistics.mean(units), 2), "min": min(units), "max": max(units)}
        rows.append(row)
    return rows


def main():
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--calls", type=int, default=20_000)
    options.add_argument("--seed", type=int, default=1)
    args = options.parse_args()
    source = replay.SOURCE.read_text(encoding="utf-8")
    result = {"schema": "crust/amm-arena-fast/v1", "scope": "local VM, synthetic pools, no network"}
    images = {"published": compile_arena_amm(source), "fast": compile_arena_amm_fast(source)}
    for name, image in images.items():
        replay.compile_arena_amm = lambda _source, image=image: image
        receipt = replay.run()
        units = receipt["measurements"]
        result[name] = {"elf_bytes": len(image), "elf_sha256": hashlib.sha256(image).hexdigest(),
                        "frozen_calls": f'{receipt["corpus"]["passed"]} of 105', "fixtures": f'{receipt["fixtures"]["passed"]} of 19',
                        "failures": receipt["failures"], "swap_cu": units["swap_cu"],
                        "swap_cu_without_logs": units["swap_cu_without_log_syscalls"], "init_cu": units["init_cu"]}
    programs = [replay.Harness(image) for image in images.values()]
    result["random_calls"] = random_calls(programs, args.calls, args.seed)
    result["cu_without_logs_by_pool_size"] = sizes(programs)
    print(json.dumps(result, indent=1))
    return bool(result["random_calls"]["differences"] or any(result[n]["failures"] for n in images))


if __name__ == "__main__":
    raise SystemExit(main())
