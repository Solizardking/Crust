#!/usr/bin/env python3
"""One-command reproducible build, verification, size, instruction-count, and
local runtime measurement harness for PL-04 toy arithmetic kernels.

Usage:
  python3 measure.py [--iters 500000] [--reps 5] [--keep-build]
  python3 measure.py --selftest-symbol-sizes

Outputs:
  - results.json (machine-readable raw measurements + environment)
  - human-readable summary tables to stdout

Verification gate:
  Each optimization build (-O2, -Os) is verified against fixtures.json and
  oracle.py BEFORE any artifact size, instruction count, or benchmark number
  is collected or emitted. If verification fails for a build, NO size or
  runtime numbers are recorded for that build and measure.py exits nonzero.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import platform
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

from oracle import KERNEL_ORDER, verify_binary

OPT_LEVELS = ["-O2", "-Os"]
BASE_CFLAGS = ["-std=c11", "-Wall", "-Wextra", "-Werror"]
DEFAULT_ITERS = 500_000
DEFAULT_REPS = 5
SYMBOL_SIZE_CLASS_IDENTICAL = "identical"
SYMBOL_SIZE_CLASS_CONTEXT_DEPENDENT = "compiler/optimization-context-dependent"


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)


def get_environment(cwd: Path) -> dict[str, Any]:
    gcc_ver = run_cmd(["gcc", "--version"], cwd).stdout.splitlines()
    objdump_ver = run_cmd(["objdump", "--version"], cwd).stdout.splitlines()
    uname_info = platform.uname()

    cpu_model = "unknown"
    cpu_cores = 0
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("model name"):
                if cpu_model == "unknown":
                    cpu_model = line.split(":", 1)[1].strip()
                cpu_cores += 1

    return {
        "gcc_version_line": gcc_ver[0] if gcc_ver else "unknown",
        "objdump_version_line": objdump_ver[0] if objdump_ver else "unknown",
        "python_version": platform.python_version(),
        "uname": {
            "system": uname_info.system,
            "node": uname_info.node,
            "release": uname_info.release,
            "version": uname_info.version,
            "machine": uname_info.machine,
        },
        "cpu_model": cpu_model,
        "logical_cpus": cpu_cores,
    }


def readelf_section_bytes(elf_path: Path, section_name: str, cwd: Path) -> int:
    """Return exact section size in bytes from `readelf -SW`."""
    proc = run_cmd(["readelf", "-SW", str(elf_path)], cwd)
    if proc.returncode != 0:
        raise RuntimeError(f"readelf -SW failed on {elf_path}: {proc.stderr}")
    # Example line:
    #   [ 1] .text             PROGBITS        0000000000000000 000040 0001f4 00  AX  0   0 16
    pattern = re.compile(
        r"^\s*\[\s*\d+\]\s+" + re.escape(section_name) + r"\s+\S+\s+[0-9a-fA-F]+\s+[0-9a-fA-F]+\s+([0-9a-fA-F]+)\b"
    )
    for line in proc.stdout.splitlines():
        m = pattern.match(line)
        if m:
            return int(m.group(1), 16)
    raise RuntimeError(f"Section {section_name!r} not found in {elf_path}")


def berkeley_size(elf_path: Path, cwd: Path) -> dict[str, int]:
    """Return Berkeley `size` columns (text, data, bss, dec)."""
    proc = run_cmd(["size", str(elf_path)], cwd)
    if proc.returncode != 0:
        raise RuntimeError(f"size failed on {elf_path}: {proc.stderr}")
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    if len(lines) < 2:
        raise RuntimeError(f"Unexpected size output for {elf_path}: {proc.stdout}")
    parts = lines[1].split()
    return {
        "text_ro_total": int(parts[0]),
        "data": int(parts[1]),
        "bss": int(parts[2]),
        "dec": int(parts[3]),
    }


def readelf_kernel_symbols(elf_path: Path, cwd: Path) -> dict[str, dict[str, int]]:
    """Return {kernel_name: {addr, size_bytes}} from `readelf -sW`."""
    proc = run_cmd(["readelf", "-sW", str(elf_path)], cwd)
    if proc.returncode != 0:
        raise RuntimeError(f"readelf -sW failed on {elf_path}: {proc.stderr}")
    found: dict[str, dict[str, int]] = {}
    # Num: Value Size Type Bind Vis Ndx Name
    sym_re = re.compile(
        r"^\s*\d+:\s+([0-9a-fA-F]+)\s+(\d+)\s+FUNC\s+\S+\s+\S+\s+\S+\s+(\S+)\s*$"
    )
    for line in proc.stdout.splitlines():
        m = sym_re.match(line)
        if m:
            name = m.group(3)
            if name in KERNEL_ORDER:
                found[name] = {
                    "addr": int(m.group(1), 16),
                    "size_bytes": int(m.group(2)),
                }
    missing = [k for k in KERNEL_ORDER if k not in found]
    if missing:
        raise RuntimeError(f"Missing kernel symbols in {elf_path}: {missing}")
    return found


def count_static_instructions(
    elf_path: Path,
    symbols: dict[str, dict[str, int]],
    cwd: Path,
) -> dict[str, dict[str, int]]:
    """Count static instructions per kernel via `objdump -d --no-show-raw-insn`.

    Counts every decoded instruction inside each kernel's ELF symbol bounds
    [st_value, st_value + st_size), excluding inter-function alignment padding
    outside st_size. Also reports nop instructions within st_size (e.g., loop
    alignment padding emitted by -O2) for full transparency.
    """
    proc = run_cmd(["objdump", "-d", "--no-show-raw-insn", str(elf_path)], cwd)
    if proc.returncode != 0:
        raise RuntimeError(f"objdump -d failed on {elf_path}: {proc.stderr}")

    label_re = re.compile(r"^([0-9a-fA-F]+)\s+<([^>]+)>:\s*$")
    insn_re = re.compile(r"^\s*([0-9a-fA-F]+):\s+(.+?)\s*$")
    nop_re = re.compile(r"^(nop\w*|data16\s+nop\w*|xchg\s+%ax,%ax)\b")

    counts: dict[str, dict[str, int]] = {
        k: {"instructions_total": 0, "instructions_non_nop": 0, "internal_nops": 0}
        for k in KERNEL_ORDER
    }

    current_fn: str | None = None
    for line in proc.stdout.splitlines():
        lm = label_re.match(line)
        if lm:
            name = lm.group(2)
            current_fn = name if name in symbols else None
            continue
        if current_fn is None:
            continue
        im = insn_re.match(line)
        if not im:
            continue
        addr = int(im.group(1), 16)
        mnemonic_str = im.group(2).strip()
        start = symbols[current_fn]["addr"]
        end = start + symbols[current_fn]["size_bytes"]
        if start <= addr < end:
            counts[current_fn]["instructions_total"] += 1
            if nop_re.match(mnemonic_str):
                counts[current_fn]["internal_nops"] += 1
            else:
                counts[current_fn]["instructions_non_nop"] += 1

    for k in KERNEL_ORDER:
        if counts[k]["instructions_total"] == 0:
            raise RuntimeError(f"Zero instructions decoded for {k} in {elf_path}")
    return counts


def run_benchmark_reps(
    binary_path: Path,
    fixtures_path: Path,
    iters: int,
    reps: int,
    cwd: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run `./kernels bench <iters> <fixtures>` `reps` times and aggregate median/min/max."""
    per_kernel_raw: dict[str, list[dict[str, Any]]] = {k: [] for k in KERNEL_ORDER}
    sum_rows_raw: dict[str, list[dict[str, Any]]] = {}

    bench_re = re.compile(
        r"^bench\s+(\S+)\s+ops=(\d+)\s+checksum=(0x[0-9a-fA-F]+)\s+elapsed_ns=(\d+)\s+ns_per_op=([0-9.]+)$"
    )
    sr_re = re.compile(
        r"^bench_sum_rows\s+n=(\d+)\s+ops=(\d+)\s+checksum=(0x[0-9a-fA-F]+)\s+elapsed_ns=(\d+)\s+ns_per_op=([0-9.]+)$"
    )

    for rep in range(reps):
        proc = run_cmd([str(binary_path), "bench", str(iters), str(fixtures_path)], cwd)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Benchmark rep {rep + 1} failed ({binary_path.name}): {proc.stderr}"
            )
        seen_k = set()
        for line in proc.stdout.splitlines():
            m = bench_re.match(line.strip())
            if m:
                kname = m.group(1)
                seen_k.add(kname)
                per_kernel_raw[kname].append({
                    "ops": int(m.group(2)),
                    "checksum": m.group(3),
                    "elapsed_ns": int(m.group(4)),
                    "ns_per_op": float(m.group(5)),
                })
                continue
            sm = sr_re.match(line.strip())
            if sm:
                n_key = f"n={sm.group(1)}"
                sum_rows_raw.setdefault(n_key, []).append({
                    "n": int(sm.group(1)),
                    "ops": int(sm.group(2)),
                    "checksum": sm.group(3),
                    "elapsed_ns": int(sm.group(4)),
                    "ns_per_op": float(sm.group(5)),
                })
        if seen_k != set(KERNEL_ORDER):
            raise RuntimeError(f"Benchmark rep {rep + 1} missing kernels: {set(KERNEL_ORDER) - seen_k}")

    def summarize(raw_map: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, samples in raw_map.items():
            checksums = {s["checksum"] for s in samples}
            if len(checksums) != 1:
                raise RuntimeError(f"Non-deterministic bench checksum for {key}: {checksums}")
            ns_vals = [s["ns_per_op"] for s in samples]
            out[key] = {
                "ops_per_rep": samples[0]["ops"],
                "checksum": samples[0]["checksum"],
                "median_ns_per_op": round(statistics.median(ns_vals), 4),
                "min_ns_per_op": round(min(ns_vals), 4),
                "max_ns_per_op": round(max(ns_vals), 4),
                "reps_ns_per_op": [round(v, 4) for v in ns_vals],
                "reps_elapsed_ns": [s["elapsed_ns"] for s in samples],
            }
        return out

    return summarize(per_kernel_raw), summarize(sum_rows_raw)


def classify_symbol_size(isolated_bytes: int, linked_bytes: int) -> dict[str, Any]:
    """Compare isolated (`kernels_only.o`) vs linked executable symbol sizes.

    Isolated-vs-linked ELF symbol size differences (e.g., GCC 14.2.0 emitting
    100 B in kernels_only.o vs 116 B in the linked executable for sum_rows)
    reflect compiler/optimization context rather than a correctness failure.
    Both sizes are reported separately alongside their delta and classification;
    `symbol_text_bytes` is preserved equal to the isolated size for backward
    compatibility.
    """
    delta = linked_bytes - isolated_bytes
    classification = (
        SYMBOL_SIZE_CLASS_IDENTICAL
        if delta == 0
        else SYMBOL_SIZE_CLASS_CONTEXT_DEPENDENT
    )
    return {
        "symbol_text_bytes": isolated_bytes,
        "symbol_text_bytes_isolated": isolated_bytes,
        "symbol_text_bytes_linked": linked_bytes,
        "symbol_size_delta_bytes": delta,
        "symbol_size_classification": classification,
    }


def build_per_kernel_metrics(
    syms_konly: dict[str, dict[str, int]],
    syms_bin: dict[str, dict[str, int]],
    insns: dict[str, dict[str, int]],
    bench_kernels: dict[str, Any],
) -> dict[str, Any]:
    """Assemble per-kernel metrics reporting isolated and linked symbol sizes."""
    per_kernel: dict[str, Any] = {}
    for k in KERNEL_ORDER:
        size_info = classify_symbol_size(
            isolated_bytes=syms_konly[k]["size_bytes"],
            linked_bytes=syms_bin[k]["size_bytes"],
        )
        per_kernel[k] = {
            **size_info,
            "instructions_total": insns[k]["instructions_total"],
            "instructions_non_nop": insns[k]["instructions_non_nop"],
            "internal_nops": insns[k]["internal_nops"],
            "bench": bench_kernels[k],
        }
    return per_kernel


def measure_build(
    opt: str,
    base_dir: Path,
    build_dir: Path,
    fixtures_path: Path,
    iters: int,
    reps: int,
) -> dict[str, Any]:
    tag = opt.lstrip("-")
    bin_rel = Path(build_dir.name) / f"kernels_{tag}"
    obj_rel = Path(build_dir.name) / f"kernels_{tag}.o"
    konly_rel = Path(build_dir.name) / f"kernels_only_{tag}.o"

    bin_path = base_dir / bin_rel
    obj_path = base_dir / obj_rel
    konly_path = base_dir / konly_rel

    compile_bin_cmd = ["gcc", *BASE_CFLAGS, opt, "-o", str(bin_rel), "kernels.c"]
    compile_obj_cmd = ["gcc", *BASE_CFLAGS, opt, "-c", "-o", str(obj_rel), "kernels.c"]
    compile_konly_cmd = [
        "gcc", *BASE_CFLAGS, opt, "-DKERNELS_ONLY", "-c", "-o", str(konly_rel), "kernels.c"
    ]

    result: dict[str, Any] = {
        "opt_flag": opt,
        "compile_commands": {
            "binary": " ".join(compile_bin_cmd),
            "object": " ".join(compile_obj_cmd),
            "kernels_only_object": " ".join(compile_konly_cmd),
        },
        "verified": False,
        "verification_errors": [],
    }

    # 1. Compile executable binary
    cp = run_cmd(compile_bin_cmd, base_dir)
    if cp.returncode != 0:
        result["verification_errors"] = [f"gcc binary build failed: {cp.stderr.strip()}"]
        return result

    # 2. MANDATORY VERIFICATION GATE — no size/runtime numbers if this fails
    ok, errors = verify_binary(bin_path, fixtures_path)
    if not ok:
        result["verified"] = False
        result["verification_errors"] = errors
        return result

    result["verified"] = True

    # 3. Compile object files (-c full and -DKERNELS_ONLY -c isolated kernels)
    for label, cmd in [("object", compile_obj_cmd), ("kernels_only_object", compile_konly_cmd)]:
        ocp = run_cmd(cmd, base_dir)
        if ocp.returncode != 0:
            raise RuntimeError(f"gcc {label} build failed: {ocp.stderr.strip()}")

    # 4. Measure whole-artifact sizes
    sizes = {
        "binary_file_bytes": bin_path.stat().st_size,
        "binary_text_section_bytes": readelf_section_bytes(bin_path, ".text", base_dir),
        "binary_berkeley_size": berkeley_size(bin_path, base_dir),
        "full_object_file_bytes": obj_path.stat().st_size,
        "full_object_text_section_bytes": readelf_section_bytes(obj_path, ".text", base_dir),
        "full_object_berkeley_size": berkeley_size(obj_path, base_dir),
        "kernels_only_object_file_bytes": konly_path.stat().st_size,
        "kernels_only_text_section_bytes": readelf_section_bytes(konly_path, ".text", base_dir),
        "kernels_only_berkeley_size": berkeley_size(konly_path, base_dir),
    }
    result["artifact_sizes"] = sizes

    # 5. Per-kernel symbol sizes (isolated vs linked) and static instruction counts
    syms_konly = readelf_kernel_symbols(konly_path, base_dir)
    syms_bin = readelf_kernel_symbols(bin_path, base_dir)
    insns = count_static_instructions(konly_path, syms_konly, base_dir)

    # 6. Run benchmark repetitions
    bench_kernels, bench_sum_rows = run_benchmark_reps(
        bin_path, fixtures_path, iters=iters, reps=reps, cwd=base_dir
    )

    result["per_kernel"] = build_per_kernel_metrics(
        syms_konly, syms_bin, insns, bench_kernels
    )
    result["sum_rows_scaling"] = bench_sum_rows
    return result


def print_summary(results: dict[str, Any]) -> None:
    env = results["environment"]
    print(f"Environment: {env['gcc_version_line']} | Python {env['python_version']} | {env['cpu_model']}")
    print(f"Fixtures: {results['fixtures_total_vectors']} vectors ({results['fixtures_counts_per_kernel']})")
    print()

    print("=== Artifact Sizes (bytes) ===")
    hdr = f"{'Build':<6} {'Verified':<8} {'BinFile':>9} {'Bin.text':>9} {'FullObj':>9} {'Obj.text':>9} {'KOnlyObj':>9} {'KOnly.text':>10}"
    print(hdr)
    print("-" * len(hdr))
    for opt in OPT_LEVELS:
        b = results["builds"][opt]
        if not b["verified"]:
            print(f"{opt:<6} {'FAIL':<8} {'(suppressed by verification gate)'}")
            continue
        s = b["artifact_sizes"]
        print(
            f"{opt:<6} {'PASS':<8} "
            f"{s['binary_file_bytes']:>9} {s['binary_text_section_bytes']:>9} "
            f"{s['full_object_file_bytes']:>9} {s['full_object_text_section_bytes']:>9} "
            f"{s['kernels_only_object_file_bytes']:>9} {s['kernels_only_text_section_bytes']:>10}"
        )
    print()

    for opt in OPT_LEVELS:
        b = results["builds"][opt]
        print(f"=== Per-Kernel Metrics ({opt}) ===")
        if not b["verified"]:
            print("  VERIFICATION FAILED — no metrics reported.")
            continue
        khdr = (
            f"{'Kernel':<15} {'IsoB':>5} {'LnkB':>5} {'Delta':>6} {'Insns':>6} {'NonNop':>7} "
            f"{'Med ns/op':>10} {'Min':>8} {'Max':>8} {'Checksum':>18}  {'SizeClass'}"
        )
        print(khdr)
        print("-" * (len(khdr) + 2))
        for k in KERNEL_ORDER:
            pk = b["per_kernel"][k]
            bm = pk["bench"]
            iso_b = pk.get("symbol_text_bytes_isolated", pk["symbol_text_bytes"])
            lnk_b = pk.get("symbol_text_bytes_linked", iso_b)
            delta_b = pk.get("symbol_size_delta_bytes", lnk_b - iso_b)
            size_cls = pk.get(
                "symbol_size_classification",
                SYMBOL_SIZE_CLASS_IDENTICAL if delta_b == 0 else SYMBOL_SIZE_CLASS_CONTEXT_DEPENDENT,
            )
            print(
                f"{k:<15} {iso_b:>5} {lnk_b:>5} {delta_b:>+6} {pk['instructions_total']:>6} "
                f"{pk['instructions_non_nop']:>7} {bm['median_ns_per_op']:>10.4f} "
                f"{bm['min_ns_per_op']:>8.4f} {bm['max_ns_per_op']:>8.4f} {bm['checksum']:>18}  {size_cls}"
            )
        print("  sum_rows scaling (fixed n):")
        for n_key in ["n=1", "n=4", "n=8", "n=16"]:
            sr = b["sum_rows_scaling"][n_key]
            print(
                f"    {n_key:<5} med={sr['median_ns_per_op']:.4f} ns/op "
                f"(min={sr['min_ns_per_op']:.4f}, max={sr['max_ns_per_op']:.4f}, checksum={sr['checksum']})"
            )
        print()


def selftest_symbol_sizes() -> int:
    """Offline regression self-test for isolated vs linked symbol size reporting.

    Covers:
      1. Synthetic GCC 14.2.0 sum_rows divergence (100 B isolated vs 116 B linked):
         must not raise, reports both sizes separately, delta=+16, backward-compat
         symbol_text_bytes=100, classification="compiler/optimization-context-dependent".
      2. Negative delta (116 B isolated vs 100 B linked): delta=-16, context-dependent.
      3. Equal sizes (100 B vs 100 B): delta=0, classification="identical".
      4. Full 6-kernel assembly + print_summary rendering with sum_rows 100 vs 116
         and all other kernels equal.
    """
    # Case 1: GCC 14.2.0 sum_rows regression (100 B isolated vs 116 B linked)
    diff_pos = classify_symbol_size(100, 116)
    assert diff_pos["symbol_text_bytes"] == 100, diff_pos
    assert diff_pos["symbol_text_bytes_isolated"] == 100, diff_pos
    assert diff_pos["symbol_text_bytes_linked"] == 116, diff_pos
    assert diff_pos["symbol_size_delta_bytes"] == 16, diff_pos
    assert diff_pos["symbol_size_classification"] == SYMBOL_SIZE_CLASS_CONTEXT_DEPENDENT, diff_pos

    # Case 2: Negative delta (linked smaller than isolated)
    diff_neg = classify_symbol_size(116, 100)
    assert diff_neg["symbol_text_bytes"] == 116, diff_neg
    assert diff_neg["symbol_text_bytes_isolated"] == 116, diff_neg
    assert diff_neg["symbol_text_bytes_linked"] == 100, diff_neg
    assert diff_neg["symbol_size_delta_bytes"] == -16, diff_neg
    assert diff_neg["symbol_size_classification"] == SYMBOL_SIZE_CLASS_CONTEXT_DEPENDENT, diff_neg

    # Case 3: Equal sizes (GCC 13.3.0 baseline)
    eq = classify_symbol_size(100, 100)
    assert eq["symbol_text_bytes"] == 100, eq
    assert eq["symbol_text_bytes_isolated"] == 100, eq
    assert eq["symbol_text_bytes_linked"] == 100, eq
    assert eq["symbol_size_delta_bytes"] == 0, eq
    assert eq["symbol_size_classification"] == SYMBOL_SIZE_CLASS_IDENTICAL, eq

    # Case 4: Full 6-kernel assembly + print_summary with synthetic GCC 14.2.0 divergence
    base_sizes = {
        "checked_add": 27,
        "mul_div_floor": 89,
        "mul_div_ceil": 121,
        "clamp": 48,
        "fee_split_bps": 88,
        "sum_rows": 100,
    }
    syms_konly = {k: {"addr": 0, "size_bytes": base_sizes[k]} for k in KERNEL_ORDER}
    syms_bin = {
        k: {"addr": 0x1000, "size_bytes": 116 if k == "sum_rows" else base_sizes[k]}
        for k in KERNEL_ORDER
    }
    insns = {
        k: {"instructions_total": 10, "instructions_non_nop": 10, "internal_nops": 0}
        for k in KERNEL_ORDER
    }
    bench_kernels = {
        k: {
            "ops_per_rep": 1000,
            "checksum": "0x0000000000000001",
            "median_ns_per_op": 1.0,
            "min_ns_per_op": 0.9,
            "max_ns_per_op": 1.1,
            "reps_ns_per_op": [1.0],
            "reps_elapsed_ns": [1000],
        }
        for k in KERNEL_ORDER
    }

    per_kernel = build_per_kernel_metrics(syms_konly, syms_bin, insns, bench_kernels)
    sr = per_kernel["sum_rows"]
    assert sr["symbol_text_bytes"] == 100, sr
    assert sr["symbol_text_bytes_isolated"] == 100, sr
    assert sr["symbol_text_bytes_linked"] == 116, sr
    assert sr["symbol_size_delta_bytes"] == 16, sr
    assert sr["symbol_size_classification"] == SYMBOL_SIZE_CLASS_CONTEXT_DEPENDENT, sr
    for k in KERNEL_ORDER:
        if k == "sum_rows":
            continue
        pk = per_kernel[k]
        assert pk["symbol_text_bytes"] == base_sizes[k], pk
        assert pk["symbol_text_bytes_isolated"] == base_sizes[k], pk
        assert pk["symbol_text_bytes_linked"] == base_sizes[k], pk
        assert pk["symbol_size_delta_bytes"] == 0, pk
        assert pk["symbol_size_classification"] == SYMBOL_SIZE_CLASS_IDENTICAL, pk

    dummy_sr_scaling = {
        f"n={n}": {
            "ops_per_rep": 1000,
            "checksum": "0x0000000000000001",
            "median_ns_per_op": 1.0,
            "min_ns_per_op": 0.9,
            "max_ns_per_op": 1.1,
        }
        for n in (1, 4, 8, 16)
    }
    dummy_build = {
        "verified": True,
        "artifact_sizes": {
            "binary_file_bytes": 21496,
            "binary_text_section_bytes": 7150,
            "full_object_file_bytes": 17800,
            "full_object_text_section_bytes": 2500,
            "kernels_only_object_file_bytes": 2400,
            "kernels_only_text_section_bytes": 500,
        },
        "per_kernel": per_kernel,
        "sum_rows_scaling": dummy_sr_scaling,
    }
    synthetic_results = {
        "environment": {
            "gcc_version_line": "synthetic-gcc-14.2.0-regression",
            "python_version": platform.python_version(),
            "cpu_model": "synthetic",
        },
        "fixtures_total_vectors": 93,
        "fixtures_counts_per_kernel": {k: 1 for k in KERNEL_ORDER},
        "builds": {opt: dummy_build for opt in OPT_LEVELS},
    }

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print_summary(synthetic_results)
    rendered = buf.getvalue()
    assert "IsoB" in rendered and "LnkB" in rendered and "Delta" in rendered, rendered
    assert "sum_rows" in rendered and "100" in rendered and "116" in rendered and "+16" in rendered, rendered
    assert SYMBOL_SIZE_CLASS_CONTEXT_DEPENDENT in rendered, rendered
    assert SYMBOL_SIZE_CLASS_IDENTICAL in rendered, rendered

    print("PASS: selftest_symbol_sizes (4/4 cases)")
    print(f"  - differing (+16 B, 100 vs 116): {diff_pos}")
    print(f"  - differing (-16 B, 116 vs 100): {diff_neg}")
    print(f"  - equal     (  0 B, 100 vs 100): {eq}")
    print("  - full 6-kernel assembly + print_summary: PASS")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Build, verify, and measure PL-04 toy kernels.")
    parser.add_argument("--iters", type=int, default=DEFAULT_ITERS, help="Bench outer iterations per rep")
    parser.add_argument("--reps", type=int, default=DEFAULT_REPS, help="Bench repetitions")
    parser.add_argument("--keep-build", action="store_true", help="Keep _build/ directory after run")
    parser.add_argument(
        "--selftest-symbol-sizes",
        action="store_true",
        help="Run offline regression self-test for isolated vs linked symbol size reporting and exit",
    )
    args = parser.parse_args(argv[1:])

    if args.selftest_symbol_sizes:
        return selftest_symbol_sizes()

    base_dir = Path(__file__).resolve().parent
    fixtures_path = base_dir / "fixtures.json"
    if not fixtures_path.exists():
        print(f"error: {fixtures_path} not found. Run `python3 oracle.py generate` first.", file=sys.stderr)
        return 1

    fixtures_meta = json.loads(fixtures_path.read_text(encoding="utf-8"))
    build_dir = base_dir / "_build"
    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.mkdir()

    try:
        builds: dict[str, Any] = {}
        all_verified = True
        for opt in OPT_LEVELS:
            b = measure_build(
                opt=opt,
                base_dir=base_dir,
                build_dir=build_dir,
                fixtures_path=fixtures_path,
                iters=args.iters,
                reps=args.reps,
            )
            builds[opt] = b
            if not b["verified"]:
                all_verified = False

        # Cross-build checksum consistency check (only when all builds passed)
        cross_build_checksums_match = False
        if all_verified:
            mismatches = []
            for k in KERNEL_ORDER:
                cs = {builds[opt]["per_kernel"][k]["bench"]["checksum"] for opt in OPT_LEVELS}
                if len(cs) != 1:
                    mismatches.append(f"{k}: {cs}")
            for n_key in ["n=1", "n=4", "n=8", "n=16"]:
                cs = {builds[opt]["sum_rows_scaling"][n_key]["checksum"] for opt in OPT_LEVELS}
                if len(cs) != 1:
                    mismatches.append(f"sum_rows({n_key}): {cs}")
            if mismatches:
                raise RuntimeError(f"Cross-build bench checksum mismatch: {mismatches}")
            cross_build_checksums_match = True

        results: dict[str, Any] = {
            "schema": "pl04-toy-kernel-measurements/v1",
            "upstream_commit_pinned": "8a4c33706bdf7570876e55c54f2006e7ede643d1",
            "note": (
                "Local x86_64 artifact sizes, static instruction counts, and wall-clock "
                "ns/op on synthetic inputs. NOT Solana CU (Crust/LiteSVM toolchain not "
                "executed in this environment)."
            ),
            "environment": get_environment(base_dir),
            "bench_config": {
                "iters_per_rep": args.iters,
                "repetitions": args.reps,
                "clock": "CLOCK_MONOTONIC",
                "inlining_policy": "kernels marked __attribute__((noinline)) with external linkage",
            },
            "fixtures_total_vectors": fixtures_meta["total_vectors"],
            "fixtures_counts_per_kernel": fixtures_meta["counts_per_kernel"],
            "all_builds_verified": all_verified,
            "cross_build_checksums_match": cross_build_checksums_match,
            "builds": builds,
        }

        out_path = base_dir / "results.json"
        out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print_summary(results)

        if not all_verified:
            print("ERROR: One or more builds failed oracle verification.", file=sys.stderr)
            return 1
        return 0
    finally:
        if not args.keep_build and build_dir.exists():
            shutil.rmtree(build_dir)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
