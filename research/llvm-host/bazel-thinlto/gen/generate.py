"""Synthetic cross-calling C++ / Zig / native-Crust program generator.

    python3 gen/generate.py --loc 50000 --out gen_out [--seed 1]

Writes <out>/BUILD.bazel plus sources:
  crust/cK.crust   native Crust (checked u64, match, muldiv), C-ABI exports
  zig/zM.zig       Zig; every fn calls a Crust export (Zig -> Crust)
  cpp/mI.cc        C++; every fn calls Zig and Crust (C++ -> Zig, C++ -> Crust)
                   and one C++ fn in a lower-numbered module (C++ -> C++)
  cpp/main.cc      folds every C++ module's entry into a checksum and exits 0
                   only if it equals the value this generator computed by
                   evaluating the same program in Python.
Mix by lines: ~60% C++, ~25% Zig, ~15% Crust. Deterministic for a seed.
The binary is executable evidence only (no proof claim).
"""
import argparse
import json
import random
import shutil
import sys
from functools import lru_cache
from pathlib import Path

MASK = (1 << 64) - 1
LINES_PER_MODULE = 400
SHARE = {"cpp": 0.60, "zig": 0.25, "crust": 0.15}
FN_LINES = {"cpp": 10, "zig": 10, "crust": 8}


