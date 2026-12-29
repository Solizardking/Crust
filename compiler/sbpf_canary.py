"""sBPF v3 lowering for one guarded unsigned subtraction predicate."""
import struct

from . import ast_nodes as A
from .errors import CompileError
from .parser import parse_source
from .typecheck import check_module


def _ident(node, name):
    return isinstance(node, A.Ident) and node.name == name


def _compare(node, op):
    if isinstance(node, A.Compare) and len(node.ops) == 1 and node.ops[0][0] == op:
        return node.first, node.ops[0][1]
    return None, None


def _role_indices(source):
    module = parse_source(source)
    check_module(module)
    if len(module.items) == 1 and isinstance(module.items[0], A.FnDecl):
        fn = module.items[0]
        names = [name for name, _ in fn.params]
        branch = fn.body.tail
        if (len(names) == 3 and all(t == "u64" for _, t in fn.params)
            and fn.ret_type == "bool" and not fn.body.stmts
            and isinstance(branch, A.If) and isinstance(branch.otherwise, A.Block)
            and not branch.then.stmts and not branch.otherwise.stmts
            and isinstance(branch.then.tail, A.BoolLit) and not branch.then.tail.value):
            b, a = _compare(branch.cond, "<")
            sub, z = _compare(branch.otherwise.tail, "==")
            if (all(isinstance(x, A.Ident) for x in (b, a, z))
                and {b.name, a.name, z.name} == set(names)
                and isinstance(sub, A.BinOp) and sub.op == "-"
                and _ident(sub.left, b.name) and _ident(sub.right, a.name)):
                return tuple(names.index(x.name) for x in (b, a, z))
    raise CompileError("sBPF canary only supports one guarded checked-debit function")


def compile_sbpf(source, *, compact_exit=False):
    b, a, z = (16 + 8 * i for i in _role_indices(source))
    # Read the Solana no-account invocation header, then the three u64 inputs.
    # ELF layout and instruction subset follow the existing Rattle316 canary;
    # the AST determines which argument slot is loaded into each register.
    rows = (
        (0x79, 2, 1, 0, 0), (0x55, 2, 0, 10, 0),
        (0x79, 2, 1, 8, 0), (0x55, 2, 0, 8, 24),
        (0x79, 2, 1, b, 0), (0x79, 3, 1, a, 0), (0x79, 4, 1, z, 0),
        (0xad, 2, 3, 4, 0), (0x1f, 2, 3, 0, 0), (0x5d, 2, 4, 2, 0),
        (0xb7, 0, 0, 0, 0), (0x95, 0, 0, 0, 0),
        (0xb7, 0, 0, 0, 1), (0x95, 0, 0, 0, 0),
    )
    if compact_exit:
        # Preload reject status. Take any reject edge straight to the
        # shared EXIT. Only the success fallthrough clears the status.
        rows = (
            (0xb7, 0, 0, 0, 1),
            (0x79, 2, 1, 0, 0), (0x55, 2, 0, 9, 0),
            (0x79, 2, 1, 8, 0), (0x55, 2, 0, 7, 24),
            (0x79, 2, 1, b, 0), (0x79, 3, 1, a, 0), (0x79, 4, 1, z, 0),
            (0xad, 2, 3, 3, 0), (0x1f, 2, 3, 0, 0), (0x5d, 2, 4, 1, 0),
            (0xb7, 0, 0, 0, 0), (0x95, 0, 0, 0, 0),
        )
    code = b"".join(struct.pack("<BBhi", op, dst | (src << 4), off, imm)
                    for op, dst, src, off, imm in rows)
    base = 1 << 32
    header = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01", 3, 247, 1,
                         base, 64, 0, 3, 64, 56, 1, 0, 0, 0)
    return header + struct.pack("<IIQQQQQQ", 1, 1, 120, base, base,
                                len(code), len(code), 8) + code
