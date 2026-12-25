"""Rebuild twice from nothing, then compare every entry point with the interpreter.

    python3 research/llvm-host/hermetic/replay.py --bazel PATH > receipt.json

Bounded differential testing, not a proof of LLVM, Clang, Zig or the linker.
"""
import argparse
import ctypes
import hashlib
import json
import random
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(HERE), str(REPO)]

import lower_u64  # noqa: E402
from compiler.interp import CrustTrap, call, load_module  # noqa: E402

BAZEL_SHA256 = "4dc8e99dfa802e252dac176d08201fd15c542ae78c448c8a89974b6f387c282c"
MAX = 2**64 - 1
LEVELS = ("O0", "O1", "O2", "O3", "Os", "Oz")
UNTOUCHED = 0xC0FFEE
U64 = ctypes.c_uint64


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Workspace:
    """A private copy of the sources with its own empty Bazel output base."""

    def __init__(self, bazel, root, repository_cache):
        self.root = root
        ignore = shutil.ignore_patterns("__pycache__", "bazel-*")
        shutil.copytree(REPO / "compiler", root / "compiler", ignore=ignore)
        shutil.copytree(REPO / "research/llvm-host", root / "research/llvm-host", ignore=ignore)
        self.dir = root / "research/llvm-host/hermetic"
        self.start = [str(bazel), f"--output_base={root / 'output'}", "--nohome_rc"]
        self.cache = f"--repository_cache={repository_cache}"

    def bazel(self, command, *args):
        done = subprocess.run([*self.start, command, *args], cwd=self.dir, text=True, capture_output=True)
        if done.returncode:
            raise RuntimeError(done.stderr)
        return done.stdout

    def build(self, *args):
        self.bazel("build", self.cache, *args)

    def close(self):
        subprocess.run([*self.start, "shutdown"], cwd=self.dir, capture_output=True)
        # Bazel marks outputs read-only; allow the temporary folder to be removed.
        subprocess.run(["chmod", "-R", "u+w", str(self.root)], capture_output=True)

    def artifacts(self):
        out = self.dir / "bazel-bin/examples"
        wanted = ("*.ll", "*.h", "*.native.o", "*.thin.o", "*.so", "*.opt/*.o")
        return {str(p.relative_to(out)): sha(p) for g in wanted for p in sorted(out.glob(g))}


def bind(library, name, arity):
    fn = getattr(library, name)
    fn.argtypes, fn.restype = [U64] * arity + [ctypes.POINTER(U64)], ctypes.c_int32

    def run(*args):
        out = U64(UNTOUCHED)
        status = fn(*args, ctypes.byref(out))
        if status == 0:
            return out.value
        assert status == 1 and out.value == UNTOUCHED, (name, args, status, out.value)
        return None

    return run


def reference(source, name):
    module = load_module(source)

    def run(*args):
        try:
            return call(module, name, *args)
        except CrustTrap:
            return None

    return run


def values(rng):
    edges = [0, 1, 2, 9999, 10000, 10001, 2**32 - 1, 2**32, 2**63 - 1, 2**63, MAX - 1, MAX]
    return rng.choice(edges) if rng.random() < 0.3 else rng.randrange(2 ** rng.randint(1, 64))


def compare(native, expected, cases, name):
    traps = 0
    for args in cases:
        want = expected(*args)
        got = native(*args)
        assert got == want, f"{name}{args}: got {got}, interpreter says {want}"
        traps += want is None
    assert 0 < traps < len(cases), f"{name}: cases must cover both success and trap"
    return {"cases": len(cases), "traps": traps, "mismatches": 0}


def check_library(path):
    library = ctypes.CDLL(str(path))
    read = lambda p: p.read_text(encoding="utf-8")  # noqa: E731
    add = reference(read(HERE.parent / "checked_add.crust"), "checked_add")
    fee = reference(read(HERE / "examples/fee.crust"), "fee")
    quote = reference(read(HERE / "examples/quote.crust"), "quote")

    def route(amount, bps, reserve_in, reserve_out):
        charged = fee(amount, bps)
        if charged is None or charged > amount:
            return None
        return quote(amount - charged, reserve_in, reserve_out)

    def batch(amounts, *pool):
        total = 0
        for amount in amounts:
            one = route(amount, *pool)
            total = None if one is None else add(total, one)
            if total is None:
                return None
        return total

    zig = library.zig_batch
    zig.argtypes = [ctypes.POINTER(U64), ctypes.c_size_t, U64, U64, U64, ctypes.POINTER(U64)]
    zig.restype = ctypes.c_int32

    def zig_batch(amounts, *pool):
        out = U64(UNTOUCHED)
        status = zig((U64 * len(amounts))(*amounts), len(amounts), *pool, ctypes.byref(out))
        assert status == 0 or (status == 1 and out.value == UNTOUCHED)
        return None if status else out.value

    rng = random.Random(20261225)
    pools = lambda: (rng.choice([0, 1, 30, 100, 9999, 10000, 10001]), values(rng), values(rng))  # noqa: E731
    small = lambda: (rng.randrange(101), rng.randrange(1, 2**32), rng.randrange(2, 2**32))  # noqa: E731
    result = {}
    for name, expected, make in (
            ("crust_checked_add", add, lambda: (values(rng), values(rng))),
            ("crust_fee", fee, lambda: (values(rng), rng.randrange(10100))),
            ("crust_quote", quote, lambda: (values(rng), values(rng), values(rng))),
            ("cpp_route", route, lambda: (values(rng), *(pools() if rng.random() < .5 else small())))):
        cases = [make() for _ in range(10000)]
        result[name] = compare(bind(library, name, len(cases[0])), expected, cases, name)
    cases = [([values(rng) if rng.random() < .05 else rng.randrange(2**31) for _ in range(rng.randrange(9))],
              *small()) for _ in range(3000)]
    result["zig_batch"] = compare(zig_batch, batch, cases, "zig_batch")
    return result


