"""Math Lab M1: `muldiv` with the split only on its slow path. Run from the repository root.

  PYTHONPATH=.:sdk/python python3 research/math-lab/m1.py [--write]

It proves the compiled bytes with Z3, then runs M0's corpus and more in a local VM. Needs `z3-solver` and `solders`.
Without --write it compares with m1-receipt.json. FeeSplit.lean is checked separately: lean research/math-lab/FeeSplit.lean
"""
import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import replay  # noqa: E402
import z3  # noqa: E402
from compiler.sbpf_finance_wide import elf  # noqa: E402
from compiler.sbpf_wide_expr import compile_wide_expr  # noqa: E402
from native.wide_expr_bench import SHAPES, VM  # noqa: E402
from verify.wide_expr import HEADER, Unproved, prove  # noqa: E402

U, D = replay.U, replay.D
FEE = (HERE / "fee_baseline.crust").read_text()
NOTHING = bytes([5, 0, 0, 0, 0, 0, 0, 0])  # ja +0
KINDS = {**{k: v for k, v in SHAPES.items() if "muldiv" in v and v.rstrip(")").split()[-1].isdigit() or k == "stock split or dividend"},
         "fixed 0.3% fee": "muldiv(a, 30, 10000)", "smallest divisor": "muldiv(a, b, 2)", "largest divisor": f"muldiv(a, b, {(1 << 31) - 1})"}
sha = lambda b: hashlib.sha256(b).hexdigest()
wrap = lambda e: f"fn f(a: u64, b: u64, c: u64) -> u64 {{\n    {e}\n}}\n"


def proved(source, image):
    try:
        r = prove(source, image, split=True)["result"]
        return {k: r[k] for k in ("status", "paths", "accepting", "rejecting")}
    except Unproved as error:
        return {"status": "refused", "why": str(error).split(";")[0]}


def controls(image):
    """Take out each guard of the split, one at a time. The prover must refuse every one."""
    code, out = image[HEADER:], {}
    at = code.index(bytes([0xbf, 0x65, 0, 0, 0, 0, 0, 0]) + bytes([0x37, 5, 0, 0]) + D.to_bytes(4, "little")) // 8
    for name, k in (("remainder product fits", at - 1), ("quotient product fits", at + 2), ("sum fits", at + 8)):
        if code[8 * k] != 0x2d:
            raise SystemExit(f"no guard at {k}")
        out[name] = proved(FEE, elf(code[:8 * k] + NOTHING + code[8 * k + 8:]))
    return out


def costs(vm, rows, images):
    """CU of each image on the same inputs. Every answer is compared with Python's integers."""
    pids, groups, corpus = {k: vm.deploy(v) for k, v in images.items()}, {}, hashlib.sha256()
    for group, words, want in rows:
        got = {k: vm.run(p, words) for k, p in pids.items()}
        if any(v[0] != want for v in got.values()):
            raise AssertionError((group, words, want, got))
        corpus.update(f"{group},{words},{want}\n".encode())
        groups.setdefault(f"{group}/{'refused' if want is None else 'accepted'}", []).append([got[k][1] for k in images])
    out = {}
    for name, r in groups.items():
        out[name] = {"cases": len(r), "mean_cu": {k: round(sum(x[i] for x in r) / len(r), 2) for i, k in enumerate(images)}, "max_cu": {k: max(x[i] for x in r) for i, k in enumerate(images)},
                     "new_wins": sum(x[-1] < x[0] for x in r), "ties": sum(x[-1] == x[0] for x in r), "new_losses": sum(x[-1] > x[0] for x in r), "worst_loss_cu": max(max(x[-1] - x[0] for x in r), 0)}
    return corpus.hexdigest(), out


def edges():
    """Both sides of every place where the emitted code changes its mind."""
    r = random.Random(1)
    top = U // (D - 1)
    for b in (1, 2, 30, 9999, D, D + 1, top - 1, top, top + 1, U - 1, U):
        for a in (0, 1, D - 1, D, U // b - 1, U // b, U // b + 1, U * D // b - 1, U * D // b, U * D // b + 1, U, *(r.randrange(U + 1) for _ in range(20))):
            for x in {a, a // D * D, a // D * D + D - 1}:
                if 0 <= x <= U:
                    q = x * b // D
                    yield "edges", [x, b], q if q <= U else None


def main():
    vm = VM()
    old, new = compile_wide_expr(FEE), compile_wide_expr(FEE, split=True)
    split = compile_wide_expr((HERE / "fee_split.crust").read_text())
    rows = [(g, [a, b], a * b // D if a * b // D <= U else None) for g, a, b in replay.cases()]
    corpus, table = costs(vm, [*rows, *edges()], {"today": old, "fee_split.crust": split, "new": new})
    kinds, r = {}, random.Random(2)
    for name, body in KINDS.items():
        source = wrap(body)
        a, b = compile_wide_expr(source), compile_wide_expr(source, split=True)
        lanes = [(lane, [r.randrange(*span), r.randrange(1, D + 1), r.randrange(1, 1 << 40)]) for lane, span in (("small", (10**6, 10**10)), ("wide", (1 << 60, 1 << 64))) for _ in range(300)]

        def want(w):
            f = lambda x, y, d: x * y // d
            v = eval(body.replace("/", "//"), {"muldiv": f, "a": w[0], "b": w[1], "c": w[2]})
            return v if 0 <= v <= U else None
        kinds[name] = {"source": body, "elf_bytes": [len(a), len(b)], "elf_sha256": sha(b), "proof": proved(source, b),
                       "cu": costs(vm, [(lane, w, want(w)) for lane, w in lanes], {"today": a, "new": b})[1]}
    out = {"schema": "crust/math-lab/split-slow-path/v1", "fee": {"elf_bytes": {"today": len(old), "fee_split.crust": len(split), "new": len(new)}, "elf_sha256": {"today": sha(old), "fee_split.crust": sha(split), "new": sha(new)},
           "proof": {"new": proved(FEE, new), "fee_split.crust": proved(FEE, split)}, "guard_removed": controls(new), "corpus_sha256": corpus, "cu": table},
           "kinds": kinds, "lean_sha256": sha((HERE / "FeeSplit.lean").read_bytes()), "solver": "z3 " + z3.get_version_string(), "vm": "solders " + __import__("solders").__version__,
           "assumes": ["the sBPF semantics in verify/wide_expr.py", "the loader and the account serialization", "the 128-bit helper, where the program still contains it"]}
    text, path = json.dumps(out, indent=1) + "\n", HERE / "m1-receipt.json"
    if "--write" in sys.argv:
        path.write_text(text)
    elif path.read_text() != text:
        raise SystemExit("the result differs from m1-receipt.json")
    for name, row in table.items():
        print(f"{name:28} {row['mean_cu']} losses {row['new_losses']}/{row['cases']}")
    for name, row in kinds.items():
        print(f"{name:32} {row['elf_bytes']} {row['proof']['status']} " + " ".join(f"{k}: {list(v['mean_cu'].values())}" for k, v in row["cu"].items()))
    print({k: v["status"] for k, v in {**out["fee"]["proof"], **out["fee"]["guard_removed"]}.items()})


if __name__ == "__main__":
    main()
