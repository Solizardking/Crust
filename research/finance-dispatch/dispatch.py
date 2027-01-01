"""Experimental routing-only rewrite of the pinned 14-op Finance ELF.

The old high-opcode dispatch is replaced with direct tests. Arithmetic, account
checks and all other instructions retain their semantics. The shipped compiler
and historical receipts remain untouched. This candidate is not a default.
"""
import hashlib
import struct
from compiler.sbpf_finance_full import full_image
from compiler.sbpf_finance_wide import elf

PIN = "ebf25f9bc57e8c9a041debb11b0ed428e2e4cecd97845fa6d37bd2cd8bde36b7"
HEADER = 120
OLD_TESTS = {50: 14, 79: 9, 109: 11, 146: 12, 191: 13}
HEAD = 258


def rows(image):
    return list(struct.iter_unpack("<BBhi", image[HEADER:]))


def target(pc, row):
    return pc + 1 + row[2]


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def candidate(image):
    if sha(image) != PIN:
        raise ValueError("input is not the pinned Finance ELF")
    original = rows(image)
    for pc, op in OLD_TESTS.items():
        if original[pc][:2] != (0x55, 2) or original[pc][3] != op:
            raise ValueError("unexpected old dispatch")
    for pc, row in zip(range(HEAD, HEAD+5), original[HEAD:HEAD+5]):
        if row[:2] != ((0x15, 2) if pc in (HEAD,HEAD+1,HEAD+3) else (0xa5,2) if pc==HEAD+2 else (0x05,0)):
            raise ValueError("unexpected head")
    old_bodies = {op: pc+1 for pc,op in OLD_TESTS.items()}
    reject = target(HEAD+11,original[HEAD+11])
    # All destination indices refer to original instruction PCs.
    routes = [(0x15,2,target(HEAD,original[HEAD]),5),
              (0x15,2,target(HEAD+1,original[HEAD+1]),2),
              (0xa5,2,target(HEAD+2,original[HEAD+2]),9)]
    routes += [(0x15,2,old_bodies[op],op) for op in (13,14,9,11,12)]
    routes.append((0x05,0,reject,0))
    # Full relocation of preserved branch/call targets; no branch may point
    # at a removed dispatch instruction except the explicitly rerouted entry.
    deleted = set(OLD_TESTS) | set(range(HEAD+1, HEAD+5))
    mapping = {}; nextpc=0
    for pc in range(len(original)):
        if pc in deleted: continue
        mapping[pc]=nextpc
        nextpc += len(routes) if pc==HEAD else 1
    out=[]
    def mapped(old):
        if old not in mapping:
            raise ValueError(f"preserved edge targets removed instruction {old}")
        return mapping[old]
    for pc,(c,r,off,imm) in enumerate(original):
        if pc in deleted: continue
        if pc == HEAD:
            for c,r,dest,imm in routes:
                out.append((c,r,mapped(dest)-len(out)-1,imm))
            continue
        if c == 0x85 and r>>4 == 1:
            imm=mapped(pc+1+imm)-len(out)-1
        elif c & 7 == 5 and c not in (0x85,0x95,0x8d):
            off=mapped(pc+1+off)-len(out)-1
        out.append((c,r,off,imm))
    return elf(b"".join(struct.pack("<BBhi",*row) for row in out)),mapping


if __name__ == "__main__":
    image,mapping=candidate(full_image()); print(len(image),sha(image))
