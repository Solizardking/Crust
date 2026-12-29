"""Read-only inventory of the implemented bounded interpreter families.

Does not execute programs, scan targets, or imply ISA completeness.
"""
import json
from research.cv14.m3 import sbpf


def report():
    families = {
        "loads": len(sbpf.SIZES),
        "immediate_stores": len(sbpf.STORE_IMM),
        "register_stores": len(sbpf.STORE_REG),
        "scalar_alu": len(sbpf.ALU),
        "unsigned_comparison_predicates": len(sbpf.JUMP),
        "wide_constant": 1,
        "unconditional_branch": 1,
        "exit": 1,
    }
    return {"schema": "crust/cv16/implemented-instruction-inventory/v1",
            "scope": "existing bounded interpreter dispatch, not exhaustive instruction conformance",
            "implemented_family_counts": families,
            "reference_isa_denominator": None,
            "unsupported_instruction_families": ["calls", "syscalls", "other arithmetic and comparison forms"],
            "unsupported_runtime_families": ["stack", "heap", "general loader", "complete runtime", "consensus"],
            "complete_isa_coverage": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
