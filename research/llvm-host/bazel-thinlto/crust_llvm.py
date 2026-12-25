"""Crust fn-layer -> LLVM IR lowering for the Bazel ThinLTO experiment.

Research-only and isolated (research/llvm-host/bazel-thinlto/): it imports
the existing frontend (compiler.parser / typecheck / ir) read-only and does not
modify compiler/ or the crust CLI. It extends the checked-add-only
research/llvm-host/lower.py to the whole u64/bool fn subset below.

Original header:
LLVM IR backend (experimental, host targets only).

Lowers the checked function IR (compiler/ir.py, schema crust/ir/v1) to
textual LLVM IR (.ll) with C-ABI exports, so native Crust modules can be
linked with C++ and Zig at the bitcode level (this directory).

This backend is independent of the sBPF path: it reads the same IR dict
that ``compiler.ir.lower_module`` produces and touches nothing else. The
host code it produces is EXECUTABLE EVIDENCE ONLY. No proof claim attaches
to it, before or after LLVM optimisation; the proof claim stays with the
sBPF path.

C ABI
-----
Every Crust ``fn name(p1: T1, ...) -> R`` becomes::

    uint32_t <prefix><name>(T1 p1, ..., R *out);

``u64`` is ``uint64_t`` and ``bool`` is C ``bool`` (``_Bool``). The return
value is a status code; ``*out`` is written only when the status is 0::

    0  ok
    1  checked u64 overflow / underflow      (interp: "u64 overflow/underflow")
    2  division by zero                       (interp: "division by zero")
    3  trap("...")                            (interp: CrustTrap(message))
    4  assert(...) failed                     (interp: "assertion failed")
    5  no value: control reached the end of a value position without one
       (an else-less ``if`` that did not return; interp yields None)

Supported subset (everything the fn layer can express over u64 and bool):
u64/bool literals, U64_MAX, identifiers, let, return, expression
statements, ``!``, ``&&``/``||`` (short-circuit), checked ``+ - * / %``,
chained comparisons (lazy, like the interpreter), if/else and else-less
if, match on u64/bool scrutinees with literal, wildcard and binding arms,
calls between functions of the module, and the builtins trap, assert,
muldiv and ceildiv (128-bit intermediate, checked result).

Unsupported, rejected with ``LlvmUnsupported`` (never miscompiled):
``str`` values anywhere except as the literal argument of ``trap`` (str
params, returns, lets, matches and comparisons); functions declared to
return ``never``; ``policy`` declarations are not lowered (the policy layer
lives in core.py and has no host form) and are listed in the manifest as
skipped. Trap messages are not carried across the ABI, only the code.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

try:
    from compiler.errors import CompileError
except ModuleNotFoundError:  # run as a script from a checkout: add the repo root
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from compiler.errors import CompileError

SCHEMA = "crust/ir/v1"
MANIFEST_SCHEMA = "crust/llvm-exports/v1"
U64_MAX = (1 << 64) - 1

ST_OK, ST_OVERFLOW, ST_DIVZERO, ST_TRAP, ST_ASSERT, ST_NOVALUE = range(6)
STATUS_NAMES = {ST_OK: "ok", ST_OVERFLOW: "overflow", ST_DIVZERO: "div_zero",
                ST_TRAP: "trap", ST_ASSERT: "assert", ST_NOVALUE: "no_value"}

_LL = {"u64": "i64", "bool": "i1"}
_C = {"u64": "uint64_t", "bool": "bool"}
_ZIG = {"u64": "u64", "bool": "bool"}
_INTRINSICS = {
    "+": "llvm.uadd.with.overflow.i64",
    "-": "llvm.usub.with.overflow.i64",
    "*": "llvm.umul.with.overflow.i64",
}
_ICMP = {"==": "eq", "!=": "ne", "<": "ult", "<=": "ule", ">": "ugt", ">=": "uge"}


class LlvmUnsupported(CompileError):
    """A construct outside the subset this backend lowers."""


def _i64(value: int) -> str:
    if not 0 <= value <= U64_MAX:
        raise LlvmUnsupported(f"integer {value} does not fit u64")
    return str(value - (1 << 64) if value >= 1 << 63 else value)


def _check_sig_type(t, fn, what):
    if t not in _LL:
        raise LlvmUnsupported(
            f"fn {fn!r}: {what} of type {t} is not supported by the LLVM backend "
            f"(only u64 and bool cross the C ABI)")


class _Fn:
    def __init__(self, fn, sigs, prefix):
        self.fn = fn
        self.sigs = sigs
        self.prefix = prefix
        self.allocas = []
        self.body = []
        self.n = 0
        self.open = True
        self.trap_blocks = {}

    # ----------------------------------------------------------- plumbing
    def tmp(self, hint="t"):
        self.n += 1
        return f"%{hint}{self.n}"

    def lbl(self, hint):
        self.n += 1
        return f"{hint}{self.n}"

    def emit(self, line):
        if not self.open:  # code after a terminator: give it a dead block
            self.label(self.lbl("dead"))
        self.body.append("  " + line)

    def term(self, line):
        self.emit(line)
        self.open = False

    def label(self, name):
        if self.open:  # fall through into the new block explicitly
            self.body.append(f"  br label %{name}")
        self.body.append(f"{name}:")
        self.open = True

    def alloca(self, ty):
        name = self.tmp("slot")
        self.allocas.append(f"  {name} = alloca {ty}")
        return name

    def trap_to(self, status):
        if status not in self.trap_blocks:
            self.trap_blocks[status] = self.lbl(f"trap.{STATUS_NAMES[status]}.")
        return self.trap_blocks[status]

    def ret_status(self, status):
        self.term(f"ret i32 {status}")

    def unsupported(self, what):
        return LlvmUnsupported(f"fn {self.fn['name']!r}: {what} is not supported "
                               f"by the LLVM backend")

    # -------------------------------------------------------------- lower
    def lower(self):
        fn = self.fn
        name = fn["name"]
        if fn["returns"] == "never":
            raise self.unsupported("a function returning never")
        _check_sig_type(fn["returns"], name, "return value")
        params, env = [], {"U64_MAX": (_i64(U64_MAX), "u64")}
        for p in fn["params"]:
            _check_sig_type(p["type"], name, f"parameter {p['name']!r}")
            reg = f"%p.{p['name']}"
            ext = " zeroext" if p["type"] == "bool" else ""
            params.append(f"{_LL[p['type']]} noundef{ext} {reg}")
            env[p["name"]] = (reg, p["type"])
        params.append("ptr noundef nonnull %out")
        value = self.block(fn["body"], env, need=True)
        if self.open:
            if fn["body"]["tail"] is None or value is None:
                self.ret_status(ST_NOVALUE)
            else:
                self.store_out("%out", value, fn["returns"])
                self.ret_status(ST_OK)
        for status, label in sorted(self.trap_blocks.items()):
            self.label(label)
            self.ret_status(status)
        head = f"define i32 @{self.prefix}{name}({', '.join(params)}) #0 {{"
        return "\n".join([head, "entry:", *self.allocas, *self.body, "}"])

    def store_out(self, ptr, value, ty):
        if ty == "bool":
            byte = self.tmp("b")
            self.emit(f"{byte} = zext i1 {value} to i8")
            self.emit(f"store i8 {byte}, ptr {ptr}")
        else:
            self.emit(f"store i64 {value}, ptr {ptr}")

    def block(self, blk, env, need):
        env = dict(env)
        for st in blk["stmts"]:
            kind = st["kind"]
            if kind == "let":
                if st["type"] == "str" or st["expr"]["type"] == "str":
                    raise self.unsupported(f"let {st['name']!r} of type str")
                v = self.expr(st["expr"], env, need=True)
                ty = st["type"] if st["type"] != "never" else st["expr"]["type"]
                env[st["name"]] = (v if v is not None else "poison", ty)
            elif kind == "return":
                v = self.expr(st["expr"], env, need=True)
                if self.open and v is not None:
                    self.store_out("%out", v, self.fn["returns"])
                    self.ret_status(ST_OK)
            elif kind == "expr":
                self.expr(st["expr"], env, need=False)
            else:  # pragma: no cover - ir.py emits no other kinds
                raise self.unsupported(f"statement {kind!r}")
        if blk["tail"] is None:
            return None
        return self.expr(blk["tail"], env, need=need)

    def expr(self, node, env, need):
        """Lower one expression. Returns an SSA value, or None when the
        expression has no value (never-typed). When a value is needed and
        a never-typed expression falls through, the function returns status
        5 (no value), mirroring the interpreter's None."""
        if node["type"] == "str" and not (node["kind"] == "str"):
            raise self.unsupported(f"a {node['kind']} expression of type str")
        v = self._expr(node, env)
        if node["type"] == "never":
            if need and self.open:
                self.ret_status(ST_NOVALUE)
            return None
        return v

    def operand(self, node, env, ty):
        v = self.expr(node, env, need=True)
        return v if v is not None else "poison"

    def _expr(self, node, env):
        k = node["kind"]
        if k == "int":
            return _i64(node["value"])
        if k == "bool":
            return "true" if node["value"] else "false"
        if k == "str":
            raise self.unsupported("a str value outside trap(\"...\")")
        if k == "ident":
            if node["name"] not in env:  # pragma: no cover - checker rejects
                raise self.unsupported(f"unknown identifier {node['name']!r}")
            reg, ty = env[node["name"]]
            if ty == "str":
                raise self.unsupported(f"identifier {node['name']!r} of type str")
            return reg
        if k == "unary":
            v = self.operand(node["expr"], env, "bool")
            r = self.tmp()
            self.emit(f"{r} = xor i1 {v}, true")
            return r
        if k == "binop":
            if node["op"] in ("&&", "||"):
                return self.logical(node, env)
            return self.arith(node, env)
        if k == "compare":
            return self.compare(node, env)
        if k == "if":
            return self.if_(node, env)
        if k == "match":
            return self.match(node, env)
        if k == "call":
            return self.call(node, env)
        raise self.unsupported(f"expression kind {k!r}")  # pragma: no cover

    def logical(self, node, env):
        slot = self.alloca("i1")
        rhs, end = self.lbl("sc.rhs."), self.lbl("sc.end.")
        lv = self.operand(node["left"], env, "bool")
        self.emit(f"store i1 {lv}, ptr {slot}")
        if node["op"] == "&&":
            self.term(f"br i1 {lv}, label %{rhs}, label %{end}")
        else:
            self.term(f"br i1 {lv}, label %{end}, label %{rhs}")
        self.label(rhs)
        rv = self.operand(node["right"], env, "bool")
        self.emit(f"store i1 {rv}, ptr {slot}")
        self.label(end)
        r = self.tmp()
        self.emit(f"{r} = load i1, ptr {slot}")
        return r

    def arith(self, node, env):
        a = self.operand(node["left"], env, "u64")
        b = self.operand(node["right"], env, "u64")
        op = node["op"]
        if op in _INTRINSICS:
            pair, r, ovf = self.tmp("ov"), self.tmp(), self.tmp("of")
            self.emit(f"{pair} = call {{ i64, i1 }} @{_INTRINSICS[op]}(i64 {a}, i64 {b})")
            self.emit(f"{r} = extractvalue {{ i64, i1 }} {pair}, 0")
            self.emit(f"{ovf} = extractvalue {{ i64, i1 }} {pair}, 1")
            ok = self.lbl("ok.")
            self.term(f"br i1 {ovf}, label %{self.trap_to(ST_OVERFLOW)}, label %{ok}")
            self.label(ok)
            return r
        if op in ("/", "%"):
            self.div_guard(b)
            r = self.tmp()
            self.emit(f"{r} = {'udiv' if op == '/' else 'urem'} i64 {a}, {b}")
            return r
        raise self.unsupported(f"operator {op!r}")  # pragma: no cover

    def div_guard(self, d):
        z, ok = self.tmp("z"), self.lbl("nz.")
        self.emit(f"{z} = icmp eq i64 {d}, 0")
        self.term(f"br i1 {z}, label %{self.trap_to(ST_DIVZERO)}, label %{ok}")
        self.label(ok)

    def compare(self, node, env):
        first = node["first"]
        prev_ty = first["type"]
        prev = self.operand(first, env, prev_ty)
        ops = node["ops"]
        if len(ops) == 1:
            return self.icmp(ops[0], prev, prev_ty, env)[0]
        slot = self.alloca("i1")
        false_l, end = self.lbl("cmp.false."), self.lbl("cmp.end.")
        for i, op in enumerate(ops):
            c, prev, prev_ty = self.icmp(op, prev, prev_ty, env)
            if i == len(ops) - 1:
                self.emit(f"store i1 {c}, ptr {slot}")
                self.term(f"br label %{end}")
            else:
                nxt = self.lbl("cmp.next.")
                self.term(f"br i1 {c}, label %{nxt}, label %{false_l}")
                self.label(nxt)
        self.label(false_l)
        self.emit(f"store i1 false, ptr {slot}")
        self.label(end)
        r = self.tmp()
        self.emit(f"{r} = load i1, ptr {slot}")
        return r

    def icmp(self, op, prev, prev_ty, env):
        rhs = op["rhs"]
        ty = rhs["type"] if rhs["type"] != "never" else prev_ty
        if "str" in (ty, prev_ty):
            raise self.unsupported("comparison of str values")
        cur = self.operand(rhs, env, ty)
        if ty == "never":  # both sides never: unreachable, any i1 will do
            return "poison", cur, ty
        c = self.tmp("c")
        self.emit(f"{c} = icmp {_ICMP[op['op']]} {_LL[ty]} {prev}, {cur}")
        return c, cur, ty

    def result_slot(self, ty):
        if ty == "never":
            return None
        if ty not in _LL:
            raise self.unsupported(f"a branch value of type {ty}")
        return self.alloca(_LL[ty])

    def put(self, slot, ty, value):
        if slot is not None and self.open and value is not None:
            self.emit(f"store {_LL[ty]} {value}, ptr {slot}")

    def take(self, slot, ty):
        if slot is None:
            return None
        r = self.tmp()
        self.emit(f"{r} = load {_LL[ty]}, ptr {slot}")
        return r

    def if_(self, node, env):
        ty = node["type"]
        slot = self.result_slot(ty)
        cond = self.operand(node["cond"], env, "bool")
        then_l, end = self.lbl("then."), self.lbl("endif.")
        else_l = self.lbl("else.") if node["else"] is not None else end
        self.term(f"br i1 {cond}, label %{then_l}, label %{else_l}")
        self.label(then_l)
        self.put(slot, ty, self.block(node["then"], env, need=slot is not None))
        if self.open:
            self.term(f"br label %{end}")
        if node["else"] is not None:
            self.label(else_l)
            other = node["else"]
            if other.get("kind") == "block":
                v = self.block(other, env, need=slot is not None)
            else:
                v = self.expr(other, env, need=slot is not None)
            self.put(slot, ty, v)
            if self.open:
                self.term(f"br label %{end}")
        self.label(end)
        return self.take(slot, ty)

    def match(self, node, env):
        ty = node["type"]
        st = node["scrut"]["type"]
        if st not in _LL:
            raise self.unsupported(f"match on a {st} scrutinee")
        slot = self.result_slot(ty)
        scrut = self.operand(node["scrut"], env, st)
        end = self.lbl("endmatch.")
        for arm in node["arms"]:
            pat = arm["pattern"]
            arm_env = env
            body = self.lbl("arm.")
            nxt = None
            if pat["kind"] == "lit":
                value = pat["value"]
                lit = ("true" if value else "false") if st == "bool" else _i64(value)
                if (st == "bool") != (type(value) is bool):  # pragma: no cover
                    raise self.unsupported("a match pattern of a different type")
                c, nxt = self.tmp("c"), self.lbl("arm.next.")
                self.emit(f"{c} = icmp eq {_LL[st]} {scrut}, {lit}")
                self.term(f"br i1 {c}, label %{body}, label %{nxt}")
            else:
                if pat["kind"] == "binding":
                    arm_env = {**env, pat["name"]: (scrut, st)}
                self.term(f"br label %{body}")
            self.label(body)
            self.put(slot, ty, self.expr(arm["expr"], arm_env, need=slot is not None))
            if self.open:
                self.term(f"br label %{end}")
            if nxt is None:
                break  # wildcard/binding: later arms are unreachable
            self.label(nxt)
        else:
            self.ret_status(ST_NOVALUE)  # unreachable after the checker
        self.label(end)
        return self.take(slot, ty)

    def call(self, node, env):
        name, args = node["name"], node["args"]
        if name == "trap":
            if args and args[0]["kind"] != "str":
                self.expr(args[0], env, need=False)
            self.ret_status(ST_TRAP)
            return None
        if name == "assert":
            v = self.operand(args[0], env, "bool")
            ok = self.lbl("assert.ok.")
            self.term(f"br i1 {v}, label %{ok}, label %{self.trap_to(ST_ASSERT)}")
            self.label(ok)
            return "true"
        vals = [self.operand(a, env, a["type"]) for a in args]
        if name in ("muldiv", "ceildiv"):
            return self.muldiv(name, *vals)
        if name not in self.sigs:  # pragma: no cover - checker rejects
            raise self.unsupported(f"call to unknown fn {name!r}")
        ptypes, ret = self.sigs[name]
        if ret == "never":
            raise self.unsupported(f"call to {name!r}, which returns never")
        out = self.alloca("i64" if ret == "u64" else "i8")
        parts = []
        for v, t in zip(vals, ptypes):
            parts.append(f"{_LL[t]} noundef{' zeroext' if t == 'bool' else ''} {v}")
        parts.append(f"ptr noundef nonnull {out}")
        status, bad, ok = self.tmp("st"), self.tmp("bad"), self.lbl("call.ok.")
        prop = self.lbl("call.err.")
        self.emit(f"{status} = call i32 @{self.prefix}{name}({', '.join(parts)})")
        self.emit(f"{bad} = icmp ne i32 {status}, 0")
        self.term(f"br i1 {bad}, label %{prop}, label %{ok}")
        self.label(prop)
        self.term(f"ret i32 {status}")
        self.label(ok)
        r = self.tmp()
        if ret == "bool":
            byte = self.tmp("b")
            self.emit(f"{byte} = load i8, ptr {out}")
            self.emit(f"{r} = trunc i8 {byte} to i1")
        else:
            self.emit(f"{r} = load i64, ptr {out}")
        return r

    def muldiv(self, name, a, b, d):
        self.div_guard(d)
        a2, b2, d2, p, q = (self.tmp(h) for h in ("wa", "wb", "wd", "wp", "wq"))
        self.emit(f"{a2} = zext i64 {a} to i128")
        self.emit(f"{b2} = zext i64 {b} to i128")
        self.emit(f"{d2} = zext i64 {d} to i128")
        self.emit(f"{p} = mul nuw i128 {a2}, {b2}")
        self.emit(f"{q} = udiv i128 {p}, {d2}")
        if name == "ceildiv":
            rem, nz, inc, q2 = (self.tmp(h) for h in ("wr", "wnz", "winc", "wq"))
            self.emit(f"{rem} = urem i128 {p}, {d2}")
            self.emit(f"{nz} = icmp ne i128 {rem}, 0")
            self.emit(f"{inc} = zext i1 {nz} to i128")
            self.emit(f"{q2} = add nuw i128 {q}, {inc}")
            q = q2
        big, ok, r = self.tmp("big"), self.lbl("fits."), self.tmp()
        self.emit(f"{big} = icmp ugt i128 {q}, {U64_MAX}")
        self.term(f"br i1 {big}, label %{self.trap_to(ST_OVERFLOW)}, label %{ok}")
        self.label(ok)
        self.emit(f"{r} = trunc i128 {q} to i64")
        return r


