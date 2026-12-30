"""Builds the M22 read-only gate. A local research program: never deploy it.

Accounts, both read-only: the SOL/USD price account, then a 16-byte record that the gate owns
(``RECORD_TAG``, then the last accepted publish time). Instruction data must be empty.
On success the return data is price_e6 (u64) and publish_time (u64).
"""
from pathlib import Path

from compiler.sbpf_finance_wide import elf
from compiler.sbpf_x402_release import (
    ADDI, CALL, DATA, EXIT, GET_CLOCK, JNE, JNEI, KEY, LDX, LDXB, LEN, MAX_PERMITTED_DATA_INCREASE,
    MOV, MOVI, OWNER, STX, Kernel, align8)
from compiler.spec import check_spec, parse_spec_source
from solders.pubkey import Pubkey

ROOT = Path(__file__).resolve().parent
ADDRESS = "7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE"
OWNER_ID = "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ"
FEED = bytes.fromhex("ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d")
DISCRIMINATOR = bytes.fromhex("22f123639d7ef4cd")
SIZE = 134
RECORD_TAG = b"CRUSTM22"
RECORD_SIZE = 16
SET_RETURN_DATA = 0xa226d3eb
JSLTI, RSHI = 0xc5, 0x77

SOURCE = 8
RECORD = SOURCE + DATA + align8(SIZE) + MAX_PERMITTED_DATA_INCREASE + 8
IX_LEN = RECORD + DATA + RECORD_SIZE + MAX_PERMITTED_DATA_INCREASE + 8
PROGRAM = IX_LEN + 8                    # the program id follows the empty instruction data


def compile_gate():
    functions = {f.name: f for f in check_spec(parse_spec_source((ROOT / "receiver_policy.crust").read_text())).helpers}
    a = Kernel(functions)
    op, jmp = a.op, a.jmp
    env = {name: a.alloc(8) for name in ("last", "now", "observed", "price", "confidence")}
    op(MOV, 9, 1)

    def word(at, value):
        op(LDX, 2, 9, at); a.const(3, value); jmp(JNE, 2, 3, "bad")

    def text(at, raw):
        for i in range(0, len(raw), 8):
            word(at + i, int.from_bytes(raw[i:i + 8], "little"))

    def account(at, size):
        """A first mention that is not writable and not executable, with exactly ``size`` bytes."""
        op(LDXB, 2, 9, at); jmp(JNEI, 2, 0, "bad", 255)
        for flag in (2, 3):
            op(LDXB, 2, 9, at + flag); jmp(JNEI, 2, 0, "bad", 0)
        op(LDX, 2, 9, at + LEN); jmp(JNEI, 2, 0, "bad", size)

    def keep(name, at, signed=False):
        op(LDX, 2, 9, at)
        if signed:
            jmp(JSLTI, 2, 0, "bad", 0)
        op(STX, 10, 2, env[name])

    # Each part is read only after the lengths that locate it have been checked.
    op(LDX, 2, 9, 0); jmp(JNEI, 2, 0, "bad", 2)
    account(SOURCE, SIZE)
    account(RECORD, RECORD_SIZE)
    op(LDX, 2, 9, IX_LEN); jmp(JNEI, 2, 0, "bad", 0)

    body = SOURCE + DATA
    text(SOURCE + KEY, bytes(Pubkey.from_string(ADDRESS)))
    text(SOURCE + OWNER, bytes(Pubkey.from_string(OWNER_ID)))
    text(body, DISCRIMINATOR)
    op(LDXB, 2, 9, body + 40); jmp(JNEI, 2, 0, "bad", 1)                       # Full
    text(body + 41, FEED)
    op(LDX, 2, 9, body + 85); op(RSHI, 2, i=32)                                # exponent
    a.const(3, 0xfffffff8); jmp(JNE, 2, 3, "bad")                              # -8
    op(LDXB, 2, 9, body + 133); jmp(JNEI, 2, 0, "bad", 0)                      # the unused byte

    for i in range(0, 32, 8):                                                  # the gate's own record
        op(LDX, 2, 9, RECORD + OWNER + i); op(LDX, 3, 9, PROGRAM + i); jmp(JNE, 2, 3, "bad")
    text(RECORD + DATA, RECORD_TAG)

    keep("price", body + 73, signed=True)
    keep("confidence", body + 81)
    keep("observed", body + 93, signed=True)
    keep("last", RECORD + DATA + 8)
    clock = a.alloc(40)
    op(MOV, 1, 10); op(ADDI, 1, i=clock); op(CALL, i=GET_CLOCK - (1 << 32)); jmp(JNEI, 0, 0, "bad", 0)
    op(LDX, 2, 10, clock + 32); jmp(JSLTI, 2, 0, "bad", 0); op(STX, 10, 2, env["now"])

    a.block(functions["observationError"].body, env, ("observationError",))
    jmp(JNEI, 0, 0, "exit", 0)
    a.block(functions["priceE6"].body, env, ("priceE6",))
    out = a.alloc(16)
    op(STX, 10, 0, out)
    op(LDX, 2, 10, env["observed"]); op(STX, 10, 2, out + 8)
    op(MOV, 1, 10); op(ADDI, 1, i=out); op(MOVI, 2, i=16); op(CALL, i=SET_RETURN_DATA - (1 << 32))
    op(MOVI, 0, i=0)
    a.label("exit"); op(EXIT)
    a.label("trap"); a.label("bad"); op(MOVI, 0, i=1); op(EXIT)
    return elf(a.code())
