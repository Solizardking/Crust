"""A faster lowering of the same AMM Arena kernels (target sbpf-arena-amm-fast).

It keeps the behaviour of compiler/sbpf_arena_amm.py: the same checks, the same
error for every input, the same two log lines and the same pool bytes. That
target stays as it is, because its ELF belongs to a published receipt.

Only source with the canonical kernels is accepted. Other source is refused,
not compiled with a different path.

What the hot path does, for a pool of exactly 24 bytes:

* The instruction words are at a fixed place, so no address is computed.
* One comparison, ``a >= rin + a`` (wrapping), finds both an empty input
  reserve and an overflow of the new reserve.
* One bound, ``rin + a + rout < 2^43`` without wrapping, then covers the fee,
  the denominator, the new reserve and the quote. They need no check of their own.
* With n = net input and d = rin + n, the quote is

      t = ((n >> 20) * rout / d) << 20
      q = t + (n * rout - t * d) / d

  in wrapping u64 arithmetic. The bound makes the first product fit, and it makes
  the true value of the remainder term smaller than 2^64, so q is exact.
  native/ArenaFast.lean proves this and the fee.
* ``amount == 0`` gives a quote of 0, so it is told apart from "no liquidity"
  only after the quote is 0. ``quote >= rout`` needs an empty input reserve,
  which the first comparison has already sent away.

A larger pool goes through ``wide``: first the same quote on ``rout % d``, for
``n < 2^40`` and ``d < 2^43``, then the 128-bit division of the other target.
"""
from . import ast_nodes as A
from .errors import CompileError
from .parser import parse_source
from .typecheck import check_module
from .sbpf_draft_amm import MULI, DIVI
from .sbpf_finance_wide import (LDX, LDXB, STX, ADD, ADDI, SUB, MUL, DIV, MOD, ANDI,
                                OR, LSHI, RSHI, MOV, MOVI, JA, JEQI, JNEI, JNE, JGE, EXIT)
from .sbpf_finance_amm import CallAsm, JLT, JLTI
from .sbpf_arena_amm import (ABORT, DATA, DATA_LEN, FLAG, GROWTH_ROOM, IS_WRITABLE, MOD_IMM,
                             NUM_ACCOUNTS, OWNER, REQUIRED_SIGNATURES, X_OFF, Y_OFF, _elf,
                             _emit_slow_muldiv_fn, _is_canonical_arena_amm, _log_64, _log_msg,
                             _syscall)

POOL = 24
IX = DATA + POOL + GROWTH_ROOM + 8      # length word of the instruction, for a 24-byte pool
TAG, AMOUNT, MINIMUM, PROGRAM = 8, 16, 24, 32          # after that length word
SPLIT = 20                              # bits of the low part of the net input
SUM_BITS = 43                           # rin + a + rout stays below 2^43 on the hot path


def _owner(asm, ix, base):
    """Error 2 unless the pool's owner is this program."""
    for j in range(0, 32, 8):
        asm.op(LDX, 2, 1, OWNER + j)
        asm.op(LDX, 4, ix, base + PROGRAM + j)
        asm.jmp(JNE, 2, 4, "err2")


def _net(asm):
    """r4 = ceil(997 * a / 1000) = a - fee, for a < 2^54."""
    asm.op(MOV, 4, 6)
    asm.op(MULI, 4, i=997)
    asm.op(ADDI, 4, i=999)
    asm.op(DIVI, 4, i=1000)


def _quote(asm, rout):
    """r7 = floor(r4 * rout / r5), clobbers r0, r2 and r4."""
    op = asm.op
    op(MOV, 7, 4)
    op(RSHI, 7, i=SPLIT)
    op(MUL, 7, rout)
    op(DIV, 7, 5)
    op(LSHI, 7, i=SPLIT)                              # t, at most the quote
    op(MUL, 4, rout)
    op(MOV, 0, 7)
    op(MUL, 0, 5)
    op(SUB, 4, 0)                                     # n * rout - t * d
    op(DIV, 4, 5)
    op(ADD, 7, 4)


