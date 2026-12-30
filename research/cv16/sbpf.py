"""A small sBPF interpreter for programs that Crust compiles. Python only.

It shares no code with the prover's model in ``verify/sbpf.py``, with LiteSVM or with Agave. It knows
SBPF v3 files with one code segment, with or without a segment of read-only data before it, the instructions
in ``instructions.py`` and the syscalls in ``syscalls.py``. The whole program is checked before it runs.
A division by zero and running out of units raise Fault, which says what Agave answers. Everything else raises
Unsupported: another syscall, a register that was never set, too many nested calls, or memory outside the
read-only data, the stack and ``program_input``. So an unknown program stops the run and is never taken as a success.
"""
import struct

from crust_sdk.app import address_bytes
from research.cv14.m1.bank import Unsupported
from research.cv16 import instructions as isa, syscalls
from research.cv16.syscalls import Fault

U64 = (1 << 64) - 1
CONSTANTS, CODE, STACK, INPUT = 0, 1 << 32, 2 << 32, 4 << 32
FRAME, DEPTH = 4096, 64          # bytes of stack for each function, and how many functions can be open at once
MAX_UNITS = 200_000             # what one program instruction adds to the units of its transaction
SPARE = 10_240                  # bytes after an account's data that a program could grow into
SIZES = {0x71: 1, 0x69: 2, 0x61: 4, 0x79: 8}                    # loads
STORE_IMM = {0x72: 1, 0x6A: 2, 0x62: 4, 0x7A: 8}
STORE_REG = {0x73: 1, 0x6B: 2, 0x63: 4, 0x7B: 8}


def load(elf: bytes):
    """The code, the first instruction and the read-only data of an SBPF v3 file, with the headers checked."""
    if len(elf) < 128:
        raise Unsupported("not a program file")
    ident, file_type, machine, version, entry, ph, _, flags, eh, ph_size, count = struct.unpack_from("<16sHHIQQQIHHH", elf)
    expected = [(1, 1, CODE)] if count == 1 else [(1, 4, CONSTANTS), (1, 1, CODE)]        # kind, access and address
    if (ident != b"\x7fELF\x02\x01\x01" + bytes(9) or (file_type, machine, version, flags) != (3, 247, 1, 3)
            or (ph, eh, ph_size) != (64, 64, 56) or count not in (1, 2) or len(elf) < 64 + 56 * count):
        raise Unsupported("a program file of another layout")
    parts, at = [], 64 + 56 * count
    for n, want in enumerate(expected):
        kind, access, offset, start, physical, size, memory = struct.unpack_from("<IIQQQQQ", elf, 64 + 56 * n)
        if ((kind, access, start) != want or physical != start or offset != at or offset >= len(elf)
                or size != memory or size % 8 or offset + size > len(elf)):
            raise Unsupported("a program file of another layout")
        parts.append(elf[offset:offset + size])
        at += size
    code = parts[-1]
    if entry % 8 or not CODE <= entry < CODE + len(code):
        raise Unsupported("a program file of another layout")
    return code, (entry - CODE) // 8, b"" if count == 1 else parts[0]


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


def run(elf: bytes, regions, limit=MAX_UNITS):
    """Run a program on its input. Returns what it returned and its units, and changes ``regions``.

    ``limit`` is what the transaction has left. It can be more than one instruction adds.
    """
    code, pc, constants = load(elf)
    why = isa.refusal(code)
    if why:
        raise Unsupported(f"this program: {why}")
    reg = [None] * 11
    reg[1], reg[10], units, frames = INPUT, STACK + FRAME, 0, []
    memories = [*regions, [STACK, bytearray(FRAME * DEPTH), "stack"],           # new and zero for each run
                [CONSTANTS, constants, None]]

    def get(n):
        if n > 10 or reg[n] is None:
            raise Unsupported(f"register {n} without a value")
        return reg[n]

    def put(n, value):
        if n > 9:
            raise Unsupported(f"writing register {n}")
        reg[n] = value & U64

    def find(at, size, store=False):
        for start, memory, owner in memories:
            if start <= at and at + size <= start + len(memory):
                if store and owner is None:
                    raise Unsupported(f"a write to {at:#x}")
                return memory, at - start
        raise Unsupported(f"memory at {at:#x}")

    while True:
        if units == limit:
            raise Fault("ProgramFailedToComplete", "a program that uses all its units")
        if not 0 <= pc < len(code) // 8:
            raise Unsupported("running past the code")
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
        elif op in isa.ALU:
            name, bits = isa.ALU[op]
            left = 0 if name == "mov" else get(dst)
            right = get(src) if op & 8 else imm
            if name in ("div", "mod") and not right & (1 << bits) - 1:
                raise Fault("ProgramFailedToComplete", "a division by zero")
            put(dst, isa.compute(name, bits, left, right))
        elif op in (isa.LITTLE, isa.BIG):
            put(dst, isa.swap(op, imm, get(dst)))
        elif op == isa.JUMP:
            pc += off
        elif op in isa.BRANCH:
            if isa.holds(*isa.BRANCH[op], get(dst), get(src) if op & 8 else imm):
                pc += off
        elif op == isa.CALL and not src:
            machine = syscalls.Machine(get, find, limit - units)
            put(0, syscalls.RUN[imm & isa.U32](machine) or 0)
            units = limit - machine.left
        elif op in (isa.CALL, isa.CALL_REGISTER):
            if len(frames) == DEPTH - 1:
                raise Unsupported("calls nested too deep")
            target = pc + imm if op == isa.CALL else ((get(dst) - CODE) & U64) // 8
            frames.append((pc, reg[6:]))
            reg[10] += FRAME
            pc = target                 # the loop checks that it is in the code
        elif op == isa.EXIT:
            if not frames:
                return get(0), units
            pc, reg[6:] = frames.pop()
        else:
            raise Unsupported(f"instruction {op:#04x}")
