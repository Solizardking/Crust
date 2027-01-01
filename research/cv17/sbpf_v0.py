"""Bounded sBPF v0 ELF loader and interpreter for CV-17 (BPFLoader2 programs such as Memo v0).

Follows pinned Agave 4.5.2 / solana-sbpf v0 rules (Apache-2.0); no code copied.
Supports sBPF v0 ELFs (e_machine=247 or 263, e_flags=0) with R_BPF_64_RELATIVE (8) and R_BPF_64_32 (10)
relocations, 4 KiB call frames (depth 64), standard sBPF v0 ALU/JMP/LD/ST/CALL/CALLX/EXIT, and
registered CV-16/17 syscalls. Fails closed with Unsupported on any unknown opcode, relocation,
or unregistered syscall.
"""
import struct

from research.cv14.m1.bank import Unsupported
from research.cv16 import instructions as isa, sbpf, syscalls
from research.cv16.syscalls import FAILED, Fault
from research.cv17.syscalls_parity import cv17_syscall_table

U32, U64 = (1 << 32) - 1, (1 << 64) - 1
CODE, STACK, HEAP, INPUT = 1 << 32, 2 << 32, 3 << 32, 4 << 32
FRAME, DEPTH, HEAP_SIZE = 4096, 64, 32 * 1024
BPFLOADER2 = "BPFLoader2111111111111111111111111111111111"


def _s32(x):
    x &= U32
    return x - (1 << 32) if x >= (1 << 31) else x


def _s64(x):
    x &= U64
    return x - (1 << 64) if x >= (1 << 63) else x


def is_sbpf_v0(elf: bytes) -> bool:
    if len(elf) < 64:
        return False
    ident, _, machine, version, _, _, _, flags = struct.unpack_from("<16sHHIQQQI", elf)
    return ident == b"\x7fELF\x02\x01\x01" + bytes(9) and machine in (247, 263) and (version, flags) == (1, 0)      # EM_BPF and EM_SBPF: Agave takes both


def load_v0(elf: bytes, syscall_table=None):
    """Load and relocate an sBPF v0 ELF. Returns (ro_image, text_off, text_len, entry_pc, call_targets)."""
    if not is_sbpf_v0(elf):
        raise Unsupported("not an sBPF v0 ELF")
    e_entry, e_phoff, e_shoff, _, _, _, _, e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<QQQIHHHHHH", elf, 24)
    if not e_shoff or not e_shnum or e_shstrndx >= e_shnum:
        raise Unsupported("sBPF v0 ELF missing section headers")
    shstr_off, shstr_sz = struct.unpack_from("<QQ", elf, e_shoff + e_shstrndx * e_shentsize + 24)
    shstr = elf[shstr_off : shstr_off + shstr_sz]

    def sec_name(idx):
        end = shstr.find(b"\0", idx)
        return shstr[idx:end].decode("ascii", "replace")

    sections = {}
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        sh_name, sh_type, _, sh_addr, sh_off, sh_sz, sh_link, _, _, sh_entsz = struct.unpack_from("<IIQQQQIIQQ", elf, off)
        sections[sec_name(sh_name)] = (sh_type, sh_addr, sh_off, sh_sz, sh_link, sh_entsz)

    if ".text" not in sections:
        raise Unsupported("sBPF v0 ELF missing .text")
    _, text_addr, text_off, text_sz, _, _ = sections[".text"]
    if text_sz % 8 or e_entry < text_addr or e_entry >= text_addr + text_sz or (e_entry - text_addr) % 8:
        raise Unsupported("sBPF v0 ELF invalid .text or entry")

    image = bytearray(elf)
    syms = []
    if ".dynsym" in sections:
        _, _, sym_off, sym_sz, sym_link, sym_entsz = sections[".dynsym"]
        lo, ls = struct.unpack_from("<QQ", elf, e_shoff + sym_link * e_shentsize + 24)
        dynstr = elf[lo : lo + ls]
        for pos in range(sym_off, sym_off + sym_sz, sym_entsz):
            st_name, _, _, st_shndx, st_val, _ = struct.unpack_from("<IBBHQQ", elf, pos)
            end = dynstr.find(b"\0", st_name)
            syms.append((dynstr[st_name:end].decode("ascii", "replace"), st_shndx, st_val))

    # Map PC -> ("syscall", hash) or ("internal", target_pc) for relocated calls
    rel_calls = {}
    if ".rel.dyn" in sections:
        _, _, rel_off, rel_sz, _, rel_entsz = sections[".rel.dyn"]
        for pos in range(rel_off, rel_off + rel_sz, rel_entsz):
            r_offset, r_info = struct.unpack_from("<QQ", elf, pos)
            r_type, r_sym = r_info & U32, r_info >> 32
            if r_type == 8:  # R_BPF_64_RELATIVE
                if text_off <= r_offset < text_off + text_sz:
                    # lddw instruction: 32-bit low in ins[0].imm (r_offset+4), 32-bit high in ins[1].imm (r_offset+12)
                    if image[r_offset] != 0x18:
                        raise Unsupported(f"R_BPF_64_RELATIVE on non-lddw opcode {image[r_offset]:#x}")
                    low = struct.unpack_from("<I", image, r_offset + 4)[0]
                    high = struct.unpack_from("<I", image, r_offset + 12)[0]
                    val = (low | (high << 32)) + CODE
                    struct.pack_into("<I", image, r_offset + 4, val & U32)
                    struct.pack_into("<I", image, r_offset + 12, (val >> 32) & U32)
                else:
                    val = struct.unpack_from("<I", image, r_offset + 4)[0] + CODE
                    struct.pack_into("<Q", image, r_offset, val & U64)
            elif r_type == 10:  # R_BPF_64_32
                if r_sym >= len(syms) or not (text_off <= r_offset < text_off + text_sz):
                    raise Unsupported("R_BPF_64_32 out of bounds")
                sym_name, st_shndx, st_val = syms[r_sym]
                pc_idx = (r_offset - text_off) // 8
                if st_shndx == 0:
                    table = cv17_syscall_table() if syscall_table is None else syscall_table
                    h = syscalls.identifier(sym_name)
                    if h not in table:
                        raise Unsupported(f"unregistered sBPF v0 syscall {sym_name}")
                    rel_calls[pc_idx] = ("syscall", h)
                else:
                    target_pc = (st_val - text_addr) // 8
                    rel_calls[pc_idx] = ("internal", target_pc)
            else:
                raise Unsupported(f"unsupported sBPF v0 relocation type {r_type}")

    entry_pc = (e_entry - text_addr) // 8
    return bytes(image), text_off, text_sz, entry_pc, rel_calls


