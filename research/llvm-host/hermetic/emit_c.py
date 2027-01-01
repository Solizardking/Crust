"""C11 backend for host Crust (research/llvm-host/hermetic/host.py).

Consumes host.load(source) unchanged and emits strict, bounds-checked, overflow-checked
C11 matching host.py's exact ABI:
  int32_t crust_<fn>(..., uint64_t *out)   // 0 = success, 1 = trap (*out untouched)

This enables compiling host Crust programs with a system C compiler (e.g. gcc) when
the pinned Zig/LLVM toolchain is not installed. It does not modify core Crust, sBPF,
or Lean backends, and receipts must explicitly record that gcc/C11 was used instead
of pinned Zig 0.15.2 / LLVM 20.1.2.
"""
import re
from compiler import ast_nodes as A
from compiler.typecheck import U64_MAX
import host

_CMP = {"==": "==", "!=": "!=", "<": "<", "<=": "<=", ">": ">", ">=": ">="}
_OVF = {"+": "__builtin_add_overflow", "-": "__builtin_sub_overflow", "*": "__builtin_mul_overflow"}


class _CEmitter:
    def __init__(self, fn, functions):
        self.fn = fn
        self.functions = functions
        self.lines = []
        self.tmp_n = 0
        self.var_n = 0
        self.indent = 1

    def fresh(self, prefix="t"):
        self.tmp_n += 1
        return f"_{prefix}{self.tmp_n}"

    def fresh_var(self, name):
        self.var_n += 1
        safe = re.sub(r"[^A-Za-z0-9_]", "_", name)
        return f"v_{safe}_{self.var_n}"

    def emit(self, text):
        self.lines.append("    " * self.indent + text)

    def _ctype(self, typ):
        return "bool" if typ == "bool" else "uint64_t"

    def render(self):
        params = []
        env = {"U64_MAX": ("scalar", f"UINT64_C({U64_MAX})", "u64")}
        for name, typ in self.fn.params:
            if typ in host.SLICES:
                elem = "uint8_t" if host.SLICES[typ] == 1 else "uint64_t"
                const = "" if typ.startswith("mut ") else "const "
                p_ptr = f"{name}_"
                p_len = f"{name}_len"
                params.extend([f"{const}{elem} *{p_ptr}", f"uint64_t {p_len}"])
                env[name] = ("slice", p_ptr, p_len, typ)
            else:
                p_var = f"{name}_"
                params.append(f"uint64_t {p_var}")
                env[name] = ("scalar", p_var, "u64")
        params.append("uint64_t *crust_out")
        sig = f"int32_t crust_{self.fn.name}({', '.join(params)})"
        self.lines = [f"{sig} {{"]
        self.indent = 1
        res = self.block_value(self.fn.body, env)
        if res is not None:
            self.emit(f"*crust_out = {res};")
            self.emit("return 0;")
        self.lines.append("}")
        return sig + ";", "\n".join(self.lines)

    def trap_if(self, cond):
        self.emit(f"if ({cond}) {{ CQ_TRAP(\"{self.fn.name}\", __LINE__); return 1; }}")

    def block_value(self, block, env):
        env = dict(env)
        if not self.statements(block, env):
            return None
        if block.tail is None:
            return None
        return self.expr(block.tail, env)

    def block_effect(self, block, env):
        env = dict(env)
        if not self.statements(block, env):
            return False
        if block.tail is not None:
            self.expr(block.tail, env)
        return True

    def statements(self, block, env):
        for stmt in block.stmts:
            if isinstance(stmt, A.Return):
                val = self.expr(stmt.expr, env)
                if val is not None:
                    self.emit(f"*crust_out = {val};")
                    self.emit("return 0;")
                return False
            if isinstance(stmt, A.Let):
                val = self.expr(stmt.expr, env)
                if val is None:
                    return False
                typ = stmt.expr.typ
                cname = self.fresh_var(stmt.name)
                self.emit(f"{self._ctype(typ)} {cname} = {val};")
                env[stmt.name] = ("scalar", cname, typ)
            elif isinstance(stmt, host.Assign):
                val = self.expr(stmt.expr, env)
                if val is None:
                    return False
                _, cname, _ = env[stmt.name]
                self.emit(f"{cname} = {val};")
            elif isinstance(stmt, host.Store):
                _, ptr, length, typ = env[stmt.name]
                idx = self.expr(stmt.at, env)
                if idx is None:
                    return False
                self.trap_if(f"{idx} >= {length}")
                val = self.expr(stmt.expr, env)
                if val is None:
                    return False
                if host.SLICES[typ] == 1:
                    self.trap_if(f"{val} > UINT64_C(255)")
                    self.emit(f"{ptr}[{idx}] = (uint8_t)({val});")
                else:
                    self.emit(f"{ptr}[{idx}] = {val};")
            elif isinstance(stmt, host.For):
                first = self.expr(stmt.first, env)
                if first is None:
                    return False
                end = self.expr(stmt.end, env)
                if end is None:
                    return False
                end_var = self.fresh("end")
                idx_var = self.fresh_var(stmt.name)
                self.emit(f"uint64_t {end_var} = {end};")
                self.emit(f"for (uint64_t {idx_var} = {first}; {idx_var} < {end_var}; ++{idx_var}) {{")
                self.indent += 1
                self.block_effect(stmt.body, {**env, stmt.name: ("scalar", idx_var, "u64")})
                self.indent -= 1
                self.emit("}")
            elif isinstance(stmt, host.While):
                limit = self.expr(stmt.limit, env)
                if limit is None:
                    return False
                left_var = self.fresh("lim")
                self.emit(f"uint64_t {left_var} = {limit};")
                self.emit("for (;;) {")
                self.indent += 1
                cond = self.expr(stmt.cond, env)
                if cond is not None:
                    self.emit(f"if (!({cond})) break;")
                    self.trap_if(f"{left_var} == 0")
                    self.emit(f"--{left_var};")
                    self.block_effect(stmt.body, dict(env))
                self.indent -= 1
                self.emit("}")
            elif isinstance(stmt.expr, A.If):
                self.emit_if_effect(stmt.expr, env)
            else:
                if self.expr(stmt.expr, env) is None:
                    return False
        return True

    def emit_if_effect(self, node, env):
        cond = self.expr(node.cond, env)
        if cond is None:
            return
        self.emit(f"if ({cond}) {{")
        self.indent += 1
        self.block_effect(node.then, dict(env))
        self.indent -= 1
        if node.otherwise is None:
            self.emit("}")
        elif isinstance(node.otherwise, A.If):
            self.emit("} else {")
            self.indent += 1
            self.emit_if_effect(node.otherwise, dict(env))
            self.indent -= 1
            self.emit("}")
        else:
            self.emit("} else {")
            self.indent += 1
            self.block_effect(node.otherwise, dict(env))
            self.indent -= 1
            self.emit("}")

    def emit_if_value(self, node, env, dest_var):
        cond = self.expr(node.cond, env)
        if cond is None:
            return
        self.emit(f"if ({cond}) {{")
        self.indent += 1
        tval = self.block_value(node.then, dict(env))
        if tval is not None:
            self.emit(f"{dest_var} = {tval};")
        self.indent -= 1
        self.emit("} else {")
        self.indent += 1
        if isinstance(node.otherwise, A.If):
            self.emit_if_value(node.otherwise, dict(env), dest_var)
        else:
            eval_ = self.block_value(node.otherwise, dict(env))
            if eval_ is not None:
                self.emit(f"{dest_var} = {eval_};")
        self.indent -= 1
        self.emit("}")

    def expr(self, node, env):
        if isinstance(node, A.IntLit):
            return f"UINT64_C({node.value})"
        if isinstance(node, A.BoolLit):
            return "true" if node.value else "false"
        if isinstance(node, A.Ident):
            return env[node.name][1]
        if isinstance(node, host.Index):
            _, ptr, length, _ = env[node.name]
            idx = self.expr(node.at, env)
            if idx is None:
                return None
            self.trap_if(f"{idx} >= {length}")
            tmp = self.fresh("idx")
            self.emit(f"uint64_t {tmp} = (uint64_t)({ptr}[{idx}]);")
            return tmp
        if isinstance(node, A.Unary):
            val = self.expr(node.expr, env)
            return None if val is None else f"(!({val}))"
        if isinstance(node, A.BinOp):
            if node.op in host.LOGIC:
                left = self.expr(node.left, env)
                if left is None:
                    return None
                res = self.fresh("log")
                if node.op == "&&":
                    self.emit(f"bool {res} = false;")
                    self.emit(f"if ({left}) {{")
                else:
                    self.emit(f"bool {res} = true;")
                    self.emit(f"if (!({left})) {{")
                self.indent += 1
                right = self.expr(node.right, env)
                if right is not None:
                    self.emit(f"{res} = {right};")
                self.indent -= 1
                self.emit("}")
                return res
            left = self.expr(node.left, env)
            if left is None:
                return None
            right = self.expr(node.right, env)
            if right is None:
                return None
            res = self.fresh("ar")
            if node.op in ("/", "%"):
                rvar = self.fresh("div")
                self.emit(f"uint64_t {rvar} = {right};")
                self.trap_if(f"{rvar} == 0")
                self.emit(f"uint64_t {res} = {left} {node.op} {rvar};")
                return res
            self.emit(f"uint64_t {res};")
            self.trap_if(f"{_OVF[node.op]}({left}, {right}, &{res})")
            return res
        if isinstance(node, A.Compare):
            left = self.expr(node.first, env)
            if left is None:
                return None
            if len(node.ops) == 1:
                op, rnode = node.ops[0]
                right = self.expr(rnode, env)
                if right is None:
                    return None
                tmp = self.fresh("cmp")
                self.emit(f"bool {tmp} = ({left} {_CMP[op]} {right});")
                return tmp
            res = self.fresh("cmp")
            self.emit(f"bool {res} = true;")
            cur = self.fresh("cv")
            self.emit(f"uint64_t {cur} = {left};")
            for op, rnode in node.ops:
                self.emit(f"if ({res}) {{")
                self.indent += 1
                right = self.expr(rnode, env)
                if right is not None:
                    nxt = self.fresh("cv")
                    self.emit(f"uint64_t {nxt} = {right};")
                    self.emit(f"{res} = ({cur} {_CMP[op]} {nxt});")
                    self.emit(f"{cur} = {nxt};")
                self.indent -= 1
                self.emit("}")
            return res
        if isinstance(node, A.If):
            if node.typ == "never":
                self.emit_if_effect(node, env)
                return None
            res = self.fresh("ifv")
            self.emit(f"{self._ctype(node.typ)} {res} = {'false' if node.typ == 'bool' else '0'};")
            self.emit_if_value(node, env, res)
            return res
        if isinstance(node, A.Call):
            if node.name == "len":
                _, _, length, _ = env[node.args[0].name]
                return length
            if node.name == "assert":
                cond = self.expr(node.args[0], env)
                if cond is None:
                    return None
                self.trap_if(f"!({cond})")
                return "true"
            if node.name == "seek":
                _, ptr, length, _ = env[node.args[0].name]
                at = self.expr(node.args[1], env)
                if at is None:
                    return None
                x, y, low, high = (a.value for a in node.args[2:])
                res = self.fresh("seek")
                at_v = self.fresh("at")
                self.emit(f"uint64_t {at_v} = {at};")
                self.trap_if(f"{at_v} > {length}")
                self.emit(f"uint64_t {res} = crust_seek_bytes({ptr}, {length}, {at_v}, {x}, {y}, {low}, {high});")
                return res
            if node.name == "copy":
                _, to_ptr, to_len, _ = env[node.args[0].name]
                at = self.expr(node.args[1], env)
                if at is None:
                    return None
                _, s_ptr, s_len, _ = env[node.args[2].name]
                first = self.expr(node.args[3], env)
                if first is None:
                    return None
                end = self.expr(node.args[4], env)
                if end is None:
                    return None
                av, fv, ev, sz, after = (self.fresh(p) for p in ("at", "fr", "en", "sz", "af"))
                self.emit(f"uint64_t {av} = {at}, {fv} = {first}, {ev} = {end};")
                self.trap_if(f"{fv} > {ev} || {ev} > {s_len}")
                self.emit(f"uint64_t {sz} = {ev} - {fv};")
                self.emit(f"uint64_t {after};")
                self.trap_if(f"__builtin_add_overflow({av}, {sz}, &{after}) || {after} > {to_len}")
                self.emit(f"if ({sz} > 0) memcpy({to_ptr} + {av}, {s_ptr} + {fv}, (size_t){sz});")
                return after
            # User function call
            callee = self.functions[node.name]
            args = []
            for arg, (_, typ) in zip(node.args, callee.params):
                if typ in host.SLICES:
                    _, ptr, length, _ = env[arg.name]
                    args.extend([ptr, length])
                else:
                    val = self.expr(arg, env)
                    if val is None:
                        return None
                    args.append(val)
            res = self.fresh("call")
            self.emit(f"uint64_t {res} = 0;")
            args.append(f"&{res}")
            self.trap_if(f"crust_{node.name}({', '.join(args)}) != 0")
            return res
        raise ValueError(f"unsupported AST node {type(node).__name__}")


