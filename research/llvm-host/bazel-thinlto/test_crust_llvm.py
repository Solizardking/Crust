"""Research lowering (research/llvm-host/bazel-thinlto/crust_llvm.py): validity and differential
execution against the reference interpreter (compiler/interp.py).

Pure-Python checks always run. The toolchain checks need LLVM tools and a
host C compiler with a libc; they are skipped when those are missing:

    CRUST_LLVM_BIN  directory holding llvm-as and clang (default: PATH)
    CRUST_HOST_CC   C compiler + linker with a libc, e.g. "zig cc" (default: cc)

Host binaries built here are executable evidence only: no proof claim.
"""
import itertools
import json
import os
import random
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import crust_llvm as L  # noqa: E402
from compiler import interp  # noqa: E402
from compiler.ir import lower_module  # noqa: E402
from compiler.typecheck import check_module  # noqa: E402
from compiler.parser import parse_source  # noqa: E402

FIXTURES = [
    HERE / "llvm_subset.crust",
    ROOT / "tests/fixtures/checked_u64.crust",
    ROOT / "examples/checked-u64/margin.crust",
]
U64_MAX = (1 << 64) - 1
EDGE = [0, 1, 2, 3, 4, 5, 7, 8, 10, 99, 100, 200, 1000, 10000,
        1 << 32, (1 << 32) - 1, 1 << 63, U64_MAX - 1, U64_MAX]


def _tool(name):
    d = os.environ.get("CRUST_LLVM_BIN")
    if d:
        p = Path(d) / name
        return str(p) if p.exists() else None
    return shutil.which(name)


def _host_cc():
    cc = shlex.split(os.environ.get("CRUST_HOST_CC", "cc"))
    return cc if shutil.which(cc[0]) else None


def _ir(path):
    src = path.read_text(encoding="utf-8")
    module = parse_source(src)
    return module, lower_module(module, check_module(module))


def _oracle(module, name, args):
    try:
        v = interp.call(module, name, *args)
    except interp.CrustTrap as exc:
        msg = str(exc)
        return {"u64 overflow/underflow": (1, None), "division by zero": (2, None),
                "assertion failed": (4, None)}.get(msg, (3, None))
    except (RecursionError, TypeError):
        return None  # outside what the interpreter itself defines
    if v is None:
        return (5, None)
    return (0, int(v))


def _inputs(params, rng, n=160):
    pools = [[False, True] if p["type"] == "bool" else EDGE for p in params]
    size = 1
    for pool in pools:
        size *= len(pool)
    if size <= n:
        out = list(itertools.product(*pools))
    else:  # sample the edge grid without materialising it
        out = [tuple(rng.choice(pool) for pool in pools) for _ in range(n)]
    for _ in range(40):
        out.append(tuple(rng.choice([False, True]) if p["type"] == "bool"
                         else rng.choice([rng.randrange(0, 50), rng.randrange(0, 1 << 64)])
                         for p in params))
    return out


def _harness(fns, prefix):
    c = ["#include <stdbool.h>", "#include <stdint.h>", "#include <stdio.h>",
         "#include <inttypes.h>"]
    for f in fns:
        ps = [L._C[p["type"]] for p in f["params"]] + [L._C[f["returns"]] + "*"]
        c.append(f"uint32_t {prefix}{f['name']}({', '.join(ps)});")
    c += ["int main(void) {", "  unsigned idx; uint64_t a[8];",
          "  while (scanf(\"%u\", &idx) == 1) {",
          "    for (int i = 0; i < 8; i++) a[i] = 0;",
          "    int n; if (scanf(\"%d\", &n) != 1) return 2;",
          "    for (int i = 0; i < n; i++) if (scanf(\"%\" SCNu64, &a[i]) != 1) return 2;",
          "    uint32_t st = 99; uint64_t v = 0;", "    switch (idx) {"]
    for i, f in enumerate(fns):
        args = [("(bool)a[%d]" if p["type"] == "bool" else "a[%d]") % j
                for j, p in enumerate(f["params"])]
        if f["returns"] == "bool":
            c.append(f"    case {i}: {{ bool o = 0; st = {prefix}{f['name']}"
                     f"({', '.join(args + ['&o'])}); v = o; break; }}")
        else:
            c.append(f"    case {i}: {{ uint64_t o = 0; st = {prefix}{f['name']}"
                     f"({', '.join(args + ['&o'])}); v = o; break; }}")
    c += ["    }", "    printf(\"%u %\" PRIu64 \"\\n\", st, st == 0 ? v : 0);", "  }",
          "  return 0;", "}", ""]
    return "\n".join(c)


