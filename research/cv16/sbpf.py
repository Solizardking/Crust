"""A small sBPF interpreter for programs that Crust compiles. Python only.

It shares no code with the prover's model in ``verify/sbpf.py``, with LiteSVM or with Agave. It knows
SBPF v3 files with one code segment, with or without a segment of read-only data before it, the instructions
in ``instructions.py`` and the syscalls in ``syscalls.py``. The whole program is checked before it runs.
A division by zero, a wrong address, a call that is not possible, a syscall that fails and running out of units raise
Fault, which says what Agave answers. Everything else raises Unsupported: another syscall, or a register that was never
set. So an unknown program stops the run and is never taken as a success.
"""
import struct

from crust_sdk.app import address_bytes
from research.cv14.m1.bank import Unsupported
from research.cv16 import instructions as isa, invoke, syscalls, sysvars as _       # both add syscalls
from research.cv16.syscalls import FAILED, Fault

U64 = (1 << 64) - 1
CONSTANTS, CODE, STACK, HEAP, INPUT = 0, 1 << 32, 2 << 32, 3 << 32, 4 << 32
HEAP_SIZE, LONGEST = 32 * 1024, 10 * 1024 * 1024            # bytes: the heap, and the most data of an account
FRAME, DEPTH = 4096, 64          # bytes of stack for each function, and how many functions can be open at once
MAX_UNITS = 200_000             # what one program instruction adds to the units of its transaction
GROWTH = 2 * LONGEST            # bytes: how much longer one transaction can make all its accounts together
SPARE = 10_240                  # bytes after an account's data that a program can write to, but that are not kept
SIZES = {0x71: 1, 0x69: 2, 0x61: 4, 0x79: 8}                    # loads
STORE_IMM = {0x72: 1, 0x6A: 2, 0x62: 4, 0x7A: 8}
STORE_REG = {0x73: 1, 0x6B: 2, 0x63: 4, 0x7B: 8}


def load(elf: bytes):
    """The code, the first instruction and the read-only data of an SBPF v3 file, with the headers checked.

    As in solana-sbpf 0.27.0, the first part is read-only data or the code, and the code follows such data. Later program
    headers and the file type mean nothing, so they are not looked at. The linker of the platform tools adds an empty one.
    """
    if len(elf) < 64 + 56:
        raise Unsupported("not a program file")
    ident, _, machine, version, entry, ph, _, flags, eh, ph_size, count = struct.unpack_from("<16sHHIQQQIHHH", elf)
    if (ident != b"\x7fELF\x02\x01\x01" + bytes(9) or (machine, version, flags) != (247, 1, 3)
            or (ph, eh, ph_size) != (64, 64, 56) or not count or len(elf) < 64 + 56 * count):
        raise Unsupported("a program file of another layout")
    constants = struct.unpack_from("<I", elf, 68)[0] == 4                               # the access of the first part
    if constants and count < 2:
        raise Unsupported("a program file of another layout")
    parts, at = [], 64 + 56 * count
    for n, want in enumerate([(1, 4, CONSTANTS), (1, 1, CODE)] if constants else [(1, 1, CODE)]):       # kind, access and address
        kind, access, offset, start, physical, size, memory = struct.unpack_from("<IIQQQQQ", elf, 64 + 56 * n)
        if ((kind, access, start) != want or physical != start or offset != at or offset >= len(elf)
                or size != memory or size % 8 or offset + size > len(elf)):
            raise Unsupported("a program file of another layout")
        parts.append(elf[offset:offset + size])
        at += size
    code = parts[-1]
    if entry % 8 or not CODE <= entry < CODE + len(code):
        raise Unsupported("a program file of another layout")
    return code, (entry - CODE) // 8, b"" if not constants else parts[0]


class AccountData(bytearray):
    """The data of an account in memory. ``error`` is what a write gives, or empty if the program can change the data."""

    def __init__(self, data, error):
        super().__init__(data)
        self.error = error