def _signatures(ir):  # noqa: D401 - helper
    return {f["name"]: ([p["type"] for p in f["params"]], f["returns"])
            for f in ir["functions"]}


def _calls(node, acc):
    if isinstance(node, dict):
        if node.get("kind") == "call":
            acc.add(node["name"])
        for v in node.values():
            _calls(v, acc)
    elif isinstance(node, list):
        for v in node:
            _calls(v, acc)
    return acc


def select_functions(ir: dict, prefix="crust_", skip_unsupported=False):
    """Return (lowered [(fn, text)], skipped {name: reason}).

    Strict by default: the first unsupported construct raises. With
    skip_unsupported, unsupported functions (and, transitively, every
    function that calls one) are left out and reported, never miscompiled.
    """
    sigs = _signatures(ir)
    skipped, texts = {}, {}
    for fn in ir["functions"]:
        try:
            texts[fn["name"]] = _Fn(fn, sigs, prefix).lower()
        except LlvmUnsupported as exc:
            if not skip_unsupported:
                raise
            skipped[fn["name"]] = exc.message
    changed = True
    while changed:
        changed = False
        for fn in ir["functions"]:
            name = fn["name"]
            if name in skipped:
                continue
            bad = sorted(c for c in _calls(fn["body"], set()) if c in skipped)
            if bad:
                skipped[name] = f"fn {name!r} calls unsupported fn {bad[0]!r}"
                changed = True
    lowered = [(fn, texts[fn["name"]]) for fn in ir["functions"]
               if fn["name"] not in skipped]
    return lowered, skipped


