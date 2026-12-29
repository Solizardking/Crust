"""Experimental one-account increment under the aligned Solana ABI."""
import struct

from . import ast_nodes as A
from .errors import CompileError
from .parser import parse_source
from .typecheck import check_module


def compile_counter(source):
    module = parse_source(source)
    check_module(module)
    if len(module.items) == 1 and isinstance(module.items[0], A.FnDecl):
        fn = module.items[0]
        e = fn.body.tail
        if (len(fn.params) == 1 and fn.params[0][1] == fn.ret_type == "u64"
                and not fn.body.stmts and isinstance(e, A.BinOp) and e.op == "+"
                and isinstance(e.left, A.Ident) and e.left.name == fn.params[0][0]
                and isinstance(e.right, A.IntLit) and e.right.value == 1):
            return _image()
    raise CompileError("sbpf-counter expects a one-argument u64 increment by one")


def _image():
    # One nonduplicate account, signing and writable, aligned ABI. The Solana
    # runtime independently rejects data changes to accounts owned by another
    # program. No CPI, lamport changes, or operation selection from ix data.
    rows = [
        (0xb7, 0, 0, 0, 1),    # default reject
        (0x79, 2, 1, 0, 0), (0x55, 2, 0, 15, 1),
        (0x71, 2, 1, 8, 0), (0x55, 2, 0, 13, 255),
        (0x71, 2, 1, 9, 0), (0x55, 2, 0, 11, 1),
        (0x71, 2, 1, 10, 0), (0x55, 2, 0, 9, 1),
        (0x71, 2, 1, 11, 0), (0x55, 2, 0, 7, 0),
        (0x79, 2, 1, 88, 0), (0x55, 2, 0, 5, 8),
        (0x79, 2, 1, 96, 0), (0x07, 2, 0, 0, 1),
        (0x15, 2, 0, 2, 0),  # unsigned wrap only at u64 max; no write on wrap
        (0x7b, 1, 2, 96, 0), (0xb7, 0, 0, 0, 0),
        (0x95, 0, 0, 0, 0),
    ]
    text = b"".join(struct.pack("<BBhi", op, dst | (src << 4), off, imm)
                    for op, dst, src, off, imm in rows)
    base = 1 << 32
    head = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01", 3, 247, 1,
                       base, 64, 0, 3, 64, 56, 1, 0, 0, 0)
    return head + struct.pack("<IIQQQQQQ", 1, 1, 120, base, base,
                              len(text), len(text), 8) + text
