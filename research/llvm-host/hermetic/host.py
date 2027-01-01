"""Host Crust: the checked-u64 subset plus slices and loops that always end.

This is a dialect for host research. It reuses the core parser through a subclass, as
Solana programs do, so the core language, the sBPF compiler and the Lean backend still
reject every form added here.

    fn count(text: bytes, wanted: u64) -> u64 {
        let mut n = 0;
        for i in 0 to len(text) { if text[i] == wanted { n = n + 1; } }
        n
    }

Added types, for parameters only:
    bytes, words            read-only slices of 8-bit and 64-bit integers
    mut bytes, mut words    writable slices

Added forms:
    len(s)   s[i]   s[i] = e;   let mut x = e;   x = e;
    for i in a to b { }         i runs from a up to b - 1; both ends are evaluated once
    while c limit n { }         traps if c still holds after n rounds; n is evaluated once

    seek(s, at, x, y, low, high)    first i >= at with s[i] == x or y, or outside low..high, else len(s)
    copy(to, at, s, from, end)      to[at..] = s[from..end]; returns the position after the copy

Both work on bytes. seek reads 16 at a time where it can, traps if at > len(s), and takes literals
from 0 to 255 for its last four arguments. copy traps unless from <= end and both ranges fit, before
it writes anything.

Every index is checked. Storing more than 255 in bytes traps. Recursion is refused and
every loop is bounded, so every call ends. After a trap, writes already made to a `mut`
slice remain, and the scalar result is untouched.

One call may not receive the same slice twice when either use is `mut`. A C, C++ or Zig
caller must follow the same rule: writable slices may not overlap any other argument.
"""
import re
from dataclasses import dataclass

from compiler import ast_nodes as A
from compiler.errors import CompileError
from compiler.interp import CrustTrap
from compiler.lexer import KEYWORDS, Token
from compiler.parser import Parser
from compiler.typecheck import U64_MAX
from lower_u64 import DATALAYOUT, TRIPLE, Unsupported, _COMPARE, _Function, _OVERFLOW

SLICES = {"bytes": 1, "words": 8, "mut bytes": 1, "mut words": 8}
RESERVED = KEYWORDS | {"mut", "for", "in", "to", "while", "limit", "len", "seek", "copy", "bytes", "words", "assert", "U64_MAX"}
ARITHMETIC, LOGIC = ("+", "-", "*", "/", "%"), ("&&", "||")


@dataclass
class Index(A.Node):
    name: str = ""
    at: object = None


@dataclass
class LetMut(A.Let):
    pass


@dataclass
class Assign(A.Node):
    name: str = ""
    expr: object = None


@dataclass
class Store(A.Node):
    name: str = ""
    at: object = None
    expr: object = None


@dataclass
class For(A.Node):
    name: str = ""
    first: object = None
    end: object = None
    body: object = None


@dataclass
class While(A.Node):
    cond: object = None
    limit: object = None
    body: object = None


def _err(node, message):
    raise CompileError(message, node.line, node.col)


# --------------------------------------------------------------- tokenizer
# The core tokenizer has no brackets, and other backends depend on it staying as it is.
_TOKEN = re.compile(r"(?P<SKIP>[ \t\r]+|//[^\n]*)|(?P<NEWLINE>\n)|(?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)|(?P<INT>[0-9]+)"
                    r"|(?P<PUNCT>->|==|!=|<=|>=|&&|\|\||[{}()\[\];:,+\-*/%<>=!])")


def tokenize(source):
    tokens, at, line, start = [], 0, 1, 0
    while at < len(source):
        match = _TOKEN.match(source, at)
        if match is None:
            raise CompileError(f"unexpected character {source[at]!r}", line, at - start + 1)
        if match.lastgroup == "NEWLINE":
            line, start = line + 1, match.end()
        elif match.lastgroup != "SKIP":
            tokens.append(Token(match.lastgroup, match.group(), line, at - start + 1))
        at = match.end()
    tokens.append(Token("EOF", "", line, at - start + 1))
    return tokens