def _fn_attrs(extra):
    """Extra function attributes, e.g. '"target-cpu"="generic"
    "target-features"="+neon,..."'. LLVM refuses to inline a callee whose
    target attributes are not compatible with the caller's, so Crust
    functions should carry the same target-cpu/target-features as the C++
    and Zig modules they are linked with (tools/polyglot.bzl probes them)."""
    extra = (extra or "").strip()
    if any(c in extra for c in "{}\n"):
        raise LlvmUnsupported("function attributes must not contain braces or newlines")
    return "nounwind" + (" " + extra if extra else "")


def generate_llvm(ir: dict, *, module_name="crust", prefix="crust_",
                  triple=None, datalayout=None, skip_unsupported=False,
                  fn_attrs=None) -> str:
    """Lower a crust/ir/v1 dict to deterministic textual LLVM IR."""
    if ir.get("schema") != SCHEMA:
        raise LlvmUnsupported(f"expected IR schema {SCHEMA}, got {ir.get('schema')!r}")
    lowered, skipped = select_functions(ir, prefix, skip_unsupported)
    out = [f"; ModuleID = 'crust:{module_name}'",
           "; Generated by research/llvm-host/bazel-thinlto/crust_llvm.py from crust/ir/v1.",
           "; Host code: executable evidence only, not covered by Crust proofs.",
           f'source_filename = "{module_name}.crust"']
    if datalayout:
        out.append(f'target datalayout = "{datalayout}"')
    if triple:
        out.append(f'target triple = "{triple}"')
    for name, reason in sorted(skipped.items()):
        out.append(f"; skipped {name}: {reason}")
    out.append("")
    for _, text in lowered:
        out.append(text)
        out.append("")
    for op in ("+", "-", "*"):
        out.append(f"declare {{ i64, i1 }} @{_INTRINSICS[op]}(i64, i64) #1")
    out += ["", f"attributes #0 = {{ {_fn_attrs(fn_attrs)} }}",
            "attributes #1 = { nocallback nofree nosync nounwind speculatable "
            "willreturn memory(none) }", ""]
    return "\n".join(out)


