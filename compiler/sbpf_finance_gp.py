"""Compact single-assembly 14-op Finance sBPF compiler (Grand Prix 4.20).

Stage 3 (final): Unified dispatch + compact AMM emitters + 128-bit muldiv
fast paths (ALU32 MOV32 zero-extension, 64x32->96-bit sq.x32 shortcut,
direct ratio.wide in cs.w1/cs.w2, cs.z0, and max(a,x)/d ordering in any.big).
"""
from .sbpf_finance_wide import (
    Asm, elf, IX, OUT, SMALL_BITS, CHUNK,
    AND, LDX, STX, ST, ADD, ADDI, SUB, MUL, DIV, MOD, LSHI, RSHI, MOV, MOVI, OR,
    ANDI, JA, JEQI, JNEI, JGT, JGTI, JGE, EXIT,
)
from .sbpf_finance_amm import (
    CallAsm, K, word, _ceil_bn, _load, _pump_cost,
    _square_scale, _mul_scale,
    JEQ, JLT, JLTI, JGEI, JLE, ORI, CALL,
    MAX, BILLION, MAX_RATE, LDDW, LDXW, MULI, DIVI, MODI,
    VT, VS, BOUGHT_CAP, HARD_CAP, V, AN,
)

X, Y, MODE, MINA = -24, -32, -40, -48

def _scale_fast(asm, a, d):
    op = asm.op
    op(MOVI, 0, i=-1); op(DIV, 0, d); op(MUL, d, 0); op(MUL, a, 0)
    op(STX, 10, d, V); op(STX, 10, a, AN)
    op(LDXW, 2, 10, V); op(LDXW, 3, 10, V + 4)

def emit_small_share_inline(asm, x, out, lt_d=False):
    op = asm.op
    if lt_d:
        op(MOV, 5, 7); op(MUL, 5, x)
        op(MOV, 4, 5); op(DIV, 4, 2); op(LSHI, 4, i=CHUNK)
        op(MOD, 5, 2); op(LSHI, 5, i=CHUNK)
        op(MOV, 0, 6); op(MUL, 0, x); op(ADD, 0, 5); op(DIV, 0, 2)
        op(ADD, 4, 0); op(STX, 1, 4, out)
    else:
        op(MOV, 4, x); op(DIV, 4, 2); op(MUL, 4, 8)
        op(MOD, x, 2)
        op(MOV, 5, 7); op(MUL, 5, x)
        op(MOV, 0, 5); op(DIV, 0, 2); op(LSHI, 0, i=CHUNK); op(ADD, 4, 0)
        op(MOD, 5, 2); op(LSHI, 5, i=CHUNK)
        op(MOV, 0, 6); op(MUL, 0, x); op(ADD, 0, 5); op(DIV, 0, 2)
        op(ADD, 4, 0); op(STX, 1, 4, out)

def emit_add_liquidity_compact(k):
    """Add Liquidity (opcode 5) with shared costing tail for side a and side b (-20 slots!)."""
    a, R = k.a, k.reject
    op, jmp = a.op, a.jmp
    op(LDX, 7, 1, word(5)); jmp(JEQI, 7, 0, R, 0)
    op(LDX, 8, 1, word(3)); op(LDX, 9, 1, word(4)); op(MOV, 0, 8)
    op(OR, 0, 9); jmp(JEQI, 0, 0, R, 0)
    zeros = []
    for name, dep, first in (("sa", 1, True), ("sb", 2, False)):
        zero, done = a.fresh("al.zero"), a.fresh("al.done")
        if not first:
            op(MOV, 8, 9)
        jmp(JEQI, 8, 0, zero, 0)
        op(LDX, 6, 1, word(dep))
        a.call("any"); jmp(JEQI, 3, 0, R, 0)
        op(LDX, 2, 1, word(6)); jmp(JGT, 2, 0, R)
        k.st(name, 0)
        a.label(done)
        zeros.append((zero, done, name))
    # Choose attaining side: r2 = delta, r3 = res, r4 = dep, r9 = ores, r5 = flag (0=a, 1=b)
    side_b, common, exact, is_b = (a.fresh(n) for n in ("al.b", "al.com", "al.ex", "al.isb"))
    k.ld(2, "sa"); k.ld(3, "sb")
    jmp(JGT, 2, 3, side_b)
    op(LDX, 3, 1, word(3)); jmp(JEQI, 3, 0, side_b, 0)
    # Side A: r2 = sa, r3 = res_a, r4 = dep_a, r9 = res_b, r5 = 0
    op(LDX, 4, 1, word(1)); op(LDX, 9, 1, word(4)); op(MOVI, 5, i=0)
    jmp(JA, 0, 0, common)
    a.label(side_b)
    # Side B: r2 = sb, r3 = res_b, r4 = dep_b, r9 = res_a, r5 = 1
    op(MOV, 2, 3); op(LDX, 3, 1, word(4)); op(LDX, 4, 1, word(2)); op(LDX, 9, 1, word(3)); op(MOVI, 5, i=1)
    a.label(common)
    jmp(JEQI, 2, 0, R, 0)
    op(STX, 1, 2, OUT + 8)                                   # write delta directly to OUT+8!
    op(MOV, 6, 2)                                            # r6 = delta (callee-saved!)
    op(MUL, 3, 2)                                            # lo(delta*res)
    op(LDX, 7, 1, word(5))                                   # liq
    op(MOV, 0, 4); op(MUL, 0, 7)                             # lo(dep*liq)
    op(SUB, 0, 3); op(DIV, 0, 7)
    op(SUB, 4, 0)                                            # my_cost = dep - floor(rem/liq)
    k.st("my_cost", 4); k.st("side", 5)
    # other_cost = ceil(delta * ores / liq); r6=delta, r7=ores, r8=liq
    op(MOV, 8, 7); op(MOV, 7, 9)
    a.call("any")
    op(MUL, 6, 7); op(MUL, 8, 0); jmp(JEQ, 6, 8, exact); op(ADDI, 0, i=1)
    a.label(exact)
    k.ld(4, "my_cost"); k.ld(5, "side")
    jmp(JNEI, 5, 0, is_b, 0)
    op(STX, 1, 4, OUT + 16); op(STX, 1, 0, OUT + 24); jmp(JA, 0, 0, "ep.z2.r0")
    a.label(is_b)
    op(STX, 1, 0, OUT + 16); op(STX, 1, 4, OUT + 24); jmp(JA, 0, 0, "ep.z2.r0")
    for zero, done, name in zeros:
        a.label(zero)
        op(MOVI, 2, i=-1); k.st(name, 2); jmp(JA, 0, 0, done)