def _swap(asm, name, rin, rout):
    """The hot path. r1 = input, r3 stays free, r6..r9 = amount, quote, new reserves."""
    op, jmp = asm.op, asm.jmp
    op(LDX, 0, 1, FLAG)
    jmp(JEQI, 0, 0, "err4", 0)
    op(LDX, 6, 1, IX + AMOUNT)
    op(LDX, 5, 1, rin)
    op(LDX, 9, 1, rout)
    op(MOV, 8, 5)
    op(ADD, 8, 6)                                     # r8 = new input reserve
    jmp(JGE, 6, 8, "edge")                            # empty reserve, or u64 overflow
    op(MOV, 0, 8)
    op(ADD, 0, 9)
    jmp(JLT, 0, 9, "wide")                            # the sum itself overflows
    op(RSHI, 0, i=SUM_BITS)
    jmp(JNEI, 0, 0, "wide", 0)
    _net(asm)
    op(ADD, 5, 4)                                     # r5 = d
    _quote(asm, 9)
    jmp(JEQI, 7, 0, "nothing", 0)
    op(LDX, 2, 1, IX + MINIMUM)
    jmp(JLT, 7, 2, "slippage")
    op(SUB, 9, 7)                                     # r9 = new output reserve
    op(STX, 1, 8, rin)
    op(STX, 1, 9, rout)
    asm.label(name + ".log")
    _log_msg(asm, "swap")
    op(MOV, 1, 6)
    op(MOV, 2, 7)
    op(MOV, 3, 8)
    op(MOV, 4, 9)
    op(MOVI, 5, i=0)
    _log_64(asm)
    op(EXIT)                                          # r0 = 0: what sol_log_64_ returned