def exports_manifest(ir: dict, *, module_name="crust", prefix="crust_",
                     ll_text=None, skip_unsupported=False) -> dict:
    lowered, skipped = select_functions(ir, prefix, skip_unsupported)
    exports = []
    for f, _ in lowered:
        exports.append({
            "crust_name": f["name"],
            "symbol": prefix + f["name"],
            "params": [{"name": p["name"], "type": p["type"]} for p in f["params"]],
            "returns": f["returns"],
            "llvm_type": "i32 (" + ", ".join(
                [_LL[p["type"]] for p in f["params"]] + ["ptr"]) + ")",
        })
    manifest = {"schema": MANIFEST_SCHEMA, "module": module_name,
                "status_codes": {str(k): v for k, v in STATUS_NAMES.items()},
                "exports": exports,
                "skipped_functions": dict(sorted(skipped.items())),
                "skipped_policies": [p["name"] for p in ir.get("policies", [])],
                "claim": "executable evidence only; no proof claim for host code"}
    if ll_text is not None:
        manifest["ll_sha256"] = hashlib.sha256(ll_text.encode()).hexdigest()
    return manifest


def c_header(ir: dict, *, module_name="crust", prefix="crust_",
             skip_unsupported=False) -> str:
    fns = [f for f, _ in select_functions(ir, prefix, skip_unsupported)[0]]
    guard = f"CRUST_{module_name.upper()}_H".replace("-", "_")
    lines = [f"/* Generated by crust_llvm.py: C ABI of Crust module "
             f"{module_name}. */",
             "/* Status: 0 ok, 1 overflow, 2 div_zero, 3 trap, 4 assert, "
             "5 no_value; *out written only on 0. */",
             f"#ifndef {guard}", f"#define {guard}",
             "#include <stdbool.h>", "#include <stdint.h>",
             "#ifdef __cplusplus", 'extern "C" {', "#endif"]
    for f in ir["functions"]:
        params = [f"{_C[p['type']]} {p['name']}" for p in f["params"]]
        params.append(f"{_C[f['returns']]} *out")
        lines.append(f"uint32_t {prefix}{f['name']}({', '.join(params)});")
    lines += ["#ifdef __cplusplus", "}", "#endif", f"#endif /* {guard} */", ""]
    return "\n".join(lines)