def plan(loc, seed):
    rng = random.Random(seed)
    counts = {}
    for lang, share in SHARE.items():
        counts[lang] = max(1, round(loc * share / LINES_PER_MODULE))
    fpm = {lang: LINES_PER_MODULE // FN_LINES[lang] for lang in SHARE}
    crust = [[dict(m=rng.randrange(1, 1000), d=rng.randrange(1, 1000),
                   c0=rng.randrange(0, 10**6), lim=rng.randrange(0, 10**6))
              for _ in range(fpm["crust"])] for _ in range(counts["crust"])]
    zig = [[dict(ck=rng.randrange(counts["crust"]), cj=rng.randrange(fpm["crust"]),
                 a=rng.randrange(1, 1 << 31) | 1, b=rng.randrange(0, 1 << 40),
                 s=rng.randrange(1, 63))
            for _ in range(fpm["zig"])] for _ in range(counts["zig"])]
    cpp = []
    for i in range(counts["cpp"]):
        fns = []
        for j in range(fpm["cpp"]):
            dep = None
            if j > 0:
                dep = (i, j - 1)
            elif i > 0:
                dep = (rng.randrange(i), rng.randrange(fpm["cpp"]))
            fns.append(dict(zm=rng.randrange(counts["zig"]), zj=rng.randrange(fpm["zig"]),
                            ck=rng.randrange(counts["crust"]), cj=rng.randrange(fpm["crust"]),
                            k1=rng.randrange(0, 1 << 16), a=rng.randrange(1, 1 << 31) | 1,
                            b=rng.randrange(0, 1 << 40), s=rng.randrange(1, 63), dep=dep))
        cpp.append(fns)
    return dict(crust=crust, zig=zig, cpp=cpp)


# ------------------------------------------------------------- reference model
def model(p):
    crust, zig, cpp = p["crust"], p["zig"], p["cpp"]

    def crust_f(k, j, x):
        f = crust[k][j]
        a = x % 1000003
        b = a * f["m"] // f["d"]
        n = a % 4
        c = b + f["c0"] if n == 0 else b * 2 if n == 1 else b + n
        return c - f["lim"] if c > f["lim"] else c + j

    @lru_cache(maxsize=None)
    def zig_f(m, j, x):
        f = zig[m][j]
        r = crust_f(f["ck"], f["cj"], x)
        acc = (r * f["a"] + f["b"]) & MASK
        acc ^= acc >> f["s"]
        if j > 0:
            acc = (acc + zig_f(m, j - 1, x >> 1)) & MASK
        return acc

    @lru_cache(maxsize=None)
    def cpp_f(i, j, x):
        f = cpp[i][j]
        r = zig_f(f["zm"], f["zj"], x ^ f["k1"])
        c = crust_f(f["ck"], f["cj"], x & 0xFFFF)
        r = (r * f["a"] + f["b"] + c) & MASK
        r ^= r >> f["s"]
        if f["dep"] is not None:
            r = (r + cpp_f(f["dep"][0], f["dep"][1], x >> 2)) & MASK
        return r

    return crust_f, zig_f, cpp_f


def checksum(p):
    sys.setrecursionlimit(1 << 20)
    _, _, cpp_f = model(p)
    acc = 0
    for i in range(len(p["cpp"])):
        acc = (acc * 31 + cpp_f(i, len(p["cpp"][i]) - 1, 1000 + i)) & MASK
    return acc


# ------------------------------------------------------------------ emitters
def emit_crust(k, fns):
    out = [f"// generated: Crust module c{k}"]
    for j, f in enumerate(fns):
        out += [f"fn f{j}(x: u64) -> u64 {{",
                "    let a = x % 1000003;",
                f"    let b = muldiv(a, {f['m']}, {f['d']});",
                f"    let c = match a % 4 {{ 0 => b + {f['c0']}, 1 => b * 2, n => b + n }};",
                f"    if c > {f['lim']} {{ c - {f['lim']} }} else {{ c + {j} }}",
                "}",
                "",
                ""]
    return "\n".join(out)


def emit_zig(m, fns):
    used = sorted({(f["ck"], f["cj"]) for f in fns})
    out = [f"// generated: Zig module z{m}"]
    out += [f"extern fn crust_c{k}_f{j}(x: u64, out: *u64) u32;" for k, j in used]
    out.append("")
    for j, f in enumerate(fns):
        prev = f"zig_z{m}_f{j - 1}(x >> 1)" if j > 0 else "0"
        out += [f"export fn zig_z{m}_f{j}(x: u64) u64 {{",
                "    var r: u64 = 0;",
                f"    if (crust_c{f['ck']}_f{f['cj']}(x, &r) != 0) return 0;",
                f"    var acc: u64 = r *% {f['a']} +% {f['b']};",
                f"    acc ^= acc >> {f['s']};",
                f"    acc +%= {prev};",
                "    return acc;",
                "}",
                "",
                ""]
    return "\n".join(out)


def emit_cpp(i, fns, fpm_cpp):
    crust_mods = sorted({f["ck"] for f in fns})
    zig_used = sorted({(f["zm"], f["zj"]) for f in fns})
    deps = sorted({f["dep"] for f in fns if f["dep"] and f["dep"][0] != i})
    out = [f"// generated: C++ module m{i}", "#include <cstdint>"]
    out += [f'#include "c{k}.h"' for k in crust_mods]
    out.append('extern "C" {')
    out += [f"uint64_t zig_z{m}_f{j}(uint64_t x);" for m, j in zig_used]
    out += [f"uint64_t cpp_m{a}_f{b}(uint64_t x);" for a, b in deps]
    out += [f"uint64_t cpp_m{i}_f{j}(uint64_t x);" for j in range(len(fns))]
    out += ["}", ""]
    for j, f in enumerate(fns):
        dep = f"cpp_m{f['dep'][0]}_f{f['dep'][1]}(x >> 2)" if f["dep"] else "0"
        out += [f'extern "C" uint64_t cpp_m{i}_f{j}(uint64_t x) {{',
                f"  uint64_t r = zig_z{f['zm']}_f{f['zj']}(x ^ {f['k1']}u);",
                "  uint64_t c = 0;",
                f"  if (crust_c{f['ck']}_f{f['cj']}(x & 0xFFFFu, &c) != 0) c = 7;",
                f"  r = r * {f['a']}u + {f['b']}ull + c;",
                f"  r ^= r >> {f['s']};",
                f"  r += {dep};",
                "  return r;",
                "}",
                ""]
    return "\n".join(out), crust_mods


def emit_main(p, expected):
    n = len(p["cpp"])
    out = ["// generated: C++ main (executable evidence only, no proof claim)",
           "#include <cinttypes>", "#include <cstdint>", "#include <cstdio>",
           'extern "C" {']
    out += [f"uint64_t cpp_m{i}_f{len(p['cpp'][i]) - 1}(uint64_t x);" for i in range(n)]
    out += ["}", "int main() {", "  uint64_t acc = 0;"]
    out += [f"  acc = acc * 31u + cpp_m{i}_f{len(p['cpp'][i]) - 1}({1000 + i}u);"
            for i in range(n)]
    out += [f"  const uint64_t expected = {expected}ull;",
            '  std::printf("checksum=%" PRIu64 " expected=%" PRIu64 "\\n", acc, expected);',
            "  return acc == expected ? 0 : 1;", "}", ""]
    return "\n".join(out)


BUILD_HEAD = '''# generated by gen/generate.py -- do not edit
load("@rules_cc//cc:cc_binary.bzl", "cc_binary")
load("@rules_cc//cc:cc_library.bzl", "cc_library")
load("//tools:polyglot.bzl", "cc_bitcode", "crust_bc", "crust_exports_check", "full_lto_obj", "thinlto_objs", "zig_bc")

COPTS = ["-O3", "-g0", "-flto=thin", "-fno-exceptions", "-fno-rtti"]
'''


def write(out_dir: Path, loc: int, seed: int):
    p = plan(loc, seed)
    expected = checksum(p)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    for d in ("crust", "zig", "cpp"):
        (out_dir / d).mkdir(parents=True)
    lines = {"crust": 0, "zig": 0, "cpp": 0}
    build = [BUILD_HEAD]
    mods = []
    for k, fns in enumerate(p["crust"]):
        text = emit_crust(k, fns)
        (out_dir / f"crust/c{k}.crust").write_text(text)
        lines["crust"] += text.count("\n")
        build.append(f'crust_bc(name = "c{k}", src = "crust/c{k}.crust", prefix = "crust_c{k}_")')
        mods.append(f":c{k}")
    for m, fns in enumerate(p["zig"]):
        text = emit_zig(m, fns)
        (out_dir / f"zig/z{m}.zig").write_text(text)
        lines["zig"] += text.count("\n")
        build.append(f'zig_bc(name = "z{m}", src = "zig/z{m}.zig")')
        mods.append(f":z{m}")
    cc_libs = []
    fpm_cpp = len(p["cpp"][0])
    for i, fns in enumerate(p["cpp"]):
        text, crust_mods = emit_cpp(i, fns, fpm_cpp)
        (out_dir / f"cpp/m{i}.cc").write_text(text)
        lines["cpp"] += text.count("\n")
        deps = ", ".join(f'":c{k}"' for k in crust_mods)
        build.append(f'cc_library(name = "m{i}", srcs = ["cpp/m{i}.cc"], copts = COPTS, deps = [{deps}])')
        cc_libs.append(f":m{i}")
    text = emit_main(p, expected)
    (out_dir / "cpp/main.cc").write_text(text)
    lines["cpp"] += text.count("\n")
    build.append('cc_library(name = "main", srcs = ["cpp/main.cc"], copts = COPTS)')
    cc_libs.append(":main")
    build.append("cc_bitcode(name = \"cpp_bc\", deps = %s)" % json.dumps(cc_libs))
    mods.append(":cpp_bc")
    build.append("MODULES = %s" % json.dumps(mods))
    build.append('''
thinlto_objs(name = "thin", srcs = MODULES)

full_lto_obj(name = "full", srcs = MODULES)

cc_binary(name = "app_thin", srcs = [":thin"], linkopts = ["-rdynamic"])

cc_binary(name = "app_full", srcs = [":full"], linkopts = ["-rdynamic"])

crust_exports_check(name = "exports_check", srcs = MODULES, binary = ":app_thin", thin = ":thin")
''')
    (out_dir / "BUILD.bazel").write_text("\n".join(build))
    meta = {"loc_target": loc, "seed": seed, "lines": lines, "total_lines": sum(lines.values()),
            "modules": {"crust": len(p["crust"]), "zig": len(p["zig"]), "cpp": len(p["cpp"]) + 1},
            "functions": {"crust": sum(map(len, p["crust"])), "zig": sum(map(len, p["zig"])),
                          "cpp": sum(map(len, p["cpp"]))},
            "expected_checksum": expected,
            "edit_targets": {"cpp": "cpp/m0.cc", "zig": "zig/z0.zig", "crust": "crust/c0.crust"}}
    (out_dir / "gen_meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--loc", type=int, required=True)
    ap.add_argument("--out", type=Path, default=Path("gen_out"))
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    meta = write(a.out, a.loc, a.seed)
    print(json.dumps({k: meta[k] for k in ("total_lines", "lines", "modules")}))


if __name__ == "__main__":
    main()
