"""sBPF v3 lowering for a no-account, constant-message Hello entrypoint."""
import struct

from . import ast_nodes as A
from .errors import CompileError
from .parser import parse_source
from .typecheck import check_module

BYTECODE = 1 << 32
SOL_LOG = 0x207559BD  # Anza's registered sol_log_ syscall identifier.


def _message(source):
    module = parse_source(source)
    check_module(module)
    if len(module.items) == 1 and isinstance(module.items[0], A.FnDecl):
        fn = module.items[0]
        value = fn.body.tail
        if (not fn.params and fn.ret_type == "str" and not fn.body.stmts
                and isinstance(value, A.StrLit)):
            msg = value.value.encode("utf-8")
            if 1 <= len(msg) <= 64 and all(0x20 <= b <= 0x7e for b in msg):
                return msg
    raise CompileError("sbpf-hello requires one zero-argument function returning a 1–64 byte printable ASCII literal")


def compile_hello(source):
    msg = _message(source)
    ro = msg.ljust((len(msg) + 7) & ~7, b"\0")
    # The sBPF v3 loader maps the read-only segment at virtual address 0.
    rows = ((0xb7, 1, 0, 0, 0), (0xb7, 2, 0, 0, len(msg)),
            (0x85, 0, 0, 0, SOL_LOG), (0xb7, 0, 0, 0, 0),
            (0x95, 0, 0, 0, 0))
    code = b"".join(struct.pack("<BBhi", op, dst | (src << 4), off, imm)
                    for op, dst, src, off, imm in rows)
    header = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01", 3, 247, 1,
                         BYTECODE, 64, 0, 3, 64, 56, 2, 0, 0, 0)
    data = struct.pack("<IIQQQQQQ", 1, 4, 176, 0, 0, len(ro), len(ro), 8)
    text = struct.pack("<IIQQQQQQ", 1, 1, 176 + len(ro), BYTECODE, BYTECODE,
                       len(code), len(code), 8)
    return header + data + text + ro + code
