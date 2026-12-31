"""Builds the two-source read-only gate. A local research program: never deploy it.

Accounts, all read-only: Pyth's SOL/USD account, Chainlink's SOL/USD account, then a 32-byte record that the gate owns
(``RECORD_TAG``, halt word, last accepted Pyth time, last accepted Chainlink time). Instruction data must be empty.
On success the return data is price_e6, Pyth's time, Chainlink's time, and which sources stated a confidence (always 1: Pyth only).
"""
from pathlib import Path

from compiler.sbpf_finance_wide import elf
from compiler.sbpf_x402_release import (
    ADDI, CALL, DATA, EXIT, GET_CLOCK, JNE, JNEI, KEY, LDX, LDXB, LEN, MAX_PERMITTED_DATA_INCREASE,
    MOV, MOVI, OWNER, RSHI, STX, Kernel, align8)
from compiler.spec import check_spec, parse_spec_source
from solders.pubkey import Pubkey

ROOT = Path(__file__).resolve().parent
PYTH = ("7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE", "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ", 134, bytes.fromhex("22f123639d7ef4cd"))
CHAINLINK = ("CH31Xns5z3M1cTAbKW34jcxPPciazARpijcHj9rxtemt", "HEvSKofvBgfaexv23kMabbYqxasxU3mQ4ibBMEmJWHny", 248, bytes.fromhex("60b3454280814975"))
FEED = bytes.fromhex("ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d")
RECORD_TAG, RECORD_SIZE, STATED_CONFIDENCE = b"CRUSTM30", 32, 1
SET_RETURN_DATA = 0xa226d3eb
JSLTI, LSHI = 0xc5, 0x67


def after(at, size):
    return at + DATA + align8(size) + MAX_PERMITTED_DATA_INCREASE + 8


A = 8
B = after(A, PYTH[2])
RECORD = after(B, CHAINLINK[2])
IX_LEN = after(RECORD, RECORD_SIZE)
PROGRAM = IX_LEN + 8                    # the program id follows the empty instruction data


def compile_gate():
    functions = {f.name: f for f in check_spec(parse_spec_source((ROOT / "two_sources.crust").read_text(encoding="utf-8"))).helpers}
    a = Kernel(functions)
    op, jmp = a.op, a.jmp
    env = {name: a.alloc(8) for name in ("halted", "now", "lastP", "lastC", "seenP", "seenC", "p", "c", "conf")}
    op(MOV, 9, 1)

    def text(at, raw):
        for i in range(0, len(raw), 8):
            op(LDX, 2, 9, at + i); a.const(3, int.from_bytes(raw[i:i + 8], "little")); jmp(JNE, 2, 3, "bad")

    def byte(at, value):
        op(LDXB, 2, 9, at); jmp(JNEI, 2, 0, "bad", value)

    def word(at, value):
        op(LDX, 2, 9, at); jmp(JNEI, 2, 0, "bad", value)

    def account(at, size):
        """A first mention that is not writable and not executable, with exactly ``size`` bytes."""
        byte(at, 255); byte(at + 2, 0); byte(at + 3, 0); word(at + LEN, size)

    def keep(name, at, signed=False):
        op(LDX, 2, 9, at)
        if signed:
            jmp(JSLTI, 2, 0, "bad", 0)
        op(STX, 10, 2, env[name])

    # Each part is read only after the lengths that locate it have been checked.
    word(0, 3)
    account(A, PYTH[2])
    account(B, CHAINLINK[2])
    account(RECORD, RECORD_SIZE)
    word(IX_LEN, 0)
    for at, (address, owner, _, discriminator) in ((A, PYTH), (B, CHAINLINK)):
        text(at + KEY, bytes(Pubkey.from_string(address)))
        text(at + OWNER, bytes(Pubkey.from_string(owner)))
        text(at + DATA, discriminator)

    body = A + DATA
    byte(body + 40, 1)                                                         # Full
    text(body + 41, FEED)
    op(LDX, 2, 9, body + 85); op(RSHI, 2, i=32)                                # exponent
    a.const(3, 0xfffffff8); jmp(JNE, 2, 3, "bad")                              # -8
    byte(body + 133, 0)                                                        # the unused byte
    keep("p", body + 73, signed=True)
    keep("conf", body + 81)
    keep("seenP", body + 93, signed=True)

    body = B + DATA
    byte(body + 8, 2)                                                          # version
    byte(body + 9, 1)                                                          # state: live
    byte(body + 138, 8)                                                        # decimals
    op(LDX, 2, 9, body + 144); op(RSHI, 2, i=32); jmp(JNEI, 2, 0, "bad", 1)    # one live report, so it is the latest
    word(body + 224, 0)                                                        # the answer is an i128: its upper half
    keep("c", body + 216, signed=True)
    op(LDX, 2, 9, body + 208); op(LSHI, 2, i=32); op(RSHI, 2, i=32); op(STX, 10, 2, env["seenC"])

    for i in range(0, 32, 8):                                                  # the gate's own record
        op(LDX, 2, 9, RECORD + OWNER + i); op(LDX, 3, 9, PROGRAM + i); jmp(JNE, 2, 3, "bad")
    text(RECORD + DATA, RECORD_TAG)
    keep("halted", RECORD + DATA + 8)
    keep("lastP", RECORD + DATA + 16)
    keep("lastC", RECORD + DATA + 24)
    clock = a.alloc(40)
    op(MOV, 1, 10); op(ADDI, 1, i=clock); op(CALL, i=GET_CLOCK - (1 << 32)); jmp(JNEI, 0, 0, "bad", 0)
    op(LDX, 2, 10, clock + 32); jmp(JSLTI, 2, 0, "bad", 0); op(STX, 10, 2, env["now"])

    a.block(functions["decision"].body, env, ("decision",))
    jmp(JNEI, 0, 0, "exit", 0)
    a.block(functions["priceE6"].body, env, ("priceE6",))
    out = a.alloc(32)
    op(STX, 10, 0, out)
    for i, name in ((8, "seenP"), (16, "seenC")):
        op(LDX, 2, 10, env[name]); op(STX, 10, 2, out + i)
    op(MOVI, 2, i=STATED_CONFIDENCE); op(STX, 10, 2, out + 24)
    op(MOV, 1, 10); op(ADDI, 1, i=out); op(MOVI, 2, i=32); op(CALL, i=SET_RETURN_DATA - (1 << 32))
    op(MOVI, 0, i=0)
    a.label("exit"); op(EXIT)
    a.label("trap"); a.label("bad"); op(MOVI, 0, i=1); op(EXIT)
    return elf(a.code())
