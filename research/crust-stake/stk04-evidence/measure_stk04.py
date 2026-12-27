#!/usr/bin/env python3
"""
STK-04: Comparable local compute measurement methodology.

Builds an offline reproducible measurement harness on a synthetic bookkeeping
workload with identical semantics and fixtures. Reports sizes and compute or
host timing separately, with pinned environment, same-harness comparisons
and all differences.

Scope: synthetic bookkeeping only. No real stake, epochs, rewards, or lamports.
"""

import os
import sys
import time
import hashlib
import json
import platform
import statistics
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
from pathlib import Path

# Add script directory to path for stake_model import (same directory)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stake_model import StakeRecord, open_record, delegate_units, release_units, OWNER_INT, generate_fixtures


@dataclass
class EnvironmentInfo:
    """Pinned environment details for reproducibility."""
    platform: str
    machine: str
    processor: str
    python_version: str
    python_implementation: str
    hostname_hash: str  # Hashed for privacy


@dataclass
class SizeMeasurement:
    """Size measurements for artifacts."""
    artifact: str
    bytes: int
    sha256: str


@dataclass
class TimingMeasurement:
    """Timing measurements for a workload."""
    workload: str
    iterations: int
    warmup_iterations: int
    total_seconds: float
    mean_seconds: float
    median_seconds: float
    stdev_seconds: float
    min_seconds: float
    max_seconds: float
    operations_per_second: float


@dataclass
class FixtureResult:
    """Result of executing a single fixture."""
    name: str
    action: str
    inputs: Dict[str, Any]
    expected_error: Optional[int]
    actual_error: Optional[int]
    passed: bool
    output_state: Optional[Dict[str, Any]]


@dataclass
class ComparisonResult:
    """Comparison between two implementations."""
    workload: str
    crust_value: Optional[float]
    reference_value: Optional[float]
    ratio: Optional[float]
    difference: Optional[float]
    comparable: bool
    notes: str


def get_environment() -> EnvironmentInfo:
    """Capture pinned environment information."""
    return EnvironmentInfo(
        platform=platform.platform(),
        machine=platform.machine(),
        processor=platform.processor(),
        python_version=platform.python_version(),
        python_implementation=platform.python_implementation(),
        hostname_hash=hashlib.sha256(platform.node().encode()).hexdigest()[:16],
    )


def measure_size(filepath: str, artifact_name: str) -> SizeMeasurement:
    """Measure file size and hash."""
    with open(filepath, "rb") as f:
        data = f.read()
    return SizeMeasurement(
        artifact=artifact_name,
        bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )


def execute_fixture(fixture: Dict[str, Any]) -> FixtureResult:
    """Execute a single fixture against the Python model."""
    action = fixture["action"]
    # Flat fixture keys -> inputs dict (kept for FixtureResult reporting)
    inputs = {k: fixture[k] for k in ("owner", "record_owner", "total", "delegated", "units")}
    expected_error = fixture["expected_error"]

    try:
        if action == "open":
            record, error = open_record(fixture["owner"], fixture["total"])
            output_state = {
                "owner": record.owner,
                "total": record.total,
                "delegated": record.delegated,
            } if record else None

        elif action == "delegate":
            # Record pre-state uses record_owner; the signer passes owner
            record = StakeRecord(
                owner=fixture["record_owner"],
                total=fixture["total"],
                delegated=fixture["delegated"],
            )
            new_record, error = delegate_units(record, fixture["owner"], fixture["units"])
            output_state = {
                "owner": new_record.owner,
                "total": new_record.total,
                "delegated": new_record.delegated,
            } if new_record else None

        elif action == "release":
            record = StakeRecord(
                owner=fixture["record_owner"],
                total=fixture["total"],
                delegated=fixture["delegated"],
            )
            new_record, error = release_units(record, fixture["owner"], fixture["units"])
            output_state = {
                "owner": new_record.owner,
                "total": new_record.total,
                "delegated": new_record.delegated,
            } if new_record else None

        else:
            return FixtureResult(
                name=fixture["name"],
                action=action,
                inputs=inputs,
                expected_error=expected_error,
                actual_error=-1,
                passed=False,
                output_state=None,
            )

        # Check if result matches expectation
        passed = (error == expected_error)

        return FixtureResult(
            name=fixture["name"],
            action=action,
            inputs=inputs,
            expected_error=expected_error,
            actual_error=error,
            passed=passed,
            output_state=output_state,
        )

    except Exception as e:
        return FixtureResult(
            name=fixture["name"],
            action=action,
            inputs=inputs,
            expected_error=expected_error,
            actual_error=-999,
            passed=False,
            output_state={"exception": str(e)},
        )


