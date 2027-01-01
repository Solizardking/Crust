"""Math Lab M2: the split for rounding up, and on the repository's real quote and margin programs. Run from the repository root.

  PYTHONPATH=.:sdk/python python3 research/math-lab/m2.py [--write]

Same method and needs as m1.py. Lean: lean research/math-lab/CeilSplit.lean
"""
import json
import random
import sys
from pathlib import Path

import m1
import z3
from compiler import interp
from compiler.sbpf_finance_wide import elf
from compiler.sbpf_wide_expr import compile_wide_expr
from native.wide_expr_bench import VM
from verify.wide_expr import HEADER, Unproved, prove

U, D, HERE, ROOT = m1.U, m1.D, m1.HERE, m1.HERE.parents[1]
MARGIN = "fn margin(notional: u64, bps: u64) -> u64 {\n    ceildiv(notional, bps, 10000)\n}\n"
FIXED = "fn margin(notional: u64) -> u64 {\n    ceildiv(notional, 500, 10000)\n}\n"
REAL = [f"native/examples/{n}.crust" for n in ("cpmm_quote", "dlmm_sell_x", "dlmm_sell_y", "payout_check", "raydium_exact_in", "rise_bid", "rise_health", "round_trip")]
up = lambda a, b: -(-a * b // D)
fits = lambda n: n if n <= U else None


def proof(source, image, cuts=()):
    try:
        r = prove(source, image, split=True, cuts=cuts)["result"]
        return {k: r[k] for k in ("status", "paths", "accepting", "rejecting")}
    except Unproved as error:
        return {"status": "refused", "why": str(error).split(";")[0]}


def controls(image):
    """Take out each check of the split, one at a time. The prover must refuse every one."""
    code, out = image[HEADER:], {}
    at = code.index(bytes([0xbf, 0x65, 0, 0, 0, 0, 0, 0]) + bytes([0x37, 5, 0, 0]) + D.to_bytes(4, "little")) // 8
    for name, k, op in (("remainder product fits", at - 1, 0x2d), ("quotient product fits", at + 2, 0x2d), ("adds one only for a remainder", at + 9, 0x15), ("adds one at all", at + 10, 0x07), ("sum fits", at + 12, 0x2d)):
        if code[8 * k] != op:
            raise SystemExit(f"no check at {k}")
        out[name] = proof(MARGIN, elf(code[:8 * k] + m1.NOTHING + code[8 * k + 8:]))
    return out


def rows():
    """M0's inputs, and both sides of every place where the emitted code changes its mind."""
    for group, a, b in m1.replay.cases():
        yield group, [a, b], fits(up(a, b))
    for _, (a, b), _ in m1.edges():
        yield "edges", [a, b], fits(up(a, b))


def real(vm, path, r):
    """One program of this repository: proof, size and CU on random words of every size."""
    source, cuts = (ROOT / path).read_text(), []
    old, new = compile_wide_expr(source), compile_wide_expr(source, split=True, cuts=cuts)
    module = interp.load_module(source)
    fn = module.items[0]
    a, b, seen = vm.deploy(old), vm.deploy(new), {"accepted": [], "refused": []}
    for _ in range(3000):
        words = [r.randrange(1 << r.randrange(1, 65)) for _ in fn.params]
        x, y = vm.run(a, words), vm.run(b, words)
        try:
            want = interp.call(module, fn.name, *words)
        except interp.CrustTrap:
            want = None
        if not x[0] == y[0] == want:
            raise AssertionError((path, words, x, y, want))
        seen["refused" if want is None else "accepted"].append((x[1], y[1]))
    cu = {k: {"cases": len(v), "cheaper": sum(y < x for x, y in v), "same": sum(y == x for x, y in v), "dearer": sum(y > x for x, y in v), "best": max((x - y for x, y in v), default=0), "worst": max((y - x for x, y in v), default=0)}
          for k, v in seen.items()}
    return {"elf_bytes": [len(old), len(new)], "elf_sha256": m1.sha(new), "proof": proof(source, new, cuts), "cu": cu}


def main():
    vm, out = VM(), {"schema": "crust/math-lab/ceil-split/v1"}
    for name, source in (("margin", MARGIN), ("fixed 5% margin", FIXED)):
        old, new = compile_wide_expr(source), compile_wide_expr(source, split=True)
        given = list(rows()) if source is MARGIN else [(g, [w[0]], fits(up(w[0], 500))) for g, w, _ in rows()]
        corpus, table = m1.costs(vm, given, {"today": old, "new": new})
        out[name] = {"elf_bytes": [len(old), len(new)], "elf_sha256": m1.sha(new), "proof": proof(source, new), "corpus_sha256": corpus, "cu": table}
    out["check_removed"] = controls(compile_wide_expr(MARGIN, split=True))
    r = random.Random(3)
    out["real"] = {path: real(vm, path, r) for path in REAL}
    out |= {"lean_sha256": m1.sha((HERE / "CeilSplit.lean").read_bytes()), "solver": "z3 " + z3.get_version_string(), "vm": "solders " + __import__("solders").__version__, "assumes": ["the same as M1"]}
    text, path = json.dumps(out, indent=1) + "\n", HERE / "m2-receipt.json"
    if "--write" in sys.argv:
        path.write_text(text)
    elif path.read_text() != text:
        raise SystemExit("the result differs from m2-receipt.json")
    for name in ("margin", "fixed 5% margin"):
        print(name, out[name]["elf_bytes"], out[name]["proof"]["status"])
        for k, v in out[name]["cu"].items():
            print(f"  {k:28} {v['mean_cu']} worst loss {v['worst_loss_cu']} losses {v['new_losses']}/{v['cases']}")
    print({k: v["status"] for k, v in out["check_removed"].items()})
    for k, v in out["real"].items():
        print(k.split("/")[-1], v["elf_bytes"], v["proof"]["status"], v["cu"])


if __name__ == "__main__":
    main()