def run_v0(elf: bytes, regions, limit=sbpf.MAX_UNITS, growth=None, frame=None, syscall_table=None):
    """Execute a relocated sBPF v0 ELF with exact Agave 4.5.2 CU metering."""
    table = cv17_syscall_table() if syscall_table is None else syscall_table
    growth = growth or sbpf.Growth()
    image, text_off, text_sz, pc, rel_calls = load_v0(elf, syscall_table=table)
    code = image[text_off : text_off + text_sz]
    n_ins = text_sz // 8
    reg = [0] * 11
    reg[1], reg[10] = INPUT, STACK + FRAME
    units, frames = 0, []
    memories = [
        *regions,
        [STACK, bytearray(FRAME * DEPTH), "stack"],
        [HEAP, bytearray(HEAP_SIZE), "heap"],
        [CODE, image, None],
    ]
    lengths = [len(memory) for _, memory, _ in regions]

    def find(at, size, store=False):
        for start, memory, owner in memories:
            around = at >= INPUT and not isinstance(memory, sbpf.AccountData)
            if start <= at and at + size <= start + len(memory) and (owner or around or not store):
                return memory, at - start
        for (start, memory, owner), length in zip(regions, lengths):
            if isinstance(memory, sbpf.AccountData) and start <= at < start + length + sbpf.SPARE and at + size <= start + length + sbpf.SPARE:
                longest = min(length + sbpf.SPARE, sbpf.LONGEST, len(memory) + max(sbpf.GROWTH - growth.grown, 0))
                if store and owner and at + size <= start + longest:
                    growth.grown += longest - len(memory)
                    memory.extend(bytes(longest - len(memory)))
                    return memory, at - start
                raise Fault("InvalidRealloc" if not memory.error else memory.error if store else "AccountDataTooSmall", f"memory at {at:#x}")
        raise Fault(FAILED, f"memory at {at:#x}")

    def alu(op, a, b, is64):
        mask = U64 if is64 else U32
        shift_mask = 63 if is64 else 31
        a &= mask
        b &= mask
        code_op = op >> 4
        if code_op == 0x0: return (a + b) & mask
        if code_op == 0x1: return (a - b) & mask
        if code_op == 0x2: return (a * b) & mask
        if code_op == 0x3:
            if b == 0: raise Fault(FAILED, "division by zero")
            return (a // b) & mask
        if code_op == 0x4: return (a | b) & mask
        if code_op == 0x5: return (a & b) & mask
        if code_op == 0x6: return (a << (b & shift_mask)) & mask
        if code_op == 0x7: return (a >> (b & shift_mask)) & mask
        if code_op == 0x8: return (-a) & mask
        if code_op == 0x9:
            if b == 0: raise Fault(FAILED, "division by zero")
            return (a % b) & mask
        if code_op == 0xA: return (a ^ b) & mask
        if code_op == 0xB: return b & mask
        if code_op == 0xC:
            sa = _s64(a) if is64 else _s32(a)
            return (sa >> (b & shift_mask)) & mask
        raise Unsupported(f"unsupported sBPF v0 ALU opcode {op:#x}")

    def cond(code_op, a, b):
        if code_op == 0x1: return a == b
        if code_op == 0x2: return a > b
        if code_op == 0x3: return a >= b
        if code_op == 0x4: return (a & b) != 0
        if code_op == 0x5: return a != b
        if code_op == 0x6: return _s64(a) > _s64(b)
        if code_op == 0x7: return _s64(a) >= _s64(b)
        if code_op == 0xA: return a < b
        if code_op == 0xB: return a <= b
        if code_op == 0xC: return _s64(a) < _s64(b)
        if code_op == 0xD: return _s64(a) <= _s64(b)
        raise Unsupported(f"unsupported sBPF v0 JMP condition {code_op:#x}")

    while True:
        if units >= limit:
            raise Fault(FAILED, "a program that uses all its units")
        if not 0 <= pc < n_ins:
            raise Fault(FAILED, "running past the code")
        cur_pc = pc
        op, regs, off, imm = struct.unpack_from("<BBhi", code, 8 * cur_pc)
        dst, src = regs & 15, regs >> 4
        pc += 1
        units += 1
        cls = op & 7
        if op == 0x18:  # lddw
            low = struct.unpack_from("<I", code, 8 * cur_pc + 4)[0]
            high = struct.unpack_from("<I", code, 8 * cur_pc + 12)[0]
            reg[dst] = low | (high << 32)
            pc += 1
        elif op in sbpf.SIZES:
            sz = sbpf.SIZES[op]
            memory, at = find((reg[src] + off) & U64, sz)
            reg[dst] = int.from_bytes(memory[at : at + sz], "little")
        elif op in sbpf.STORE_IMM or op in sbpf.STORE_REG:
            sz = sbpf.STORE_IMM.get(op) or sbpf.STORE_REG[op]
            val = (imm & U64) if op in sbpf.STORE_IMM else reg[src]
            memory, at = find((reg[dst] + off) & U64, sz, store=True)
            memory[at : at + sz] = (val & ((1 << (8 * sz)) - 1)).to_bytes(sz, "little")
        elif cls in (4, 7):  # ALU32 (4) / ALU64 (7)
            is64 = (cls == 7)
            b = reg[src] if (op & 8) else (imm & U64 if is64 else imm & U32)
            reg[dst] = alu(op, reg[dst], b, is64)
        elif op == 0x05:  # ja
            pc += off
        elif op == 0x85:  # call
            rel = rel_calls.get(cur_pc)
            if rel is not None and rel[0] == "syscall":
                h = rel[1]
                machine = syscalls.Machine(lambda n: reg[n], find, limit - units, frame)
                reg[0] = (table[h](machine) or 0) & U64
                units = limit - machine.left
            elif rel is not None and rel[0] == "internal":
                if len(frames) + 1 >= DEPTH:
                    raise Fault(FAILED, "call depth exceeded")
                frames.append((pc, reg[6], reg[7], reg[8], reg[9], reg[10]))
                reg[10] += FRAME
                pc = rel[1]
            elif src == 1:  # PC-relative internal call
                if len(frames) + 1 >= DEPTH:
                    raise Fault(FAILED, "call depth exceeded")
                frames.append((pc, reg[6], reg[7], reg[8], reg[9], reg[10]))
                reg[10] += FRAME
                pc = cur_pc + 1 + imm
            else:
                h = imm & U32
                if h not in table:
                    raise Unsupported(f"unregistered sBPF v0 syscall hash {h:#x}")
                machine = syscalls.Machine(lambda n: reg[n], find, limit - units, frame)
                reg[0] = (table[h](machine) or 0) & U64
                units = limit - machine.left
        elif op == 0x8D:  # callx (sBPF v0: target vaddr in register imm&15)
            target_reg = imm & 15
            target_addr = reg[target_reg]
            if target_addr < CODE + text_off or target_addr >= CODE + text_off + text_sz or (target_addr - (CODE + text_off)) % 8:
                raise Fault(FAILED, f"invalid callx target {target_addr:#x}")
            if len(frames) + 1 >= DEPTH:
                raise Fault(FAILED, "call depth exceeded")
            frames.append((pc, reg[6], reg[7], reg[8], reg[9], reg[10]))
            reg[10] += FRAME
            pc = (target_addr - (CODE + text_off)) // 8
        elif op == 0x95:  # exit
            if not frames:
                return reg[0], units
            pc, reg[6], reg[7], reg[8], reg[9], reg[10] = frames.pop()
        elif cls == 5:  # JMP64 conditional
            b = reg[src] if (op & 8) else (imm & U64)
            if cond(op >> 4, reg[dst], b):
                pc += off
        else:
            raise Unsupported(f"unsupported sBPF v0 opcode {op:#x} at pc={cur_pc}")
