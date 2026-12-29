"""Which SBPF v3 instructions the CV-16 interpreter runs, out of those the pinned reference accepts.

Counts opcodes only. It runs no program. ``ordinary_reference.py`` compares what they compute.
"""
import json
from research.cv14.m3 import sbpf as frozen
from research.cv16 import instructions as isa

FAMILIES = {
    "loads": set(isa.LOADS), "stores": set(isa.STORES), "constant": {isa.CONSTANT},
    "alu32": {op for op, (_, bits) in isa.ALU.items() if bits == 32}, "alu64": {op for op, (_, bits) in isa.ALU.items() if bits == 64},
    "byte_order": {isa.LITTLE, isa.BIG}, "branches32": {op for op, (_, bits) in isa.BRANCH.items() if bits == 32},
    "branches64": {op for op, (_, bits) in isa.BRANCH.items() if bits == 64}, "jump": {isa.JUMP}, "exit": {isa.EXIT},
    "calls": {isa.CALL, isa.CALL_REGISTER},
}
FROZEN = {*frozen.SIZES, *frozen.STORE_IMM, *frozen.STORE_REG, *frozen.ALU, *(op | kind for op in frozen.JUMP for kind in (5, 13)), 0x18, 0x05, 0x95}


def report():
    return {"schema": "crust/cv16/instruction-inventory/v3", "reference": "solana-sbpf 0.27.0, verifier rules for SBPF v3",
            "accepted_by_reference": len(isa.FORMS), "run_by_cv14": len(FROZEN), "run_by_cv16": len(isa.FORMS),
            "families": {name: {"accepted": len(ops), "run_by_cv14": len(ops & FROZEN), "run_by_cv16": len(ops)}
                         for name, ops in FAMILIES.items()},
            "run_in_part": ["0x85: calls to functions of the same program, not syscalls"],
            "unsupported_outcomes": ["division by zero", "memory faults", "calls nested deeper than 63", "calls to outside the code", "using all compute units"],
            "unsupported_runtime": ["syscalls", "calls between programs", "heap", "read-only data", "files other than one-segment v3"],
            "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