def zig_externs(ir: dict, *, prefix="crust_", skip_unsupported=False) -> str:
    lines = []
    for f, _ in select_functions(ir, prefix, skip_unsupported)[0]:
        params = [f"{p['name']}: {_ZIG[p['type']]}" for p in f["params"]]
        params.append(f"out: *{_ZIG[f['returns']]}")
        lines.append(f"pub extern fn {prefix}{f['name']}({', '.join(params)}) u32;")
    return "\n".join(lines) + "\n"


def load_ir(path: Path) -> dict:
    from compiler.ir import lower_module
    from compiler.parser import parse_source
    from compiler.typecheck import check_module
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise CompileError(f"cannot read UTF-8 source: {exc}")
    module = parse_source(source)
    protections = check_module(module)
    return lower_module(module, protections)


def add_arguments(p):
    p.add_argument("source", type=Path, help=".crust source (fn layer)")
    p.add_argument("--out", type=Path, required=True, help="output .ll path")
    p.add_argument("--module-name", help="module name (default: source stem)")
    p.add_argument("--prefix", default="crust_", help="exported symbol prefix")
    p.add_argument("--triple", help="target triple to stamp into the module")
    p.add_argument("--datalayout", help="target datalayout to stamp into the module")
    p.add_argument("--header", type=Path, help="also write a C header")
    p.add_argument("--zig-externs", type=Path, help="also write Zig extern decls")
    p.add_argument("--fn-attrs-file", type=Path,
                   help="file with extra LLVM function attributes (e.g. the target-cpu "
                        "and target-features of the toolchain Crust links with)")
    p.add_argument("--skip-unsupported", action="store_true",
                   help="leave out (and report) functions outside the subset "
                        "instead of failing")
    p.add_argument("--manifest", type=Path,
                   help="also write the exports manifest (crust/llvm-exports/v1)")


