"""Lower a bounded checked-u64 subset of Crust to LLVM IR for the host experiment.

Input is the typed IR from the existing parser and type checker. The admitted
subset is: non-recursive functions whose parameters and result are all u64, using
u64/bool lets, literals, + - * / %, comparisons (chained too), && || !, if/else,
early return, assert(cond), and calls between functions of the same module.
Everything else raises Unsupported. Nothing is approximated.

Host ABI, unchanged from ../lower.py: i32 crust_<name>(u64..., u64 *out)
returns 0 on success, or 1 on CrustTrap with *out untouched.

This is an experiment, not the Crust backend. The sBPF compiler does not use it.
"""
from compiler.ir import lower_module
from compiler.parser import parse_source
from compiler.typecheck import U64_MAX, check_module

TRIPLE = "x86_64-unknown-linux-gnu"
# The layout Clang and Zig both use for this target on LLVM 19.1.
DATALAYOUT = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"

_OVERFLOW = {"+": "uadd", "-": "usub", "*": "umul"}
_DIVIDE = {"/": "udiv", "%": "urem"}
_COMPARE = {"==": "eq", "!=": "ne", "<": "ult", "<=": "ule", ">": "ugt", ">=": "uge"}
_LLVM = {"u64": "i64", "bool": "i1"}


class Unsupported(ValueError):
    """The module is valid Crust but outside the experimental host subset."""


def typed_functions(source: str) -> list:
    ast = parse_source(source)
    ir = lower_module(ast, check_module(ast))
    if ir["policies"]:
        raise Unsupported("policies are outside the host subset")
    if not ir["functions"]:
        raise Unsupported("module has no functions")
    for fn in ir["functions"]:
        if fn["returns"] != "u64" or any(p["type"] != "u64" for p in fn["params"]):
            raise Unsupported(f"{fn['name']}: every parameter and the result must be u64")
    _reject_recursion(ir["functions"])
    return ir["functions"]


def _calls(node):
    if isinstance(node, dict):
        if node.get("kind") == "call":
            yield node["name"]
        for value in node.values():
            yield from _calls(value)
    elif isinstance(node, list):
        for value in node:
            yield from _calls(value)


def _reject_recursion(functions):
    graph = {fn["name"]: set(_calls(fn["body"])) for fn in functions}
    done, active = set(), set()

    def visit(name):
        if name in active:
            raise Unsupported(f"{name}: recursion is outside the host subset")
        if name in done or name not in graph:
            return
        active.add(name)
        for callee in sorted(graph[name]):
            visit(callee)
        active.discard(name)
        done.add(name)

    for name in graph:
        visit(name)


