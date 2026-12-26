#!/usr/bin/env python3
"""Independent Python reference oracle for PL-04 toy arithmetic kernels.

Generates fixtures.json using exact Python arbitrary-precision integer arithmetic,
and verifies C harness output line-by-line against both fixtures.json expected
values and live oracle recomputation.

Usage:
  python3 oracle.py generate [fixtures.json]
  python3 oracle.py verify <c_binary> [fixtures.json]
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

UINT64_MAX = (1 << 64) - 1
BPS_DENOM = 10_000
SUM_ROWS_CAP = 64


# ---------------------------------------------------------------------------
# Reference kernel implementations (exact integer arithmetic)
# ---------------------------------------------------------------------------

def checked_add(a: int, b: int) -> dict[str, int]:
    """Return a + b if it fits in uint64, else refuse (ok=0, value=0)."""
    s = a + b
    if s > UINT64_MAX:
        return {"ok": 0, "value": 0}
    return {"ok": 1, "value": s}


def mul_div_floor(a: int, b: int, d: int) -> dict[str, int]:
    """Return floor((a * b) / d) if d > 0 and quotient fits in uint64, else refuse."""
    if d == 0:
        return {"ok": 0, "value": 0}
    q = (a * b) // d
    if q > UINT64_MAX:
        return {"ok": 0, "value": 0}
    return {"ok": 1, "value": q}


def mul_div_ceil(a: int, b: int, d: int) -> dict[str, int]:
    """Return ceil((a * b) / d) if d > 0 and result fits in uint64, else refuse."""
    if d == 0:
        return {"ok": 0, "value": 0}
    q, r = divmod(a * b, d)
    res = q + (1 if r != 0 else 0)
    if res > UINT64_MAX:
        return {"ok": 0, "value": 0}
    return {"ok": 1, "value": res}


def clamp(x: int, lo: int, hi: int) -> dict[str, int]:
    """Clamp x to [lo, hi]; refuse if lo > hi."""
    if lo > hi:
        return {"ok": 0, "value": 0}
    if x < lo:
        return {"ok": 1, "value": lo}
    if x > hi:
        return {"ok": 1, "value": hi}
    return {"ok": 1, "value": x}


def fee_split_bps(amount: int, bps: int) -> dict[str, int]:
    """Split amount into fee = floor(amount*bps/10000) and net = amount - fee; refuse bps > 10000."""
    if bps > BPS_DENOM:
        return {"ok": 0, "fee": 0, "net": 0}
    fee = (amount * bps) // BPS_DENOM
    net = amount - fee
    return {"ok": 1, "fee": fee, "net": net}


def sum_rows(n: int) -> dict[str, int]:
    """Bounded loop summing row(i) = ((i + 1) * 37) ^ ((i * i) + 11) for i in 0..n-1.

    Refuses if n > SUM_ROWS_CAP (64).
    """
    if n > SUM_ROWS_CAP:
        return {"ok": 0, "value": 0}
    total = 0
    for i in range(n):
        row = ((i + 1) * 37) ^ ((i * i) + 11)
        total += row
    assert total <= UINT64_MAX
    return {"ok": 1, "value": total}


KERNELS = {
    "checked_add": (2, checked_add),
    "mul_div_floor": (3, mul_div_floor),
    "mul_div_ceil": (3, mul_div_ceil),
    "clamp": (3, clamp),
    "fee_split_bps": (2, fee_split_bps),
    "sum_rows": (1, sum_rows),
}

KERNEL_ORDER = [
    "checked_add",
    "mul_div_floor",
    "mul_div_ceil",
    "clamp",
    "fee_split_bps",
    "sum_rows",
]


def format_expected_line(kernel: str, inputs: list[int], out: dict[str, int]) -> str:
    """Format canonical line matching C harness output: `kernel inputs... -> outputs...`."""
    in_str = " ".join(str(x) for x in inputs)
    if kernel == "fee_split_bps":
        out_str = f"ok={out['ok']} fee={out['fee']} net={out['net']}"
    else:
        out_str = f"ok={out['ok']} value={out['value']}"
    return f"{kernel} {in_str} -> {out_str}"


def build_fixtures() -> dict[str, Any]:
    """Build synthetic boundary and representative test vectors for all kernels."""
    M = UINT64_MAX
    HALF = 1 << 63

    raw_cases: list[tuple[str, list[int], str]] = [
        # --- checked_add ---
        ("checked_add", [0, 0], "zero plus zero"),
        ("checked_add", [0, 1], "zero plus one"),
        ("checked_add", [1, 0], "one plus zero"),
        ("checked_add", [1, 1], "one plus one"),
        ("checked_add", [123456789, 987654321], "typical mid-range sum"),
        ("checked_add", [M, 0], "UINT64_MAX plus zero"),
        ("checked_add", [0, M], "zero plus UINT64_MAX"),
        ("checked_add", [M - 1, 1], "exact UINT64_MAX boundary"),
        ("checked_add", [M, 1], "overflow by 1"),
        ("checked_add", [1, M], "overflow by 1 symmetric"),
        ("checked_add", [HALF, HALF - 1], "2^63 + (2^63 - 1) exact max"),
        ("checked_add", [HALF, HALF], "2^63 + 2^63 overflow"),
        ("checked_add", [M, M], "UINT64_MAX + UINT64_MAX overflow"),

        # --- mul_div_floor ---
        ("mul_div_floor", [0, 0, 1], "zero numerator"),
        ("mul_div_floor", [0, M, 1], "zero times max"),
        ("mul_div_floor", [1, 1, 1], "unit exact"),
        ("mul_div_floor", [1, 1, 0], "refuse divisor zero"),
        ("mul_div_floor", [0, 0, 0], "refuse divisor zero with zero numerator"),
        ("mul_div_floor", [10, 20, 5], "exact division"),
        ("mul_div_floor", [7, 3, 4], "remainder 1 (21 / 4)"),
        ("mul_div_floor", [7, 3, 5], "remainder 1 (21 / 5)"),
        ("mul_div_floor", [10, 20, 3], "remainder d-1 (200 / 3, rem 2)"),
        ("mul_div_floor", [7, 3, 22], "quotient 0, remainder d-1 (21 / 22)"),
        ("mul_div_floor", [100, 100, 99], "10000 / 99, remainder 1"),
        ("mul_div_floor", [100, 100, 101], "10000 / 101, remainder 1"),
        ("mul_div_floor", [M, 1, 1], "UINT64_MAX exact"),
        ("mul_div_floor", [M, M, M], "128-bit intermediate exact UINT64_MAX"),
        ("mul_div_floor", [M, 2, 2], "128-bit intermediate exact (M*2)/2"),
        ("mul_div_floor", [M, 1, 7], "UINT64_MAX / 7, remainder 1"),
        ("mul_div_floor", [M, 6, 7], "128-bit intermediate, remainder d-1 (6)"),
        ("mul_div_floor", [M - 1, M - 1, M - 2], "floor == UINT64_MAX with remainder 1"),
        ("mul_div_floor", [M, 2, 1], "refuse quotient overflow (M*2)/1"),
        ("mul_div_floor", [M, M, M - 1], "refuse quotient overflow M+1"),

        # --- mul_div_ceil ---
        ("mul_div_ceil", [0, 0, 1], "zero numerator"),
        ("mul_div_ceil", [0, M, 1], "zero times max"),
        ("mul_div_ceil", [1, 1, 1], "unit exact"),
        ("mul_div_ceil", [1, 1, 0], "refuse divisor zero"),
        ("mul_div_ceil", [0, 0, 0], "refuse divisor zero with zero numerator"),
        ("mul_div_ceil", [10, 20, 5], "exact division"),
        ("mul_div_ceil", [7, 3, 4], "remainder 1 rounds up (21 / 4)"),
        ("mul_div_ceil", [7, 3, 5], "remainder 1 rounds up (21 / 5)"),
        ("mul_div_ceil", [10, 20, 3], "remainder d-1 rounds up (200 / 3, rem 2)"),
        ("mul_div_ceil", [7, 3, 22], "quotient 0, remainder d-1 rounds up to 1"),
        ("mul_div_ceil", [100, 100, 99], "10000 / 99, remainder 1 rounds up"),
        ("mul_div_ceil", [100, 100, 101], "10000 / 101, remainder 1 rounds up"),
        ("mul_div_ceil", [M, 1, 1], "UINT64_MAX exact"),
        ("mul_div_ceil", [M, M, M], "128-bit intermediate exact UINT64_MAX"),
        ("mul_div_ceil", [M, 2, 2], "128-bit intermediate exact (M*2)/2"),
        ("mul_div_ceil", [M, 1, 7], "UINT64_MAX / 7, remainder 1 rounds up"),
        ("mul_div_ceil", [M, 6, 7], "128-bit intermediate, remainder d-1 rounds up"),
        ("mul_div_ceil", [M - 1, M - 1, M - 2], "refuse ceil overflow (floor==UINT64_MAX, rem 1)"),
        ("mul_div_ceil", [M, 2, 1], "refuse quotient overflow (M*2)/1"),
        ("mul_div_ceil", [M, M, M - 1], "refuse quotient overflow M+1"),

        # --- clamp ---
        ("clamp", [0, 0, 0], "all zero"),
        ("clamp", [5, 10, 20], "below lower bound"),
        ("clamp", [10, 10, 20], "at lower bound"),
        ("clamp", [15, 10, 20], "strictly inside bounds"),
        ("clamp", [20, 10, 20], "at upper bound"),
        ("clamp", [25, 10, 20], "above upper bound"),
        ("clamp", [0, 1, M], "below at zero"),
        ("clamp", [M, 0, M - 1], "above at UINT64_MAX"),
        ("clamp", [M, 0, M], "at UINT64_MAX upper bound"),
        ("clamp", [42, 42, 42], "point range lo == hi"),
        ("clamp", [10, 20, 10], "refuse inverted bounds lo > hi"),
        ("clamp", [0, M, 0], "refuse extreme inverted bounds"),

        # --- fee_split_bps ---
        ("fee_split_bps", [0, 0], "zero amount, 0 bps"),
        ("fee_split_bps", [0, 10000], "zero amount, 10000 bps"),
        ("fee_split_bps", [1, 0], "unit amount, 0 bps"),
        ("fee_split_bps", [1, 1], "unit amount, 1 bps rounds fee to 0"),
        ("fee_split_bps", [1, 9999], "unit amount, 9999 bps remainder d-1"),
        ("fee_split_bps", [1, 10000], "unit amount, 10000 bps full fee"),
        ("fee_split_bps", [9999, 1], "9999 * 1 bps remainder d-1 -> fee 0"),
        ("fee_split_bps", [10000, 1], "10000 * 1 bps exact -> fee 1"),
        ("fee_split_bps", [10001, 1], "10001 * 1 bps remainder 1 -> fee 1"),
        ("fee_split_bps", [10000, 9999], "10000 * 9999 bps exact"),
        ("fee_split_bps", [10000, 10000], "10000 * 10000 bps exact"),
        ("fee_split_bps", [1_000_000, 250], "typical 2.5% fee"),
        ("fee_split_bps", [M, 0], "UINT64_MAX, 0 bps"),
        ("fee_split_bps", [M, 1], "UINT64_MAX, 1 bps (128-bit intermediate)"),
        ("fee_split_bps", [M, 9999], "UINT64_MAX, 9999 bps (128-bit intermediate)"),
        ("fee_split_bps", [M, 10000], "UINT64_MAX, 10000 bps full fee"),
        ("fee_split_bps", [10000, 10001], "refuse bps == 10001"),
        ("fee_split_bps", [0, 10001], "refuse bps == 10001 with zero amount"),
        ("fee_split_bps", [M, M], "refuse bps == UINT64_MAX"),

        # --- sum_rows ---
        ("sum_rows", [0], "n = 0 empty loop"),
        ("sum_rows", [1], "n = 1"),
        ("sum_rows", [4], "n = 4"),
        ("sum_rows", [8], "n = 8"),
        ("sum_rows", [16], "n = 16"),
        ("sum_rows", [32], "n = 32"),
        ("sum_rows", [SUM_ROWS_CAP], "n = cap (64)"),
        ("sum_rows", [SUM_ROWS_CAP + 1], "refuse n = cap + 1 (65)"),
        ("sum_rows", [M], "refuse n = UINT64_MAX"),
    ]

    vectors: list[dict[str, Any]] = []
    counts: dict[str, int] = {k: 0 for k in KERNEL_ORDER}
    for idx, (kernel, inputs, note) in enumerate(raw_cases):
        arity, fn = KERNELS[kernel]
        if len(inputs) != arity:
            raise ValueError(f"Bad arity for {kernel}: expected {arity}, got {len(inputs)}")
        for v in inputs:
            if not (0 <= v <= UINT64_MAX):
                raise ValueError(f"Input out of uint64 range: {v}")
        expected = fn(*inputs)
        counts[kernel] += 1
        vectors.append({
            "id": f"{kernel}_{counts[kernel]:02d}",
            "kernel": kernel,
            "inputs": inputs,
            "expected": expected,
            "note": note,
        })

    return {
        "schema": "pl04-toy-kernel-fixtures/v1",
        "generated_by": "oracle.py",
        "constants": {
            "uint64_max": UINT64_MAX,
            "bps_denom": BPS_DENOM,
            "sum_rows_cap": SUM_ROWS_CAP,
            "sum_rows_formula": "sum_{i=0}^{n-1} (((i + 1) * 37) ^ ((i * i) + 11))",
        },
        "counts_per_kernel": counts,
        "total_vectors": len(vectors),
        "vectors": vectors,
    }


def generate_fixtures(out_path: Path) -> None:
    data = build_fixtures()
    out_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def verify_binary(binary_path: Path, fixtures_path: Path) -> tuple[bool, list[str]]:
    """Run C binary against fixtures_path and compare every output line against
    both fixtures.json expected outputs and live Python oracle recomputation.
    """
    errors: list[str] = []
    data = json.loads(fixtures_path.read_text(encoding="utf-8"))
    vectors = data.get("vectors", [])
    if not vectors:
        return False, ["No vectors found in fixtures file."]

    proc = subprocess.run(
        [str(binary_path), "run", str(fixtures_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        errors.append(
            f"C binary exited nonzero ({proc.returncode}): stderr={proc.stderr.strip()!r}"
        )
        return False, errors

    actual_lines = [line for line in proc.stdout.splitlines() if line.strip() != ""]
    if len(actual_lines) != len(vectors):
        errors.append(
            f"Line count mismatch: expected {len(vectors)} lines, got {len(actual_lines)}"
        )
        return False, errors

    for i, (vec, actual_line) in enumerate(zip(vectors, actual_lines)):
        kernel = vec["kernel"]
        inputs = vec["inputs"]
        expected_from_file = vec["expected"]

        if kernel not in KERNELS:
            errors.append(f"Vector {i}: unknown kernel {kernel!r}")
            continue

        arity, fn = KERNELS[kernel]
        if len(inputs) != arity:
            errors.append(f"Vector {i} ({vec.get('id')}): wrong arity")
            continue

        oracle_out = fn(*inputs)
        expected_line_file = format_expected_line(kernel, inputs, expected_from_file)
        expected_line_oracle = format_expected_line(kernel, inputs, oracle_out)

        if actual_line != expected_line_file:
            errors.append(
                f"Vector {i} ({vec.get('id')}) C vs fixtures.json mismatch:\n"
                f"  expected(file): {expected_line_file}\n"
                f"  actual(C):      {actual_line}"
            )
        if actual_line != expected_line_oracle:
            errors.append(
                f"Vector {i} ({vec.get('id')}) C vs oracle.py mismatch:\n"
                f"  expected(oracle): {expected_line_oracle}\n"
                f"  actual(C):        {actual_line}"
            )

    return len(errors) == 0, errors


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("Usage: oracle.py generate [fixtures.json] | verify <c_binary> [fixtures.json]", file=sys.stderr)
        return 2

    cmd = argv[1]
    default_fixtures = Path(__file__).resolve().parent / "fixtures.json"

    if cmd == "generate":
        out_path = Path(argv[2]) if len(argv) >= 3 else default_fixtures
        generate_fixtures(out_path)
        data = json.loads(out_path.read_text(encoding="utf-8"))
        print(f"Generated {out_path} with {data['total_vectors']} vectors: {data['counts_per_kernel']}")
        return 0

    if cmd == "verify":
        if len(argv) < 3:
            print("Usage: oracle.py verify <c_binary> [fixtures.json]", file=sys.stderr)
            return 2
        binary_path = Path(argv[2])
        fixtures_path = Path(argv[3]) if len(argv) >= 4 else default_fixtures
        ok, errors = verify_binary(binary_path, fixtures_path)
        if not ok:
            print(f"VERIFICATION FAILED ({len(errors)} error(s)):", file=sys.stderr)
            for err in errors[:20]:
                print(err, file=sys.stderr)
            return 1
        data = json.loads(fixtures_path.read_text(encoding="utf-8"))
        print(f"VERIFICATION PASSED: {data['total_vectors']} vectors matched ({binary_path.name})")
        return 0

    print(f"Unknown command: {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