class Programs:
    """Random well-typed programs inside the admitted subset."""

    def __init__(self, seed):
        self.rng, self.functions = random.Random(seed), []

    def u64(self, names, depth):
        rng = self.rng
        if depth == 0 or rng.random() < 0.15:
            return rng.choice(names) if rng.random() < 0.7 else str(rng.choice([0, 1, 2, 3, 7, 10, 255, 2**32, MAX]))
        roll = rng.random()
        if roll < 0.62:
            return f"({self.u64(names, depth - 1)} {rng.choice('++--**/%')} {self.u64(names, depth - 1)})"
        if roll < 0.87 or not self.functions:
            return (f"(if {self.boolean(names, depth - 1)} {{ {self.u64(names, depth - 1)} }} "
                    f"else {{ {self.u64(names, depth - 1)} }})")
        name, arity = rng.choice(self.functions)
        return f"{name}({', '.join(self.u64(names, depth - 1) for _ in range(arity))})"

    def boolean(self, names, depth):
        rng = self.rng
        roll = rng.random()
        if depth == 0 or roll < 0.5:
            ops = rng.choice([1, 1, 1, 2, 3])
            text = self.u64(names, max(depth - 1, 0))
            for _ in range(ops):
                text += f" {rng.choice(['==', '!=', '<', '<=', '>', '>='])} {self.u64(names, max(depth - 1, 0))}"
            return f"({text})"
        if roll < 0.9:
            return f"({self.boolean(names, depth - 1)} {rng.choice(['&&', '||'])} {self.boolean(names, depth - 1)})"
        return f"(!{self.boolean(names, depth - 1)})"

    def function(self, index):
        rng, arity = self.rng, self.rng.randint(1, 4)
        names = [f"p{i}" for i in range(arity)]
        lines = []
        for i in range(rng.randrange(4)):
            roll = rng.random()
            if roll < 0.6:
                lines.append(f"let v{i} = {self.u64(names, 2)};")
                names = names + [f"v{i}"]
            elif roll < 0.8:
                lines.append(f"if {self.boolean(names, 1)} {{ return {self.u64(names, 2)}; }};")
            else:
                lines.append(f"assert({self.boolean(names, 1)});")
        lines.append(self.u64(names, 3))
        params = ", ".join(f"p{i}: u64" for i in range(arity))
        text = f"fn f{index}({params}) -> u64 {{ {' '.join(lines)} }}"
        # Call depth stays bounded so the interpreter remains fast.
        if index % 3 == 0:
            self.functions = self.functions[-5:] + [(f"f{index}", arity)]
        return arity, text


def fuzz(zig, temp, count, inputs):
    """Lower random programs and compare every optimization level with the interpreter."""
    programs = Programs(500)
    made = [programs.function(i) for i in range(count)]
    source = "\n".join(text for _, text in made)
    ir = lower_u64.lower(source, "fuzz")
    (temp / "fuzz.ll").write_text(ir, encoding="utf-8")
    module, rng = load_module(source), random.Random(501)
    cases = []
    for index, (arity, _) in enumerate(made):
        for _ in range(inputs):
            args = [rng.randrange(20) if rng.random() < .5 else values(rng) for _ in range(arity)]
            try:
                want = call(module, f"f{index}", *args)
            except CrustTrap:
                want = None
            cases.append((index, args, want))
    result = {"programs": count, "inputs": len(cases), "traps": sum(c[2] is None for c in cases),
              "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
              "ir_sha256": hashlib.sha256(ir.encode()).hexdigest(), "levels": {}}
    for opt in LEVELS:
        obj, lib = temp / f"{opt}.o", temp / f"{opt}.so"
        subprocess.run([zig, "clang", f"--target={lower_u64.TRIPLE}", f"-{opt}", "-fPIC", "-c", "-Wno-override-module",
                        "-x", "ir", temp / "fuzz.ll", "-o", obj], check=True)
        subprocess.run([zig, "ld.lld", "-m", "elf_x86_64", "-shared", "-z", "defs", obj, "-o", lib], check=True)
        library = ctypes.CDLL(str(lib))
        functions = [bind(library, f"crust_f{i}", arity) for i, (arity, _) in enumerate(made)]
        for index, args, want in cases:
            got = functions[index](*args)
            assert got == want, f"{opt} {made[index][1]} {args}: got {got}, interpreter says {want}"
        result["levels"][opt] = {"mismatches": 0, "object_bytes": obj.stat().st_size,
                                 "text_bytes": text_bytes(obj)}
    return result