def emit_muldiv_fn_compact(asm):
    op, jmp = asm.op, asm.jmp
    LIMIT = (1 << 31) - 1

    # Shared helper for Remove Liquidity small-d single share:
    # Input: r2=d, r3=x, r4=a (<=d<2^42). Output: r0 = floor(a*x/d).
    asm.label("sm.share")
    jmp(JEQI, 4, 0, "sm.z", 0)
    op(MOVI, 5, i=-1); op(DIV, 5, 4); jmp(JGT, 3, 5, "sm.s2")
    op(MOV, 0, 4); op(MUL, 0, 3); op(DIV, 0, 2); op(EXIT)
    asm.label("sm.z"); op(MOVI, 0, i=0); op(EXIT)
    asm.label("sm.s2")
    op(MOV, 7, 4); op(RSHI, 7, i=CHUNK); op(MOV, 6, 4); op(ANDI, 6, i=(1 << CHUNK) - 1)
    op(MOV, 0, 3); op(DIV, 0, 2); op(MUL, 0, 4)
    op(MOD, 3, 2)
    op(MOV, 5, 7); op(MUL, 5, 3)
    op(MOV, 8, 5); op(DIV, 8, 2); op(LSHI, 8, i=CHUNK); op(ADD, 0, 8)
    op(MOD, 5, 2); op(LSHI, 5, i=CHUNK)
    op(MOV, 8, 6); op(MUL, 8, 3); op(ADD, 8, 5); op(DIV, 8, 2)
    op(ADD, 0, 8); op(EXIT)

    # cs: Remove Liquidity entry (calls sm.share for d < 2^42, saving 36 slots!)
    asm.label("cs")
    op(MOV, 0, 2); op(RSHI, 0, i=SMALL_BITS); jmp(JNEI, 0, 0, "cs.wide", 0)
    op(STX, 10, 5, MINA); op(MOV, 6, 2); op(MOV, 7, 8)       # callee-saved: r6=d, r7=a, r9=x2
    op(MOV, 4, 8); asm.call("sm.share")                      # r0 = out1
    op(LDX, 5, 10, MINA); jmp(JLT, 0, 5, "cs.fail")
    op(STX, 1, 0, OUT + 8)
    jmp(JEQI, 9, 0, "cs.z2", 0)
    op(MOV, 2, 6); op(MOV, 3, 9); op(MOV, 4, 7); asm.call("sm.share")
    op(STX, 1, 0, OUT + 16)
    op(MOVI, 0, i=0); op(EXIT)

    asm.label("cs.small")
    jmp(JEQI, 8, 0, "cs.z0", 0); op(MOVI, 4, i=-1); op(DIV, 4, 8)
    jmp(JGT, 3, 4, "cs.w1")
    op(MUL, 3, 8); op(DIV, 3, 2); jmp(JLT, 3, 5, "cs.fail"); op(STX, 1, 3, OUT + 8)
    jmp(JGT, 9, 4, "cs.w2")
    op(MUL, 9, 8); op(DIV, 9, 2); op(STX, 1, 9, OUT + 16)
    op(MOVI, 0, i=0); op(EXIT)
    asm.label("cs.w2")
    op(MOV, 6, 8); op(MOV, 7, 9); op(MOV, 8, 2); asm.call("ratio.wide"); op(STX, 1, 0, OUT + 16)
    op(MOVI, 0, i=0); op(EXIT)
    asm.label("cs.w1")
    op(STX, 10, 5, MINA)
    jmp(JGT, 9, 4, "cs.long")
    op(MOV, 6, 8); op(MOV, 7, 3); op(MOV, 8, 2); asm.call("ratio.wide")
    op(LDX, 5, 10, MINA); jmp(JLT, 0, 5, "cs.fail"); op(STX, 1, 0, OUT + 8)
    op(MUL, 9, 6); op(DIV, 9, 8); op(STX, 1, 9, OUT + 16)
    op(MOVI, 0, i=0); op(EXIT)

    asm.label("cs.wide")
    for r in (8, 3, 9):
        jmp(JLTI, r, 0, "cs.small", LIMIT)
    op(STX, 10, 5, MINA)
    asm.label("cs.long")
    op(STX, 10, 3, X); op(STX, 10, 9, Y)
    op(ST, 10, 0, MODE, 1)
    _scale_fast(asm, 8, 2)
    # FALL STRAIGHT INTO sq.body! (-1 CU on every cs.long!)

    d0, end, f1, f2 = (asm.fresh(n) for n in ("sq.d0", "sq.end", "sq.f1", "sq.f2"))
    asm.label("sq.body")
    op(LDXW, 5, 10, X); op(LDXW, 4, 10, X + 4)
    op(LDXW, 0, 10, AN); op(LDXW, 9, 10, AN + 4)
    op(MOV, 6, 0); op(MUL, 6, 5)
    op(MOV, 7, 6); op(RSHI, 7, i=32); op(0xbc, 6, 6)
    op(MUL, 5, 9); op(ADD, 5, 7)
    jmp(JEQI, 4, 0, "sq.x32", 0)
    op(MUL, 0, 4); op(MUL, 9, 4)
    op(MOV, 7, 5); op(RSHI, 7, i=32); op(ADD, 9, 7)
    op(0xbc, 5, 5); op(ADD, 0, 5)
    op(0xbc, 4, 0)
    op(RSHI, 0, i=32); op(ADD, 9, 0)
    op(MOV, 7, 9); op(DIV, 7, 3); op(MOD, 9, 3); op(LSHI, 9, i=32); op(OR, 9, 4)
    op(MOV, 5, 7); op(MUL, 5, 2); jmp(JGT, 5, 9, f1); op(SUB, 9, 5)
    asm.label(d0)
    op(MOV, 0, 9); op(DIV, 0, 3); op(MOD, 9, 3); op(LSHI, 9, i=32); op(OR, 9, 6)
    op(MOV, 4, 0); op(MUL, 4, 2); jmp(JGT, 4, 9, f2)
    asm.label(end)
    op(LSHI, 7, i=32); op(ADD, 0, 7)
    op(LDX, 4, 10, MODE)
    jmp(JEQI, 4, 0, "sq.exit", 0)
    jmp(JEQI, 4, 0, "sq.cs2", 2)
    op(STX, 1, 0, OUT + 8)
    op(LDX, 4, 10, MINA); jmp(JLT, 0, 4, "cs.fail")
    op(LDX, 4, 10, Y); jmp(JEQI, 4, 0, "cs.z2", 0)
    op(STX, 10, 4, X); op(ST, 10, 0, MODE, 2)
    jmp(JA, 0, 0, "sq.body")
    asm.label("sq.cs2")
    op(STX, 1, 0, OUT + 16)
    op(MOVI, 0, i=0)
    asm.label("sq.exit")
    op(EXIT)

    asm.label("sq.x32")
    op(MOV, 9, 5); op(MOVI, 7, i=0); jmp(JA, 0, 0, d0)
    asm.label(f1)
    op(SUB, 9, 5); op(LDX, 5, 10, V)
    op(ADDI, 7, i=-1); op(ADD, 9, 5); jmp(JGT, 5, 9, d0)
    op(ADDI, 7, i=-1); op(ADD, 9, 5); jmp(JA, 0, 0, d0)
    asm.label(f2)
    op(SUB, 9, 4); op(LDX, 5, 10, V)
    op(ADDI, 0, i=-1); op(ADD, 9, 5); jmp(JGT, 5, 9, end)
    op(ADDI, 0, i=-1); jmp(JA, 0, 0, end)

    asm.label("ratio")
    op(MOV, 0, 6); op(OR, 0, 7); op(RSHI, 0, i=32); jmp(JNEI, 0, 0, "ratio.wide", 0)
    op(MOV, 0, 6); op(MUL, 0, 7); op(DIV, 0, 8); op(MOVI, 3, i=1); op(EXIT)
    asm.label("ratio.wide")
    op(STX, 10, 7, X)
    op(ST, 10, 0, MODE, 0)
    _scale_fast(asm, 6, 8)
    jmp(JA, 0, 0, "sq.body")

    asm.label("any")
    jmp(JLTI, 7, 0, "any.small", LIMIT); jmp(JLTI, 6, 0, "any.flip", LIMIT)
    asm.label("any.wide")
    jmp(JGT, 6, 8, "any.swap")
    jmp(JA, 0, 0, "ratio.wide")
    asm.label("any.swap")
    jmp(JGT, 7, 8, "any.big")
    op(MOV, 0, 6); op(MOV, 6, 7); op(MOV, 7, 0); jmp(JA, 0, 0, "ratio.wide")
    asm.label("any.flip")
    op(MOV, 0, 6); op(MOV, 6, 7); op(MOV, 7, 0)
    asm.label("any.small")
    jmp(JEQI, 7, 0, "any.zero", 0)
    op(MOVI, 5, i=-1); op(DIV, 5, 7)
    jmp(JGT, 6, 5, "any.narrow")
    op(MOV, 0, 6); op(MUL, 0, 7); op(DIV, 0, 8); op(MOVI, 3, i=1); op(EXIT)
    asm.label("any.narrow")
    op(MOV, 0, 8); op(RSHI, 0, i=32); jmp(JNEI, 0, 0, "any.wide", 0)
    op(MOV, 0, 6); op(DIV, 0, 8); jmp(JGT, 0, 5, "any.fail")
    op(MOD, 6, 8); op(MUL, 6, 7); op(DIV, 6, 8)
    op(MUL, 0, 7); op(ADD, 0, 6); jmp(JGT, 6, 0, "any.fail")
    op(MOVI, 3, i=1); op(EXIT)
    asm.label("any.big")
    jmp(JGE, 6, 7, "any.big.go")
    op(MOV, 0, 6); op(MOV, 6, 7); op(MOV, 7, 0)
    asm.label("any.big.go")
    op(MOV, 0, 6); op(DIV, 0, 8)
    op(MOVI, 4, i=-1); op(DIV, 4, 7)
    jmp(JGT, 0, 4, "any.fail")
    op(MUL, 0, 7)                                            # p = q1 * x
    op(MOD, 6, 8)                                            # r1 = a % d < d
    op(MOV, 5, 8); op(RSHI, 5, i=32); jmp(JNEI, 5, 0, "any.big.w", 0)
    # d < 2^32: r1 < 2^32, r2 = x % d < 2^32 -> r1*r2 < 2^64!
    op(MOV, 4, 7); op(DIV, 4, 8); op(MUL, 4, 6)              # r1 * (x / d) < x <= MAX
    op(MOD, 7, 8); op(MUL, 6, 7); op(DIV, 6, 8)              # (r1 * r2) / d
    op(ADD, 4, 6)                                            # t = floor(r1*x/d) < x <= MAX
    op(ADD, 0, 4); jmp(JLT, 0, 4, "any.fail")
    op(MOVI, 3, i=1); op(EXIT)
    asm.label("any.big.w")
    op(STX, 10, 0, MINA)
    asm.call("ratio.wide")
    op(LDX, 4, 10, MINA)
    op(ADD, 0, 4)
    jmp(JLT, 0, 4, "any.fail")
    op(MOVI, 3, i=1); op(EXIT)
    asm.label("any.zero"); op(MOVI, 0, i=0); op(MOVI, 3, i=1); op(EXIT)
    asm.label("any.fail"); op(MOVI, 3, i=0); op(EXIT)

    asm.label("pump.cost")
    op(MOV, 0, 6); op(MULI, 0, i=195); op(ADDI, 0, i=9_999); op(DIVI, 0, i=10_000)
    op(MOV, 3, 6); op(MULI, 3, i=30); op(ADDI, 3, i=9_999); op(DIVI, 3, i=10_000)
    op(ADD, 0, 3); op(ADD, 0, 6); op(EXIT)

    asm.label("proto.rate")
    op(MOV, 0, 3)
    jmp(JLTI, 0, 0, "pr.sm", 5_000_000); jmp(JLTI, 0, 0, "pr.md", 10_000_001)
    op(ADDI, 0, i=-10_000_000); op(DIVI, 0, i=10); op(ADDI, 0, i=2_500_000); op(EXIT)
    asm.label("pr.sm"); op(RSHI, 0, i=1); op(EXIT)
    asm.label("pr.md"); op(MOVI, 0, i=2_500_000); op(EXIT)

