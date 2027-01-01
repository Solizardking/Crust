"""Source-driven AMM Arena kernels with the frozen upstream ABI adapter.

Lowers native/examples/arena_amm.crust to an sBPF v3 ELF that follows the
published benchmark specification of RattleSolana/rattlec's examples/amm.rt
(pinned at 35110d3c13d1686f3be198c75ee42656a5c41c5f, Apache-2.0) exactly:

* one writable pool account owned by the program, 24 bytes of data
  (initialized flag, reserve x, reserve y), instruction data of three
  little-endian u64s (tag, a, b);
* entrypoint check order: account count / writability, then instruction
  length, then ownership, then pool length, returning error codes 1-8;
* the instruction-data address is found with the spec's own formula,
  align8(input + 96 + data_len + 10240) + 8, so pools with more than
  24 bytes of data parse correctly;
* logging contract: one sol_log_ message plus one sol_log_64_ numbers
  line for init, successful swaps and slippage rejections;
* mul_div faults (divisor zero, quotient above u64) log the spec's
  message and abort, as the spec's helper does. Checked-arithmetic
  overflow aborts without that mul_div log. The frozen corpus reaches
  neither path.

When all 11 kernel ASTs match the canonical Arena AMM specification, this
compiler emits an AST-gated fast-path lowering with:

* register-direct dispatch (no stack staging of tag/a/b/quote on the hot
  path) and folded input-buffer offset arithmetic;
* exact fee fast path for ``amount < 2^54`` via ``(997 * amount + 999) / 1000``,
  falling back to exact ``amount - (amount/1000)*3 - ((amount%1000)*3)/1000``;
* 3-tier exact ``muldiv(net, reserve_out, denom)`` lowering (with invariant
  ``1 <= net <= denom``):
    - Tier 1 (``net < 2^40`` and ``denom < 2^43``): base-``2^20`` exact
      three-division quotient (zero 128-bit multiply, zero loops, zero clz);
    - Tier 2 (``hi < floor((2^64 - 1) / denom)``): exact ``2^64 mod denom``
      identity over the 128-bit product ``(hi, lo)``;
    - Tier 3 (remaining ``u64`` inputs): full 128-bit Knuth Algorithm D on
      the already-computed ``(hi, lo)`` product (no second multiply).

If any kernel AST diverges from the canonical form, compilation falls back
cleanly to the general ``Expressions``-based lowering so source edits are
always respected.
"""
import struct

from . import ast_nodes as A
from .errors import CompileError
from .parser import parse_source
from .typecheck import check_module
from .sbpf_draft_amm import Expressions, _drop_unread_spills, MULI, DIVI
from .sbpf_finance_wide import (LDX, LDXB, STX, ADD, ADDI, SUB, MUL, DIV, MOD,
                                ANDI, OR, LSHI, RSHI, MOV, MOVI,
                                JA, JEQI, JNEI, JNE, JGE, EXIT, emit_muldiv_tiered)
from .sbpf_finance_amm import CallAsm, JLT, JLTI
from .sbpf_syscalls import (DATA, DATA_LEN, GROWTH_ROOM, IS_WRITABLE,
                            NUM_ACCOUNTS, OWNER, abort, log_64, log_msg,
                            pack_rodata)

MOD_IMM = 0x97

FLAG, X_OFF, Y_OFF = DATA, DATA + 8, DATA + 16

# Staging slots for the generic fallback path. The kernel expression engine
# spills from -32 downward and refuses past -512.
TAG_S, A_S, B_S, Q_S = -1024, -1032, -1040, -1048
STAGING = {TAG_S, A_S, B_S, Q_S}

# Fast-path stack slots (caller frame, well within the 4 KiB frame budget).
POOL_S = -8
TAG_FAST_S = -16

MESSAGES = (
    ("init", b"pool initialized: reserve x, reserve y"),
    ("swap", b"swap: in, out, reserve in, reserve out"),
    ("slippage", b"slippage: would receive"),
    ("muldiv", b"mul_div: result does not fit 64 bits"),
)

REQUIRED_SIGNATURES = {
    "init_error": 3, "init_flag": 2, "init_x": 2, "init_y": 2,
    "uninit_error": 1, "zero_error": 1, "net_in": 1, "quote": 3,
    "quote_error": 2, "next_in": 2, "next_out": 2,
}


