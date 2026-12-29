"""Fixed CTC1 classical transfer slice; no allocator, CPI or PQ execution."""
import struct
from .errors import CompileError
from .ir import lower_module
from .parser import parse_source
from .typecheck import check_module

# The reviewed Crust arithmetic profile. Refuse out-of-profile semantics.
PROFILE = """
fn transfer_allowed(balance: u64, recipient: u64, amount: u64, nonce: u64) -> bool {
 amount > 0 && amount <= balance && amount <= U64_MAX - recipient && nonce < U64_MAX
}
fn debit(balance: u64, amount: u64) -> u64 { balance - amount }
fn credit(balance: u64, amount: u64) -> u64 { balance + amount }
fn next_nonce(nonce: u64) -> u64 { nonce + 1 }
"""


def compile_token(source):
    def lower(text):
        module = parse_source(text)
        return lower_module(module, check_module(module))
    # Existing IR includes locations: strip only location metadata.
    def shape(value):
        if isinstance(value, dict):
            return {k:shape(v) for k,v in value.items() if k not in ("line","col","loc")}
        if isinstance(value, list):
            return [shape(v) for v in value]
        return value
    if shape(lower(source)) != shape(lower(PROFILE)):
        raise CompileError("sbpf-token supports only the audited-shape CTC1 arithmetic profile")
    return _image()


def _image():
    # Aligned Solana serialization with exactly two nonduplicate length-96
    # writable, nonexecutable accounts; data loads follow those guards.
    left, right, ix = 8, 10440, 20872
    rows = []
    reject = []
    def op(code, d=0, s=0, off=0, imm=0):
        rows.append((code,d,s,off,imm))
    def check(code,d,s=0,imm=0):
        reject.append(len(rows))
        op(code,d,s,imm=imm)
    def word(d, off):
        op(0x79,d,1,off)
    def byte(d,off):
        op(0x71,d,1,off)
    op(0xb7,0,imm=1)
    word(2,0)
    check(0x55,2,imm=2)
    for start in (left,right):
        byte(2,start)
        check(0x55,2,imm=255)
        byte(2,start+2)
        check(0x55,2,imm=1)
        byte(2,start+3)
        check(0x55,2)
        word(2,start+80)
        check(0x55,2,imm=96)
        word(2,start+88)
        check(0x55,2,imm=int.from_bytes(b"CTC1","little"))
    byte(2,left+1)
    check(0x55,2,imm=1)
    word(2,ix)
    check(0x55,2,imm=24)
    for offset in range(0,32,8):
        word(2,ix+32+offset)  # appended program ID
        for start in (left,right):
            word(3,start+40+offset)
            check(0x5d,2,3)
        word(2,left+8+offset)  # source account is its own authority in this profile
        word(3,left+88+40+offset)
        check(0x5d,2,3)
        word(2,left+88+8+offset)
        word(3,right+88+8+offset)
        check(0x5d,2,3)
    word(2,left+88+88)
    check(0x15,2)
    word(3,ix+24)
    check(0x5d,2,3)
    word(5,right+88+88)
    check(0x15,5)
    word(2,left+88+80)
    word(3,ix+16)
    check(0x5d,2,3)
    op(0x07,2,imm=1)
    check(0x15,2)
    word(3,ix+8)
    check(0x15,3)
    word(4,left+88+72)
    check(0xad,4,3)
    word(5,right+88+72)
    op(0x0f,5,3)
    check(0xad,5,3)
    op(0x1f,4,3)
    op(0x7b,1,4,left+88+72)
    op(0x7b,1,5,right+88+72)
    op(0x7b,1,2,left+88+80)
    op(0xb7,0)
    end=len(rows)
    op(0x95)
    for i in reject:
        code,d,s,_,imm=rows[i]
        rows[i]=(code,d,s,end-i-1,imm)
    text=b"".join(struct.pack("<BBhi",code,d|(s<<4),off,imm) for code,d,s,off,imm in rows)
    base=1<<32
    head=struct.pack("<16sHHIQQQIHHHHHH",b"\x7fELF\x02\x01\x01",3,247,1,
                     base,64,0,3,64,56,1,0,0,0)
    return head+struct.pack("<IIQQQQQQ",1,1,120,base,base,len(text),len(text),8)+text
