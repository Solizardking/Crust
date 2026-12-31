"""Independent naive reference verifier for differential testing against adapter.py.

Uses a completely separate control flow: decodes raw bytes manually, re-sorts entries
to verify canonical order, recomputes exact sums and thresholds from scratch, and
checks every invariant independently.
"""
from __future__ import annotations

from .schema import (
    ENTRY_LEN,
    HEADER_LEN,
    MAX_ENTRIES,
    PROGRAM_ID,
    PROVENANCE_CLASSES,
    SUPPORTED_VERSIONS,
    U64_MAX,
    VALID_SLOT_KINDS,
    SnapshotContext,
    expected_pda_for_slot,
)


def _u16_le(buf: bytes, off: int) -> int:
    return buf[off] | (buf[off + 1] << 8)


def _u64_le(buf: bytes, off: int) -> int:
    acc = 0
    for shift in range(8):
        acc |= buf[off + shift] << (8 * shift)
    return acc


def reference_verify_snapshot(data: bytes, context: SnapshotContext) -> tuple[bool, str]:
    """Return (valid, status_tag) independently of adapter.py."""
    if context.schema_version not in SUPPORTED_VERSIONS:
        return False, "refused_context"
    if context.slot_kind not in VALID_SLOT_KINDS:
        return False, "refused_context"
    if context.provenance_class not in PROVENANCE_CLASSES:
        return False, "refused_context"
    if not context.cluster_genesis or not context.cluster_genesis.strip():
        return False, "refused_context"
    if context.owner_program != PROGRAM_ID:
        return False, "refused_context"
    if context.account_address != expected_pda_for_slot(context.slot_kind):
        return False, "refused_context"

    if not isinstance(data, (bytes, bytearray, memoryview)):
        return False, "refused_decode"
    buf = bytes(data)
    if len(buf) < HEADER_LEN:
        return False, "refused_decode"

    epoch = _u64_le(buf, 0)
    total = _u64_le(buf, 8)
    n = _u16_le(buf, 16)
    super_idx = _u16_le(buf, 18)
    slow_idx = _u16_le(buf, 20)
    fast_idx = _u16_le(buf, 22)

    used = HEADER_LEN + n * ENTRY_LEN
    if len(buf) < used:
        return False, "refused_decode"

    if any(b != 0 for b in buf[used:]):
        return False, "refused_semantic"

    if n == 0:
        if context.slot_kind == "previous" and all(b == 0 for b in buf[:HEADER_LEN]):
            return True, "valid_empty_previous_skipped"
        return False, "refused_semantic"

    if n > MAX_ENTRIES or total == 0:
        return False, "refused_semantic"
    if context.expected_epoch is not None and epoch != context.expected_epoch:
        return False, "refused_semantic"

    stakes = [_u64_le(buf, HEADER_LEN + 8 * i) for i in range(n)]
    base = HEADER_LEN + 8 * n
    addrs = [buf[base + 32 * i : base + 32 * (i + 1)] for i in range(n)]

    if any(s == 0 for s in stakes):
        return False, "refused_semantic"
    if len(set(addrs)) != n:
        return False, "refused_semantic"

    pairs = list(zip(stakes, addrs))
    canonical = sorted(pairs, key=lambda p: (-p[0], p[1]))
    if pairs != canonical:
        return False, "refused_semantic"

    s_total = sum(stakes)
    if s_total > U64_MAX or s_total != total:
        return False, "refused_semantic"

    # Recompute first-crossing indices from scratch.
    cum = 0
    exp_slow = exp_super = exp_fast = None
    for i, s in enumerate(stakes):
        cum += s
        if exp_slow is None and 5 * cum >= 3 * total:
            exp_slow = i
        if exp_super is None and 3 * cum > 2 * total:
            exp_super = i
        if exp_fast is None and 5 * cum >= 4 * total:
            exp_fast = i

    if slow_idx != exp_slow or super_idx != exp_super or fast_idx != exp_fast:
        return False, "refused_semantic"

    return True, "valid_canonical"