def run(args) -> int:
    try:
        ir = load_ir(args.source)
        name = args.module_name or args.source.stem
        skip = args.skip_unsupported
        attrs = None
        if args.fn_attrs_file:
            try:
                attrs = args.fn_attrs_file.read_text(encoding="utf-8")
            except OSError as exc:
                raise CompileError(f"cannot read --fn-attrs-file: {exc}")
        text = generate_llvm(ir, module_name=name, prefix=args.prefix,
                             triple=args.triple, datalayout=args.datalayout,
                             skip_unsupported=skip, fn_attrs=attrs)
        outputs = [(args.out, text)]
        if args.header:
            outputs.append((args.header, c_header(ir, module_name=name, prefix=args.prefix,
                                                  skip_unsupported=skip)))
        if args.zig_externs:
            outputs.append((args.zig_externs, zig_externs(ir, prefix=args.prefix,
                                                          skip_unsupported=skip)))
        if args.manifest:
            m = exports_manifest(ir, module_name=name, prefix=args.prefix, ll_text=text,
                                 skip_unsupported=skip)
            outputs.append((args.manifest, json.dumps(m, indent=2, sort_keys=True) + "\n"))
    except CompileError as exc:
        print(exc.format(str(args.source)), file=sys.stderr)
        return 1
    for path, data in outputs:
        if path.exists() and path.resolve() == args.source.resolve():
            print(f"{args.source}: error: output would overwrite the input", file=sys.stderr)
            return 1
        path.write_text(data, encoding="utf-8", newline="\n")
    print(f"{args.source}: emitted -> {args.out} (llvm-ir, host, executable evidence only)")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="crust_llvm.py",
                                description="lower a .crust fn module to LLVM IR")
    add_arguments(p)
    return run(p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