def emit_pump_compact(k):
    a, R = k.a, k.reject
    op, jmp = a.op, a.jmp
    lo, dec, have, capped, bought, under = (a.fresh(n) for n in (
        "p.budget", "p.dec", "p.have", "p.cap", "p.bought", "p.used"))
    product = VT * VS
    op(LDX, 2, 1, word(1)); op(LDX, 3, 1, word(2))
    _load(a, 4, HARD_CAP); jmp(JGT, 3, 4, R)
    jmp(JGE, 3, 2, lo); op(MOV, 2, 3)
    a.label(lo)
    jmp(JLTI, 2, 0, R, 10_000_000)
    op(MOV, 7, 2); op(MOV, 0, 2); op(DIVI, 0, i=20); op(SUB, 7, 0)
    op(MOV, 6, 7); op(MULI, 6, i=10_000); op(DIVI, 6, i=10_225)
    a.call("pump.cost")
    jmp(JGT, 0, 7, dec)
    a.label(have)
    _load(a, 3, VS); op(ADD, 3, 6)
    _load(a, 5, product >> 22); op(MOV, 4, 5)
    op(DIV, 5, 3); op(MOD, 4, 3); op(LSHI, 5, i=22); op(LSHI, 4, i=22)
    op(DIV, 4, 3); op(ADD, 5, 4)
    _load(a, 4, VT - 1); op(SUB, 4, 5)
    _load(a, 5, BOUGHT_CAP); jmp(JGT, 4, 5, capped)
    a.label(bought)
    op(MOV, 8, 0); op(DIVI, 8, i=19); op(ADD, 8, 0)
    jmp(JGE, 2, 8, under); op(MOV, 8, 2)
    a.label(under)
    op(MOV, 3, 8); op(DIVI, 3, i=20)
    op(LDX, 5, 1, word(1)); op(SUB, 5, 8)
    op(ST, 1, 0, OUT, 1)
    for j, r in enumerate((4, 8, 3, 0, 5)):
        op(STX, 1, r, OUT + 8 + 8 * j)
    op(MOVI, 0, i=0); op(EXIT)
    a.label(dec)
    op(ADDI, 6, i=-1); a.call("pump.cost"); jmp(JGT, 0, 7, dec)
    op(MOV, 5, 7); op(SUB, 5, 0); jmp(JGTI, 5, 0, R, 2)
    jmp(JA, 0, 0, have)
    a.label(capped)
    op(MOV, 4, 5)
    _load(a, 0, _pump_cost(VS * BOUGHT_CAP // (VT - BOUGHT_CAP) + 1))
    jmp(JGT, 0, 7, R)
    op(MOV, 5, 7); op(SUB, 5, 0); jmp(JGTI, 5, 0, R, 2)
    jmp(JA, 0, 0, bought)

def emit_swap_opt(k):
    a, R = k.a, k.reject
    op, jmp = a.op, a.jmp
    out1, paid, out2, fee, out3, done = (a.fresh(n) for n in ("sw.o1", "sw.paid", "sw.o2", "sw.fee",
                                                              "sw.o3", "sw.done"))
    op(LDX, 2, 1, word(6)); jmp(JLTI, 2, 0, R, 500_000); jmp(JGTI, 2, 0, R, 890_000_000)
    op(LDX, 2, 1, word(7)); jmp(JGTI, 2, 0, R, 10_000)
    op(LDX, 2, 1, word(1)); op(LDX, 8, 1, word(3)); op(ADD, 8, 2); jmp(JGT, 2, 8, R)
    jmp(JEQI, 8, 0, R, 0)
    op(LDX, 2, 1, word(2)); op(LDX, 7, 1, word(4)); op(ADD, 7, 2); jmp(JGT, 2, 7, R)
    jmp(JEQI, 7, 0, R, 0)
    op(LDX, 6, 1, word(5))
    op(LDX, 0, 1, word(0)); jmp(JNEI, 0, 0, out1, 3)
    op(LDX, 5, 1, word(6)); _ceil_bn(a, 9, 6, 5)
    jmp(JGE, 9, 6, R); op(SUB, 6, 9); jmp(JA, 0, 0, paid)
    a.label(out1)
    jmp(JEQI, 6, 0, R, 0)
    a.label(paid)
    op(MOV, 2, 8); op(ADD, 8, 6); jmp(JGT, 2, 8, R)
    a.call("any")
    op(MOV, 7, 0)
    jmp(JEQI, 7, 0, R, 0); op(LDX, 3, 1, word(2)); jmp(JGE, 7, 3, R)
    op(LDX, 0, 1, word(0)); jmp(JNEI, 0, 0, out2, 3)
    op(LDX, 8, 1, word(5)); op(MOV, 9, 8); op(SUB, 9, 6)
    jmp(JA, 0, 0, fee)
    a.label(out2)
    op(MOV, 8, 7); op(LDX, 5, 1, word(6)); _ceil_bn(a, 9, 7, 5)
    a.label(fee)
    op(LDX, 3, 1, word(6)); a.call("proto.rate"); op(MOV, 3, 0)
    _ceil_bn(a, 5, 8, 3)
    jmp(JGE, 9, 8, R); jmp(JGT, 5, 9, R)
    op(MOV, 8, 9); op(SUB, 8, 5)
    op(LDX, 0, 1, word(7))
    op(MOV, 3, 8); op(DIVI, 3, i=10_000); op(MUL, 3, 0)
    op(MOV, 2, 8); op(MODI, 2, i=10_000); op(MUL, 2, 0); op(DIVI, 2, i=10_000); op(ADD, 3, 2)
    op(SUB, 8, 3)
    op(LDX, 4, 1, word(2)); op(SUB, 4, 7)
    op(LDX, 0, 1, word(0)); jmp(JNEI, 0, 0, out3, 3)
    op(ADD, 6, 3); jmp(JA, 0, 0, done)
    a.label(out3)
    op(ADD, 4, 3); op(SUB, 7, 9)
    a.label(done)
    op(LDX, 2, 1, word(1)); op(MOV, 0, 2); op(ADD, 2, 6); jmp(JGT, 0, 2, R)
    op(ST, 1, 0, OUT, 1)
    for j, r in enumerate((7, 2, 4, 8, 5)):
        op(STX, 1, r, OUT + 8 + 8 * j)
    op(MOVI, 0, i=0); op(EXIT)

def emit_schedule_compact(k):
    a, R = k.a, k.reject
    op, jmp = a.op, a.jmp
    op(LDX, 2, 1, word(1)); jmp(JGTI, 2, 0, R, 2)
    op(LDX, 3, 1, word(2)); jmp(JLTI, 3, 0, R, 500_000); jmp(JGTI, 3, 0, R, 890_000_000)
    op(LDX, 4, 1, word(3)); jmp(JGTI, 4, 0, R, 65_535)
    op(LDX, 6, 1, word(8)); jmp(JGTI, 6, 0, R, 16_777_215)
    op(LDX, 9, 1, word(9)); jmp(JGTI, 9, 0, R, 16_777_215)
    have, one, keep, exp_l = (a.fresh(n) for n in ("s.base", "s.one", "s.k", "s.exp"))
    jmp(JEQI, 2, 0, have, 0)
    op(LDX, 5, 1, word(5))
    jmp(JEQI, 2, 0, one, 1)
    jmp(JGTI, 5, 0, R, 10_000)
    per_l = a.fresh("s.per")
    a.label(per_l)
    op(LDX, 0, 1, word(4)); jmp(JEQI, 0, 0, have, 0)
    op(LDX, 7, 1, word(6)); op(LDX, 8, 1, word(7)); jmp(JGT, 7, 8, keep)
    op(SUB, 8, 7); op(DIV, 8, 0)
    jmp(JGE, 8, 4, keep); op(MOV, 4, 8)
    a.label(keep)
    jmp(JEQI, 2, 0, exp_l, 2)
    op(MUL, 4, 5); op(SUB, 3, 4); jmp(JA, 0, 0, have)

    a.label(one)
    jmp(JEQI, 4, 0, have, 0)
    jmp(JGT, 5, 3, R)
    op(MOV, 0, 4); op(MUL, 0, 5); jmp(JGT, 0, 3, R)
    jmp(JA, 0, 0, per_l)

    a.label(exp_l)
    strip, loop, next_bit, last, zero = (a.fresh(n) for n in (
        "s.strip", "s.loop", "s.next", "s.last", "s.zero"))
    jmp(JEQI, 4, 0, have, 0)
    jmp(JEQI, 5, 0, have, 0)
    op(MOVI, 7, i=10_000); op(SUB, 7, 5)
    _load(a, 8, 10**14); op(MUL, 7, 8)
    a.label(strip)
    op(MOV, 0, 4); op(ANDI, 0, i=1); jmp(JNEI, 0, 0, loop, 0)
    jmp(JEQI, 7, 0, zero, 0)
    _square_scale(a, 7); op(RSHI, 4, i=1); jmp(JA, 0, 0, strip)
    a.label(loop)
    op(MOV, 8, 7)
    a.label(next_bit)
    op(RSHI, 4, i=1); jmp(JEQI, 4, 0, last, 0)
    jmp(JEQI, 7, 0, zero, 0)
    _square_scale(a, 7)
    op(MOV, 0, 4); op(ANDI, 0, i=1); jmp(JEQI, 0, 0, next_bit, 0)
    op(STX, 10, 4, -16)
    op(MOV, 2, 3); _mul_scale(a, 8, 7); op(MOV, 3, 2)
    op(LDX, 4, 10, -16); jmp(JNEI, 8, 0, next_bit, 0)
    a.label(last)
    op(MOV, 4, 8); op(MODI, 4, i=BILLION); op(DIVI, 8, i=BILLION)
    op(MUL, 4, 3); op(DIVI, 4, i=BILLION); op(MUL, 3, 8); op(ADD, 3, 4); op(DIVI, 3, i=BILLION)
    jmp(JA, 0, 0, have)
    a.label(zero)
    op(MOVI, 3, i=0)

    a.label(have)
    op(STX, 1, 3, OUT + 8)
    op(MUL, 6, 6); _load(a, 4, 100_000_000_000)
    op(MOV, 2, 6); op(DIV, 2, 4); op(MOD, 6, 4)
    op(MUL, 2, 9); op(MUL, 6, 9)
    _load(a, 0, 99_999_999_999); op(ADD, 6, 0); op(DIV, 6, 4); op(ADD, 2, 6)
    op(STX, 1, 2, OUT + 16)
    op(ADD, 3, 2)
    capped = a.fresh("s.cap")
    jmp(JLTI, 3, 0, capped, MAX_RATE + 1); op(MOVI, 3, i=MAX_RATE)
    a.label(capped)
    op(STX, 1, 3, OUT + 24)
    a.call("proto.rate")
    op(STX, 1, 0, OUT + 32)
    jmp(JA, 0, 0, "ep.z1.r0")

def emit_six_ops_opt(asm, reject):
    op, jmp = asm.op, asm.jmp
    def ld(d, o): op(LDX, d, 1, o)
    def finish_r0_clean(regs):
        op(ST, 1, 0, OUT, 1)
        for slot, reg in enumerate(regs + (None,) * (5 - len(regs))):
            if reg is None: op(ST, 1, 0, OUT + 8 + 8 * slot, 0)
            else: op(STX, 1, reg, OUT + 8 + 8 * slot)
        op(EXIT)
    JLEI = 0xb5

    # Opcode 10: Vault Coverage (inline epilogue: 49 CU!)
    asm.label("op10")
    for result, start in [(4, IX + 16), (5, IX + 48)]:
        ld(result, start)
        for slot in (1, 2, 3):
            ld(2, start + 8 * slot); jmp(JLT, result, 2, reject); op(SUB, result, 2)
    finish_r0_clean((4, 5))

    # Opcode 14: Block Fit (margin -3 CU -> share ep.z1!)
    asm.label("op14")
    _load(asm, 2, 4294967295)
    for reg, slot, upper in ((4, 0, 50000000), (5, 1, 50000000), (6, 2, 20000000),
                             (7, 3, 4294967295), (8, 4, 4294967295)):
        ld(reg, IX + 16 + 8 * slot)
        if upper == 4294967295: jmp(JGT, reg, 2, reject)
        else: jmp(JGTI, reg, 0, reject, upper)
    for reg, delta in ((4, 7), (5, 8), (6, 7)):
        op(ADD, reg, delta)
    op(MOVI, 9, i=0)
    bf_done = asm.fresh("bf.done")
    for reg, limit in ((4, 50000000), (5, 50000000), (6, 20000000)):
        jmp(JGTI, reg, 0, bf_done, limit)
    op(MOVI, 9, i=1)
    asm.label(bf_done)
    for reg, off in ((9, 104), (4, 112), (5, 120), (6, 128)): op(STX, 1, reg, off)
    jmp(JA, 0, 0, "ep.z1")

    # Opcode 9: Vesting (margin -3 CU -> share ep.z4!)
    asm.label("op9")
    ld(3, IX + 16); ld(4, IX + 56)
    op(MOVI, 9, i=0)
    v_write, v_term = asm.fresh("v.write"), asm.fresh("v.term")
    jmp(JLT, 4, 3, v_write)
    ld(5, IX + 24); ld(6, IX + 48)
    jmp(JEQI, 5, 0, v_term, 0)
    op(SUB, 4, 3); op(DIV, 4, 5)
    jmp(JLE, 6, 4, v_term)
    op(MOV, 6, 4)
    asm.label(v_term)
    ld(7, IX + 40); ld(9, IX + 32)
    jmp(JEQI, 7, 0, v_write, 0)
    op(MOVI, 8, i=-1); op(SUB, 8, 9); op(DIV, 8, 7)
    jmp(JGT, 6, 8, reject)
    op(MUL, 6, 7); op(ADD, 9, 6)
    asm.label(v_write)
    op(STX, 1, 9, OUT + 8)
    jmp(JA, 0, 0, "ep.z4")

    # Opcode 11: Rent Transition (margin -1 CU -> keep inline!)
    asm.label("op11")
    ld(3, IX + 24); ld(4, IX + 40); ld(5, IX + 48); ld(6, IX + 56)
    jmp(JGTI, 3, 0, reject, 10485760); jmp(JGTI, 4, 0, reject, 10485760)
    _load(asm, 2, 4294967295); jmp(JGT, 5, 2, reject)
    jmp(JEQI, 6, 0, reject, 0); jmp(JGTI, 6, 0, reject, 2)
    op(MOV, 7, 3); op(MOV, 8, 4)
    op(MUL, 5, 6)
    for reg in (7, 8):
        op(ADDI, reg, i=128); op(MUL, reg, 5)
    ld(5, IX + 32); op(MOVI, 9, i=1)
    r_write = asm.fresh("r.write")
    jmp(JEQI, 5, 0, r_write, 0); jmp(JGE, 5, 8, r_write)
    op(MOVI, 9, i=0)
    jmp(0x5d, 3, 4, r_write)
    ld(6, IX + 16)
    jmp(JGT, 5, 6, r_write)
    jmp(JGE, 6, 7, r_write)
    op(MOVI, 9, i=1)
    asm.label(r_write)
    finish_r0_clean((7, 8, 9))

    # Opcode 12: Compute Budget (margin -4 CU -> share ep.z1!)
    asm.label("op12")
    for reg, slot in ((3, 0), (4, 1), (5, 2), (6, 3), (7, 4), (8, 5)):
        ld(reg, IX + 16 + 8 * slot)
    jmp(JGTI, 3, 0, reject, 1)
    _load(asm, 2, 4294967295)
    jmp(JGT, 4, 2, reject); jmp(JGT, 5, 2, reject)
    jmp(JLTI, 6, 0, reject, 32768); jmp(JGTI, 6, 0, reject, 262144)
    op(ANDI, 6, i=1023); jmp(JNEI, 6, 0, reject, 0)
    jmp(JEQI, 8, 0, reject, 0); jmp(JGTI, 8, 0, reject, 65535)
    cb_u, cb_sat, cb_fee, cb_d, cb_w = (asm.fresh(n) for n in ("cb.u", "cb.sat", "cb.fee", "cb.d", "cb.w"))
    jmp(JLEI, 4, 0, cb_u, 1400000); op(MOVI, 4, i=1400000)
    asm.label(cb_u)
    jmp(JNEI, 3, 0, cb_fee, 0)
    jmp(JEQI, 5, 0, reject, 0)
    _load(asm, 2, 13176245766935)
    jmp(JGT, 7, 2, cb_sat)
    op(MUL, 7, 4); op(ADDI, 7, i=999999); op(DIVI, 7, i=1000000)
    jmp(JA, 0, 0, cb_fee)
    asm.label(cb_sat)
    op(MOVI, 7, i=-1)
    asm.label(cb_fee)
    jmp(JLEI, 5, 0, cb_d, 67108864); op(MOVI, 5, i=67108864)
    asm.label(cb_d)
    op(MULI, 8, i=5000); op(MOV, 9, 7); op(ADD, 9, 8)
    jmp(JGE, 9, 7, cb_w)
    op(MOVI, 9, i=-1)
    asm.label(cb_w)
    for reg, off in ((4, 104), (5, 112), (7, 120), (9, 128)): op(STX, 1, reg, off)
    jmp(JA, 0, 0, "ep.z1")

    # Opcode 13: Priority Cost (margin -5 CU -> share ep.z3!)
    asm.label("op13")
    for reg, slot in ((3, 0), (4, 1), (5, 2), (6, 3)):
        ld(reg, IX + 16 + 8 * slot)
    jmp(JEQI, 3, 0, reject, 0); jmp(JGTI, 3, 0, reject, 12)
    for reg in (4, 5, 6): jmp(JGTI, reg, 0, reject, 16320)
    ld(7, IX + 16 + 8 * 4); jmp(JGTI, 7, 0, reject, 64)
    ld(8, IX + 16 + 8 * 5)
    ld(9, IX + 16 + 8 * 6); jmp(JGTI, 9, 0, reject, 1400000)
    ld(2, IX + 16 + 8 * 7); jmp(JGTI, 2, 0, reject, 67108864)
    op(MULI, 7, i=300); op(ADD, 9, 7)
    p_cap, p_pg0, p_pgd, p_rew = (asm.fresh(n) for n in ("p.cap", "p.pg0", "p.pgd", "p.rew"))
    jmp(JLEI, 8, 0, p_cap, 65535); op(MOVI, 8, i=65535)
    asm.label(p_cap)
    op(RSHI, 8, i=2); op(ADD, 9, 8)
    jmp(JEQI, 2, 0, p_pg0, 0)
    op(ADDI, 2, i=32767); op(RSHI, 2, i=15); op(LSHI, 2, i=3); op(ADD, 9, 2)
    jmp(JA, 0, 0, p_pgd)
    asm.label(p_pg0)
    op(ADDI, 9, i=8)
    asm.label(p_pgd)
    op(MOV, 7, 3); op(ADD, 7, 4); op(ADD, 7, 5); op(ADD, 7, 6); op(MULI, 7, i=2500)
    for reg, factor in ((3, 720), (4, 2400), (5, 6690), (6, 4800)):
        op(MULI, reg, i=factor); op(ADD, 9, reg)
    ld(4, IX + 16 + 8 * 8); op(ADD, 4, 7)
    _load(asm, 2, 1099511627775)
    jmp(JLE, 4, 2, p_rew)
    op(MOV, 4, 2)
    asm.label(p_rew)
    op(STX, 1, 9, OUT + 8)
    op(ADDI, 9, i=1); op(MULI, 4, i=1000000); op(DIV, 4, 9)
    op(STX, 1, 4, OUT + 16)
    # Fall straight into shared zero-store epilogue ladder!
    asm.label("ep.z3")
    op(ST, 1, 0, OUT + 24, 0)
    asm.label("ep.z2")
    op(ST, 1, 0, OUT + 32, 0)
    asm.label("ep.z1")
    op(ST, 1, 0, OUT + 40, 0)
    op(ST, 1, 0, OUT, 1)
    op(EXIT)
    asm.label("ep.z4")
    op(ST, 1, 0, OUT + 16, 0)
    jmp(JA, 0, 0, "ep.z3")
    asm.label("ep.z2.r0")
    op(ST, 1, 0, OUT + 32, 0)
    asm.label("ep.z1.r0")
    op(ST, 1, 0, OUT + 40, 0)
    op(ST, 1, 0, OUT, 1)
    op(MOVI, 0, i=0); op(EXIT)

def emit_wallet_opt(asm, reject):
    op, jmp = asm.op, asm.jmp
    soft, left, fits = asm.fresh("w.soft"), asm.fresh("w.left"), asm.fresh("w.fits")
    op(LDX, 3, 1, IX + 16); jmp(JLTI, 3, 0, reject, 10000000)
    op(LDX, 4, 1, IX + 32); jmp(JEQI, 4, 0, reject, 0); jmp(JGTI, 4, 0, reject, 10000)
    op(LDX, 5, 1, IX + 24); jmp(JGE, 3, 5, soft); op(MOV, 3, 5)
    asm.label(soft)
    op(MOV, 2, 3); op(DIVI, 2, i=10000); op(MUL, 2, 4)
    op(MODI, 3, i=10000); op(MUL, 3, 4); op(DIVI, 3, i=10000); op(ADD, 2, 3)
    op(LDX, 5, 1, IX + 40); op(MOVI, 7, i=0); jmp(JGE, 5, 2, left)
    op(MOV, 7, 2); op(SUB, 7, 5)
    asm.label(left)
    op(LDX, 5, 1, IX + 48); op(MOVI, 8, i=0); jmp(JGT, 5, 7, fits); op(MOVI, 8, i=1)
    asm.label(fits)
    op(ST, 1, 0, OUT, 1); op(STX, 1, 2, OUT + 8); op(STX, 1, 7, OUT + 16); op(STX, 1, 8, OUT + 24)
    op(ST, 1, 0, OUT + 32, 0); op(ST, 1, 0, OUT + 40, 0)
    op(EXIT)

def emit_claim_opt(k):
    """Claim (opcode 2) falls straight into cs.claim (-1 CU vs JA)!"""
    a, R = k.a, k.reject
    op, jmp = a.op, a.jmp
    op(LDX, 2, 1, word(2)); jmp(JEQI, 2, 0, R, 0)
    op(LDX, 8, 1, word(1)); jmp(JGT, 8, 2, R)
    op(LDX, 0, 1, word(3)); jmp(JGT, 0, 2, R)
    op(MOV, 9, 2); op(SUB, 9, 0); op(LDX, 3, 1, word(4))
    op(ST, 1, 0, OUT, 1)
    for off in (24, 32, 40): op(ST, 1, 0, OUT + off, 0)
    op(MOV, 0, 2); op(RSHI, 0, i=SMALL_BITS); jmp(JNEI, 0, 0, "cs.wide", 0)
    op(MOV, 7, 8); op(RSHI, 7, i=CHUNK); op(MOV, 6, 8); op(ANDI, 6, i=(1 << CHUNK) - 1)
    emit_small_share_inline(a, 3, OUT + 8, lt_d=False)
    jmp(JEQI, 9, 0, "cs.z2", 0)
    jmp(JEQ, 9, 2, "cs.eq2")
    emit_small_share_inline(a, 9, OUT + 16, lt_d=True)
    op(MOVI, 0, i=0); op(EXIT)
    a.label("cs.eq2")
    op(STX, 1, 8, OUT + 16)
    op(MOVI, 0, i=0); op(EXIT)
    a.label("cs.z0")
    op(ST, 1, 0, OUT + 8, 0)
    a.label("cs.z2")
    op(ST, 1, 0, OUT + 16, 0)
    op(MOVI, 0, i=0); op(EXIT)
    a.label("cs.fail")
    op(MOVI, 0, i=1); op(EXIT)

def emit_remove_liquidity_opt(k):
    a, R = k.a, k.reject
    op, jmp = a.op, a.jmp
    op(LDX, 8, 1, word(1)); jmp(JEQI, 8, 0, R, 0)
    op(LDX, 2, 1, word(4)); jmp(JGT, 8, 2, R)
    op(LDX, 3, 1, word(2)); op(LDX, 5, 1, word(5)); jmp(JGT, 5, 3, R)
    op(LDX, 9, 1, word(3)); op(LDX, 4, 1, word(6)); jmp(JGT, 4, 9, R)
    a.call("cs")
    jmp(JNEI, 0, 0, R, 0)
    op(LDX, 2, 1, OUT + 16); op(LDX, 3, 1, word(6)); jmp(JGT, 3, 2, R)
    jmp(JA, 0, 0, "ep.z3")

def compact_full_image():
    asm = CallAsm()
    op, jmp = asm.op, asm.jmp
    R = "reject"

    op(LDX, 2, 1, 0); jmp(JNEI, 2, 0, R, 1)
    op(0x71, 2, 1, 10); jmp(JNEI, 2, 0, R, 1)
    op(LDX, 2, 1, 88); jmp(JNEI, 2, 0, R, 48)
    op(LDX, 2, 1, IX); jmp(JNEI, 2, 0, R, 80)
    for j in range(0, 32, 8):
        op(LDX, 2, 1, 48 + j); op(LDX, 3, 1, IX + 88 + j); jmp(0x5d, 2, 3, R)

    op(LDX, 2, 1, IX + 8)
    jmp(JNEI, 2, 0, "dispatch", 10)
    emit_six_ops_opt(asm, R)

    asm.label("dispatch")
    jmp(JGTI, 2, 0, "d.hi", 8)
    jmp(JEQI, 2, 0, "op2", 2)
    jmp(JGTI, 2, 0, "d.58", 4)
    jmp(JEQI, 2, 0, "op1", 1)
    jmp(JGTI, 2, 0, "op3", 2)
    jmp(JA, 0, 0, R)

    asm.label("d.58")
    jmp(JEQI, 2, 0, "op6", 6)
    jmp(JEQI, 2, 0, "op5", 5)
    jmp(JEQI, 2, 0, "op7", 7)
    jmp(JA, 0, 0, "op8")

    asm.label("d.hi")
    jmp(JGTI, 2, 0, "d.1214", 11)
    jmp(JEQI, 2, 0, "op9", 9)
    jmp(JA, 0, 0, "op11")

    asm.label("d.1214")
    jmp(JEQI, 2, 0, "op14", 14)
    jmp(JEQI, 2, 0, "op12", 12)
    jmp(JEQI, 2, 0, "op13", 13)
    jmp(JA, 0, 0, R)

    k = K(asm, R)
    for label, emit in (
        ("op3", lambda: emit_swap_opt(k)),
        ("op5", lambda: emit_add_liquidity_compact(k)),
        ("op6", lambda: emit_remove_liquidity_opt(k)),
        ("op7", lambda: emit_pump_compact(k)),
        ("op8", lambda: emit_schedule_compact(k)),
        ("op2", lambda: emit_claim_opt(k)),
        ("op1", lambda: emit_wallet_opt(asm, R)),
    ):
        asm.label(label)
        emit()

    asm.label(R)
    op(MOVI, 0, i=1); op(EXIT)
    emit_muldiv_fn_compact(asm)
    return elf(asm.code())