def text_bytes(path):
    """Size of executable code in an ELF64 object or library, without headers and symbols."""
    data = Path(path).read_bytes()
    table, = struct.unpack_from("<Q", data, 40)
    size, count = struct.unpack_from("<HH", data, 58)
    sections = [struct.unpack_from("<IIQQQQ", data, table + i * size) for i in range(count)]
    return sum(s[5] for s in sections if s[1] == 1 and s[2] & 4)


def shared_abi(zig, objects):
    """Every language's bitcode must name the same data layout and target."""
    seen = set()
    for path in objects:
        text = subprocess.run([zig, "clang", f"--target={lower_u64.TRIPLE}", "-O0", "-Xclang", "-disable-llvm-passes",
                               "-S", "-emit-llvm", "-x", "ir", path, "-o", "-"],
                              check=True, capture_output=True, text=True).stdout
        seen.add(tuple(line for line in text.splitlines() if line.startswith("target ")))
    want = (f'target datalayout = "{lower_u64.DATALAYOUT}"', f'target triple = "{lower_u64.TRIPLE}"')
    assert seen == {want}, seen
    return {"modules": len(objects), "triple": lower_u64.TRIPLE, "datalayout": lower_u64.DATALAYOUT}


def adder_sizes(zig, temp):
    """The first milestone's function, rebuilt by this toolchain at every level."""
    (temp / "add.ll").write_text(lower_u64.lower((HERE.parent / "checked_add.crust").read_text(), "checked_add"))
    sizes = {}
    for opt in LEVELS:
        obj = temp / f"add-{opt}.o"
        subprocess.run([zig, "clang", f"--target={lower_u64.TRIPLE}", f"-{opt}", "-fPIC", "-c", "-Wno-override-module",
                        "-x", "ir", temp / "add.ll", "-o", obj], check=True)
        sizes[opt] = {"object_bytes": obj.stat().st_size, "text_bytes": text_bytes(obj)}
    return sizes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bazel", required=True, type=Path, help="Bazel 8.4.2 for Linux x86-64")
    parser.add_argument("--repository-cache", type=Path, help="reuse checksum-verified downloads")
    parser.add_argument("--check", type=Path, help="fail unless the result equals this receipt")
    options = parser.parse_args()
    if sha(options.bazel) != BAZEL_SHA256:
        parser.error("this is not the pinned Bazel 8.4.2 linux-x86_64 binary")
    with tempfile.TemporaryDirectory() as name:
        temp = Path(name)
        downloads = options.repository_cache or temp / "downloads"
        builds = [Workspace(options.bazel.resolve(), temp / f"clean-{i}", downloads.resolve()) for i in (1, 2)]
        try:
            for build in builds:
                build.build("//examples:all", "--output_groups=+objects")
            first, second = (b.artifacts() for b in builds)
            assert first == second, [k for k in first if first[k] != second.get(k)]
            zig = next((builds[0].root / "output/external").glob("*zig/ziglang/zig"))
            out = builds[0].dir / "bazel-bin/examples"
            result = {
                "schema": "crust/llvm-host-hermetic/v1",
                "scope": "finite differential testing and same-host clean rebuilds; not a proof, not sBPF",
                "toolchain": {"bazel_8.4.2_sha256": BAZEL_SHA256, "zig_0.14.1_llvm_19.1.7_sha256": sha(zig)},
                "clean_builds_equal": True,
                "artifacts_sha256": first,
                "shared_abi": shared_abi(zig, sorted(out.glob("*.thin.o"))),
                "library_bytes": {m: {"file": (out / f"librouter_{m}.so").stat().st_size,
                                      "text": text_bytes(out / f"librouter_{m}.so")} for m in ("native", "thin")},
                "checked_add_bytes": adder_sizes(zig, temp),
                "differential": {m: check_library(out / f"librouter_{m}.so") for m in ("native", "thin")},
                "lowering_fuzz": fuzz(zig, temp, 400, 100),
            }
        finally:
            for build in builds:
                build.close()
    print(json.dumps(result, indent=2, sort_keys=True))
    if options.check:
        recorded = json.loads(options.check.read_text(encoding="utf-8"))
        if recorded != result:
            sys.exit("DIFFERENT: " + ", ".join(k for k in result if recorded.get(k) != result[k]))
        print("same bytes as " + str(options.check), file=sys.stderr)


if __name__ == "__main__":
    main()
