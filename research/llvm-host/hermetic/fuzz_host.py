"""Check host Crust against its reference interpreter at every optimization level.

    python3 research/llvm-host/hermetic/fuzz_host.py --zig /path/to/zig

1. On programs without slices or loops, the host interpreter must equal the core Crust interpreter.
2. Random programs with slices and loops must give the same result, trap and slice contents when
   compiled at O0, O1, O2, O3, Os and Oz. Guard bytes around each slice catch stray writes.

This is finite differential testing, not a proof.
"""
import argparse
import ctypes
import hashlib
import json
import random
import subprocess
import tempfile
from pathlib import Path

import replay
import host
from compiler.interp import CrustTrap, call, load_module

U64, MAX, GUARD = ctypes.c_uint64, 2**64 - 1, 32


class Programs:
    def __init__(self, seed):
        self.rng, self.functions = random.Random(seed), []

    def pick(self, *weighted):
        return self.rng.choices([w[0] for w in weighted], [w[1] for w in weighted])[0]

    def u64(self, depth):
        rng, kind = self.rng, self.pick(("name", 5), ("int", 3), *((k, w * bool(depth)) for k, w in (
            ("math", 7), ("index", 6), ("len", 2), ("seek", 2), ("copy", 2), ("if", 2), ("call", 2))))
        if kind == "name":
            return rng.choice(self.names)
        if kind == "len":
            return f"len({rng.choice(self.slices)[0]})"
        if kind == "index":
            name = rng.choice(self.slices)[0]
            at = self.u64(depth - 1)
            return f"{name}[{at}]" if rng.random() < .3 else f"{name}[({at}) % len({name})]"
        if kind == "seek":
            texts = [name for name, typ in self.slices if typ.endswith("bytes")]
            if not texts:
                return "0"
            name, at = rng.choice(texts), self.u64(depth - 1)
            x, y, low = rng.choice([0, 34, 255, rng.randrange(256)]), rng.choice([92, rng.randrange(256)]), rng.choice([0, 0, 1, 32, 255])
            return f"seek({name}, {at if rng.random() < .3 else f'({at}) % (len({name}) + 1)'}, {x}, {y}, {low}, {rng.choice([255, 255, 126, 127, rng.randrange(256)])})"
        if kind == "copy":
            to = [name for name, typ in self.slices if typ == "mut bytes"]
            source = [name for name, typ in self.slices if typ.endswith("bytes") and name != (to or [None])[0]]
            if not to or not source:
                return "1"
            to, source = to[0], rng.choice(source)
            first, end = rng.choice(["0", "0", "1", self.u64(1)]), rng.choice([f"len({source})", "2", self.u64(1)])
            return f"copy({to}, {rng.choice(['0', '0', '1', self.u64(1)])}, {source}, {first}, {end})"
        if kind == "math":
            return f"({self.u64(depth - 1)} {rng.choice('+++-*/%')} {self.u64(depth - 1)})"
        if kind == "if":
            return f"(if {self.boolean(depth - 1)} {{ {self.u64(depth - 1)} }} else {{ {self.u64(depth - 1)} }})"
        if kind == "call" and self.functions:
            made = self.call(depth)
            if made:
                return made
        return str(rng.choice([0, 1, 1, 2, 3, 7, 10, 48, 255, 256, 2**32, MAX]))

    def call(self, depth):
        name, params = self.rng.choice(self.functions)
        free, args = list(self.slices), []
        for typ in params:
            if typ == "u64":
                args.append(self.u64(depth - 1))
                continue
            fits = [s for s in free if s[1] in (typ, "mut " + typ)]
            if not fits:
                return None
            chosen = self.rng.choice(fits)
            free.remove(chosen)
            args.append(chosen[0])
        return f"{name}({', '.join(args)})"

    def boolean(self, depth):
        rng = self.rng
        if self.flags and rng.random() < .2:
            return rng.choice(self.flags)
        if depth and rng.random() < .3:
            return f"({self.boolean(depth - 1)} {rng.choice(['&&', '||'])} {self.boolean(depth - 1)})"
        text = self.u64(depth)
        for _ in range(rng.choice([1, 1, 1, 2])):
            text += f" {rng.choice(['==', '!=', '<', '<=', '>', '>='])} {self.u64(depth)}"
        return f"({'!' if rng.random() < .1 else ''}({text}))"

    def block(self, depth):
        saved = self.names, self.cells, self.flags
        self.names, self.cells, self.flags = list(self.names), list(self.cells), list(self.flags)
        text = " ".join(self.statement(depth) for _ in range(self.rng.randint(1, 3)))
        self.names, self.cells, self.flags = saved
        return f"{{ {text} }}"

    def statement(self, depth):
        rng, deep = self.rng, bool(depth)
        writable = [s for s in self.slices if s[1].startswith("mut ")]
        kind = self.pick(("let", 3), ("mut", 2), ("set", 5 * bool(self.cells)), ("store", 5 * bool(writable)),
                         ("assert", 1), ("return", .4 * (not deep)), ("if", 3 * deep), ("for", 4 * deep), ("while", 3 * deep))
        if kind in ("let", "mut"):
            self.count += 1
            name = f"v{self.count}"
            if rng.random() < .15:
                text = f"let {name} = {self.boolean(1)};"
                self.flags.append(name)
                return text
            text = f"let {'mut ' if kind == 'mut' else ''}{name} = {self.u64(2)};"
            self.names.append(name)
            if kind == "mut":
                self.cells.append(name)
            return text
        if kind == "set":
            name = rng.choice(self.cells)
            return f"{name} = {self.u64(2)};" if rng.random() < .5 else f"{name} = ({name} + {self.u64(1)}) % 1000003;"
        if kind == "store":
            name, typ = rng.choice(writable)
            value = self.u64(2) if typ == "mut words" or rng.random() < .15 else f"({self.u64(2)}) % 256"
            at = self.u64(1) if rng.random() < .15 else f"({self.u64(1)}) % len({name})"
            return f"{name}[{at}] = {value};"
        if kind == "assert":
            return f"assert({self.boolean(1)} || {self.boolean(1)});"
        if kind == "return":
            return f"if {self.boolean(1)} {{ return {self.u64(1)}; }}"
        if kind == "if":
            other = rng.choice(["", f" else {self.block(depth - 1)}",
                                f" else if {self.boolean(1)} {self.block(depth - 1)}"])
            return f"if {self.boolean(1)} {self.block(depth - 1)}{other}"
        self.count += 1
        name = f"i{self.count}"
        if kind == "for":
            end = rng.choice([f"len({rng.choice(self.slices)[0]})", f"({self.u64(1)}) % 7"])
            first = rng.choice(["0", "0", "1", f"({self.u64(1)}) % 4"])
            self.names.append(name)
            body = self.block(depth - 1)
            self.names.remove(name)
            return f"for {name} in {first} to {end} {body}"
        text = f"let mut {name} = 0; while {name} < ({self.u64(1)}) % 6 limit {rng.choice([3, 5, 6, 6, 9])} "
        self.names.append(name)
        return text + f"{{ {name} = {name} + 1; {self.block(depth - 1)[1:]}"

    def function(self, index):
        rng = self.rng
        params = [f"mut {rng.choice(['bytes', 'words'])}"]
        params += [rng.choice(["u64", "u64", "bytes", "words", "mut bytes", "mut words"]) for _ in range(rng.randrange(4))]
        rng.shuffle(params)
        self.slices = [(f"p{i}", t) for i, t in enumerate(params) if t != "u64"]
        self.names, self.cells, self.flags = [f"p{i}" for i, t in enumerate(params) if t == "u64"] or ["U64_MAX"], [], []
        self.count = 0
        body = " ".join(self.statement(2) for _ in range(rng.randint(1, 4)))
        header = ", ".join(f"p{i}: {t}" for i, t in enumerate(params))
        text = f"fn f{index}({header}) -> u64 {{ {body} {self.u64(2)} }}"
        if index % 4 == 0:
            self.functions = self.functions[-4:] + [(f"f{index}", params)]
        return params, text