# ------------------------------------------------------------------ parser
class HostParser(Parser):
    bare_if = True

    def _type_name(self):
        first = self.expect_ident()
        name = first.text
        if name == "mut":
            name = "mut " + self.expect_ident().text
        if name != "u64" and name not in SLICES:
            raise CompileError(f"unknown host type {name!r}", first.line, first.col)
        return name

    def _name(self):
        token = self.expect_ident()
        if token.text in RESERVED:
            raise CompileError(f"{token.text!r} is a reserved word", token.line, token.col)
        return token

    def _parse_primary(self):
        expr = super()._parse_primary()
        if isinstance(expr, A.Ident) and self.at_punct("["):
            self.next()
            at = self.parse_expr()
            self.expect_punct("]")
            return Index(name=expr.name, at=at, line=expr.line, col=expr.col)
        return expr

    def parse_block(self):
        opened = self.expect_punct("{")
        block = A.Block(line=opened.line, col=opened.col)
        while not self.at_punct("}"):
            token = self.peek()
            here = {"line": token.line, "col": token.col}
            if token.kind == "EOF":
                raise CompileError("unterminated block", token.line, token.col)
            if self.at_ident("let"):
                self.next()
                kind = A.Let
                if self.at_ident("mut"):
                    self.next()
                    kind = LetMut
                name = self._name()
                self.expect_punct("=")
                block.stmts.append(kind(name=name.text, expr=self.parse_expr(), **here))
                self.expect_punct(";")
            elif self.at_ident("return"):
                self.next()
                block.stmts.append(A.Return(expr=self.parse_expr(), **here))
                self.expect_punct(";")
            elif self.at_ident("for"):
                self.next()
                name = self._name()
                self.expect_ident("in")
                first = self.parse_expr()
                self.expect_ident("to")
                end = self.parse_expr()
                block.stmts.append(For(name=name.text, first=first, end=end, body=self.parse_block(), **here))
            elif self.at_ident("while"):
                self.next()
                cond = self.parse_expr()
                self.expect_ident("limit")
                limit = self.parse_expr()
                block.stmts.append(While(cond=cond, limit=limit, body=self.parse_block(), **here))
            else:
                expr = self.parse_expr()
                if self.at_punct("=") and isinstance(expr, (A.Ident, Index)):
                    self.next()
                    value = self.parse_expr()
                    self.expect_punct(";")
                    block.stmts.append(Assign(name=expr.name, expr=value, **here) if isinstance(expr, A.Ident)
                                       else Store(name=expr.name, at=expr.at, expr=value, **here))
                elif self.at_punct(";"):
                    self.next()
                    block.stmts.append(A.ExprStmt(expr=expr, **here))
                elif isinstance(expr, A.If) and not self.at_punct("}"):
                    block.stmts.append(A.ExprStmt(expr=expr, **here))
                else:
                    block.tail = expr
                    break
        self.expect_punct("}")
        return block