def _image():
    asm = CallAsm()
    op, jmp = asm.op, asm.jmp

    op(LDX, 2, 1, NUM_ACCOUNTS)
    jmp(JNEI, 2, 0, "err8", 1)
    op(LDXB, 2, 1, IS_WRITABLE)
    jmp(JNEI, 2, 0, "err8", 1)
    op(LDX, 2, 1, DATA_LEN)
    jmp(JNEI, 2, 0, "long", POOL)
    op(LDX, 2, 1, IX)
    jmp(JNEI, 2, 0, "err8", 24)
    _owner(asm, 1, IX)
    op(LDX, 2, 1, IX + TAG)
    jmp(JNEI, 2, 0, "other", 1)
    _swap(asm, "xy", X_OFF, Y_OFF)

    asm.label("other")
    jmp(JNEI, 2, 0, "rest", 2)
    _swap(asm, "yx", Y_OFF, X_OFF)

    # ---- everything below is off the hot path ------------------------------
    # A pool of another length: find the instruction with the spec's formula.
    asm.label("long")                                 # r2 = pool length
    op(MOV, 9, 2)
    op(MOV, 3, 1)
    op(ADDI, 3, i=DATA + GROWTH_ROOM + 8 + 7)
    op(ADD, 3, 9)
    op(ANDI, 3, i=-8)                                 # r3 = place of the length word
    op(LDX, 2, 3, 0)
    jmp(JNEI, 2, 0, "err8", 24)
    _owner(asm, 3, 0)
    jmp(JLTI, 9, 0, "err8", POOL)
    op(LDX, 2, 3, TAG)
    jmp(JA, 0, 0, "any")
    asm.label("rest")
    op(MOV, 3, 1)
    op(ADDI, 3, i=IX)
    asm.label("any")                                  # r2 = tag, r3 = length word
    op(LDX, 6, 3, AMOUNT)
    op(LDX, 0, 1, FLAG)
    jmp(JEQI, 2, 0, "init", 0)
    jmp(JEQI, 0, 0, "err4", 0)
    op(LDX, 5, 1, X_OFF)
    op(LDX, 9, 1, Y_OFF)
    jmp(JEQI, 2, 0, "any.swap", 1)
    jmp(JNEI, 2, 0, "err1", 2)
    op(LDX, 5, 1, Y_OFF)
    op(LDX, 9, 1, X_OFF)
    asm.label("any.swap")
    op(MOV, 8, 5)
    op(ADD, 8, 6)
    jmp(JGE, 6, 8, "slow")
    jmp(JA, 0, 0, "wide.have_ix")

    asm.label("wide")                                 # rin > 0 and rin + a < 2^64
    op(MOV, 3, 1)
    op(ADDI, 3, i=IX)
    asm.label("wide.have_ix")
    jmp(JEQI, 6, 0, "err6", 0)
    op(MOV, 0, 6)
    op(RSHI, 0, i=54)
    jmp(JNEI, 0, 0, "slow", 0)
    _net(asm)
    op(ADD, 5, 4)
    op(MOV, 0, 5)
    op(RSHI, 0, i=3)
    op(OR, 0, 4)
    op(RSHI, 0, i=40)
    jmp(JNEI, 0, 0, "slow.divide", 0)                 # n < 2^40 and d < 2^43
    op(MOV, 0, 9)
    op(DIV, 0, 5)
    op(MUL, 0, 4)                                     # n * (rout / d), at most the quote
    op(STX, 10, 0, -8)
    op(MOV, 2, 9)
    op(MOD, 2, 5)
    _quote(asm, 2)                                    # n * (rout % d) / d
    op(LDX, 0, 10, -8)
    op(ADD, 7, 0)
    asm.label("finish")                               # r7 = quote, r3 = length word
    jmp(JEQI, 7, 0, "nothing", 0)
    op(LDX, 2, 3, MINIMUM)
    jmp(JLT, 7, 2, "slippage")
    op(SUB, 9, 7)
    op(LDX, 2, 3, TAG)
    jmp(JEQI, 2, 0, "finish.xy", 1)
    op(STX, 1, 8, Y_OFF)
    op(STX, 1, 9, X_OFF)
    jmp(JA, 0, 0, "xy.log")
    asm.label("finish.xy")
    op(STX, 1, 8, X_OFF)
    op(STX, 1, 9, Y_OFF)
    jmp(JA, 0, 0, "xy.log")

    asm.label("edge")
    op(MOV, 3, 1)
    op(ADDI, 3, i=IX)
    asm.label("slow")                                 # any u64, any reserve
    jmp(JEQI, 6, 0, "err6", 0)
    op(MOV, 0, 6)
    op(DIVI, 0, i=1000)
    op(MULI, 0, i=3)
    op(MOV, 2, 6)
    op(MOD_IMM, 2, i=1000)
    op(MULI, 2, i=3)
    op(DIVI, 2, i=1000)
    op(ADD, 0, 2)                                     # fee
    op(MOV, 4, 6)
    op(SUB, 4, 0)                                     # n
    op(ADD, 5, 4)                                     # d
    jmp(JLT, 5, 4, "arithmetic_error")
    asm.label("slow.divide")                          # r4 = n, r5 = d
    op(STX, 10, 1, -8)
    op(STX, 10, 3, -16)
    op(MOV, 2, 4)
    op(MOV, 3, 9)
    op(MOV, 4, 5)
    asm.call("slow_muldiv")
    jmp(JNEI, 2, 0, "arithmetic_error", 0)
    op(MOV, 7, 0)
    op(LDX, 1, 10, -8)
    op(LDX, 3, 10, -16)
    jmp(JGE, 7, 9, "err7")                            # also when both are 0
    jmp(JGE, 8, 6, "finish")                          # the new reserve did not overflow
    jmp(JEQI, 7, 0, "err7", 0)
    op(LDX, 2, 3, MINIMUM)
    jmp(JLT, 7, 2, "slippage")

    asm.label("arithmetic_error")
    _log_msg(asm, "muldiv")
    _syscall(asm, ABORT)
    op(EXIT)

    asm.label("init")                                 # r0 = flag, r6 = a
    jmp(JNEI, 0, 0, "err3", 0)
    op(LDX, 7, 3, MINIMUM)
    jmp(JEQI, 6, 0, "err6", 0)
    jmp(JEQI, 7, 0, "err6", 0)
    op(MOVI, 0, i=1)
    op(STX, 1, 0, FLAG)
    op(STX, 1, 6, X_OFF)
    op(STX, 1, 7, Y_OFF)
    _log_msg(asm, "init")
    op(MOVI, 8, i=0)
    asm.label("two")                                  # log r6, r7, 0, 0, 0 and return r8
    op(MOV, 1, 6)
    op(MOV, 2, 7)
    op(MOVI, 3, i=0)
    op(MOVI, 4, i=0)
    op(MOVI, 5, i=0)
    _log_64(asm)
    op(MOV, 0, 8)
    op(EXIT)

    asm.label("slippage")                             # r7 = quote, r2 = minimum
    op(MOV, 6, 7)
    op(MOV, 7, 2)
    _log_msg(asm, "slippage")
    op(MOVI, 8, i=5)
    jmp(JA, 0, 0, "two")

    asm.label("nothing")
    jmp(JEQI, 6, 0, "err6", 0)
    for code in (7, 1, 2, 3, 4, 6, 8):
        asm.label(f"err{code}")
        op(MOVI, 0, i=code)
        op(EXIT)

    _emit_slow_muldiv_fn(asm)
    return _elf(asm.code())


def compile_arena_amm_fast(source):
    """Lower the canonical Arena AMM kernels. Any other source is an error."""
    module = parse_source(source)
    check_module(module)
    functions = {it.name: it for it in module.items if isinstance(it, A.FnDecl)}
    for name, arity in REQUIRED_SIGNATURES.items():
        fn = functions.get(name)
        if fn is None or [t for _, t in fn.params] != ["u64"] * arity or fn.ret_type != "u64":
            raise CompileError(f"arena AMM expects {name} with {arity} u64 inputs and u64 result")
    if not _is_canonical_arena_amm(functions):
        raise CompileError("sbpf-arena-amm-fast accepts only the published AMM Arena kernels; "
                           "use --target sbpf-arena-amm for a changed source")
    return _image()