class Slice:
    """A C buffer with guard bytes on both sides."""

    def __init__(self, typ, values):
        self.width, self.size = host.SLICES[typ], len(values)
        self.raw = (ctypes.c_ubyte * (2 * GUARD + self.width * self.size))(*([0xA5] * (2 * GUARD + self.width * self.size)))
        data = b"".join(v.to_bytes(self.width, "little") for v in values)
        ctypes.memmove(ctypes.addressof(self.raw) + GUARD, data, len(data))
        self.arguments = [ctypes.c_void_p(ctypes.addressof(self.raw) + GUARD), U64(self.size)]

    def values(self):
        raw = bytes(self.raw)
        assert set(raw[:GUARD] + raw[len(raw) - GUARD:]) == {0xA5}, "wrote outside a slice"
        data = raw[GUARD:len(raw) - GUARD]
        return [int.from_bytes(data[i:i + self.width], "little") for i in range(0, len(data), self.width)]


def run_native(function, params, args):
    slices = [Slice(t, a) if t != "u64" else None for t, a in zip(params, args)]
    flat = [x for s, a in zip(slices, args) for x in (s.arguments if s else [U64(a)])]
    out = U64(0xC0FFEE)
    function.restype = ctypes.c_int32
    status = function(*flat, ctypes.byref(out))
    assert status == 0 or (status == 1 and out.value == 0xC0FFEE), status
    return None if status else out.value, [s.values() if s else a for s, a in zip(slices, args)]