class PureLowering(unittest.TestCase):
    def test_deterministic_and_versioned(self):
        for path in FIXTURES:
            _, ir = _ir(path)
            a = L.generate_llvm(ir, module_name=path.stem, skip_unsupported=True)
            b = L.generate_llvm(ir, module_name=path.stem, skip_unsupported=True)
            self.assertEqual(a, b)
            self.assertIn("executable evidence only", a)

    def test_strict_mode_rejects_str(self):
        _, ir = _ir(ROOT / "tests/fixtures/checked_u64.crust")
        with self.assertRaises(L.LlvmUnsupported):
            L.generate_llvm(ir)
        lowered, skipped = L.select_functions(ir, skip_unsupported=True)
        self.assertIn("pick", skipped)
        self.assertNotIn("pick", [f["name"] for f, _ in lowered])

    def test_subset_fixture_lowers_completely(self):
        _, ir = _ir(HERE / "llvm_subset.crust")
        lowered, skipped = L.select_functions(ir)
        self.assertEqual(skipped, {})
        self.assertEqual(len(lowered), len(ir["functions"]))

    def test_manifest_and_abi_text(self):
        _, ir = _ir(ROOT / "examples/checked-u64/margin.crust")
        m = L.exports_manifest(ir, module_name="margin", prefix="m_")
        self.assertEqual(m["schema"], "crust/llvm-exports/v1")
        sym = {e["symbol"]: e for e in m["exports"]}
        self.assertEqual(sym["m_margin"]["llvm_type"], "i32 (i64, i64, i64, ptr)")
        self.assertIn("uint32_t m_params_ok(uint64_t size, uint64_t price, "
                      "uint64_t imr_bps, bool *out);", L.c_header(ir, prefix="m_"))
        self.assertIn("pub extern fn m_whole_lots(amount: u64, lot: u64, out: *u64) u32;",
                      L.zig_externs(ir, prefix="m_"))

    def test_large_literals_are_twos_complement(self):
        self.assertEqual(L._i64(U64_MAX), "-1")
        self.assertEqual(L._i64(1 << 63), str(-(1 << 63)))
        self.assertEqual(L._i64(5), "5")


class Cli(unittest.TestCase):
    def test_cli_writes_ll_header_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            r = subprocess.run(
                [sys.executable, str(HERE / "crust_llvm.py"),
                 str(ROOT / "examples/checked-u64/margin.crust"), "--out", str(td / "m.ll"),
                 "--prefix", "margin_", "--header", str(td / "m.h"),
                 "--manifest", str(td / "m.json"), "--zig-externs", str(td / "m.zig")],
                capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("define i32 @margin_margin(", (td / "m.ll").read_text())
            self.assertIn("margin_fee", (td / "m.h").read_text())
            self.assertIn("margin_fee", (td / "m.zig").read_text())
            m = json.loads((td / "m.json").read_text())
            self.assertEqual(len(m["exports"]), 8)

    def test_strict_cli_rejects_unsupported(self):
        with tempfile.TemporaryDirectory() as td:
            r = subprocess.run(
                [sys.executable, str(HERE / "crust_llvm.py"),
                 str(ROOT / "tests/fixtures/checked_u64.crust"), "--out", str(Path(td) / "x.ll")],
                capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(r.returncode, 1)
            self.assertIn("not supported by the LLVM backend", r.stderr)


@unittest.skipUnless(_tool("llvm-as") and _tool("clang") and _host_cc(),
                     "needs llvm-as, clang (CRUST_LLVM_BIN) and a host cc (CRUST_HOST_CC)")
class Differential(unittest.TestCase):
    def _run(self, path, opt):
        module, ir = _ir(path)
        lowered, skipped = L.select_functions(ir, prefix="t_", skip_unsupported=True)
        fns = [f for f, _ in lowered]
        text = L.generate_llvm(ir, module_name=path.stem, prefix="t_",
                               skip_unsupported=True)
        rng = random.Random(f"{path.name}:{opt}")
        cases, expect = [], []
        for i, f in enumerate(fns):
            for args in _inputs(f["params"], rng):
                want = _oracle(module, f["name"], args)
                if want is None:
                    continue
                cases.append(f"{i} {len(args)} " + " ".join(str(int(a)) for a in args))
                expect.append((f["name"], args, want))
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "m.ll").write_text(text)
            subprocess.run([_tool("llvm-as"), str(td / "m.ll"), "-o", str(td / "m.bc")],
                           check=True, capture_output=True)
            subprocess.run([_tool("clang"), opt, "-c", "-Wno-override-module",
                            str(td / "m.ll"), "-o", str(td / "m.o")],
                           check=True, capture_output=True)
            (td / "h.c").write_text(_harness(fns, "t_"))
            subprocess.run(_host_cc() + ["-O1", str(td / "h.c"), str(td / "m.o"),
                                         "-o", str(td / "h")],
                           check=True, capture_output=True)
            out = subprocess.run([str(td / "h")], input="\n".join(cases) + "\n",
                                 check=True, capture_output=True, text=True).stdout
        got = [tuple(int(x) for x in line.split()) for line in out.splitlines()]
        self.assertEqual(len(got), len(expect))
        for (name, args, want), (st, v) in zip(expect, got):
            self.assertEqual((st, v if st == 0 else None), want,
                             f"{path.name}:{name}{args} at {opt}")
        return len(expect), skipped

    def test_fixtures_match_interpreter(self):
        total = 0
        for path in FIXTURES:
            for opt in ("-O0", "-O3"):
                with self.subTest(fixture=path.name, opt=opt):
                    n, _ = self._run(path, opt)
                    self.assertGreater(n, 50)
                    total += n
        self.assertGreater(total, 1000)


if __name__ == "__main__":
    unittest.main()