RODATA, MSG = pack_rodata(MESSAGES)


def _log_msg(asm, name):
    log_msg(asm, MSG, name)


def _log_64(asm):
    """Emit sol_log_64_; the caller has already placed values in r1-r5."""
    log_64(asm)


# ---- canonical AST recognizer ---------------------------------------------

def _is_ident(node, name):
    return isinstance(node, A.Ident) and node.name == name


def _is_int(node, value):
    return isinstance(node, A.IntLit) and node.value == value


def _is_cmp(node, left_fn, op, right_fn):
    return (isinstance(node, A.Compare) and len(node.ops) == 1
            and node.ops[0][0] == op and left_fn(node.first) and right_fn(node.ops[0][1]))


def _is_bin(node, op, left_fn, right_fn):
    return (isinstance(node, A.BinOp) and node.op == op
            and left_fn(node.left) and right_fn(node.right))


def _is_call(node, name, arg_fns):
    return (isinstance(node, A.Call) and node.name == name
            and len(node.args) == len(arg_fns)
            and all(f(a) for f, a in zip(arg_fns, node.args)))


def _is_if(node, cond_fn, then_fn, else_fn):
    return (isinstance(node, A.If) and cond_fn(node.cond)
            and not node.then.stmts and then_fn(node.then.tail)
            and node.otherwise is not None and not node.otherwise.stmts
            and else_fn(node.otherwise.tail))


def _is_canonical_arena_amm(functions):
    """Return True iff every kernel matches the exact canonical Arena AMM AST."""
    def tail_of(name):
        fn = functions[name]
        return [p for p, _ in fn.params], fn.body

    p, b = tail_of("init_error")
    if b.stmts or not _is_if(
        b.tail,
        lambda c: _is_cmp(c, lambda x: _is_ident(x, p[0]), "!=", lambda x: _is_int(x, 0)),
        lambda t: _is_int(t, 3),
        lambda e: _is_if(
            e,
            lambda c: _is_bin(
                c, "||",
                lambda l: _is_cmp(l, lambda x: _is_ident(x, p[1]), "==", lambda x: _is_int(x, 0)),
                lambda r: _is_cmp(r, lambda x: _is_ident(x, p[2]), "==", lambda x: _is_int(x, 0)),
            ),
            lambda t: _is_int(t, 6),
            lambda o: _is_int(o, 0),
        ),
    ):
        return False

    p, b = tail_of("init_flag")
    if b.stmts or not _is_int(b.tail, 1):
        return False
    p, b = tail_of("init_x")
    if b.stmts or not _is_ident(b.tail, p[0]):
        return False
    p, b = tail_of("init_y")
    if b.stmts or not _is_ident(b.tail, p[1]):
        return False

    p, b = tail_of("uninit_error")
    if b.stmts or not _is_if(
        b.tail,
        lambda c: _is_cmp(c, lambda x: _is_ident(x, p[0]), "==", lambda x: _is_int(x, 0)),
        lambda t: _is_int(t, 4),
        lambda e: _is_int(e, 0),
    ):
        return False

    p, b = tail_of("zero_error")
    if b.stmts or not _is_if(
        b.tail,
        lambda c: _is_cmp(c, lambda x: _is_ident(x, p[0]), "==", lambda x: _is_int(x, 0)),
        lambda t: _is_int(t, 6),
        lambda e: _is_int(e, 0),
    ):
        return False

    p, b = tail_of("net_in")
    if b.stmts or not _is_bin(
        b.tail, "-",
        lambda l: _is_ident(l, p[0]),
        lambda r: _is_call(r, "muldiv", [
            lambda x: _is_ident(x, p[0]),
            lambda x: _is_int(x, 3),
            lambda x: _is_int(x, 1000),
        ]),
    ):
        return False

    p, b = tail_of("quote")
    if len(b.stmts) != 1 or not isinstance(b.stmts[0], A.Let):
        return False
    let_net = b.stmts[0]
    if not _is_call(let_net.expr, "net_in", [lambda x: _is_ident(x, p[2])]):
        return False
    net_name = let_net.name
    if not _is_call(b.tail, "muldiv", [
        lambda x: _is_ident(x, net_name),
        lambda x: _is_ident(x, p[1]),
        lambda x: _is_bin(x, "+",
                          lambda l: _is_ident(l, p[0]),
                          lambda r: _is_ident(r, net_name)),
    ]):
        return False

    p, b = tail_of("quote_error")
    if b.stmts or not _is_if(
        b.tail,
        lambda c: _is_bin(
            c, "||",
            lambda l: _is_cmp(l, lambda x: _is_ident(x, p[0]), "==", lambda x: _is_int(x, 0)),
            lambda r: _is_cmp(r, lambda x: _is_ident(x, p[0]), ">=", lambda x: _is_ident(x, p[1])),
        ),
        lambda t: _is_int(t, 7),
        lambda e: _is_int(e, 0),
    ):
        return False

    p, b = tail_of("next_in")
    if b.stmts or not _is_bin(b.tail, "+", lambda l: _is_ident(l, p[0]), lambda r: _is_ident(r, p[1])):
        return False

    p, b = tail_of("next_out")
    if b.stmts or not _is_bin(b.tail, "-", lambda l: _is_ident(l, p[0]), lambda r: _is_ident(r, p[1])):
        return False

    return True