def run_reference(interpreter, name, params, args):
    args = [list(a) if t != "u64" else a for t, a in zip(params, args)]
    try:
        return interpreter.call(name, *args), args
    except CrustTrap:
        return None, args


def compile_levels(zig, temp, ir):
    # LLVM may turn a loop into memset or memcpy; the running process supplies those.
    (temp / "host.ll").write_text(ir, encoding="utf-8")
    for opt in replay.LEVELS:
        obj, lib = temp / f"{opt}.o", temp / f"{opt}.so"
        subprocess.run([zig, "clang", f"--target={host.TRIPLE}", f"-{opt}", "-fPIC", "-c", "-Wno-override-module",
                        "-x", "ir", temp / "host.ll", "-o", obj], check=True)
        subprocess.run([zig, "ld.lld", "-m", "elf_x86_64", "-shared", obj, "-o", lib], check=True)
        yield opt, ctypes.CDLL(str(lib))


def core_parity(count, inputs):
    programs = replay.Programs(700)
    made = [programs.function(i) for i in range(count)]
    source = "\n".join(text for _, text in made)
    core, ours, rng, traps = load_module(source), host.Interpreter(source), random.Random(701), 0
    for index, (arity, text) in enumerate(made):
        for _ in range(inputs):
            args = [rng.randrange(20) if rng.random() < .5 else replay.values(rng) for _ in range(arity)]
            try:
                want = call(core, f"f{index}", *args)
            except CrustTrap:
                want = None
            got, _ = run_reference(ours, f"f{index}", ["u64"] * arity, args)
            assert got == want, (text, args, got, want)
            traps += want is None
    return {"programs": count, "inputs": count * inputs, "traps": traps, "mismatches": 0}


def fuzz(zig, temp, count, inputs, seed=800, lower=host.lower):
    programs, rng = Programs(seed), random.Random(seed + 1)
    made = [programs.function(i) for i in range(count)]
    source = "\n".join(text for _, text in made)
    interpreter, cases = host.Interpreter(source), []
    for index, (params, _) in enumerate(made):
        for _ in range(inputs):
            args = []
            for typ in params:
                size, top = rng.choice([0, 1, 2, 3, 5, 8, 17, 33, 50]), 256 if typ.endswith("bytes") else 2 ** rng.choice([4, 16, 64])
                args.append((rng.randrange(20) if rng.random() < .6 else replay.values(rng)) if typ == "u64"
                            else [rng.randrange(top) for _ in range(size)])
            cases.append((index, args, run_reference(interpreter, f"f{index}", params, args)))
    ir = lower(source, "fuzz")
    result = {"programs": count, "inputs": len(cases), "traps": sum(c[2][0] is None for c in cases),
              "inputs_that_changed_a_slice": sum(c[1] != c[2][1] for c in cases),
              "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
              "ir_sha256": hashlib.sha256(ir.encode()).hexdigest(), "mismatches": {}}
    for opt, library in compile_levels(zig, temp, ir):
        for index, args, want in cases:
            params, text = made[index]
            got = run_native(getattr(library, f"crust_f{index}"), params, args)
            assert got == want, f"{opt}\n{text}\n{args}\ngot  {got}\nwant {want}"
        result["mismatches"][opt] = 0
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zig", required=True, type=Path)
    parser.add_argument("--programs", type=int, default=600)
    parser.add_argument("--inputs", type=int, default=60)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as name:
        print(json.dumps({"schema": "crust/host-dialect-fuzz/v1", "zig_sha256": replay.sha(options.zig),
                          "core_interpreter_parity": core_parity(400, 50),
                          "compiled": fuzz(options.zig.resolve(), Path(name), options.programs, options.inputs)}, indent=2))