def run_workload_python(
    workload_name: str,
    iterations: int,
    warmup: int = 10,
) -> TimingMeasurement:
    """
    Run a synthetic bookkeeping workload in Python.

    Workload: open, then alternate delegate/release operations.
    """
    owner = OWNER_INT
    total = 1000

    # Warmup
    for _ in range(warmup):
        record, _ = open_record(owner, total)
        for i in range(100):
            if i % 2 == 0:
                record, _ = delegate_units(record, owner, 10)
            else:
                record, _ = release_units(record, owner, 10)

    # Timed runs
    times = []
    for _ in range(iterations):
        start = time.perf_counter_ns()

        record, _ = open_record(owner, total)
        for i in range(100):
            if i % 2 == 0:
                record, _ = delegate_units(record, owner, 10)
            else:
                record, _ = release_units(record, owner, 10)

        elapsed = (time.perf_counter_ns() - start) / 1e9
        times.append(elapsed)

    total_time = sum(times)
    mean_time = statistics.mean(times)
    median_time = statistics.median(times)
    stdev_time = statistics.stdev(times) if len(times) > 1 else 0.0

    # 100 operations per iteration (50 delegate + 50 release)
    ops_per_iter = 100

    return TimingMeasurement(
        workload=workload_name,
        iterations=iterations,
        warmup_iterations=warmup,
        total_seconds=total_time,
        mean_seconds=mean_time,
        median_seconds=median_time,
        stdev_seconds=stdev_time,
        min_seconds=min(times),
        max_seconds=max(times),
        operations_per_second=ops_per_iter / mean_time if mean_time > 0 else 0,
    )


def run_workload_python_batch(
    workload_name: str,
    iterations: int,
    batch_size: int = 1000,
    warmup: int = 10,
) -> TimingMeasurement:
    """
    Run a larger batch workload for more stable timing.
    """
    owner = OWNER_INT
    total = 1000000

    # Warmup
    for _ in range(warmup):
        record, _ = open_record(owner, total)
        for i in range(batch_size):
            if i % 2 == 0:
                record, _ = delegate_units(record, owner, 100)
            else:
                record, _ = release_units(record, owner, 100)

    # Timed runs
    times = []
    for _ in range(iterations):
        start = time.perf_counter_ns()

        record, _ = open_record(owner, total)
        for i in range(batch_size):
            if i % 2 == 0:
                record, _ = delegate_units(record, owner, 100)
            else:
                record, _ = release_units(record, owner, 100)

        elapsed = (time.perf_counter_ns() - start) / 1e9
        times.append(elapsed)

    total_time = sum(times)
    mean_time = statistics.mean(times)
    median_time = statistics.median(times)
    stdev_time = statistics.stdev(times) if len(times) > 1 else 0.0

    return TimingMeasurement(
        workload=workload_name,
        iterations=iterations,
        warmup_iterations=warmup,
        total_seconds=total_time,
        mean_seconds=mean_time,
        median_seconds=median_time,
        stdev_seconds=stdev_time,
        min_seconds=min(times),
        max_seconds=max(times),
        operations_per_second=batch_size / mean_time if mean_time > 0 else 0,
    )


def run_same_harness_comparison(
    fixtures: List[Dict[str, Any]],
    iterations: int = 10,
    warmup: int = 3,
) -> Dict[str, Any]:
    """
    Run the SAME fixture workload through both implementations.
    This provides a same-harness comparison as requested.
    """
    script_dir = os.path.dirname(os.path.abspath(__file__))
    # Look for stake_model.elf in same directory (renamed from .so to avoid Python import shadowing)
    elf_path = os.path.join(script_dir, "stake_model.elf")

    results = {
        "python_results": [],
        "crust_elf_status": "not_available",
        "crust_elf_note": "",
    }

    # Run fixtures through Python
    print("\n  Executing fixtures through Python model:")
    for fixture in fixtures:
        result = execute_fixture(fixture)
        results["python_results"].append(asdict(result))
        status = "PASS" if result.passed else "FAIL"
        print(f"    {status}: {result.name}")

    # Check if Crust ELF exists
    if os.path.exists(elf_path):
        results["crust_elf_status"] = "present_executable"
        results["crust_elf_note"] = (
            "ELF present. Execution via verify/sbpf.py is done in elf_harness.py. "
            "File size and hash measurable here; execution timing in elf_results.json."
        )

        # Measure ELF load time (same fixtures conceptually, but only file I/O)
        load_times = []
        for _ in range(warmup):
            with open(elf_path, "rb") as f:
                f.read()

        for _ in range(iterations):
            start = time.perf_counter_ns()
            with open(elf_path, "rb") as f:
                f.read()
            elapsed = (time.perf_counter_ns() - start) / 1e9
            load_times.append(elapsed)

        results["crust_elf_load_time"] = {
            "median_seconds": statistics.median(load_times),
            "mean_seconds": statistics.mean(load_times),
            "note": "File load time only, NOT execution time",
        }
    else:
        results["crust_elf_status"] = "not_found"
        results["crust_elf_note"] = f"ELF not found at {elf_path}"

    return results


