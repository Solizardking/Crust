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


def ordinary_shift(operation, left, right):
    """Scope: ordinary shifts with a count from 0 through 63."""
    if not 0 <= right < 64:
        raise ValueError("outside ordinary shift fixture")
    left &= MASK
    if operation == "left":
        return (left << right) & MASK
    if operation == "right":
        return left >> right
    if operation == "signed_right":
        signed = left if left < 1 << 63 else left - (1 << 64)
        return (signed >> right) & MASK
    raise ValueError("unknown shift")