# ----------------------------------------------------------------- checker
class _Checker:
    """Types every expression. A block's type is 'never' when no path falls out of it."""

    def __init__(self, functions):
        self.functions = functions

    def function(self, fn):
        env = {"U64_MAX": ("u64", False)}
        for name, typ in fn.params:
            if name in RESERVED or name in env:
                _err(fn, f"parameter name {name!r} is reserved or repeated")
            env[name] = (typ, False)
        if fn.ret_type != "u64":
            raise Unsupported(f"{fn.name}: the result must be u64")
        if self.value_block(fn.body, env) not in ("u64", "never"):
            _err(fn, f"{fn.name}: the final value must be u64")

    def bind(self, env, node, name, typ, mutable):
        if name in env:
            _err(node, f"{name!r} is already defined")
        env[name] = (typ, mutable)

    def want(self, node, env, typ):
        found = self.expr(node, env)
        if found != typ:
            _err(node, f"expected {typ}, found {found}")

    def statements(self, block, env):
        ended = False
        for stmt in block.stmts:
            if ended:
                _err(stmt, "this statement can never run")
            if isinstance(stmt, A.Let):
                typ = self.expr(stmt.expr, env)
                if typ not in ("u64", "bool"):
                    _err(stmt, f"cannot bind a value of type {typ}")
                self.bind(env, stmt, stmt.name, typ, isinstance(stmt, LetMut))
            elif isinstance(stmt, A.Return):
                self.want(stmt.expr, env, "u64")
                ended = True
            elif isinstance(stmt, Assign):
                typ, mutable = self.lookup(stmt, stmt.name, env)
                if not mutable:
                    _err(stmt, f"{stmt.name!r} is not a `let mut` variable")
                self.want(stmt.expr, env, typ)
            elif isinstance(stmt, Store):
                if not self.lookup(stmt, stmt.name, env)[0].startswith("mut "):
                    _err(stmt, f"{stmt.name!r} is not a mut slice")
                self.want(stmt.at, env, "u64")
                self.want(stmt.expr, env, "u64")
            elif isinstance(stmt, For):
                self.want(stmt.first, env, "u64")
                self.want(stmt.end, env, "u64")
                inner = dict(env)
                self.bind(inner, stmt, stmt.name, "u64", False)
                self.effect_block(stmt.body, inner)
            elif isinstance(stmt, While):
                self.want(stmt.cond, env, "bool")
                self.want(stmt.limit, env, "u64")
                self.effect_block(stmt.body, dict(env))
            elif isinstance(stmt.expr, A.If):
                ended = self.effect_if(stmt.expr, env)
            else:
                self.expr(stmt.expr, env)
        return ended

    def effect_block(self, block, env):
        """A block run for what it does. Returns whether it always leaves the function."""
        if isinstance(block.tail, A.If):
            block.stmts.append(A.ExprStmt(expr=block.tail, line=block.tail.line, col=block.tail.col))
            block.tail = None
        if block.tail is not None:
            _err(block.tail, "this value is not used; end the statement with ';'")
        return self.statements(block, env)

    def effect_if(self, node, env):
        self.want(node.cond, env, "bool")
        node.typ = "unit"
        then = self.effect_block(node.then, dict(env))
        if node.otherwise is None:
            return False
        if isinstance(node.otherwise, A.If):
            return self.effect_if(node.otherwise, env) and then
        return self.effect_block(node.otherwise, dict(env)) and then

    def value_block(self, block, env):
        env = dict(env)
        if self.statements(block, env):
            if block.tail is not None:
                _err(block.tail, "this value can never be reached")
            return "never"
        if block.tail is None:
            _err(block, "this block must end with a value or a return")
        return self.expr(block.tail, env)

    def lookup(self, node, name, env):
        if name not in env:
            _err(node, f"unknown name {name!r}")
        return env[name]

    def expr(self, node, env):
        node.typ = self.infer(node, env)
        return node.typ

    def infer(self, node, env):
        if isinstance(node, A.IntLit):
            if node.value > U64_MAX:
                _err(node, "integer does not fit u64")
            return "u64"
        if isinstance(node, A.BoolLit):
            return "bool"
        if isinstance(node, A.Ident):
            typ = self.lookup(node, node.name, env)[0]
            if typ in SLICES:
                _err(node, f"slice {node.name!r} can only be indexed, measured or passed on")
            return typ
        if isinstance(node, Index):
            if self.lookup(node, node.name, env)[0] not in SLICES:
                _err(node, f"{node.name!r} is not a slice")
            self.want(node.at, env, "u64")
            return "u64"
        if isinstance(node, A.Unary):
            self.want(node.expr, env, "bool")
            return "bool"
        if isinstance(node, A.BinOp):
            typ = "bool" if node.op in LOGIC else "u64"
            self.want(node.left, env, typ)
            self.want(node.right, env, typ)
            return typ
        if isinstance(node, A.Compare):
            typ = self.expr(node.first, env)
            for op, right in node.ops:
                if typ != "u64" and not (typ == "bool" and op in ("==", "!=")):
                    _err(node, f"cannot use {op} on {typ}")
                self.want(right, env, typ)
            return "bool"
        if isinstance(node, A.If):
            self.want(node.cond, env, "bool")
            if node.otherwise is None:
                _err(node, "an if used as a value needs an else")
            types = {self.value_block(node.then, env),
                     self.expr(node.otherwise, env) if isinstance(node.otherwise, A.If)
                     else self.value_block(node.otherwise, env)} - {"never"}
            if len(types) > 1:
                _err(node, "the branches have different types")
            return types.pop() if types else "never"
        if isinstance(node, A.Call):
            return self.call(node, env)
        raise Unsupported(f"{type(node).__name__} is outside the host subset")

    def call(self, node, env):
        if node.name == "assert":
            if len(node.args) != 1:
                _err(node, "assert takes one condition")
            self.want(node.args[0], env, "bool")
            return "bool"
        if node.name == "len":
            if len(node.args) != 1 or not isinstance(node.args[0], A.Ident) \
                    or self.lookup(node, node.args[0].name, env)[0] not in SLICES:
                _err(node, "len takes one slice")
            return "u64"
        if node.name == "seek":
            if len(node.args) != 6 or not isinstance(node.args[0], A.Ident) \
                    or self.lookup(node, node.args[0].name, env)[0] not in ("bytes", "mut bytes") \
                    or not all(isinstance(a, A.IntLit) and a.value <= 255 for a in node.args[2:]):
                _err(node, "seek takes bytes, a position and four literals up to 255")
            self.want(node.args[1], env, "u64")
            return "u64"
        if node.name == "copy":
            to, source = (node.args[0], node.args[2]) if len(node.args) == 5 else (None, None)
            if not isinstance(to, A.Ident) or not isinstance(source, A.Ident) or to.name == source.name \
                    or self.lookup(node, to.name, env)[0] != "mut bytes" \
                    or self.lookup(node, source.name, env)[0] not in ("bytes", "mut bytes"):
                _err(node, "copy takes mut bytes, a position, different bytes and a range")
            for at in (1, 3, 4):
                self.want(node.args[at], env, "u64")
            return "u64"
        if node.name not in self.functions:
            raise Unsupported(f"{node.name}() is not a function of this host module")
        params = self.functions[node.name].params
        if len(params) != len(node.args):
            _err(node, f"{node.name} takes {len(params)} arguments")
        used, written = [], set()
        for arg, (_, typ) in zip(node.args, params):
            if typ == "u64":
                self.want(arg, env, "u64")
                continue
            found = self.lookup(arg, arg.name, env)[0] if isinstance(arg, A.Ident) else None
            if found not in (typ, "mut " + typ):
                _err(arg, f"expected a {typ} slice")
            arg.typ = found
            used.append(arg.name)
            if typ.startswith("mut "):
                written.add(arg.name)
        if any(used.count(name) > 1 for name in written):
            _err(node, "a mut slice cannot be passed twice in one call")
        return "u64"