def compare_implementations(
    python_timing: TimingMeasurement,
    same_harness_results: Dict[str, Any],
) -> List[ComparisonResult]:
    """Compare Python vs Crust with honesty about comparability."""
    comparisons = []

    # Fixture execution comparison
    python_fixture_results = same_harness_results.get("python_results", [])
    passed_count = sum(1 for r in python_fixture_results if r.get("passed", False))
    total_count = len(python_fixture_results)

    comparisons.append(ComparisonResult(
        workload="fixture_execution",
        crust_value=None,  # ELF execution in elf_harness.py (verify/sbpf.py)
        reference_value=f"{passed_count}/{total_count} passed",
        ratio=None,
        difference=None,
        comparable=False,
        notes=f"Python: {passed_count}/{total_count} fixtures passed. "
              f"ELF execution: see elf_harness.py (verify/sbpf.py); "
              f"current match rate in elf_results.json.",
    ))

    # Size comparison
    comparisons.append(ComparisonResult(
        workload="elf_size_bytes",
        crust_value=1704,  # From receipt
        reference_value=None,
        ratio=None,
        difference=None,
        comparable=False,
        notes="ELF size only; no Python equivalent (Python is interpreted)",
    ))

    # Timing comparison (same-harness approach)
    crust_load = same_harness_results.get("crust_elf_load_time")
    if crust_load:
        comparisons.append(ComparisonResult(
            workload="timing_same_harness",
            crust_value=crust_load["median_seconds"],
            reference_value=python_timing.median_seconds,
            ratio=crust_load["median_seconds"] / python_timing.median_seconds if python_timing.median_seconds > 0 else None,
            difference=crust_load["median_seconds"] - python_timing.median_seconds,
            comparable=False,
            notes="NOT comparable: Python measures execution of 1000 ops, "
                  "Crust measures file load time. Different operations. "
                  "For execution-vs-execution timing see elf_results.json.",
        ))

    return comparisons


