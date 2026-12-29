"""Which SBPF v3 instructions and which syscalls the CV-16 interpreter runs, out of those the pinned reference has.

Counts them only. It runs no program. The ``*_reference.py`` files compare what they do.
"""
import json
from research.cv14.m3 import sbpf as frozen
from research.cv16 import instructions as isa, syscalls

FAMILIES = {
    "loads": set(isa.LOADS), "stores": set(isa.STORES), "constant": {isa.CONSTANT},
    "alu32": {op for op, (_, bits) in isa.ALU.items() if bits == 32}, "alu64": {op for op, (_, bits) in isa.ALU.items() if bits == 64},
    "byte_order": {isa.LITTLE, isa.BIG}, "branches32": {op for op, (_, bits) in isa.BRANCH.items() if bits == 32},
    "branches64": {op for op, (_, bits) in isa.BRANCH.items() if bits == 64}, "jump": {isa.JUMP}, "exit": {isa.EXIT},
    "calls": {isa.CALL, isa.CALL_REGISTER},
}
FROZEN = {*frozen.SIZES, *frozen.STORE_IMM, *frozen.STORE_REG, *frozen.ALU, *(op | kind for op in frozen.JUMP for kind in (5, 13)), 0x18, 0x05, 0x95}


def report():
    return {"schema": "crust/cv16/instruction-inventory/v4", "reference": "solana-sbpf 0.27.0, verifier rules for SBPF v3",
            "accepted_by_reference": len(isa.FORMS), "run_by_cv14": len(FROZEN), "run_by_cv16": len(isa.FORMS),
            "families": {name: {"accepted": len(ops), "run_by_cv14": len(ops & FROZEN), "run_by_cv16": len(ops)}
                         for name, ops in FAMILIES.items()},
            "run_in_part": ["0x85: calls to functions of the same program, and the syscalls below"],
            "syscalls": {"reference": "every name that solana-syscalls 4.5.2 can register", "names": len(syscalls.NAMES), "run_by_cv16": len(syscalls.RUN),
                         "run": [n for n in syscalls.NAMES if syscalls.identifier(n) in syscalls.RUN],
                         "refused": [n for n in syscalls.NAMES if syscalls.identifier(n) not in syscalls.RUN]},
            "unsupported_outcomes": ["division by zero", "memory faults", "syscalls that fail", "calls nested deeper than 63", "calls to outside the code", "using more than all compute units"],
            "unsupported_runtime": ["the other syscalls", "calls between programs", "heap", "log messages", "files other than v3 with one code segment and at most one of read-only data"],
            "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