def _called(node):
    if isinstance(node, A.Call):
        yield node.name
    for value in vars(node).values() if isinstance(node, A.Node) else node if isinstance(node, (list, tuple)) else ():
        yield from _called(value)


def load(source):
    """Parse and check a host module. Returns {name: FnDecl} in source order."""
    module = HostParser(tokenize(source)).parse_module()
    functions = {}
    for item in module.items:
        if not isinstance(item, A.FnDecl):
            raise Unsupported("policies are outside the host subset")
        if item.name in functions or item.name in RESERVED | {"trap", "muldiv", "ceildiv"}:
            _err(item, f"function name {item.name!r} is reserved or repeated")
        functions[item.name] = item
    if not functions:
        raise Unsupported("module has no functions")
    calls = {name: set(_called(fn.body)) & set(functions) for name, fn in functions.items()}
    done = set()
    while len(done) < len(calls):
        ready = {name for name in calls if name not in done and calls[name] <= done}
        if not ready:
            raise Unsupported("recursion is outside the host subset")
        done |= ready
    checker = _Checker(functions)
    for fn in functions.values():
        checker.function(fn)
    return functions


# ------------------------------------------------------------- interpreter
class _Return(Exception):
    pass


def _checked(value):
    if not 0 <= value <= U64_MAX:
        raise CrustTrap("u64 overflow/underflow")
    return value


class Interpreter:
    """The reference meaning. Slices are Python sequences; mut slices are changed in place."""

    def __init__(self, source):
        self.functions = load(source)

    def call(self, name, *args):
        fn = self.functions[name]
        env = {"U64_MAX": [U64_MAX], **{p: [value] for (p, _), value in zip(fn.params, args)}}
        try:
            return self.block(fn.body, env, dict(fn.params))
        except _Return as result:
            return result.args[0]

    def block(self, block, env, types):
        env = dict(env)  # new names stay inside; cells of outer names are shared
        for stmt in block.stmts:
            self.statement(stmt, env, types)
        return None if block.tail is None else self.expr(block.tail, env, types)

    def item(self, node, env, types):
        data, at = env[node.name][0], self.expr(node.at, env, types)
        if at >= len(data):
            raise CrustTrap("index out of bounds")
        return data, at

    def statement(self, stmt, env, types):
        if isinstance(stmt, A.Let):
            env[stmt.name] = [self.expr(stmt.expr, env, types)]
        elif isinstance(stmt, A.Return):
            raise _Return(self.expr(stmt.expr, env, types))
        elif isinstance(stmt, Assign):
            env[stmt.name][0] = self.expr(stmt.expr, env, types)
        elif isinstance(stmt, Store):
            data, at = self.item(stmt, env, types)
            value = self.expr(stmt.expr, env, types)
            if types[stmt.name] == "mut bytes" and value > 255:
                raise CrustTrap("value does not fit a byte")
            data[at] = value
        elif isinstance(stmt, For):
            first, end = self.expr(stmt.first, env, types), self.expr(stmt.end, env, types)
            for value in range(first, end):
                self.block(stmt.body, {**env, stmt.name: [value]}, types)
        elif isinstance(stmt, While):
            left = self.expr(stmt.limit, env, types)
            while self.expr(stmt.cond, env, types):
                if not left:
                    raise CrustTrap("loop limit reached")
                left -= 1
                self.block(stmt.body, env, types)
        else:
            self.expr(stmt.expr, env, types)

    def expr(self, node, env, types):
        if isinstance(node, (A.IntLit, A.BoolLit)):
            return node.value
        if isinstance(node, A.Ident):
            return env[node.name][0]
        if isinstance(node, Index):
            data, at = self.item(node, env, types)
            return data[at]
        if isinstance(node, A.Unary):
            return not self.expr(node.expr, env, types)
        if isinstance(node, A.BinOp):
            left = self.expr(node.left, env, types)
            if node.op in LOGIC:
                return self.expr(node.right, env, types) if left == (node.op == "&&") else left
            right = self.expr(node.right, env, types)
            if node.op in ("/", "%"):
                if not right:
                    raise CrustTrap("division by zero")
                return left // right if node.op == "/" else left % right
            return _checked(left + right if node.op == "+" else left - right if node.op == "-" else left * right)
        if isinstance(node, A.Compare):
            left = self.expr(node.first, env, types)
            for op, node_right in node.ops:
                right = self.expr(node_right, env, types)
                if not {"==": left == right, "!=": left != right, "<": left < right, "<=": left <= right,
                        ">": left > right, ">=": left >= right}[op]:
                    return False
                left = right
            return True
        if isinstance(node, A.If):
            if self.expr(node.cond, env, types):
                return self.block(node.then, env, types)
            if node.otherwise is None:
                return None
            return self.expr(node.otherwise, env, types) if isinstance(node.otherwise, A.If) \
                else self.block(node.otherwise, env, types)
        if node.name == "len":
            return len(env[node.args[0].name][0])
        if node.name == "seek":
            data, at = env[node.args[0].name][0], self.expr(node.args[1], env, types)
            x, y, low, high = (a.value for a in node.args[2:])
            if at > len(data):
                raise CrustTrap("seek starts past the end")
            return next((i for i in range(at, len(data)) if data[i] in (x, y) or not low <= data[i] <= high), len(data))
        if node.name == "copy":
            to, source = env[node.args[0].name][0], env[node.args[2].name][0]
            at, first, end = (self.expr(node.args[i], env, types) for i in (1, 3, 4))
            if first > end or end > len(source) or at > len(to) or end - first > len(to) - at:
                raise CrustTrap("copy out of bounds")
            to[at:at + end - first] = source[first:end]
            return at + end - first
        args = [self.expr(arg, env, types) for arg in node.args]
        if node.name == "assert":
            if not args[0]:
                raise CrustTrap("assertion failed")
            return True
        return self.call(node.name, *args)


