"""A small sBPF interpreter for programs that Crust compiles. Python only.

It shares no code with the prover's model in ``verify/sbpf.py``, with LiteSVM or with Agave. It knows
SBPF v3 files with one code segment and the instructions below. Everything else raises Unsupported: a
syscall, a call, another instruction, a register that was never set, or memory that is not listed in
``program_input``. So an unknown program stops the run and is never taken as a success.
"""
import struct

from crust_sdk.app import address_bytes
from research.cv14.m1.bank import Unsupported
from research.cv16.scalar import scalar, ordinary_shift

U64 = (1 << 64) - 1
CODE, INPUT = 1 << 32, 4 << 32
MAX_UNITS = 200_000             # Agave's default for one instruction
SPARE = 10_240                  # bytes after an account's data that a program could grow into
SIZES = {0x71: 1, 0x69: 2, 0x61: 4, 0x79: 8}                    # loads
STORE_IMM = {0x72: 1, 0x6A: 2, 0x62: 4, 0x7A: 8}
STORE_REG = {0x73: 1, 0x6B: 2, 0x63: 4, 0x7B: 8}
ALU = {0x07: "add", 0x0F: "add", 0x1F: "sub", 0xB7: "mov", 0xBF: "mov"}     # 0x17 has other operands in v2
BITWISE = {0x47: "or", 0x4F: "or", 0x57: "and", 0x5F: "and", 0xA7: "xor", 0xAF: "xor"}
SHIFTS = {0x67: "left", 0x6F: "left", 0x77: "right", 0x7F: "right", 0xC7: "signed_right", 0xCF: "signed_right"}
JUMP = {0x10: lambda a, b: a == b, 0x50: lambda a, b: a != b, 0x20: lambda a, b: a > b,
        0x30: lambda a, b: a >= b, 0xA0: lambda a, b: a < b, 0xB0: lambda a, b: a <= b}    # unsigned


def load(elf: bytes):
    """The code and the first instruction of an SBPF v3 file, with the header checked."""
    if len(elf) < 128:
        raise Unsupported("not a program file")
    ident, file_type, machine, version, entry, ph, _, flags, eh, ph_size, ph_count = struct.unpack_from("<16sHHIQQQIHHH", elf)
    kind, access, offset, start, _, size, memory = struct.unpack_from("<IIQQQQQ", elf, 64)
    if (ident != b"\x7fELF\x02\x01\x01" + bytes(9) or (file_type, machine, version, flags) != (3, 247, 1, 3)
            or (ph, eh, ph_size, ph_count) != (64, 64, 56, 1) or (kind, access, offset, start) != (1, 1, 120, CODE)
            or size != memory or not size or size % 8 or offset + size > len(elf)
            or entry % 8 or not CODE <= entry < CODE + size):
        raise Unsupported("a program file of another layout")
    return elf[offset:offset + size], (entry - CODE) // 8


def program_input(accounts, data: bytes, program_id: str):
    """The memory Solana gives a program, as [start, bytes, writable account].

    ``accounts`` holds (address, Account, signer, writable), in the order of the instruction.
    """
    regions, start, head, seen = [], INPUT, bytearray(struct.pack("<Q", len(accounts))), {}
    for position, (key, a, signer, writable) in enumerate(accounts):
        if key in seen:
            head += struct.pack("<Q", seen[key])        # the same account again: only its first position
            continue
        seen[key] = position
        head += struct.pack("<BBBB4x", 255, signer, writable, a.executable)
        head += address_bytes(key) + address_bytes(a.owner) + struct.pack("<QQ", a.lamports, len(a.data))
        regions.append([start, head, None])
        start += len(head)
        mine = writable and a.owner == program_id and not a.executable
        regions.append([start, bytearray(a.data), key if mine else None])
        start += len(a.data) + SPARE
        head = bytearray(-len(a.data) % 8) + struct.pack("<Q", U64)
    head += struct.pack("<Q", len(data)) + data + address_bytes(program_id)
    regions.append([start, head, None])
    return regions


def run(elf: bytes, regions):
    """Run a program on its input. Returns what it returned and its units, and changes ``regions``."""
    code, pc = load(elf)
    reg = [None] * 11
    reg[1], units = INPUT, 0

    def get(n):
        if n > 10 or reg[n] is None:
            raise Unsupported(f"register {n} without a value")
        return reg[n]

    def put(n, value):
        if n > 9:
            raise Unsupported(f"writing register {n}")
        reg[n] = value & U64

    def find(at, size, store=False):
        for start, memory, owner in regions:
            if start <= at and at + size <= start + len(memory):
                if store and owner is None:
                    raise Unsupported(f"a write to {at:#x}")
                return memory, at - start
        raise Unsupported(f"memory at {at:#x}")

    while True:
        if not 0 <= pc < len(code) // 8:
            raise Unsupported("running past the code")
        if units == MAX_UNITS:
            raise Unsupported("a program that uses all its units")
        op, regs, off, imm = struct.unpack_from("<BBhi", code, 8 * pc)
        dst, src = regs & 15, regs >> 4
        pc, units = pc + 1, units + 1
        if op == 0x18:
            low, high = struct.unpack_from("<I", code, 8 * pc - 4)[0], code[8 * pc:8 * pc + 8]
            if len(high) != 8 or high[:4] != bytes(4) or src or off:
                raise Unsupported("this 64-bit constant")
            put(dst, low | struct.unpack("<I", high[4:])[0] << 32)
            pc += 1
        elif op in SIZES:
            memory, at = find(get(src) + off & U64, SIZES[op])
            put(dst, int.from_bytes(memory[at:at + SIZES[op]], "little"))
        elif op in STORE_IMM or op in STORE_REG:
            size = STORE_IMM.get(op) or STORE_REG[op]
            value = imm if op in STORE_IMM else get(src)
            memory, at = find(get(dst) + off & U64, size, store=True)
            memory[at:at + size] = (value & (1 << 8 * size) - 1).to_bytes(size, "little")
        elif op in ALU:
            value = get(src) if op & 8 else imm
            put(dst, value if ALU[op] == "mov" else get(dst) + value if ALU[op] == "add" else get(dst) - value)
        elif op in BITWISE:
            put(dst, scalar(BITWISE[op], get(dst), get(src) if op & 8 else imm))
        elif op in SHIFTS:
            count = get(src) if op & 8 else imm
            if not 0 <= count < 64:
                raise Unsupported("outside ordinary shift scope")
            put(dst, ordinary_shift(SHIFTS[op], get(dst), count))
        elif op == 0x05:
            pc += off
        elif op & 7 == 5 and op & 0xF0 in JUMP:
            if JUMP[op & 0xF0](get(dst), get(src) if op & 8 else imm & U64):
                pc += off
        elif op == 0x95:
            return get(0), units
        else:
            raise Unsupported(f"instruction {op:#04x}")
