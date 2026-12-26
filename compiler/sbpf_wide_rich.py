"""Richer sbpf-wide-expr lowering: helper functions, bool, if, and several u64 results.

The straight-line single-u64 path stays in ``sbpf_wide_expr``. This module is
used when the source needs more than that. Bool values are 0 or 1. A bool
parameter rejects any instruction word other than 0 or 1. ``if`` evaluates
only the taken branch. Up to six u64 results are written to the 48-byte
output account, in the order named by ``outputs``.
"""
from . import ast_nodes as A
from .errors import CompileError
from .sbpf_finance_amm import CallAsm
from .sbpf_finance_wide import (
    ADD, ADDI, DIV, EXIT, IX, JEQI, JGT, JLTI, JNEI, LDX, MOD, MOV, MOVI, MUL, OUT, STX, SUB,
    elf, emit_muldiv, prelude,
)

JEQ, JA = 0x1d, 0x05
LDDW = 0x18
U64 = (1 << 64) - 1
IMM_MAX = 0x7fffffff
MAX_OUT = 6
MAX_DEPTH = 16


def _err(node, msg):
    raise CompileError(msg, getattr(node, "line", None), getattr(node, "col", None))


class _Rich:
    def __init__(self, fns, entry, outputs):
        self.fns = fns
        self.entry = entry
        self.outputs = outputs
        self.asm = CallAsm()
        self.slots = 0
        self.cold = []
        self.depth = 0

    def slot(self):
        self.slots += 1
        if self.slots > 62:
            raise CompileError("sbpf-wide-expr exceeds its stack-frame budget")
        return -8 * self.slots

    def mark(self):
        return self.slots

    def release(self, mark):
        self.slots = mark

    def const(self, dst, value):
        if value <= IMM_MAX:
            self.asm.op(MOVI, dst, i=value)
        else:
            low, high = value & 0xffffffff, value >> 32
            self.asm.op(LDDW, dst, i=low - (1 << 32) if low >> 31 else low)
            self.asm.op(0, i=high - (1 << 32) if high >> 31 else high)

    def load(self, dst, env, name, node):
        if name not in env:
            _err(node, f"unknown identifier {name!r}")
        base, off = env[name]
        self.asm.op(LDX, dst, base, off)

    def binop(self, op, d, t):
        asm = self.asm
        if op == "+":
            asm.op(ADD, d, t)
            asm.jmp(JGT, t, d, "reject")
        elif op == "-":
            asm.jmp(JGT, t, d, "reject")
            asm.op(SUB, d, t)
        elif op == "*":
            done = asm.fresh("mul")
            asm.jmp(JEQI, d, 0, done, 0)
            asm.op(MOVI, 0, i=-1)
            asm.op(DIV, 0, d)
            asm.jmp(JGT, t, 0, "reject")
            asm.label(done)
            asm.op(MUL, d, t)
        else:
            asm.jmp(JEQI, t, 0, "reject", 0)
            asm.op(DIV if op == "/" else MOD, d, t)

    def binop_imm(self, op, d, value):
        asm = self.asm
        if op == "+":
            asm.op(ADDI, d, i=value)
            asm.jmp(JLTI, d, 0, "reject", value)
        elif op == "-":
            asm.jmp(JLTI, d, 0, "reject", value)
            asm.op(ADDI, d, i=-value)
        elif op == "*":
            if value > 1:
                self.const(0, U64 // value)
                asm.jmp(JGT, d, 0, "reject")
                asm.op(0x27, d, i=value)
        else:
            asm.op(0x37 if op == "/" else 0x97, d, i=value)

    def ratio(self, node, env):
        """Leave floor or ceiling of a * b / d in r2. Uses r6-r8 like the straight-line path."""
        a, b, d = node.args
        up = node.name == "ceildiv"
        held = self.mark()
        sa, sb, sd = self.slot(), self.slot(), self.slot()
        self.emit_u64(a, env)
        self.asm.op(STX, 10, 2, sa)
        self.emit_u64(b, env)
        self.asm.op(STX, 10, 2, sb)
        self.emit_u64(d, env)
        self.asm.op(STX, 10, 2, sd)
        self.asm.op(LDX, 6, 10, sa)
        self.asm.op(LDX, 7, 10, sb)
        self.asm.op(LDX, 8, 10, sd)
        wide, back = self.asm.fresh("ratio.wide"), self.asm.fresh("ratio.back")
        self.asm.jmp(JEQI, 7, 0, wide, 0)
        self.asm.op(MOVI, 0, i=-1)
        self.asm.op(DIV, 0, 7)
        self.asm.jmp(JGT, 6, 0, wide)
        self.asm.op(MUL, 6, 7)
        self.asm.jmp(JEQI, 8, 0, "reject", 0)
        if up:
            self.asm.op(MOV, 0, 6)
            self.asm.op(MOD, 0, 8)
        self.asm.op(DIV, 6, 8)
        if up:
            self.asm.jmp(JEQI, 0, 0, back, 0)
            self.asm.op(ADDI, 6, i=1)
        self.asm.label(back)
        self.cold.append((wide, back, up))
        self.asm.op(MOV, 2, 6)
        self.release(held)

    def emit_cold(self, wide, back, up):
        asm = self.asm
        asm.label(wide)
        asm.call("muldiv")
        asm.jmp(JNEI, 5, 0, "reject", 0)
        if up:
            exact = asm.fresh("ratio.exact")
            asm.op(MUL, 6, 7)
            asm.op(MOV, 7, 0)
            asm.op(MUL, 7, 8)
            asm.jmp(JEQ, 6, 7, exact)
            asm.jmp(JEQI, 0, 0, "reject", -1)
            asm.op(ADDI, 0, i=1)
            asm.label(exact)
        asm.op(MOV, 6, 0)
        asm.jmp(JA, 0, 0, back)

    def emit_bool(self, node, env):
        """Leave 0 or 1 in r2."""
        if isinstance(node, A.BoolLit):
            self.asm.op(MOVI, 2, i=1 if node.value else 0)
        elif isinstance(node, A.Ident):
            self.load(2, env, node.name, node)
        elif isinstance(node, A.Unary) and node.op == "!":
            self.emit_bool(node.expr, env)
            self.asm.op(0xa7, 2, i=1)  # XORI: 0 <-> 1
        elif isinstance(node, A.BinOp) and node.op in ("&&", "||"):
            left, join = self.asm.fresh("bool.left"), self.asm.fresh("bool.join")
            self.emit_bool(node.left, env)
            if node.op == "&&":
                self.asm.jmp(JEQI, 2, 0, join, 0)
            else:
                self.asm.jmp(JNEI, 2, 0, join, 0)
            self.emit_bool(node.right, env)
            self.asm.label(join)
        elif isinstance(node, A.Compare):
            self.emit_compare(node, env)
        elif isinstance(node, A.If):
            self.emit_if(node, env, want_bool=True)
        elif isinstance(node, A.Call) and node.name in self.fns:
            self.emit_call(node, env)
        else:
            _err(node, "sbpf-wide-expr cannot lower this bool expression")

    def emit_compare(self, node, env):
        if len(node.ops) != 1:
            _err(node, "sbpf-wide-expr lowers one comparison at a time")
        op, rhs = node.ops[0]
        held = self.mark()
        sl, sr = self.slot(), self.slot()
        left, right = node.first, rhs
        if getattr(left, "typ", None) == "bool" or isinstance(left, (A.BoolLit, A.Compare)):
            self.emit_bool(left, env)
        else:
            self.emit_u64(left, env)
        self.asm.op(STX, 10, 2, sl)
        if getattr(right, "typ", None) == "bool" or isinstance(right, (A.BoolLit, A.Compare)):
            self.emit_bool(right, env)
        else:
            self.emit_u64(right, env)
        self.asm.op(STX, 10, 2, sr)
        self.asm.op(LDX, 2, 10, sl)
        self.asm.op(LDX, 3, 10, sr)
        yes, done = self.asm.fresh("cmp.yes"), self.asm.fresh("cmp.done")
        jump = {"==": (0x1d, False), "!=": (0x5d, False), ">": (0x2d, False),
                ">=": (0x3d, False), "<": (0xad, False), "<=": (0xbd, False)}[op]
        self.asm.jmp(jump[0], 2, 3, yes)
        self.asm.op(MOVI, 2, i=0)
        self.asm.jmp(JA, 0, 0, done)
        self.asm.label(yes)
        self.asm.op(MOVI, 2, i=1)
        self.asm.label(done)
        self.release(held)

    def emit_if(self, node, env, want_bool):
        if node.otherwise is None:
            _err(node, "sbpf-wide-expr needs an else branch")
        otherwise, join = self.asm.fresh("if.else"), self.asm.fresh("if.join")
        self.emit_bool(node.cond, env)
        self.asm.jmp(JEQI, 2, 0, otherwise, 0)
        self.emit_block(node.then, env, want_bool)
        self.asm.jmp(JA, 0, 0, join)
        self.asm.label(otherwise)
        if isinstance(node.otherwise, A.If):
            self.emit_if(node.otherwise, env, want_bool)
        else:
            self.emit_block(node.otherwise, env, want_bool)
        self.asm.label(join)

    def emit_block(self, block, env, want_bool):
        env = dict(env)
        for stmt in block.stmts:
            if not isinstance(stmt, A.Let):
                _err(stmt, "sbpf-wide-expr expects lets in a branch")
            self.emit_value(stmt.expr, env)
            off = self.slot()
            self.asm.op(STX, 10, 2, off)
            env[stmt.name] = (10, off)
        if block.tail is None:
            _err(block, "branch must end with a value")
        if want_bool:
            self.emit_bool(block.tail, env)
        else:
            self.emit_u64(block.tail, env)

    def emit_call(self, node, env):
        fn = self.fns[node.name]
        if self.depth >= MAX_DEPTH:
            _err(node, "sbpf-wide-expr call depth exceeded")
        self.depth += 1
        held = self.mark()
        inner = {}
        for (pname, ptyp), arg in zip(fn.params, node.args):
            if ptyp == "bool":
                self.emit_bool(arg, env)
            else:
                self.emit_u64(arg, env)
            off = self.slot()
            self.asm.op(STX, 10, 2, off)
            inner[pname] = (10, off)
        if fn.ret_type == "bool":
            self.emit_fn_body(fn, inner, want_bool=True)
        else:
            self.emit_fn_body(fn, inner, want_bool=False)
        self.release(held)
        self.depth -= 1

    def emit_fn_body(self, fn, env, want_bool):
        env = dict(env)
        for stmt in fn.body.stmts:
            if not isinstance(stmt, A.Let):
                _err(stmt, "sbpf-wide-expr expects lets followed by a tail expression")
            self.emit_value(stmt.expr, env)
            off = self.slot()
            self.asm.op(STX, 10, 2, off)
            env[stmt.name] = (10, off)
        if fn.body.tail is None:
            _err(fn, "sbpf-wide-expr expects a tail expression")
        if want_bool:
            self.emit_bool(fn.body.tail, env)
        else:
            self.emit_u64(fn.body.tail, env)

    def emit_value(self, node, env):
        if getattr(node, "typ", None) == "bool":
            self.emit_bool(node, env)
        else:
            self.emit_u64(node, env)

    def emit_u64(self, node, env):
        if isinstance(node, A.IntLit):
            self.const(2, node.value)
        elif isinstance(node, A.Ident) and node.name == "U64_MAX":
            self.asm.op(MOVI, 2, i=-1)
        elif isinstance(node, A.Ident):
            self.load(2, env, node.name, node)
        elif isinstance(node, A.Call) and node.name in ("muldiv", "ceildiv"):
            self.ratio(node, env)
        elif isinstance(node, A.Call) and node.name in self.fns:
            self.emit_call(node, env)
        elif isinstance(node, A.BinOp) and node.op in "+-*/%" and len(node.op) == 1:
            held = self.mark()
            sl, sr = self.slot(), self.slot()
            self.emit_u64(node.left, env)
            self.asm.op(STX, 10, 2, sl)
            if isinstance(node.right, A.IntLit) and 0 < node.right.value <= IMM_MAX:
                self.asm.op(LDX, 2, 10, sl)
                self.binop_imm(node.op, 2, node.right.value)
                self.release(held)
                return
            self.emit_u64(node.right, env)
            self.asm.op(STX, 10, 2, sr)
            self.asm.op(LDX, 2, 10, sl)
            self.asm.op(LDX, 3, 10, sr)
            self.binop(node.op, 2, 3)
            self.release(held)
        elif isinstance(node, A.If):
            self.emit_if(node, env, want_bool=False)
        else:
            _err(node, "sbpf-wide-expr cannot lower this u64 expression")

    def compile(self):
        prelude(self.asm, "reject")
        env = {}
        for i, (name, typ) in enumerate(self.entry.params):
            env[name] = (1, IX + 8 + 8 * i)
            if typ == "bool":
                self.asm.op(LDX, 2, 1, IX + 8 + 8 * i)
                self.asm.jmp(JGT, 2, 0, "reject")  # placeholder, replaced below
        # The JGT against r0 is wrong: r0 is unknown. Check word > 1 with immediate.
        # Rebuild param checks properly.
        # (The loop above may have emitted a bad jump; rebuild from scratch.)
        return self._compile_clean()

    def _compile_clean(self):
        self.asm = CallAsm()
        self.slots = 0
        self.cold = []
        prelude(self.asm, "reject")
        env = {}
        for i, (name, typ) in enumerate(self.entry.params):
            if typ not in ("u64", "bool"):
                raise CompileError("sbpf-wide-expr expects u64 or bool parameters")
            env[name] = (1, IX + 8 + 8 * i)
            if typ == "bool":
                self.asm.op(LDX, 2, 1, IX + 8 + 8 * i)
                self.asm.jmp(0x25, 2, 0, "reject", 1)  # JGTI r2, 1
        held_out = []
        for name in self.outputs:
            fn = self.fns[name]
            if fn.ret_type != "u64":
                raise CompileError(f"{name} must return u64")
            if [t for _, t in fn.params] != [t for _, t in self.entry.params] or \
                    [n for n, _ in fn.params] != [n for n, _ in self.entry.params]:
                raise CompileError(f"{name} must take the same parameters as {self.entry.name}")
            off = self.slot()
            held = self.mark()
            self.emit_fn_body(fn, env, want_bool=False)
            self.asm.op(STX, 10, 2, off)
            self.release(held)
            held_out.append(off)
        for i, off in enumerate(held_out):
            self.asm.op(LDX, 2, 10, off)
            self.asm.op(STX, 1, 2, OUT + 8 * i)
        self.asm.op(MOVI, 0, i=0)
        self.asm.op(EXIT)
        for block in self.cold:
            self.emit_cold(*block)
        self.asm.label("reject")
        self.asm.op(MOVI, 0, i=1)
        self.asm.op(EXIT)
        if self.asm.calls:
            self.asm.label("muldiv")
            emit_muldiv(self.asm, "muldiv.fail", short=True)
            self.asm.op(MOV, 0, 6)
            self.asm.op(MOVI, 5, i=0)
            self.asm.op(EXIT)
            self.asm.label("muldiv.fail")
            self.asm.op(MOVI, 5, i=1)
            self.asm.op(EXIT)
        return elf(self.asm.code())


def needs_rich(mod, outputs):
    if outputs:
        return True
    fns = [item for item in mod.items if isinstance(item, A.FnDecl)]
    if len(fns) != 1:
        return True
    fn = fns[0]
    if fn.ret_type != "u64" or any(t != "u64" for _, t in fn.params):
        return True
    return _has_rich(fn.body)


def _has_rich(node):
    if isinstance(node, (A.If, A.Compare, A.BoolLit, A.Unary)):
        return True
    if isinstance(node, A.BinOp) and node.op in ("&&", "||"):
        return True
    if isinstance(node, A.Call) and node.name not in ("muldiv", "ceildiv"):
        return True
    if isinstance(node, A.Block):
        return any(_has_rich(s) for s in node.stmts) or (node.tail is not None and _has_rich(node.tail))
    if isinstance(node, A.Let):
        return _has_rich(node.expr)
    if isinstance(node, A.BinOp):
        return _has_rich(node.left) or _has_rich(node.right)
    if isinstance(node, A.Call):
        return any(_has_rich(a) for a in node.args)
    return False


def compile_rich(mod, outputs=None):
    fns = {item.name: item for item in mod.items if isinstance(item, A.FnDecl)}
    if not fns:
        raise CompileError("sbpf-wide-expr expects at least one function")
    entry = list(fns.values())[-1]
    names = list(outputs) if outputs else [entry.name]
    if not 1 <= len(names) <= MAX_OUT:
        raise CompileError(f"sbpf-wide-expr writes 1 to {MAX_OUT} u64 results")
    for name in names:
        if name not in fns:
            raise CompileError(f"unknown output function {name!r}")
    if len(entry.params) > 10:
        raise CompileError("sbpf-wide-expr expects up to ten arguments")
    return _Rich(fns, entry, names)._compile_clean()