def lower_c(source, header_name="crust_module.h"):
    """Return (header_text, source_text) for a host Crust module."""
    functions = host.load(source)
    sigs = []
    bodies = []
    for fn in functions.values():
        sig, body = _CEmitter(fn, functions).render()
        sigs.append(sig)
        bodies.append(body)
    hdr = [
        "// Generated from host Crust via emit_c.py. 0 = success, 1 = trap (*out untouched).",
        "// Writable slices must not overlap any other argument.",
        "#pragma once",
        "#include <stdint.h>",
        "#ifdef __cplusplus",
        'extern "C" {',
        "#endif",
        *sigs,
        "#ifdef __cplusplus",
        "}",
        "#endif",
        "",
    ]
    c_src = [
        "// Generated from host Crust via emit_c.py (C11 backend matching host.py semantics).",
        "#include <stdbool.h>",
        "#include <stdint.h>",
        "#include <string.h>",
        "#ifdef CQ_DEBUG_TRAP",
        "#include <stdio.h>",
        "#define CQ_TRAP(fn, ln) fprintf(stderr, \"TRAP in %s line %d\\n\", fn, ln)",
        "#else",
        "#define CQ_TRAP(fn, ln) ((void)0)",
        "#endif",
        f'#include "{header_name}"',
        "",
        "static inline uint64_t crust_seek_bytes(const uint8_t *s, uint64_t n, uint64_t at,",
        "                                        uint8_t x, uint8_t y, uint8_t low, uint8_t high) {",
        "    for (uint64_t i = at; i < n; ++i) {",
        "        uint8_t c = s[i];",
        "        if (c == x || c == y || c < low || c > high) return i;",
        "    }",
        "    return n;",
        "}",
        "",
        "// Internal forward declarations",
        *sigs,
        "",
        "\n\n".join(bodies),
        "",
    ]
    return "\n".join(hdr), "\n".join(c_src)
