"""Positive ordinary scalar model comparisons; not an Agave execution test."""
import json
from research.cv16.scalar import scalar

VALUES = (0, 1, 2, 7, 15, 16, 255, 256, 65535, 65536,
          0x12345678, 0xABCDEF00, 1 << 31, 1 << 32, 1 << 63, (1 << 64)-1)


def oracle(operation, left, right):
    # Independent per-bit truth tables on 64-bit ordinary values.
    table = {"and": (0, 0, 0, 1), "or": (0, 1, 1, 1), "xor": (0, 1, 1, 0)}[operation]
    value = 0
    for bit in range(64):
        index = 2 * ((left >> bit) & 1) + ((right >> bit) & 1)
        value += table[index] << bit
    return value


def report():
    comparisons = 0
    for op in ("and", "or", "xor"):
        for left in VALUES:
            for right in VALUES:
                if scalar(op, left, right) != oracle(op, left, right):
                    raise AssertionError("ordinary scalar model differs")
                comparisons += 1
    return {"schema": "crust/cv16/scalar-model/v1",
            "operations": ["and", "or", "xor"], "ordinary_comparisons": comparisons,
            "reference": "independent truth table; documented solana-sbpf 0.27.0 semantics",
            "agave_runtime_executed": False, "vm_dispatch_integrated": False,
            "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