# ---------------------------------------------------------------- lowering
class _HostFunction(_Function):
    """Adds slices, mutable locals and loops to the u64 lowering. Works on the typed AST."""

    def __init__(self, fn, functions):
        super().__init__({"name": fn.name})
        self.decl, self.functions = fn, functions

    def render(self):
        env, params = {"U64_MAX": ("value", str(U64_MAX))}, []
        for index, (name, typ) in enumerate(self.decl.params):
            if typ == "u64":
                params.append(f"i64 %a{index}")
                env[name] = ("value", f"%a{index}")
            else:
                access = "noalias nocapture" if typ.startswith("mut ") else "nocapture readonly"
                params += [f"ptr {access} %a{index}", f"i64 %n{index}"]
                env[name] = ("slice", f"%a{index}", f"%n{index}", SLICES[typ])
        params.append("ptr noalias nocapture %out")
        value = self.value_block(self.decl.body, env)
        if value is not None:
            self.ret(value)
        lines = [f"define i32 @crust_{self.decl.name}({', '.join(params)}) nounwind {{", "entry:"]
        lines += [f"  {slot} = alloca {typ}, align 8" for slot, typ in self.slots] + self.lines
        return "\n".join(lines + (["trap:", "  ret i32 1"] if self.traps else []) + ["}"])

    def slot(self, typ):
        name = f"%s{len(self.slots)}"
        self.slots.append((name, typ))
        return name

    def jump(self, label):
        self.emit(f"br label %{label}")

    # Statements return False once control has left the function.
    def statements(self, block, env):
        for stmt in block.stmts:
            if not self.statement(stmt, env):
                return False
        return True

    def value_block(self, block, env):
        env = dict(env)
        return self.expr(block.tail, env) if self.statements(block, env) else None

    def statement(self, stmt, env):
        if isinstance(stmt, A.Return):
            value = self.expr(stmt.expr, env)
            if value is not None:
                self.ret(value)
            return False
        if isinstance(stmt, A.Let):
            value = self.expr(stmt.expr, env)
            if value is None:
                return False
            if isinstance(stmt, LetMut):
                typ = {"u64": "i64", "bool": "i1"}[stmt.expr.typ]
                cell = self.slot(typ)
                self.emit(f"store {typ} {value}, ptr {cell}, align 8")
                env[stmt.name] = ("cell", cell, typ)
            else:
                env[stmt.name] = ("value", value)
            return True
        if isinstance(stmt, Assign):
            value = self.expr(stmt.expr, env)
            if value is None:
                return False
            _, cell, typ = env[stmt.name]
            self.emit(f"store {typ} {value}, ptr {cell}, align 8")
            return True
        if isinstance(stmt, Store):
            address = self.address(stmt, env)
            value = None if address is None else self.expr(stmt.expr, env)
            if value is None:
                return False
            if env[stmt.name][3] == 8:
                self.emit(f"store i64 {value}, ptr {address}, align 8")
                return True
            wide, byte = self.temp(), self.temp()
            self.emit(f"{wide} = icmp ugt i64 {value}, 255")
            self.trap_if(wide)
            self.emit(f"{byte} = trunc i64 {value} to i8")
            self.emit(f"store i8 {byte}, ptr {address}, align 1")
            return True
        if isinstance(stmt, For):
            return self.for_loop(stmt, env)
        if isinstance(stmt, While):
            return self.while_loop(stmt, env)
        if isinstance(stmt.expr, A.If):
            return self.effect_if(stmt.expr, env)
        return self.expr(stmt.expr, env) is not None

    def for_loop(self, stmt, env):
        first = self.expr(stmt.first, env)
        end = None if first is None else self.expr(stmt.end, env)
        if end is None:
            return False
        head, body, done = self.label("for"), self.label("body"), self.label("done")
        cell, value, more, following = self.slot("i64"), self.temp(), self.temp(), self.temp()
        self.emit(f"store i64 {first}, ptr {cell}, align 8")
        self.jump(head)
        self.start(head)
        self.emit(f"{value} = load i64, ptr {cell}, align 8")
        self.emit(f"{more} = icmp ult i64 {value}, {end}")
        self.emit(f"br i1 {more}, label %{body}, label %{done}")
        self.start(body)
        if self.statements(stmt.body, {**env, stmt.name: ("value", value)}):
            self.emit(f"{following} = add nuw i64 {value}, 1")
            self.emit(f"store i64 {following}, ptr {cell}, align 8")
            self.jump(head)
        self.start(done)
        return True

    def while_loop(self, stmt, env):
        limit = self.expr(stmt.limit, env)
        if limit is None:
            return False
        head, enter, done = self.label("while"), self.label("enter"), self.label("done")
        cell = self.slot("i64")
        self.emit(f"store i64 {limit}, ptr {cell}, align 8")
        self.jump(head)
        self.start(head)
        cond = self.expr(stmt.cond, env)
        if cond is None:
            return False
        self.emit(f"br i1 {cond}, label %{enter}, label %{done}")
        self.start(enter)
        left, spent, following = self.temp(), self.temp(), self.temp()
        self.emit(f"{left} = load i64, ptr {cell}, align 8")
        self.emit(f"{spent} = icmp eq i64 {left}, 0")
        self.trap_if(spent)
        self.emit(f"{following} = sub nuw i64 {left}, 1")
        self.emit(f"store i64 {following}, ptr {cell}, align 8")
        if self.statements(stmt.body, dict(env)):
            self.jump(head)
        self.start(done)
        return True

    def effect_if(self, node, env):
        cond = self.expr(node.cond, env)
        if cond is None:
            return False
        then, join = self.label("then"), self.label("join")
        other = self.label("else") if node.otherwise is not None else join
        self.emit(f"br i1 {cond}, label %{then}, label %{other}")
        self.start(then)
        falls = self.statements(node.then, dict(env))
        if falls:
            self.jump(join)
        if node.otherwise is None:
            falls = True
        else:
            self.start(other)
            run = self.effect_if if isinstance(node.otherwise, A.If) else self.statements
            if run(node.otherwise, dict(env)):
                self.jump(join)
                falls = True
        if falls:
            self.start(join)
        return falls

    def address(self, node, env):
        at = self.expr(node.at, env)
        if at is None:
            return None
        _, base, length, width = env[node.name]
        outside, address = self.temp(), self.temp()
        self.emit(f"{outside} = icmp uge i64 {at}, {length}")
        self.trap_if(outside)
        self.emit(f"{address} = getelementptr inbounds i{8 * width}, ptr {base}, i64 {at}")
        return address

    def expr(self, node, env):
        if isinstance(node, A.IntLit):
            return str(node.value)
        if isinstance(node, A.BoolLit):
            return "true" if node.value else "false"
        if isinstance(node, A.Ident):
            kind, value, *rest = env[node.name]
            if kind == "value":
                return value
            out = self.temp()
            self.emit(f"{out} = load {rest[0]}, ptr {value}, align 8")
            return out
        if isinstance(node, Index):
            address = self.address(node, env)
            if address is None:
                return None
            out = self.temp()
            if env[node.name][3] == 8:
                self.emit(f"{out} = load i64, ptr {address}, align 8")
                return out
            wide = self.temp()
            self.emit(f"{out} = load i8, ptr {address}, align 1")
            self.emit(f"{wide} = zext i8 {out} to i64")
            return wide
        if isinstance(node, A.Unary):
            return self.expr_unary({"expr": node.expr}, env)
        if isinstance(node, A.BinOp):
            return self.expr_binop({"op": node.op, "left": node.left, "right": node.right}, env)
        if isinstance(node, A.Compare):
            return self.compare(node, env)
        if isinstance(node, A.If):
            return self.value_if(node, env)
        return self.call(node, env)

    def compare(self, node, env):
        left, typ = self.expr(node.first, env), node.first.typ
        end, incoming, out = None, [], None
        for index, (op, right_node) in enumerate(node.ops):
            right = None if left is None else self.expr(right_node, env)
            if right is None:
                raise Unsupported("comparison operand that never yields a value")
            out = self.temp()
            self.emit(f"{out} = icmp {_COMPARE[op]} {'i64' if typ == 'u64' else 'i1'} {left}, {right}")
            left = right
            if index + 1 < len(node.ops):
                end = end or self.label("cmp")
                following = self.label("link")
                incoming.append(("false", self.block))
                self.emit(f"br i1 {out}, label %{following}, label %{end}")
                self.start(following)
        if end is None:
            return out
        incoming.append((out, self.block))
        self.jump(end)
        self.start(end)
        return self.phi("bool", incoming)

    def value_if(self, node, env):
        cond = self.expr(node.cond, env)
        if cond is None:
            return None
        then, other, end = self.label("then"), self.label("else"), self.label("join")
        self.emit(f"br i1 {cond}, label %{then}, label %{other}")
        incoming = []
        for label, branch in ((then, node.then), (other, node.otherwise)):
            self.start(label)
            value = self.expr(branch, env) if isinstance(branch, A.If) else self.value_block(branch, env)
            if value is not None:
                incoming.append((value, self.block))
                self.jump(end)
        if not incoming:
            return None
        self.start(end)
        return self.phi(node.typ, incoming)

    def call(self, node, env):
        if node.name == "len":
            return env[node.args[0].name][2]
        if node.name == "seek":
            _, base, length, _ = env[node.args[0].name]
            at = self.expr(node.args[1], env)
            if at is None:
                return None
            outside, out = self.temp(), self.temp()
            self.emit(f"{outside} = icmp ugt i64 {at}, {length}")
            self.trap_if(outside)
            x, y, low, high = (a.value for a in node.args[2:])
            self.emit(f"{out} = call i64 @crust.seek(ptr {base}, i64 {length}, i64 {at}, i8 {x}, i8 {y}, i8 {low}, i8 {high})")
            return out
        if node.name == "copy":
            (_, to, room, _), (_, source, length, _) = env[node.args[0].name], env[node.args[2].name]
            at, first, end = values = [self.expr(node.args[i], env) for i in (1, 3, 4)]
            if None in values:
                return None
            for left, right in ((first, end), (end, length), (at, room)):
                bad = self.temp()
                self.emit(f"{bad} = icmp ugt i64 {left}, {right}")
                self.trap_if(bad)
            size, free, full, target, start, after = (self.temp() for _ in range(6))
            self.emit(f"{size} = sub nuw i64 {end}, {first}")
            self.emit(f"{free} = sub nuw i64 {room}, {at}")
            self.emit(f"{full} = icmp ugt i64 {size}, {free}")
            self.trap_if(full)
            self.emit(f"{target} = getelementptr inbounds i8, ptr {to}, i64 {at}")
            self.emit(f"{start} = getelementptr inbounds i8, ptr {source}, i64 {first}")
            self.emit(f"call void @llvm.memcpy.p0.p0.i64(ptr {target}, ptr {start}, i64 {size}, i1 false)")
            self.emit(f"{after} = add nuw i64 {at}, {size}")
            return after
        args = []
        params = [("", "u64")] if node.name == "assert" else self.functions[node.name].params
        for arg, (_, typ) in zip(node.args, params):
            if typ in SLICES:
                _, base, length, _ = env[arg.name]
                args += [f"ptr {base}", f"i64 {length}"]
                continue
            value = self.expr(arg, env)
            if value is None:
                return None
            args.append(f"i64 {value}")
        if node.name == "assert":
            failed = self.temp()
            self.emit(f"{failed} = xor i1 {value}, true")
            self.trap_if(failed)
            return "true"
        slot = self.slot("i64")
        status, bad, out = self.temp(), self.temp(), self.temp()
        self.emit(f"{status} = call i32 @crust_{node.name}({', '.join([*args, f'ptr {slot}'])})")
        self.emit(f"{bad} = icmp ne i32 {status}, 0")
        self.trap_if(bad)
        self.emit(f"{out} = load i64, ptr {slot}, align 8")
        return out