def program_input(accounts, data: bytes, program_id: str):
    """The memory Solana gives a program, as [start, bytes, writable account].

    ``accounts`` holds (address, Account, signer, writable), in the order of the instruction.
    """
    regions, start, head, seen, places = [], INPUT, bytearray(struct.pack("<Q", len(accounts))), {}, []
    for position, (key, a, signer, writable) in enumerate(accounts):
        if key in seen:
            head += struct.pack("<Q", seen[key])        # the same account again: only its first position
            places.append(places[seen[key]])
            continue
        seen[key] = position
        places.append(start + len(head))
        head += struct.pack("<BBBB4x", 255, signer, writable, a.executable)
        head += address_bytes(key) + address_bytes(a.owner) + struct.pack("<QQ", a.lamports, len(a.data))
        regions.append([start, head, None])
        start += len(head)
        error = "ReadonlyDataModified" if not writable else "ExternalAccountDataModified" if a.owner != program_id else ""
        regions.append([start, AccountData(a.data, error), None if error else key])
        start += len(a.data) + SPARE
        head = bytearray(-len(a.data) % 8) + struct.pack("<Q", U64)
    head += struct.pack("<Q", len(data)) + data + address_bytes(program_id)
    head += bytes(-(start + len(head)) % 8) + struct.pack(f"<{len(places)}Q", *places)     # where each account is
    regions.append([start, head, None])
    return regions


class Growth:
    """How many bytes all accounts of a transaction together are longer than before it."""
    grown = 0


def run(elf: bytes, regions, limit=MAX_UNITS, growth=None, frame=None):
    """Run a program on its input. Returns what it returned and its units, and changes ``regions``.

    ``limit`` is what the transaction has left. It can be more than one instruction adds. The bank reads the result.
    ``growth`` counts how much longer all accounts of the transaction together are. A program that writes past the end of
    an account adds to it. ``frame`` is who runs, for a program that calls another one.
    """
    growth = growth or Growth()
    code, pc, constants = load(elf)
    why = isa.refusal(code)
    if why:
        raise Unsupported(f"this program: {why}")
    reg = [None] * 11
    reg[1], reg[10], units, frames = INPUT, STACK + FRAME, 0, []
    memories = [*regions, [STACK, bytearray(FRAME * DEPTH), "stack"],           # new and zero for each run
                [HEAP, bytearray(HEAP_SIZE), "heap"], [CONSTANTS, constants, None]]
    lengths = [len(memory) for _, memory, _ in regions]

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
            around = at >= INPUT and not isinstance(memory, AccountData)        # the input between the data of the accounts
            if start <= at and at + size <= start + len(memory) and (owner or around or not store):
                return memory, at - start
        for (start, memory, owner), length in zip(regions, lengths):
            if isinstance(memory, AccountData) and start <= at < start + length + SPARE and at + size <= start + length + SPARE:
                longest = min(length + SPARE, LONGEST, len(memory) + max(GROWTH - growth.grown, 0))
                if store and owner and at + size <= start + longest:
                    growth.grown += longest - len(memory)
                    memory.extend(bytes(longest - len(memory)))
                    return memory, at - start
                raise Fault("InvalidRealloc" if not memory.error else memory.error if store else "AccountDataTooSmall", f"memory at {at:#x}")
        raise Fault(FAILED, f"memory at {at:#x}")

    while True:
        if units == limit:
            raise Fault(FAILED, "a program that uses all its units")
        if not 0 <= pc < len(code) // 8:
            raise Fault(FAILED, "running past the code")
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
                raise Fault(FAILED, "a division by zero")
            put(dst, isa.compute(name, bits, left, right))
        elif op in (isa.LITTLE, isa.BIG):
            put(dst, isa.swap(op, imm, get(dst)))
        elif op == isa.JUMP:
            pc += off
        elif op in isa.BRANCH:
            if isa.holds(*isa.BRANCH[op], get(dst), get(src) if op & 8 else imm):
                pc += off
        elif op == isa.CALL and not src:
            machine = syscalls.Machine(get, find, limit - units, frame)
            try:
                put(0, syscalls.RUN[imm & isa.U32](machine) or 0)
            except Fault as fault:
                fault.units = limit - machine.left
                raise
            units = limit - machine.left
        elif op in (isa.CALL, isa.CALL_REGISTER):
            if len(frames) == DEPTH - 1:
                raise Fault(FAILED, "calls nested too deep")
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
