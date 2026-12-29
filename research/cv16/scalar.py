"""Ordinary fixed-width scalar bitwise semantics for the CV-16 research lane.

Reference: solana-sbpf 0.27.0; no memory, loader, syscall or consensus changes.
"""
MASK = (1 << 64) - 1
OPERATIONS = {
    "and": lambda left, right: left & right,
    "or": lambda left, right: left | right,
    "xor": lambda left, right: left ^ right,
}


def scalar(operation, left, right):
    return OPERATIONS[operation](left & MASK, right & MASK) & MASK
