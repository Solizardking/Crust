"""Compare generated Crust with the output of the original Rust functions.

Usage: PYTHONPATH=<crust root> python3 compare.py ryu.crust normal.tsv traps.tsv OUT.json
Both Crust backends run every row: the reference interpreter and generated Python.
Trap rows with a negative i32 argument cannot be written as u64. They are counted, not run.
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from compiler.codegen_py import generate_python
from compiler.interp import CrustTrap, call, load_module


def rows(path):
    for line in Path(path).read_text(encoding="ascii").splitlines():
        name, args, result = line.split("\t")
        yield name, [int(a) for a in args.split(",")], result


def value(text):
    return {"true": True, "false": False}[text] if text in ("true", "false") else int(text)


def backends(source):
    module = load_module(source)
    space = {}
    exec(compile(generate_python(module, {}), "<generated>", "exec"), space)
    traps = tuple(v for v in space.values() if isinstance(v, type) and issubclass(v, Exception))
    if not traps:
        raise ValueError("generated Python declares no trap type")
    return {
        "interpreter": (lambda name, args: call(module, name, *args), (CrustTrap,)),
        "python": (lambda name, args: space[name](*args), traps),
    }


def compare(source, normal, traps):
    report = {}
    for label, (run, trap_types) in backends(source).items():
        equal, trapped, negative, bad = Counter(), Counter(), Counter(), []
        for name, args, text in normal:
            want = value(text)
            try:
                got = run(name, args)
            except trap_types as error:
                got = f"trap: {error}"
            if type(got) is type(want) and got == want:
                equal[name] += 1
            else:
                bad.append([name, args, text, str(got)])
        for name, args, text in traps:
            if text != "panic":
                raise ValueError("trap file must contain panics only")
            if min(args) < 0:
                negative[name] += 1
                continue
            try:
                bad.append([name, args, text, str(run(name, args))])
            except trap_types:
                trapped[name] += 1
        report[label] = {
            "equal": sum(equal.values()), "equal_by_function": dict(sorted(equal.items())),
            "trapped": sum(trapped.values()), "trapped_by_function": dict(sorted(trapped.items())),
            "negative_i32_not_representable": sum(negative.values()),
            "mismatches": len(bad), "first_mismatches": bad[:10],
        }
    return report


if __name__ == "__main__":
    crust, normal, traps, out = sys.argv[1:]
    result = {"sha256": {p: hashlib.sha256(Path(f).read_bytes()).hexdigest()
                         for p, f in (("crust", crust), ("normal", normal), ("traps", traps))}}
    result["backends"] = compare(Path(crust).read_text(encoding="utf-8"), list(rows(normal)), list(rows(traps)))
    Path(out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: {x: v[x] for x in ("equal", "trapped", "negative_i32_not_representable", "mismatches")}
                      for k, v in result["backends"].items()}))
    sys.exit(any(v["mismatches"] for v in result["backends"].values()))
