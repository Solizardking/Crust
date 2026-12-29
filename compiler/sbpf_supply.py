"""Fixed CTC1 mint/burn slice: two accounts, no allocator, CPI or PQ execution.

Mint cell (96 bytes, "CTM1"): mint@8 authority@40 supply@72 nonce@80 cap@88.
Instruction (24 bytes): amount, expected nonce, op (1 = mint, 2 = burn).
mint: accounts [mint cell (signer = own authority), destination CTC1 cell].
burn: accounts [source CTC1 cell (signer = own authority), mint cell].
"""
import struct
from .errors import CompileError
from .ir import lower_module
from .parser import parse_source
from .typecheck import check_module

PROFILE = """
fn mint_allowed(cap: u64, supply: u64, balance: u64, amount: u64, nonce: u64) -> bool {
 amount > 0 && supply <= cap && amount <= cap - supply && balance <= cap && amount <= cap - balance && nonce < U64_MAX
}
fn burn_allowed(supply: u64, balance: u64, amount: u64, nonce: u64) -> bool {
 amount > 0 && amount <= balance && amount <= supply && nonce < U64_MAX
}
fn minted(value: u64, amount: u64) -> u64 { value + amount }
fn burned(value: u64, amount: u64) -> u64 { value - amount }
"""

MAGIC = {"cell": int.from_bytes(b"CTC1", "little"), "mint": int.from_bytes(b"CTM1", "little")}


def compile_supply(source):
    def lower(text):
        module = parse_source(text)
        return lower_module(module, check_module(module))
    def shape(value):
        if isinstance(value, dict):
            return {k: shape(v) for k, v in value.items() if k not in ("line", "col", "loc")}
        if isinstance(value, list):
            return [shape(v) for v in value]
        return value
    if shape(lower(source)) != shape(lower(PROFILE)):
        raise CompileError("sbpf-token-supply supports only the audited-shape CTC1 supply profile")
    return _image()


def _image():
    A, B, IX = 8, 10440, 20872
    da, db = A + 88, B + 88          # data bases of the two accounts
    rows, labels, fix = [], {}, []
    def op(code, d=0, s=0, off=0, imm=0):
        rows.append([code, d, s, off, imm])
    def jmp(code, d, s=0, imm=0, to="rej"):
        fix.append((len(rows), to)); op(code, d, s, imm=imm)
    def label(name):
        labels[name] = len(rows)
    def ld(d, off): op(0x79, d, 1, off)
    def ldb(d, off): op(0x71, d, 1, off)
    def st(off, s): op(0x7b, 1, s, off)
    # Reject codes: jne imm 0x55, jne reg 0x5d, jeq imm 0x15, jgt reg 0x2d.
    op(0xb7, 0, imm=1)
    ld(2, 0); jmp(0x55, 2, imm=2)
    for start in (A, B):
        ldb(2, start); jmp(0x55, 2, imm=255)       # not a duplicate
        ldb(2, start + 2); jmp(0x55, 2, imm=1)     # writable
        ldb(2, start + 3); jmp(0x55, 2)            # not executable
        ld(2, start + 80); jmp(0x55, 2, imm=96)    # data length
    ldb(2, A + 1); jmp(0x55, 2, imm=1)             # first account signs
    ld(2, IX); jmp(0x55, 2, imm=24)
    for k in range(0, 32, 8):
        ld(2, IX + 32 + k)                         # appended program id
        for start in (A, B):
            ld(3, start + 40 + k); jmp(0x5d, 2, 3)
        ld(2, A + 8 + k); ld(3, da + 40 + k); jmp(0x5d, 2, 3)   # key == authority
        ld(2, da + 8 + k); ld(3, db + 8 + k); jmp(0x5d, 2, 3)   # same mint id
    ld(3, IX + 8); jmp(0x15, 3)                    # amount != 0
    ld(4, IX + 16)                                 # expected nonce
    ld(6, IX + 24)
    jmp(0x15, 6, imm=1, to="mint")
    jmp(0x55, 6, imm=2)
    # burn: A = source cell, B = mint cell
    ld(2, da); jmp(0x55, 2, imm=MAGIC["cell"])
    ld(2, db); jmp(0x55, 2, imm=MAGIC["mint"])
    ld(2, da + 88); jmp(0x15, 2)                   # epoch nonzero
    ld(2, da + 80); jmp(0x5d, 2, 4)                # nonce matches
    op(0x07, 2, imm=1); jmp(0x15, 2)               # nonce < U64_MAX
    ld(5, da + 72); jmp(0x2d, 3, 5)                # amount <= balance
    ld(7, db + 72); jmp(0x2d, 3, 7)                # amount <= supply
    op(0x1f, 5, 3); op(0x1f, 7, 3)
    st(da + 72, 5); st(da + 80, 2); st(db + 72, 7)
    jmp(0x05, 0, to="ok")
    label("mint")                                  # A = mint cell, B = destination
    ld(2, da); jmp(0x55, 2, imm=MAGIC["mint"])
    ld(2, db); jmp(0x55, 2, imm=MAGIC["cell"])
    ld(2, da + 80); jmp(0x5d, 2, 4)
    op(0x07, 2, imm=1); jmp(0x15, 2)
    ld(5, da + 72); ld(7, da + 88)                 # supply, cap
    jmp(0x2d, 5, 7)                                # supply <= cap
    op(0xbf, 9, 7); op(0x1f, 9, 5); jmp(0x2d, 3, 9)  # amount <= cap - supply
    ld(8, db + 72); jmp(0x2d, 8, 7)                # balance <= cap
    op(0x1f, 7, 8); jmp(0x2d, 3, 7)                # amount <= cap - balance
    op(0x0f, 5, 3); op(0x0f, 8, 3)
    st(da + 72, 5); st(da + 80, 2); st(db + 72, 8)
    label("ok"); op(0xb7, 0)
    label("rej"); op(0x95)
    for i, to in fix:
        rows[i][3] = labels[to] - i - 1
    text = b"".join(struct.pack("<BBhi", c, d | (s << 4), o, m) for c, d, s, o, m in rows)
    base = 1 << 32
    head = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01", 3, 247, 1,
                       base, 64, 0, 3, 64, 56, 1, 0, 0, 0)
    return head + struct.pack("<IIQQQQQQ", 1, 1, 120, base, base, len(text), len(text), 8) + text
