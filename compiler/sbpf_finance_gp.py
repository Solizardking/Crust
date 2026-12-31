"""Compact single-assembly 14-op Finance sBPF compiler (Grand Prix 4.20).

Stage 1: Unified single-assembly layout with a single account/instruction
prelude, balanced opcode dispatch tree, compact six-op bodies (opcodes 9-14)
sharing a zero-store epilogue ladder, and compact Wallet (op 1).
"""
from .sbpf_finance_wide import (
    elf, IX, OUT,
    LDX, STX, ST, ADD, ADDI, SUB, MUL, DIV, MOD, LSHI, RSHI, MOV, MOVI,
    ANDI, JA, JEQI, JNEI, JGT, JGTI, JGE, EXIT,
)
from .sbpf_finance_amm import (
    CallAsm, K, _load,
    JLT, JLTI, JLE, MULI, DIVI, MODI,
    emit_swap, emit_add_liquidity, emit_remove_liquidity,
    emit_pump, emit_schedule, emit_muldiv_fn, emit_claim_cs,
)

JLEI = 0xb5


def emit_six_ops_opt(asm, reject):
    op, jmp = asm.op, asm.jmp

    def ld(d, o):
        op(LDX, d, 1, o)

    def finish_r0_clean(regs):
        op(ST, 1, 0, OUT, 1)
        for slot, reg in enumerate(regs + (None,) * (5 - len(regs))):
            if reg is None:
                op(ST, 1, 0, OUT + 8 + 8 * slot, 0)
            else:
                op(STX, 1, reg, OUT + 8 + 8 * slot)
        op(EXIT)

    # Opcode 10: Vault Coverage (fall-through hot path)
    asm.label("op10")
    for result, start in [(4, IX + 16), (5, IX + 48)]:
        ld(result, start)
        for slot in (1, 2, 3):
            ld(2, start + 8 * slot); jmp(JLT, result, 2, reject); op(SUB, result, 2)
    finish_r0_clean((4, 5))

    # Opcode 14: Block Fit
    asm.label("op14")
    _load(asm, 2, 4294967295)
    for reg, slot, upper in ((4, 0, 50000000), (5, 1, 50000000), (6, 2, 20000000),
                             (7, 3, 4294967295), (8, 4, 4294967295)):
        ld(reg, IX + 16 + 8 * slot)
        if upper == 4294967295:
            jmp(JGT, reg, 2, reject)
        else:
            jmp(JGTI, reg, 0, reject, upper)
    for reg, delta in ((4, 7), (5, 8), (6, 7)):
        op(ADD, reg, delta)
    op(MOVI, 9, i=0)
    bf_done = asm.fresh("bf.done")
    for reg, limit in ((4, 50000000), (5, 50000000), (6, 20000000)):
        jmp(JGTI, reg, 0, bf_done, limit)
    op(MOVI, 9, i=1)
    asm.label(bf_done)
    for reg, off in ((9, 104), (4, 112), (5, 120), (6, 128)):
        op(STX, 1, reg, off)
    jmp(JA, 0, 0, "ep.z1")

    # Opcode 9: Vesting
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

    # Opcode 11: Rent Transition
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

    # Opcode 12: Compute Budget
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
    for reg, off in ((4, 104), (5, 112), (7, 120), (9, 128)):
        op(STX, 1, reg, off)
    jmp(JA, 0, 0, "ep.z1")

    # Opcode 13: Priority Cost
    asm.label("op13")
    for reg, slot in ((3, 0), (4, 1), (5, 2), (6, 3)):
        ld(reg, IX + 16 + 8 * slot)
    jmp(JEQI, 3, 0, reject, 0); jmp(JGTI, 3, 0, reject, 12)
    for reg in (4, 5, 6):
        jmp(JGTI, reg, 0, reject, 16320)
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
    # Shared zero-store epilogue ladder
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


def compact_full_image():
    """Compile all 14 finance opcodes into a single compact sBPF ELF."""
    asm = CallAsm()
    op, jmp = asm.op, asm.jmp
    R = "reject"

    # Single account + instruction-shape prelude
    op(LDX, 2, 1, 0); jmp(JNEI, 2, 0, R, 1)
    op(0x71, 2, 1, 10); jmp(JNEI, 2, 0, R, 1)
    op(LDX, 2, 1, 88); jmp(JNEI, 2, 0, R, 48)
    op(LDX, 2, 1, IX); jmp(JNEI, 2, 0, R, 80)
    for j in range(0, 32, 8):
        op(LDX, 2, 1, 48 + j); op(LDX, 3, 1, IX + 88 + j); jmp(0x5d, 2, 3, R)

    op(LDX, 2, 1, IX + 8)
    jmp(JNEI, 2, 0, "dispatch", 10)
    emit_six_ops_opt(asm, R)

    # Balanced opcode dispatch tree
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
        ("op3", lambda: emit_swap(k)),
        ("op5", lambda: emit_add_liquidity(k)),
        ("op6", lambda: emit_remove_liquidity(k)),
        ("op7", lambda: emit_pump(k)),
        ("op8", lambda: emit_schedule(k)),
        ("op2", lambda: emit_claim_cs(k)),
        ("op1", lambda: emit_wallet_opt(asm, R)),
    ):
        asm.label(label)
        emit()

    asm.label(R)
    op(MOVI, 0, i=1); op(EXIT)
    emit_muldiv_fn(asm)
    return elf(asm.code())