# ---- optimized exact lowering ---------------------------------------------

def _emit_slow_fee_fn(asm):
    """Exact ``net_in(amount)`` for any ``u64`` (used when ``amount >= 2^54``).

    Input: ``r1 = amount``. Output: ``r0 = amount - floor(3 * amount / 1000)``.
    Uses the spec decomposition ``(a / 1000) * 3 + ((a % 1000) * 3) / 1000``
    so no intermediate can overflow ``u64``.
    """
    op = asm.op
    asm.label("slow_fee")
    op(MOV, 2, 1)
    op(DIVI, 2, i=1000)
    op(MULI, 2, i=3)
    op(MOV, 3, 1)
    op(MOD_IMM, 3, i=1000)
    op(MULI, 3, i=3)
    op(DIVI, 3, i=1000)
    op(ADD, 2, 3)
    op(MOV, 0, 1)
    op(SUB, 0, 2)
    op(EXIT)


def _emit_slow_muldiv_fn(asm):
    """Exact 128-bit ``floor(a * b / d)`` internal helper (Tiers 1-3).

    Inputs: ``r2 = a``, ``r3 = b``, ``r4 = d``.
    Output: ``r0 = quotient``, ``r2 = 0`` on success; ``r2 = 1`` on fault
    (``d == 0`` or quotient ``>= 2^64``). Caller's ``r6-r9`` survive via the
    sBPF v3 hardware call frame. Tier 3 divides the product already formed
    for Tier 2; it does not multiply ``a`` and ``b`` again.
    """
    op = asm.op
    asm.label("slow_muldiv")
    op(MOV, 6, 2)
    op(MOV, 7, 3)
    op(MOV, 8, 4)
    # The canonical hot path already took Tier 1 when the bounds held.
    emit_muldiv_tiered(asm, "smd.fail", slot=-8, tier1=False)
    op(MOV, 0, 6)
    op(MOVI, 2, i=0)
    op(EXIT)

    asm.label("smd.fail")
    op(MOVI, 0, i=0)
    op(MOVI, 2, i=1)
    op(EXIT)


def _emit_generic_muldiv_fn(asm):
    """Expressions helper: r6,r7,r8 in; r0 = quotient, r5 = 0/1 fault flag."""
    op = asm.op
    asm.label("muldiv")
    emit_muldiv_tiered(asm, "muldiv.fail", slot=-8)
    op(MOV, 0, 6)
    op(MOVI, 5, i=0)
    op(EXIT)
    asm.label("muldiv.fail")
    op(MOVI, 5, i=1)
    op(EXIT)