def _splat(name):
    return (f"  %{name}.one = insertelement <16 x i8> poison, i8 %{name}, i64 0\n"
            f"  %{name}.all = shufflevector <16 x i8> %{name}.one, <16 x i8> poison, <16 x i32> zeroinitializer\n")


# Plain LLVM vector operations, so every target has a correct version. The tail is scalar.
SEEK = """declare i16 @llvm.cttz.i16(i16, i1 immarg)

define internal i64 @crust.seek(ptr nocapture readonly %s, i64 %n, i64 %at, i8 %x, i8 %y, i8 %low, i8 %high) alwaysinline nounwind {
entry:
""" + _splat("x") + _splat("y") + _splat("low") + _splat("high") + """  br label %blocks
blocks:
  %i = phi i64 [ %at, %entry ], [ %i.next, %miss ]
  %left = sub nuw i64 %n, %i
  %room = icmp uge i64 %left, 16
  br i1 %room, label %block, label %tail
block:
  %p = getelementptr inbounds i8, ptr %s, i64 %i
  %v = load <16 x i8>, ptr %p, align 1
  %vx = icmp eq <16 x i8> %v, %x.all
  %vy = icmp eq <16 x i8> %v, %y.all
  %vl = icmp ult <16 x i8> %v, %low.all
  %v1 = or <16 x i1> %vx, %vy
  %vh = icmp ugt <16 x i8> %v, %high.all
  %v3 = or <16 x i1> %vl, %vh
  %v2 = or <16 x i1> %v1, %v3
  %bits = bitcast <16 x i1> %v2 to i16
  %none = icmp eq i16 %bits, 0
  br i1 %none, label %miss, label %hit
miss:
  %i.next = add nuw i64 %i, 16
  br label %blocks
hit:
  %first = call i16 @llvm.cttz.i16(i16 %bits, i1 true)
  %first.wide = zext i16 %first to i64
  %found = add nuw i64 %i, %first.wide
  ret i64 %found
tail:
  %j = phi i64 [ %i, %blocks ], [ %j.next, %step ]
  %end = icmp uge i64 %j, %n
  br i1 %end, label %done, label %look
look:
  %q = getelementptr inbounds i8, ptr %s, i64 %j
  %c = load i8, ptr %q, align 1
  %cx = icmp eq i8 %c, %x
  %cy = icmp eq i8 %c, %y
  %cl = icmp ult i8 %c, %low
  %c1 = or i1 %cx, %cy
  %ch = icmp ugt i8 %c, %high
  %c3 = or i1 %cl, %ch
  %c2 = or i1 %c1, %c3
  br i1 %c2, label %done, label %step
step:
  %j.next = add nuw i64 %j, 1
  br label %tail
done:
  ret i64 %j
}"""


