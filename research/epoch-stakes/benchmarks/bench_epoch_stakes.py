#!/usr/bin/env python3
"""S4 fair local decoder & threshold benchmark (host Python adapter vs. naive reference).

NOTE: Measures local host decode + canonical verify wall-clock and memory on
identical inputs. Explicitly NOT comparable to on-chain SBF Update CU costs.
"""
from __future__ import annotations

import json
from pathlib import Path
import platform
import random
import statistics
import sys
import time
import tracemalloc

HERE = Path(__file__).resolve().parent
PKG_PARENT = HERE.parent
if str(PKG_PARENT) not in sys.path:
    sys.path.insert(0, str(PKG_PARENT))

from epoch_stakes import (  # noqa: E402
    CURRENT_PDA,
    PROGRAM_ID,
    SnapshotContext,
    encode_snapshot,
    reference_verify_snapshot,
    verify_snapshot,
)


def percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    k = int(round((pct / 100.0) * (len(sorted_vals) - 1)))
    return sorted_vals[max(0, min(k, len(sorted_vals) - 1))]


def run_bench(n_entries: int, iterations: int = 30) -> dict[str, object]:
    rng = random.Random(20261231 + n_entries)
    entries = [(rng.randbytes(32), rng.randint(1, 10_000_000_000)) for _ in range(n_entries)]
    raw = encode_snapshot(epoch=800, entries=entries, padding_len=64)
    ctx = SnapshotContext(
        cluster_genesis="bench-genesis-0001",
        slot_kind="current",
        expected_epoch=800,
        account_address=CURRENT_PDA,
        owner_program=PROGRAM_ID,
        provenance_class="synthetic",
    )

    # Cold run
    t0 = time.perf_counter()
    env = verify_snapshot(raw, context=ctx)
    cold_adapter_us = (time.perf_counter() - t0) * 1e6
    assert env.valid

    t0 = time.perf_counter()
    ref_ok, _ = reference_verify_snapshot(raw, ctx)
    cold_ref_us = (time.perf_counter() - t0) * 1e6
    assert ref_ok

    # Warm runs
    adapter_us: list[float] = []
    ref_us: list[float] = []
    tracemalloc.start()
    for _ in range(iterations):
        t0 = time.perf_counter()
        assert verify_snapshot(raw, context=ctx).valid
        adapter_us.append((time.perf_counter() - t0) * 1e6)

        t0 = time.perf_counter()
        assert reference_verify_snapshot(raw, ctx)[0]
        ref_us.append((time.perf_counter() - t0) * 1e6)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    adapter_us.sort()
    ref_us.sort()
    return {
        "n_entries": n_entries,
        "payload_bytes": len(raw),
        "iterations": iterations,
        "adapter_cold_us": round(cold_adapter_us, 2),
        "adapter_median_us": round(statistics.median(adapter_us), 2),
        "adapter_p95_us": round(percentile(adapter_us, 95), 2),
        "adapter_p99_us": round(percentile(adapter_us, 99), 2),
        "reference_cold_us": round(cold_ref_us, 2),
        "reference_median_us": round(statistics.median(ref_us), 2),
        "reference_p95_us": round(percentile(ref_us, 95), 2),
        "reference_p99_us": round(percentile(ref_us, 99), 2),
        "peak_traced_memory_bytes": peak_bytes,
    }


def main() -> int:
    results = {
        "schema": "crust/epoch-stakes-bench/v1",
        "disclaimer": "Local host Python decode+verify timing only; NOT comparable to on-chain SBF Update CU.",
        "platform": platform.platform(),
        "python": platform.python_version(),
        "runs": [run_bench(10, 40), run_bench(100, 30), run_bench(1000, 15)],
        "authorization": False,
    }
    out = HERE / "benchmark-results.json"
    out.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
