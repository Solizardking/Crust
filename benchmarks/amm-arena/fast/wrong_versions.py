#!/usr/bin/env python3
"""Break the faster AMM on purpose and see whether the Lean theorems notice.

    PYTHONPATH=. python benchmarks/amm-arena/fast/wrong_versions.py --lean LEAN [NAME ...]

Each wrong version changes one line of compiler/sbpf_arena_fast.py. Its first paths are then given to Lean.
Nine versions fail there. "zero amount in wide" does not: it is wrong only on a path with the 128-bit
division, which has no theorem. The tests in tests/test_arena_fast.py catch that one.
"""
import argparse
import inspect
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import compiler.sbpf_arena_fast as fast  # noqa: E402
from verify import arena_fast_paths as paths  # noqa: E402

#: name: (the line as it is, the line as it should not be)
WRONG = {
    'bound 2^45': (
        'SUM_BITS = 43',
        'SUM_BITS = 45'),
    'fee rounds down': (
        'op(ADDI, 4, i=999)',
        'op(ADDI, 4, i=998)'),
    'no overflow test': (
        '    jmp(JLT, 0, 9, "wide")                            # the sum itself overflows\n',
        ''),
    'empty reserve test': (
        '    jmp(JGE, 6, 8, "edge")                            # empty reserve, or u64 overflow\n',
        ''),
    'minimum is strict': (
        '    jmp(JLT, 7, 2, "slippage")\n    op(SUB, 9, 7)                                     # r9 = new',
        '    jmp(JGE, 2, 7, "slippage")\n    op(SUB, 9, 7)                                     # r9 = new'),
    'split 2^21': (
        'SPLIT = 20 ',
        'SPLIT = 21 '),
    'zero amount in wide': (
        '    asm.label("wide.have_ix")\n    jmp(JEQI, 6, 0, "err6", 0)\n',
        '    asm.label("wide.have_ix")\n'),
    'reserves swapped': (
        '    op(STX, 1, 8, rin)\n    op(STX, 1, 9, rout)\n    asm.label(name',
        '    op(STX, 1, 9, rin)\n    op(STX, 1, 8, rout)\n    asm.label(name'),
    'owner word': (
        'for j in range(0, 32, 8):',
        'for j in range(0, 24, 8):'),
    'amount instead of net': (
        '    op(ADD, 5, 4)                                     # r5 = d',
        '    op(ADD, 5, 6)                                     # r5 = d'),
}


ONLY_TESTED = {"zero amount in wide"}


def attempt(name, lean, folder, count):
    code, (old, new) = inspect.getsource(fast), WRONG[name]
    if code.count(old) != 1:
        raise SystemExit(f"{name}: the line to change is not there once")
    space = {"__name__": "compiler.wrong", "__package__": "compiler"}
    exec(compile(code.replace(old, new), "wrong", "exec"), space)
    source = (ROOT / "native/examples/arena_amm.crust").read_text(encoding="utf-8")
    try:
        text = paths.lean(space["compile_arena_amm_fast"](source))
    except paths.Refused as error:
        return f"refused before Lean: {error}"
    head, rest = text.split("namespace ArenaFast\n\n")
    theorems = [t for t in rest.split("\n\n")[:-1] if ":= " in t][:count]
    file = Path(folder) / "Wrong.lean"
    file.write_text(head + "namespace ArenaFast\n\n" + "\n\n".join(theorems) + "\n\nend ArenaFast\n", encoding="utf-8")
    run = subprocess.run([lean, str(file)], env={**os.environ, "LEAN_PATH": str(folder)}, capture_output=True, text=True)
    return f"{run.stdout.count(': error')} of {count} theorems fail" if run.returncode else None


def main():
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--lean", default="lean")
    options.add_argument("--theorems", type=int, default=5)
    options.add_argument("names", nargs="*", metavar="NAME", help=", ".join(WRONG))
    args = options.parse_args()
    missed = 0
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([args.lean, "-o", f"{folder}/ArenaFast.olean", str(ROOT / "native/ArenaFast.lean")], check=True)
        for name in args.names or WRONG:
            result = attempt(name, args.lean, folder, args.theorems)
            missed += result is None and name not in ONLY_TESTED
            print(f"{name}: {result or ('no theorem covers it, only tests' if name in ONLY_TESTED else 'NOT NOTICED')}", flush=True)
    return missed


if __name__ == "__main__":
    raise SystemExit(main())