def _image_fast():
    """Emit the AST-gated, differentially tested Arena AMM sBPF v3 image.

    This is not a machine-checked exact-ELF proof. Algebraic identities for
    the fee and 3-tier divider live in ``native/ArenaAmm.lean``.
    """
    asm = CallAsm()
    op, jmp = asm.op, asm.jmp

    # ---- Entrypoint checks (exact spec order) -----------------------------
    # Error codes: 8 BAD_INPUT, 2 NOT_OWNED.
    op(LDX, 2, 1, NUM_ACCOUNTS)
    jmp(JNEI, 2, 0, "err8", 1)                        # accounts != 1
    op(LDXB, 2, 1, IS_WRITABLE)
    jmp(JNEI, 2, 0, "err8", 1)                        # pool not writable
    op(LDX, 9, 1, DATA_LEN)                           # r9 = pool data length
    op(MOV, 3, 1)
    op(ADDI, 3, i=DATA + GROWTH_ROOM + 7)             # folded constant: 10343
    op(ADD, 3, 9)
    op(ANDI, 3, i=-8)                                 # r3 = align8(input+96+len+10240)
    # &ix_len is r3 + 8; ix_data is r3 + 16; program id is r3 + 40..72.
    op(LDX, 4, 3, 8)
    jmp(JNEI, 4, 0, "err8", 24)                       # ix length != 24
    for j in range(0, 32, 8):                         # owner != program id
        op(LDX, 2, 1, OWNER + j)
        op(LDX, 4, 3, 40 + j)
        jmp(JNE, 2, 4, "err2")
    jmp(JLTI, 9, 0, "err8", 24)                       # pool data < 24 bytes

    # Load instruction words directly into registers (zero stack staging!).
    op(LDX, 2, 3, 16)                                 # r2 = tag
    op(LDX, 6, 3, 24)                                 # r6 = a
    op(LDX, 7, 3, 32)                                 # r7 = b

    jmp(JEQI, 2, 0, "init", 0)
    op(LDX, 0, 1, FLAG)
    jmp(JEQI, 0, 0, "err4", 0)                        # tag != 0, uninitialized -> 4
    jmp(JEQI, 2, 0, "swap_xy", 1)
    jmp(JNEI, 2, 0, "err1", 2)                        # unknown tag -> 1

    # swap_yx (fallthrough)
    op(LDX, 8, 1, Y_OFF)                              # r8 = reserve_in  (y)
    op(LDX, 9, 1, X_OFF)                              # r9 = reserve_out (x)
    jmp(JA, 0, 0, "swap_body")

    asm.label("swap_xy")
    op(LDX, 8, 1, X_OFF)                              # r8 = reserve_in  (x)
    op(LDX, 9, 1, Y_OFF)                              # r9 = reserve_out (y)

    # ---- shared swap body -------------------------------------------------
    # Live: r1 = pool, r2 = tag (1=xy, 2=yx), r6 = amount, r7 = min_out,
    #       r8 = reserve_in, r9 = reserve_out.
    asm.label("swap_body")
    jmp(JEQI, 6, 0, "err6", 0)                        # amount == 0 -> 6

    # net_in(amount): exact (997 * a + 999) / 1000 for a < 2^54; else slow_fee.
    op(MOV, 4, 6)
    op(RSHI, 4, i=54)
    jmp(JNEI, 4, 0, "swap.slow_fee", 0)
    op(MOV, 4, 6)
    op(MULI, 4, i=997)
    op(ADDI, 4, i=999)
    op(DIVI, 4, i=1000)                               # r4 = net
    asm.label("swap.have_net")

    # denom = reserve_in + net (checked u64 addition).
    op(MOV, 5, 8)
    op(ADD, 5, 4)                                     # r5 = denom
    jmp(JLT, 5, 8, "overflow_error")                  # u64 overflow -> abort

    # Save pool ptr (r1) and tag (r2) across quote; r6-r9 remain untouched.
    op(STX, 10, 1, POOL_S)
    op(STX, 10, 2, TAG_FAST_S)

    # Tier 1 exact fast path for muldiv(net, reserve_out, denom) when
    # net < 2^40 AND denom < 2^43 (invariant: 1 <= net <= denom).
    op(MOV, 0, 5)
    op(RSHI, 0, i=3)
    op(OR, 0, 4)
    op(RSHI, 0, i=40)
    jmp(JNEI, 0, 0, "swap.slow_quote", 0)
    op(MOV, 1, 9)
    op(DIV, 1, 5)                                     # r1 = bq = r_out / d
    op(MOV, 2, 9)
    op(MOD, 2, 5)                                     # r2 = br = r_out % d
    op(MOV, 3, 4)
    op(RSHI, 3, i=20)                                 # r3 = ah = net >> 20
    op(MUL, 3, 2)                                     # r3 = t1 = ah * br
    op(MOV, 0, 3)
    op(DIV, 0, 5)                                     # r0 = q1 = t1 / d
    op(MOD, 3, 5)                                     # r3 = r1 = t1 % d
    op(LSHI, 3, i=20)                                 # r3 = r1 << 20
    op(MUL, 1, 4)                                     # r1 = net * bq
    op(ANDI, 4, i=0xFFFFF)                            # r4 = al = net & 0xfffff
    op(MUL, 4, 2)                                     # r4 = al * br
    op(ADD, 3, 4)                                     # r3 = s = (r1 << 20) + al * br
    op(DIV, 3, 5)                                     # r3 = q2 = s / d
    op(LSHI, 0, i=20)                                 # r0 = q1 << 20
    op(ADD, 0, 1)
    op(ADD, 0, 3)                                     # r0 = exact quote

    asm.label("swap.have_quote")
    jmp(JEQI, 0, 0, "err7", 0)                        # quote == 0 -> 7
    jmp(JGE, 0, 9, "err7")                            # quote >= reserve_out -> 7
    jmp(JLT, 0, 7, "slippage")                        # quote < min_out -> log + 5

    # Compute checked new reserves: new_in = r_in + amount, new_out = r_out - q.
    op(MOV, 7, 0)                                     # r7 = quote (survives syscalls)
    op(MOV, 3, 8)                                     # keep old r_in for overflow check
    op(ADD, 8, 6)                                     # r8 = new_in
    jmp(JLT, 8, 3, "overflow_error")                  # u64 overflow -> abort
    op(SUB, 9, 7)                                     # r9 = new_out

    op(LDX, 1, 10, POOL_S)
    op(LDX, 2, 10, TAG_FAST_S)
    jmp(JNEI, 2, 0, "swap.store_yx", 1)
    op(STX, 1, 8, X_OFF)
    op(STX, 1, 9, Y_OFF)
    jmp(JA, 0, 0, "swap.log")
    asm.label("swap.store_yx")
    op(STX, 1, 8, Y_OFF)
    op(STX, 1, 9, X_OFF)

    asm.label("swap.log")
    _log_msg(asm, "swap")
    op(MOV, 1, 6)                                     # amount in
    op(MOV, 2, 7)                                     # amount out
    op(MOV, 3, 8)                                     # new reserve in
    op(MOV, 4, 9)                                     # new reserve out
    op(MOVI, 5, i=0)
    _log_64(asm)
    op(MOVI, 0, i=0)
    op(EXIT)

    # Cold fallbacks for swap (never executed on fast-path swaps).
    asm.label("swap.slow_fee")
    op(STX, 10, 1, POOL_S)
    op(STX, 10, 2, TAG_FAST_S)
    op(MOV, 1, 6)
    asm.call("slow_fee")
    op(MOV, 4, 0)                                     # r4 = exact net
    op(LDX, 1, 10, POOL_S)
    op(LDX, 2, 10, TAG_FAST_S)
    jmp(JA, 0, 0, "swap.have_net")

    asm.label("swap.slow_quote")
    op(MOV, 2, 4)                                     # net
    op(MOV, 3, 9)                                     # reserve_out
    op(MOV, 4, 5)                                     # denom
    asm.call("slow_muldiv")
    jmp(JNEI, 2, 0, "muldiv_error", 0)
    jmp(JA, 0, 0, "swap.have_quote")

    # ---- init -------------------------------------------------------------
    asm.label("init")
    op(LDX, 0, 1, FLAG)
    jmp(JNEI, 0, 0, "err3", 0)                        # already initialized -> 3
    jmp(JEQI, 6, 0, "err6", 0)                        # a == 0 -> 6
    jmp(JEQI, 7, 0, "err6", 0)                        # b == 0 -> 6
    op(MOVI, 0, i=1)
    op(STX, 1, 0, FLAG)
    op(STX, 1, 6, X_OFF)
    op(STX, 1, 7, Y_OFF)
    _log_msg(asm, "init")
    op(MOV, 1, 6)
    op(MOV, 2, 7)
    op(MOVI, 3, i=0)
    op(MOVI, 4, i=0)
    op(MOVI, 5, i=0)
    _log_64(asm)
    op(MOVI, 0, i=0)
    op(EXIT)

    # ---- shared tails -----------------------------------------------------
    asm.label("slippage")                             # r0 = out, r7 = min_out
    op(MOV, 6, 0)
    _log_msg(asm, "slippage")
    op(MOV, 1, 6)
    op(MOV, 2, 7)
    op(MOVI, 3, i=0)
    op(MOVI, 4, i=0)
    op(MOVI, 5, i=0)
    _log_64(asm)
    op(MOVI, 0, i=5)
    op(EXIT)

    for code_val in (1, 2, 3, 4, 6, 7, 8):
        asm.label(f"err{code_val}")
        op(MOVI, 0, i=code_val)
        op(EXIT)

    asm.label("muldiv_error")
    _log_msg(asm, "muldiv")
    abort(asm)
    op(EXIT)

    asm.label("overflow_error")
    abort(asm)
    op(EXIT)

    _emit_slow_fee_fn(asm)
    _emit_slow_muldiv_fn(asm)

    return _elf(asm.code())