class _Function:
    """Emits one function. An expression that always leaves yields None."""

    def __init__(self, fn):
        self.fn = fn
        self.lines, self.slots = [], []
        self.temps = self.labels = 0
        self.block = "entry"
        self.traps = False

    def temp(self):
        self.temps += 1
        return f"%t{self.temps}"

    def label(self, hint):
        self.labels += 1
        return f"{hint}{self.labels}"

    def emit(self, line):
        self.lines.append("  " + line)

    def start(self, label):
        self.lines.append(f"{label}:")
        self.block = label

    def trap_if(self, cond):
        self.traps = True
        ok = self.label("ok")
        self.emit(f"br i1 {cond}, label %trap, label %{ok}")
        self.start(ok)

    def render(self):
        env = {"U64_MAX": str(U64_MAX)}
        for index, param in enumerate(self.fn["params"]):
            env[param["name"]] = f"%a{index}"
        value = self.body(self.fn["body"], env)
        if value is not None:
            self.ret(value)
        params = [f"i64 %a{i}" for i in range(len(self.fn["params"]))] + ["ptr %out"]
        out = [f"define i32 @crust_{self.fn['name']}({', '.join(params)}) nounwind {{", "entry:"]
        out += [f"  {slot} = alloca i64, align 8" for slot in self.slots]
        out += self.lines
        if self.traps:
            out += ["trap:", "  ret i32 1"]
        return "\n".join(out + ["}"])

    def ret(self, value):
        self.emit(f"store i64 {value}, ptr %out, align 8")
        self.emit("ret i32 0")

    def body(self, block, env):
        env = dict(env)
        for stmt in block["stmts"]:
            value = self.expr(stmt["expr"], env)
            if value is None:
                return None
            if stmt["kind"] == "let":
                if stmt["type"] not in _LLVM:
                    raise Unsupported(f"let {stmt['name']}: type {stmt['type']}")
                env[stmt["name"]] = value
            elif stmt["kind"] == "return":
                self.ret(value)
                return None
        if block["tail"] is None:
            raise Unsupported("block without a final value")
        return self.expr(block["tail"], env)

    def expr(self, node, env):
        handler = getattr(self, "expr_" + node["kind"], None)
        if handler is None:
            raise Unsupported(f"{node['kind']} expressions are outside the host subset")
        return handler(node, env)

    def expr_int(self, node, env):
        return str(node["value"])

    def expr_bool(self, node, env):
        return "true" if node["value"] else "false"

    def expr_ident(self, node, env):
        return env[node["name"]]

    def expr_unary(self, node, env):
        value = self.expr(node["expr"], env)
        if value is None:
            return None
        out = self.temp()
        self.emit(f"{out} = xor i1 {value}, true")
        return out

    def expr_binop(self, node, env):
        op = node["op"]
        left = self.expr(node["left"], env)
        if left is None:
            return None
        if op in ("&&", "||"):
            return self.short_circuit(op, left, node["right"], env)
        right = self.expr(node["right"], env)
        if right is None:
            return None
        if op in _DIVIDE:
            zero, out = self.temp(), self.temp()
            self.emit(f"{zero} = icmp eq i64 {right}, 0")
            self.trap_if(zero)
            self.emit(f"{out} = {_DIVIDE[op]} i64 {left}, {right}")
            return out
        pair, flag, out = self.temp(), self.temp(), self.temp()
        self.emit(f"{pair} = call {{ i64, i1 }} @llvm.{_OVERFLOW[op]}.with.overflow.i64"
                  f"(i64 {left}, i64 {right})")
        self.emit(f"{flag} = extractvalue {{ i64, i1 }} {pair}, 1")
        self.trap_if(flag)
        self.emit(f"{out} = extractvalue {{ i64, i1 }} {pair}, 0")
        return out

    def short_circuit(self, op, left, right_node, env):
        rhs, end = self.label("rhs"), self.label("end")
        origin = self.block
        yes, no = (rhs, end) if op == "&&" else (end, rhs)
        self.emit(f"br i1 {left}, label %{yes}, label %{no}")
        self.start(rhs)
        right = self.expr(right_node, env)
        incoming = [("false" if op == "&&" else "true", origin)]
        if right is not None:
            incoming.append((right, self.block))
            self.emit(f"br label %{end}")
        self.start(end)
        return self.phi("bool", incoming)

    def phi(self, typ, incoming):
        out = self.temp()
        self.emit(f"{out} = phi {_LLVM[typ]} " + ", ".join(f"[ {v}, %{b} ]" for v, b in incoming))
        return out

    def expr_compare(self, node, env):
        previous = self.expr(node["first"], env)
        if previous is None:
            return None
        typ, end, incoming = node["first"]["type"], None, []
        for index, step in enumerate(node["ops"]):
            current = self.expr(step["rhs"], env)
            if current is None:
                raise Unsupported("comparison operand that never yields a value")
            if typ not in _LLVM:
                raise Unsupported(f"comparison of {typ}")
            out = self.temp()
            self.emit(f"{out} = icmp {_COMPARE[step['op']]} {_LLVM[typ]} {previous}, {current}")
            typ, previous = step["rhs"]["type"], current
            if index + 1 < len(node["ops"]):
                # A failed link stops the chain before later operands can trap.
                end = end or self.label("cmp")
                following = self.label("link")
                incoming.append(("false", self.block))
                self.emit(f"br i1 {out}, label %{following}, label %{end}")
                self.start(following)
        if end is None:
            return out
        incoming.append((out, self.block))
        self.emit(f"br label %{end}")
        self.start(end)
        return self.phi("bool", incoming)

    def expr_if(self, node, env):
        cond = self.expr(node["cond"], env)
        if cond is None:
            return None
        then, other, end = self.label("then"), self.label("else"), self.label("join")
        if node["else"] is None:
            # The checker only admits this form when the then-block returns.
            self.emit(f"br i1 {cond}, label %{then}, label %{end}")
            self.start(then)
            if self.body(node["then"], env) is not None:
                raise Unsupported("if without else must return")
            self.start(end)
            return "void"
        self.emit(f"br i1 {cond}, label %{then}, label %{other}")
        incoming = []
        for label, branch in ((then, node["then"]), (other, node["else"])):
            self.start(label)
            run = self.body if branch["kind"] == "block" else self.expr
            value = run(branch, env)
            if value is not None:
                incoming.append((value, self.block))
                self.emit(f"br label %{end}")
        if not incoming:
            return None
        self.start(end)
        if node["type"] not in _LLVM:
            raise Unsupported(f"if of type {node['type']}")
        return self.phi(node["type"], incoming)

    def expr_call(self, node, env):
        name = node["name"]
        if name in ("trap", "muldiv", "ceildiv"):
            raise Unsupported(f"{name}() is outside the host subset")
        args = []
        for arg in node["args"]:
            value = self.expr(arg, env)
            if value is None:
                return None
            args.append(value)
        if name == "assert":
            failed = self.temp()
            self.emit(f"{failed} = xor i1 {args[0]}, true")
            self.trap_if(failed)
            return "true"
        slot = f"%s{len(self.slots)}"
        self.slots.append(slot)
        status, bad, out = self.temp(), self.temp(), self.temp()
        joined = ", ".join([f"i64 {a}" for a in args] + [f"ptr {slot}"])
        self.emit(f"{status} = call i32 @crust_{name}({joined})")
        self.emit(f"{bad} = icmp ne i32 {status}, 0")
        self.trap_if(bad)
        self.emit(f"{out} = load i64, ptr {slot}, align 8")
        return out


