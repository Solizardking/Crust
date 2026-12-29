"""The SBPF v3 instructions that pinned solana-sbpf 0.27.0 accepts, and what the ordinary ones compute.

``FORMS`` is the denominator: every opcode the reference verifier accepts in a v3 file. ``verifier_reference.py``
compares it, and ``refusal``, with that verifier. This file copies no code from the reference.
"""
from research.cv16 import syscalls as known

U32, U64 = (1 << 32) - 1, (1 << 64) - 1
OPS = {0x0: "add", 0x1: "sub", 0x2: "mul", 0x3: "div", 0x4: "or", 0x5: "and", 0x6: "lsh", 0x7: "rsh",
       0x9: "mod", 0xA: "xor", 0xB: "mov", 0xC: "arsh"}
CONDITIONS = {0x1: "eq", 0x2: "gt", 0x3: "ge", 0x4: "set", 0x5: "ne", 0x6: "sgt", 0x7: "sge",
              0xA: "lt", 0xB: "le", 0xC: "slt", 0xD: "sle"}
LOADS = {0x71: 1, 0x69: 2, 0x61: 4, 0x79: 8}
STORES = {0x72: 1, 0x6A: 2, 0x62: 4, 0x7A: 8, 0x73: 1, 0x6B: 2, 0x63: 4, 0x7B: 8}
CONSTANT, JUMP, CALL, CALL_REGISTER, EXIT = 0x18, 0x05, 0x85, 0x8D, 0x95
LITTLE, BIG = 0xD4, 0xDC                                                                    # byte order

# opcode: (name, width in bits). Bit 0x08 says that the second operand is a register.
ALU = {high << 4 | reg | kind: (name, bits) for high, name in OPS.items() for reg in (0, 8) for kind, bits in ((4, 32), (7, 64))}
ALU |= {0x84: ("neg", 32), 0x87: ("neg", 64)}
BRANCH = {high << 4 | reg | kind: (name, bits) for high, name in CONDITIONS.items() for reg in (0, 8) for kind, bits in ((6, 32), (5, 64))}
FORMS = {CONSTANT, JUMP, CALL, CALL_REGISTER, EXIT, LITTLE, BIG, *LOADS, *STORES, *ALU, *BRANCH}
FUNCTION = 1            # the source field of 0x85 when it calls a function of the same program. Otherwise it is a syscall


def signed(value, bits):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> bits - 1 else value


def compute(name, bits, left, right):
    """The new 64-bit register. ``right`` is a register, or an immediate with its sign.

    A division by zero stops a real program with an error. That is not modelled: it raises ZeroDivisionError.
    """
    mask = (1 << bits) - 1
    a, b = left & mask, right & mask
    if name in ("add", "sub", "mul"):
        value = a + b if name == "add" else a - b if name == "sub" else a * b
        return signed(value, bits) & U64            # v3 extends the sign of a 32-bit sum, difference or product
    if name in ("lsh", "rsh", "arsh"):
        count = b % bits                            # a register's count wraps around
        return (a << count if name == "lsh" else a >> count if name == "rsh" else signed(a, bits) >> count) & mask
    if name == "neg":
        return -a & mask
    return {"div": lambda: a // b, "mod": lambda: a % b, "or": lambda: a | b, "and": lambda: a & b,
            "xor": lambda: a ^ b, "mov": lambda: b}[name]()


def swap(op, bits, value):
    """The low bits of a register, in the byte order the instruction asks for."""
    return int.from_bytes((value & (1 << bits) - 1).to_bytes(bits // 8, "little"), "little" if op == LITTLE else "big")


def holds(name, bits, left, right):
    """Whether a branch is taken."""
    if name == "set":
        return left & right & (1 << bits) - 1 != 0
    if name[0] == "s":
        a, b, name = signed(left, bits), signed(right, bits), name[1:]
    else:
        a, b = left & (1 << bits) - 1, right & (1 << bits) - 1
    return {"eq": a == b, "ne": a != b, "gt": a > b, "ge": a >= b, "lt": a < b, "le": a <= b}[name]


def refusal(code: bytes, syscalls=False):
    """Why this v3 code cannot run, or None. The reference verifier refuses the same code, except for syscalls.

    ``syscalls`` lets all of those through. The interpreter never sets it, so it refuses a program with a syscall that
    is not in ``syscalls.RUN``. As in the reference, where a function call goes is checked only when the call runs.
    """
    if not code or len(code) % 8:
        return "length"
    count, n = len(code) // 8, 0
    while n < count:
        op, dst, src = code[8 * n], code[8 * n + 1] & 15, code[8 * n + 1] >> 4
        off = int.from_bytes(code[8 * n + 2:8 * n + 4], "little", signed=True)
        imm = int.from_bytes(code[8 * n + 4:8 * n + 8], "little", signed=True)
        name, bits = ALU.get(op, (None, 0))
        if op not in FORMS:
            return f"instruction {op:#04x}"
        if op == CALL and src != FUNCTION and not syscalls and (src or imm & U32 not in known.RUN):
            return "a syscall"
        if op == CONSTANT:
            if n + 1 >= count or code[8 * n + 8]:
                return "half a constant"
            n += 1
        elif not op & 8 and (name in ("div", "mod") and imm == 0 or name in ("lsh", "rsh", "arsh") and not 0 <= imm < bits):
            return "immediate"
        elif op in (LITTLE, BIG) and imm not in (16, 32, 64):
            return "byte order"
        elif op == JUMP or op in BRANCH:
            if not 0 <= n + 1 + off < count or code[8 * (n + 1 + off)] == 0:
                return "jump target"
        elif op == CALL_REGISTER and dst > 9:
            return "call register"
        if src > 10 or dst > (10 if op in STORES else 9):
            return "register"
        n += 1
    return None