def lower(source, name="module"):
    functions = load(source)
    head = ["; host Crust: 0 success, 1 CrustTrap; scalar result unchanged on trap",
            f'source_filename = "{name}.crust"', f'target datalayout = "{DATALAYOUT}"',
            f'target triple = "{TRIPLE}"', ""]
    head += [f"declare {{ i64, i1 }} @llvm.{op}.with.overflow.i64(i64, i64)" for op in _OVERFLOW.values()]
    head.append("declare void @llvm.memcpy.p0.p0.i64(ptr, ptr, i64, i1 immarg)")
    bodies = [_HostFunction(fn, functions).render() for fn in functions.values()]
    if any("seek" in set(_called(fn.body)) for fn in functions.values()):
        bodies.append(SEEK)
    return "\n".join(head) + "\n\n" + "\n\n".join(bodies) + "\n"


def c_header(source):
    """C declarations. A slice becomes a pointer and an element count."""
    out = ["// Generated from host Crust. 0 = success, 1 = trap (*out untouched).",
           "// Writable slices must not overlap any other argument.",
           "#pragma once", "#include <stdint.h>", "#ifdef __cplusplus", 'extern "C" {', "#endif"]
    for fn in load(source).values():
        params = []
        for name, typ in fn.params:
            if typ == "u64":
                params.append(f"uint64_t {name}_")
            else:
                const = "" if typ.startswith("mut ") else "const "
                params += [f"{const}{'uint8_t' if SLICES[typ] == 1 else 'uint64_t'} *{name}_", f"uint64_t {name}_len"]
        out.append(f"int32_t crust_{fn.name}({', '.join([*params, 'uint64_t *out'])});")
    return "\n".join(out + ["#ifdef __cplusplus", "}", "#endif"]) + "\n"