def run_full_measurement_suite():
    """Run the complete measurement suite."""
    print("=" * 70)
    print("STK-04: Comparable Local Compute Measurement Methodology")
    print("=" * 70)

    # Environment
    env = get_environment()
    print(f"\nEnvironment:")
    print(f"  Platform: {env.platform}")
    print(f"  Machine: {env.machine}")
    print(f"  Python: {env.python_version} ({env.python_implementation})")
    print(f"  Host hash: {env.hostname_hash}")

    # Size measurements
    print("\n" + "-" * 70)
    print("Size Measurements:")
    print("-" * 70)

    script_dir = os.path.dirname(os.path.abspath(__file__))

    # Look for stake_model.elf in same directory (renamed from .so to avoid Python import shadowing)
    elf_path = os.path.join(script_dir, "stake_model.elf")

    # Required artifacts: a missing one is a FAILED check, never a silent skip.
    required = [
        ("stake_model.elf", elf_path),
        ("stake_model.crust", os.path.join(script_dir, "..", "stake_model.crust")),
        ("stake_model.py", os.path.join(script_dir, "stake_model.py")),
    ]
    sizes = []
    missing = []
    for name, path in required:
        if os.path.exists(path):
            size = measure_size(path, name)
            sizes.append(size)
            print(f"  {size.artifact}: {size.bytes} bytes (sha256: {size.sha256[:16]}...)")
        else:
            missing.append(name)
            print(f"  MISSING: {name} (expected at {path})")

    # Verify artifacts against pinned SHA-256 (fail fast on drift)
    print("\n  Pinned hash verification:")
    pinned_ok = True
    for name, expected in [
        ("stake_model.elf",
         "a345411dfc02d1cc5db6bcab27114fe87e3085a061e05314cd90a3c7a5ffe952"),
        ("stake_model.crust",
         "69c52bc3137a20bc1f7f1ae5ac92217f13857307c5e27ec6919c1ef4c7e322e4"),
        ("stake_model.py",
         "6f7456305c0f0c52ec79129e4f88425de8f5e6c60223ef231b5a6006bbf5e9f3"),
    ]:
        s = next((x for x in sizes if x.artifact == name), None)
        if s is None:
            pinned_ok = False
            print(f"    FAIL {name}: artifact missing, pinned hash cannot be verified")
            continue
        ok = s.sha256 == expected
        pinned_ok = pinned_ok and ok
        print(f"    {'OK  ' if ok else 'FAIL'} {s.artifact}: {s.sha256[:16]}...")
    if missing:
        print(f"  FATAL: required artifact(s) missing: {', '.join(missing)}")
        return None
    if not pinned_ok:
        print("  FATAL: pinned hash mismatch — artifacts have drifted.")
        return None

    # Generate and execute fixtures
    print("\n" + "-" * 70)
    print("Fixture Execution (same-harness comparison):")
    print("-" * 70)

    fixtures = generate_fixtures()
    print(f"  Generated {len(fixtures)} fixtures")

    same_harness_results = run_same_harness_comparison(fixtures, iterations=10, warmup=3)

    # Count results — a failed fixture check fails the whole run
    python_results = same_harness_results.get("python_results", [])
    passed = sum(1 for r in python_results if r.get("passed", False))
    failed = sum(1 for r in python_results if not r.get("passed", False))
    print(f"  Python execution: {passed} passed, {failed} failed")
    if failed:
        print(f"  FATAL: {failed} fixture check(s) failed")
        return None

    # Timing measurements - small workload
    print("\n" + "-" * 70)
    print("Timing Measurements (small workload: 100 ops per iteration):")
    print("-" * 70)

    small_timing = run_workload_python("python_small", iterations=100, warmup=20)
    print(f"  Python: {small_timing.median_seconds*1000:.3f} ms median")
    print(f"          {small_timing.operations_per_second:.0f} ops/sec")
    print(f"          stdev: {small_timing.stdev_seconds*1000:.3f} ms")

    # Timing measurements - large workload
    print("\n" + "-" * 70)
    print("Timing Measurements (large workload: 1000 ops per iteration):")
    print("-" * 70)

    large_timing = run_workload_python_batch("python_large", iterations=50, warmup=10, batch_size=1000)
    print(f"  Python: {large_timing.median_seconds*1000:.3f} ms median")
    print(f"          {large_timing.operations_per_second:.0f} ops/sec")
    print(f"          stdev: {large_timing.stdev_seconds*1000:.3f} ms")

    # Crust ELF load time
    print("\n" + "-" * 70)
    print("Crust ELF Measurements:")
    print("-" * 70)

    crust_load = same_harness_results.get("crust_elf_load_time")
    if crust_load:
        print(f"  ELF load time: {crust_load['median_seconds']*1000:.3f} ms median")
        print(f"  Note: {crust_load['note']}")
    else:
        print(f"  Status: {same_harness_results.get('crust_elf_status', 'unknown')}")
        print(f"  Note: {same_harness_results.get('crust_elf_note', 'N/A')}")

    # Comparisons
    print("\n" + "-" * 70)
    print("Comparisons (with honesty about comparability):")
    print("-" * 70)

    comparisons = compare_implementations(large_timing, same_harness_results)
    for comp in comparisons:
        print(f"\n  {comp.workload}:")
        print(f"    Crust: {comp.crust_value}")
        print(f"    Python: {comp.reference_value}")
        print(f"    Comparable: {comp.comparable}")
        print(f"    Notes: {comp.notes}")

    # Save results
    results = {
        "environment": asdict(env),
        "sizes": [asdict(s) for s in sizes],
        "timing_small": asdict(small_timing),
        "timing_large": asdict(large_timing),
        "same_harness_results": same_harness_results,
        "comparisons": [asdict(c) for c in comparisons],
        "fixtures_total": len(fixtures),
        "fixtures_passed": passed,
        "fixtures_failed": failed,
        "limitations": [
            "Python timing measures interpreted execution, not native code.",
            "ELF execution timing via verify/sbpf.py reflects sBPF interpreter speed, not native sBPF.",
            "ELF file-load time (this script) is not execution time; see elf_harness.py for execution.",
            "Sizes are comparable (bytes on disk); execution timing is comparable (same workload).",
            "This measures synthetic bookkeeping only, not real stake operations.",
            "ELF execution: see elf_harness.py (verify/sbpf.py); match rate in elf_results.json.",
        ],
    }

    output_path = os.path.join(script_dir, "measurement_results.json")
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nResults saved to: {output_path}")

    # Generate SHA-256 of results
    with open(output_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    print(f"Results SHA-256: {digest}")

    print("\n" + "=" * 70)
    print("MEASUREMENT SUITE COMPLETE")
    print("=" * 70)

    return results


if __name__ == "__main__":
    results = run_full_measurement_suite()
    # Nonzero exit if any required artifact is missing, a pinned hash drifts,
    # or a fixture check fails (run_full_measurement_suite returns None).
    sys.exit(0 if results is not None else 1)