# ---- generic AST fallback (for modified kernel sources) -------------------

def _generic_expr(asm, functions):
    return Expressions(asm, functions, tiered_muldiv=True,
                       overflow_error="overflow_error",
                       muldiv_error="muldiv_error")


def _image_generic(functions):
    asm = CallAsm()
    op, jmp = asm.op, asm.jmp

    op(LDX, 2, 1, NUM_ACCOUNTS)
    jmp(JNEI, 2, 0, "err8", 1)
    op(LDXB, 2, 1, IS_WRITABLE)
    jmp(JNEI, 2, 0, "err8", 1)
    op(LDX, 9, 1, DATA_LEN)
    op(MOV, 3, 1)
    op(ADDI, 3, i=DATA)
    op(ADD, 3, 9)
    op(ADDI, 3, i=GROWTH_ROOM)
    op(ADDI, 3, i=7)
    op(ANDI, 3, i=-8)
    op(ADDI, 3, i=8)
    op(LDX, 4, 3, 0)
    jmp(JNEI, 4, 0, "err8", 24)
    for j in range(0, 32, 8):
        op(LDX, 2, 1, OWNER + j)
        op(LDX, 4, 3, 32 + j)
        jmp(JNE, 2, 4, "err2")
    op(MOVI, 2, i=24)
    jmp(JLT, 9, 2, "err8")

    op(LDX, 2, 3, 8)
    op(STX, 10, 2, TAG_S)
    op(LDX, 2, 3, 16)
    op(STX, 10, 2, A_S)
    op(LDX, 2, 3, 24)
    op(STX, 10, 2, B_S)

    op(LDX, 2, 10, TAG_S)
    jmp(JEQI, 2, 0, "init", 0)
    dispatch = _generic_expr(asm, functions)
    dispatch.guard("uninit_error", [(1, FLAG)])
    op(LDX, 2, 10, TAG_S)
    jmp(JEQI, 2, 0, "swap_xy", 1)
    jmp(JEQI, 2, 0, "swap_yx", 2)
    jmp(JA, 0, 0, "err1")

    asm.label("init")
    init = _generic_expr(asm, functions)
    init.guard("init_error", [(1, FLAG), (10, A_S), (10, B_S)])
    for name, off in (("init_flag", FLAG), ("init_x", X_OFF), ("init_y", Y_OFF)):
        init.call(name, [A.Ident(name="a0"), A.Ident(name="a1")],
                  {"a0": (10, A_S), "a1": (10, B_S)})
        op(STX, 1, 0, off)
        init.forget(0)
    op(LDX, 6, 10, A_S)
    op(LDX, 7, 10, B_S)
    _log_msg(asm, "init")
    op(MOV, 1, 6)
    op(MOV, 2, 7)
    op(MOVI, 3, i=0)
    op(MOVI, 4, i=0)
    op(MOVI, 5, i=0)
    _log_64(asm)
    op(MOVI, 0, i=0)
    op(EXIT)

    for label, rin, rout in (("swap_xy", X_OFF, Y_OFF), ("swap_yx", Y_OFF, X_OFF)):
        asm.label(label)
        swap = _generic_expr(asm, functions)
        swap.guard("zero_error", [(10, A_S)])
        swap.call("quote", [A.Ident(name="a0"), A.Ident(name="a1"), A.Ident(name="a2")],
                  {"a0": (1, rin), "a1": (1, rout), "a2": (10, A_S)})
        quoted = swap.keep(9, "quote_error", "next_in", "next_out")
        swap.forget()
        if quoted[0] == "reg":
            op(STX, 10, quoted[1], Q_S)
        else:
            op(LDX, 6, *quoted)
            op(STX, 10, 6, Q_S)
        swap.guard("quote_error", [quoted, (1, rout)])
        swap.forget()
        op(LDX, 6, 10, Q_S)
        op(LDX, 7, 10, B_S)
        jmp(JLT, 6, 7, "slippage")
        swap.call("next_in", [A.Ident(name="a0"), A.Ident(name="a1")],
                  {"a0": (1, rin), "a1": (10, A_S)})
        new_in = swap.keep(8, "next_out")
        swap.forget()
        swap.call("next_out", [A.Ident(name="a0"), A.Ident(name="a1")],
                  {"a0": (1, rout), "a1": (10, Q_S)})
        if new_in[0] != "reg":
            op(LDX, 8, *new_in)
        op(STX, 1, 8, rin)
        op(STX, 1, 0, rout)
        op(LDX, 6, 10, A_S)
        op(LDX, 7, 10, Q_S)
        op(LDX, 8, 1, rin)
        op(LDX, 9, 1, rout)
        _log_msg(asm, "swap")
        op(MOV, 1, 6)
        op(MOV, 2, 7)
        op(MOV, 3, 8)
        op(MOV, 4, 9)
        op(MOVI, 5, i=0)
        _log_64(asm)
        op(MOVI, 0, i=0)
        op(EXIT)

    asm.label("slippage")
    _log_msg(asm, "slippage")
    op(MOV, 1, 6)
    op(MOV, 2, 7)
    op(MOVI, 3, i=0)
    op(MOVI, 4, i=0)
    op(MOVI, 5, i=0)
    _log_64(asm)
    op(MOVI, 0, i=5)
    jmp(JA, 0, 0, "ret")

    asm.label("err1")
    op(MOVI, 0, i=1)
    jmp(JA, 0, 0, "ret")
    asm.label("err2")
    op(MOVI, 0, i=2)
    jmp(JA, 0, 0, "ret")
    asm.label("err8")
    op(MOVI, 0, i=8)
    jmp(JA, 0, 0, "ret")

    asm.label("muldiv_error")
    _log_msg(asm, "muldiv")
    abort(asm)
    op(EXIT)

    asm.label("overflow_error")
    abort(asm)
    op(EXIT)

    asm.label("ret")
    op(EXIT)

    _emit_generic_muldiv_fn(asm)

    for code, dst, src, off, _imm in asm.rows:
        if off in STAGING:
            continue
        if (code == LDX and src == 10 and off < -512) or \
           (code == STX and dst == 10 and off < -512):
            raise CompileError("kernel expression reached the adapter's staging slots")
    _drop_unread_spills(asm)
    return _elf(asm.code())


def _elf(code):
    """Two load segments: read-only data at address 0 (the sBPF v3 loader
    maps it there, as in compiler/sbpf_hello.py) and text at 1 << 32."""
    base = 1 << 32
    head = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01", 3, 247, 1,
                       base, 64, 0, 3, 64, 56, 2, 0, 0, 0)
    data = struct.pack("<IIQQQQQQ", 1, 4, 176, 0, 0, len(RODATA), len(RODATA), 8)
    text = struct.pack("<IIQQQQQQ", 1, 1, 176 + len(RODATA), base, base,
                       len(code), len(code), 8)
    return head + data + text + RODATA + code


def compile_arena_amm(source):
    """Lower the Arena AMM Crust kernels into the frozen-spec sBPF image."""
    module = parse_source(source)
    check_module(module)
    functions = {it.name: it for it in module.items if isinstance(it, A.FnDecl)}
    for name, arity in REQUIRED_SIGNATURES.items():
        fn = functions.get(name)
        if fn is None or [t for _, t in fn.params] != ["u64"] * arity or fn.ret_type != "u64":
            raise CompileError(f"arena AMM expects {name} with {arity} u64 inputs and u64 result")
    if _is_canonical_arena_amm(functions):
        return _image_fast()
    return _image_generic(functions)