def lower(source: str, name: str = "module") -> str:
    functions = [_Function(fn).render() for fn in typed_functions(source)]
    head = [
        "; experimental host ABI: 0 success, 1 CrustTrap; output unchanged on trap",
        f'source_filename = "{name}.crust"',
        f'target datalayout = "{DATALAYOUT}"',
        f'target triple = "{TRIPLE}"',
        "",
    ] + [f"declare {{ i64, i1 }} @llvm.{op}.with.overflow.i64(i64, i64)"
         for op in _OVERFLOW.values()]
    return "\n".join(head) + "\n\n" + "\n\n".join(functions) + "\n"


def c_header(source: str) -> str:
    """The C view of a module's interface. It changes only when a signature does."""
    out = ["// Generated from Crust typed IR. 0 = success, 1 = trap (out untouched).",
           "#pragma once", "#include <stdint.h>", "#ifdef __cplusplus", 'extern "C" {', "#endif"]
    for fn in typed_functions(source):
        params = [f"uint64_t {p['name']}_" for p in fn["params"]] + ["uint64_t *out"]
        out.append(f"int32_t crust_{fn['name']}({', '.join(params)});")
    return "\n".join(out + ["#ifdef __cplusplus", "}", "#endif"]) + "\n"


def zig_interface(source: str) -> str:
    """The Zig view of the same interface."""
    out = ["// Generated from Crust typed IR. 0 = success, 1 = trap (out untouched)."]
    for fn in typed_functions(source):
        params = ["u64"] * len(fn["params"]) + ["out: *u64"]
        params = [p if ":" in p else f"_: {p}" for p in params]
        out.append(f"pub extern fn crust_{fn['name']}({', '.join(params)}) callconv(.c) i32;")
    return "\n".join(out) + "\n"
