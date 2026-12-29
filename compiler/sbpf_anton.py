"""Narrow no-account sBPF v3 backend for the Anton accounting predicate.

Only the exact typed assertion shape is admitted. It checks ten u64
arguments, uses no account data or CPI, and returns 0 on acceptance, 1
on refusal. It is not an Anchor-compatible vault or a general backend.
"""
import struct

from .errors import CompileError
from .parser import parse_source
from .typecheck import check_module
from .ir import lower_module

ROLES = ("balance", "amount", "nonce", "expected_nonce", "volume", "count",
         "next_balance", "next_volume", "next_count", "next_nonce")
_REFERENCE = """fn anton_trade(balance: u64, amount: u64, nonce: u64, expected_nonce: u64,
 volume: u64, count: u64, next_balance: u64, next_volume: u64, next_count: u64,
 next_nonce: u64) -> bool {
 amount != 0 && nonce == expected_nonce &&
 amount <= balance && balance - amount == next_balance &&
 amount <= next_volume && next_volume - amount == volume &&
 next_count != 0 && next_count - 1 == count &&
 next_nonce != 0 && next_nonce - 1 == nonce
}"""


def _typed(source):
    module = parse_source(source)
    protections = check_module(module)
    return lower_module(module, protections)


def _layout(source):
    candidate = _typed(source)
    reference = _typed(_REFERENCE)
    if candidate["policies"] or len(candidate["functions"]) != 1:
        raise CompileError("sbpf-anton requires exactly one Anton accounting predicate")
    function = candidate["functions"][0]
    names = tuple(param["name"] for param in function["params"])
    if len(names) != len(ROLES) or set(names) != set(ROLES):
        raise CompileError("sbpf-anton requires the ten named u64 operands")
    # Parameter order changes ABI offsets; compare the rest of the typed IR
    # exactly, including every guard, arithmetic operation and return type.
    reference["functions"][0]["params"] = sorted(reference["functions"][0]["params"],
                                                  key=lambda p: p["name"])
    function["params"] = sorted(function["params"], key=lambda p: p["name"])
    if candidate != reference:
        raise CompileError("sbpf-anton refuses noncanonical accounting predicates")
    return {role: 16 + 8 * names.index(role) for role in ROLES}


def compile_anton(source):
    offsets = _layout(source)
    rows = []
    reject_edges = []

    def emit(op, dst=0, src=0, off=0, imm=0):
        rows.append((op, dst, src, off, imm))

    def reject(op, dst, src=0, imm=0):
        reject_edges.append(len(rows))
        emit(op, dst, src, imm=imm)

    def load(dst, role):
        emit(0x79, dst, 1, offsets[role])

    # Shared rejection exit. Validate the no-account header before payload.
    emit(0xb7, 0, imm=1)
    emit(0x79, 2, 1, 0)
    reject(0x55, 2, imm=0)
    emit(0x79, 2, 1, 8)
    reject(0x55, 2, imm=80)
    load(3, "amount")
    reject(0x15, 3, imm=0)
    load(2, "nonce")
    load(4, "expected_nonce")
    reject(0x5d, 2, 4)
    # Debit and volume conservation, with unsigned underflow guards.
    for left, right in (("balance", "next_balance"), ("next_volume", "volume")):
        load(2, left)
        reject(0xad, 2, 3)
        emit(0x1f, 2, 3)
        load(4, right)
        reject(0x5d, 2, 4)
    # Inverse increments exclude wrapped values before subtraction.
    emit(0xb7, 3, imm=1)
    for after, before in (("next_count", "count"), ("next_nonce", "nonce")):
        load(2, after)
        reject(0x15, 2, imm=0)
        emit(0x1f, 2, 3)
        load(4, before)
        reject(0x5d, 2, 4)
    emit(0xb7, 0, imm=0)
    exit_index = len(rows)
    emit(0x95)
    for index in reject_edges:
        op, dst, src, _, imm = rows[index]
        rows[index] = (op, dst, src, exit_index - index - 1, imm)
    code = b"".join(struct.pack("<BBhi", op, dst | (src << 4), off, imm)
                    for op, dst, src, off, imm in rows)
    base = 1 << 32
    header = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01", 3, 247, 1,
                         base, 64, 0, 3, 64, 56, 1, 0, 0, 0)
    return header + struct.pack("<IIQQQQQQ", 1, 1, 120, base, base,
                                len(code), len(code), 8) + code
