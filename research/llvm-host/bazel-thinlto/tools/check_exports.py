"""Post--O3 check of the Crust C-ABI boundary in a polyglot binary.

check:      every export in every crust/llvm-exports/v1 manifest must be
            (a) defined with the declared LLVM signature in the module's
                post--O3 IR (ThinLTO backend output), and
            (b) a defined text symbol (T) in the final binary (llvm-nm).
public-api: write main + every Crust export, one per line (full-LTO internalize list).

The host binary is executable evidence only; this check is about symbol and
signature integrity across the language boundary, not a proof.
"""
import argparse
import json
import re
import subprocess
import sys

DEFINE = re.compile(r"^define\s+(?:[^@]*?\s)?i32\s+@([A-Za-z0-9_.$]+)\((.*)\)[^)]*\{\s*$", re.M)
TYPE = re.compile(r"^(i1|i8|i64|ptr)\b")


def _split_top(params: str):
    """Split a parameter list on commas outside (), [] and {}: attributes
    such as initializes((0, 8)) carry commas of their own."""
    parts, depth, cur = [], 0, []
    for ch in params:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur).strip())
    return parts


def _sig(params: str):
    out = []
    for p in _split_top(params):
        m = TYPE.match(p)
        out.append(m.group(1) if m else p.split()[0])
    return "i32 (" + ", ".join(out) + ")"


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--report", required=True)
    c.add_argument("--nm", required=True)
    c.add_argument("--binary", required=True)
    c.add_argument("--manifest", action="append", default=[])
    c.add_argument("--post-o3-ir", action="append", default=[])
    p = sub.add_parser("public-api")
    p.add_argument("out")
    p.add_argument("manifests", nargs="*")
    a = ap.parse_args(argv)

    manifests = [json.load(open(m)) for m in a.manifests if True] if a.cmd == "public-api" \
        else [json.load(open(m)) for m in a.manifest]
    if a.cmd == "public-api":
        names = ["main"] + sorted(e["symbol"] for m in manifests for e in m["exports"])
        open(a.out, "w").write("\n".join(names) + "\n")
        return 0

    defined_ir = {}
    for path in a.post_o3_ir:
        for name, params in DEFINE.findall(open(path).read()):
            defined_ir[name] = _sig(params)
    nm = subprocess.run([a.nm, "--defined-only", a.binary], check=True,
                        capture_output=True, text=True).stdout
    text_syms = {parts[2] for parts in (l.split() for l in nm.splitlines())
                 if len(parts) == 3 and parts[1] in ("T", "t")}
    results, failures = [], 0
    for m in manifests:
        for e in m["exports"]:
            sym = e["symbol"]
            ir_sig = defined_ir.get(sym)
            ok_ir = ir_sig == e["llvm_type"]
            ok_bin = sym in text_syms
            failures += not (ok_ir and ok_bin)
            results.append({"module": m["module"], "symbol": sym, "declared": e["llvm_type"],
                            "post_o3_ir": ir_sig, "in_binary": ok_bin,
                            "ok": ok_ir and ok_bin})
    report = {"schema": "crust-polyglot-exports-check/v1",
              "claim": "executable evidence only; no proof claim for host code",
              "exports_checked": len(results), "failures": failures,
              "post_o3_ir_modules": len(a.post_o3_ir), "results": results}
    open(a.report, "w").write(json.dumps(report, indent=1, sort_keys=True) + "\n")
    if failures:
        print(f"{failures} export(s) failed the post-O3 check", file=sys.stderr)
        return 1
    print(f"ok: {len(results)} Crust exports present with declared signatures after -O3")
    return 0


if __name__ == "__main__":
    sys.exit(main())
