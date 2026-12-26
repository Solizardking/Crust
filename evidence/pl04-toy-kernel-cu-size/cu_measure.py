#!/usr/bin/env python3
"""Reproducible Crust sBPF compilation, LiteSVM oracle verification, and CU /
sBPF ELF size measurement harness for PL-04 toy arithmetic kernels.

Usage:
  python3 cu_measure.py --crust-dir /path/to/crust/checkout [--reps 2] [--out cu-results.json]

Requirements:
  - Crust checkout at pinned commit (contains ./crust and verify/cu_report.py)
  - solders==0.29.0 (provides solders.litesvm.LiteSVM)
  - z3-solver==5.5.0 for the default proved compile (--no-proof skips proving)

Verification gate:
  All 93 synthetic fixture vectors in fixtures.json (plus noop baseline and
  exhaustive sum_rows n in 0..=64 + refuse checks) are executed in local
  LiteSVM and verified against BOTH fixtures.json expected values AND live
  oracle.py recomputation BEFORE any CU or ELF size metrics are emitted.
  If any check fails, all CU and ELF size outputs are suppressed and the
  script exits nonzero.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import shutil
import site
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import gen_crust_kernels
import oracle
from oracle import KERNEL_ORDER, KERNELS

EXPECTED_CRUST_COMMIT = "8a4c33706bdf7570876e55c54f2006e7ede643d1"
SENTINEL_VALUE = 0xDEADBEEF11111111
SENTINEL_FEE = 0xDEADBEEF22222222
SENTINEL_NET = 0xDEADBEEF33333333

ARG_NAMES: dict[str, tuple[str, ...]] = {
    "checked_add": ("a", "b"),
    "mul_div_floor": ("a", "b", "d"),
    "mul_div_ceil": ("a", "b", "d"),
    "clamp": ("x", "lo", "hi"),
    "fee_split_bps": ("amount", "bps"),
    "sum_rows": ("n",),
}


def _import_solders():
    """Import solders (falling back to user site-packages if PYTHONNOUSERSITE hid it)."""
    try:
        import solders
        return solders
    except ImportError:
        user_site = site.getusersitepackages()
        if user_site and Path(user_site).is_dir() and user_site not in sys.path:
            sys.path.append(user_site)
        import solders
        return solders


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)


def detect_crust_dir(explicit: str | None) -> Path:
    if explicit:
        p = Path(explicit).expanduser().resolve()
        if not (p / "crust").is_file():
            raise FileNotFoundError(f"Crust CLI not found at {p / 'crust'}")
        return p
    # Convenience fallback for the local PL-04 isolated workspace layout
    for candidate in (
        BASE_DIR.parents[2] / "isolated-run",
        Path.cwd() / "isolated-run",
    ):
        if (candidate / "crust").is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        "Crust checkout not found. Pass --crust-dir /path/to/crust-checkout."
    )


def get_crust_commit(crust_dir: Path) -> str:
    proc = run_cmd(["git", "rev-parse", "HEAD"], crust_dir)
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return "unknown"


def compile_crust_program(
    crust_dir: Path,
    source_path: Path,
    out_dir: Path,
    network: str = "both",
    optimize: bool = False,
    proof: bool = True,
) -> tuple[Path, Path, list[str], str, dict[str, Any] | None, bytes | None]:
    cmd = [
        sys.executable,
        str(crust_dir / "crust"),
        "program",
        str(source_path),
        *([] if proof else ["--no-proof"]),
        "--network",
        network,
        "--out-dir",
        str(out_dir),
    ]
    if optimize:
        cmd.append("--optimize")
    proc = run_cmd(cmd, crust_dir)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Crust compile failed (rc={proc.returncode}):\n"
            f"stdout: {proc.stdout}\nstderr: {proc.stderr}"
        )
    so_files = sorted(out_dir.glob("*.so"))
    idl_files = sorted(out_dir.glob("*.idl.json"))
    if len(so_files) != 1 or len(idl_files) != 1:
        raise RuntimeError(
            f"Expected 1 .so and 1 .idl.json in {out_dir}, found so={so_files}, idl={idl_files}"
        )
    proof_receipt: dict[str, Any] | None = None
    proof_bytes: bytes | None = None
    if proof:
        proof_files = sorted(out_dir.glob("*.proof.json"))
        if len(proof_files) != 1:
            raise RuntimeError(
                f"Expected 1 .proof.json in {out_dir}, found {proof_files}"
            )
        proof_bytes = proof_files[0].read_bytes()
        proof_receipt = json.loads(proof_bytes.decode("utf-8"))
        if proof_receipt.get("status") != "proved":
            raise RuntimeError(f"Proof receipt status is not 'proved': {proof_receipt}")
        if proof_receipt.get("elf_sha256") != sha256_bytes(so_files[0].read_bytes()):
            raise RuntimeError("Proof receipt elf_sha256 does not match compiled .so")
    return so_files[0], idl_files[0], cmd, proc.stdout.strip(), proof_receipt, proof_bytes


def analyze_sbpf_elf(crust_dir: Path, elf_bytes: bytes, idl: dict[str, Any]) -> tuple[dict[str, Any], dict[str, int]]:
    """Parse ELF metrics using Crust's verify.cu_report and compute exact
    linear-dispatch skip CU per instruction directly from the compiled ELF.
    """
    if str(crust_dir) not in sys.path:
        sys.path.insert(0, str(crust_dir))
    from verify.cu_report import decode_text, parse_elf

    parsed = parse_elf(elf_bytes)
    insns = decode_text(
        parsed["text"],
        version=parsed["sbpf_version"],
        functions=parsed["functions"],
    )

    # Compute exact dispatch-skip CU for each instruction in IDL source order.
    # In Crust's linear dispatcher (compiler/program_sbpf.py), each prior
    # instruction with 1 account executes:
    #   - 8 sBPF instructions when ix data length differs (jumps on ix_len mismatch)
    #   - 11 sBPF instructions when ix data length matches (also checks 8-byte disc)
    # Cross-check by locating each instruction's 8-byte discriminator LDDW in insns.
    disc_to_name = {
        int.from_bytes(bytes(ins["discriminator"]), "little"): ins["name"]
        for ins in idl["instructions"]
    }
    found_disc_pcs: dict[str, int] = {}
    for insn in insns:
        if insn["mnemonic"] == "lddw" and insn["imm64"] in disc_to_name:
            found_disc_pcs[disc_to_name[insn["imm64"]]] = insn["pc"]

    if set(found_disc_pcs.keys()) != {ins["name"] for ins in idl["instructions"]}:
        raise RuntimeError(
            f"Could not locate all instruction discriminators in ELF: found {found_disc_pcs}"
        )

    ix_sizes = {
        ins["name"]: 8 + 8 * len(ins["args"])
        for ins in idl["instructions"]
    }
    ordered_names = [ins["name"] for ins in idl["instructions"]]
    # Verify ELF order matches IDL source order
    if ordered_names != sorted(ordered_names, key=lambda n: found_disc_pcs[n]):
        raise RuntimeError("ELF instruction order differs from IDL order")

    dispatch_skip: dict[str, int] = {}
    for idx, name in enumerate(ordered_names):
        skip_cu = 0
        for prev in ordered_names[:idx]:
            skip_cu += 11 if ix_sizes[prev] == ix_sizes[name] else 8
        dispatch_skip[name] = skip_cu

    elf_info = {
        "file": "pl04_kernels.so",
        "elf_bytes": parsed["elf_bytes"],
        "text_bytes": parsed["text_bytes"],
        "text_offset": parsed["text_offset"],
        "text_source": parsed["text_source"],
        "sbpf_version": parsed["sbpf_version"],
        "machine": parsed["machine"],
        "sbpf_instruction_count": len(insns),
        "program_headers": parsed["program_headers"],
        "section_headers": parsed["section_headers"],
        "elf_sha256": parsed["sha256"],
        "instruction_disc_pcs": found_disc_pcs,
    }
    return elf_info, dispatch_skip


def _custom_error_code(err_obj: Any) -> int | None:
    try:
        err = err_obj.err()
    except TypeError:
        err = err_obj.err
    m = re.search(r"Custom\((\d+)\)", str(err))
    return int(m.group(1)) if m else None


def _cu_from_meta(meta: Any) -> int:
    val = meta.compute_units_consumed
    return int(val() if callable(val) else val)


def _summarize_cu(values: list[int]) -> dict[str, Any]:
    if not values:
        return {"count": 0, "min": None, "mean": None, "max": None}
    return {
        "count": len(values),
        "min": min(values),
        "mean": round(sum(values) / len(values), 4),
        "max": max(values),
    }


def run_litesvm_measurements(
    elf_bytes: bytes,
    idl: dict[str, Any],
    fixtures: dict[str, Any],
    dispatch_skip: dict[str, int],
    reps: int,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Run noop, all 93 fixtures, and exhaustive sum_rows verification in local LiteSVM."""
    _import_solders()
    from solders.account import Account
    from solders.instruction import AccountMeta, Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import TransactionMetadata

    errors: list[str] = []

    vm = LiteSVM()
    # Deterministic synthetic payer keypair from fixed seed (local LiteSVM only, no real keys)
    payer = Keypair.from_seed(bytes(range(32)))
    vm.airdrop(payer.pubkey(), 10**12)
    pid = Pubkey.from_bytes(bytes([0x42]) * 32)
    vm.add_program(pid, elf_bytes)

    out_key = Pubkey.from_bytes(bytes([0x07]) * 32)
    out_acct_def = next(a for a in idl["accounts"] if a["name"] == "Output")
    out_tag = bytes(out_acct_def["discriminator"])
    out_space = 8 + 3 * 8  # 32 bytes
    out_lamports = (128 + out_space) * 6960
    ix_discs = {ins["name"]: bytes(ins["discriminator"]) for ins in idl["instructions"]}

    def reset_out() -> None:
        raw = out_tag + struct.pack("<3Q", SENTINEL_VALUE, SENTINEL_FEE, SENTINEL_NET)
        vm.set_account(out_key, Account(out_lamports, raw, pid, False, 0))

    def read_out() -> tuple[bytes, int, int, int]:
        acct = vm.get_account(out_key)
        data = bytes(acct.data)
        tag = data[:8]
        val, fee, net = struct.unpack_from("<3Q", data, 8)
        return tag, val, fee, net

    def invoke(ix_name: str, args: list[int]) -> tuple[bool, int | None, int, tuple[bytes, int, int, int]]:
        reset_out()
        vm.expire_blockhash()
        ix_data = ix_discs[ix_name] + b"".join(struct.pack("<Q", v) for v in args)
        ix = Instruction(pid, ix_data, [AccountMeta(out_key, False, True)])
        tx = Transaction.new_signed_with_payer(
            [ix], payer.pubkey(), [payer], vm.latest_blockhash()
        )
        res = vm.send_transaction(tx)
        state = read_out()
        if isinstance(res, TransactionMetadata):
            return True, None, _cu_from_meta(res), state
        meta = res.meta() if callable(res.meta) else res.meta
        return False, _custom_error_code(res), _cu_from_meta(meta), state

    # 1. Baseline noop verification across `reps`
    noop_cus: list[int] = []
    for rep in range(reps):
        ok, code, cu, (tag, val, fee, net) = invoke("noop", [])
        if not ok or tag != out_tag or val != 0 or fee != SENTINEL_FEE or net != SENTINEL_NET:
            errors.append(
                f"noop rep {rep + 1} failed: ok={ok} code={code} state={(val, fee, net)}"
            )
        noop_cus.append(cu)
    if len(set(noop_cus)) != 1:
        errors.append(f"noop CU not deterministic across reps: {noop_cus}")
    baseline_cu = noop_cus[0]

    # 2. All 93 fixture vectors verified against BOTH fixtures.json AND live oracle.py
    vectors = fixtures.get("vectors", [])
    if not vectors:
        return False, ["No vectors found in fixtures.json"], {}

    per_vector: list[dict[str, Any]] = []
    for i, vec in enumerate(vectors):
        vid = vec["id"]
        kernel = vec["kernel"]
        inputs = vec["inputs"]
        exp_file = vec["expected"]

        if kernel not in KERNELS:
            errors.append(f"Vector {i} ({vid}): unknown kernel {kernel!r}")
            continue
        arity, oracle_fn = KERNELS[kernel]
        if len(inputs) != arity:
            errors.append(f"Vector {i} ({vid}): bad arity {len(inputs)} != {arity}")
            continue

        exp_oracle = oracle_fn(*inputs)
        if exp_file != exp_oracle:
            errors.append(
                f"Vector {i} ({vid}): fixtures.json expected {exp_file} != oracle.py {exp_oracle}"
            )

        rep_cus: list[int] = []
        last_ok = False
        last_code: int | None = None
        for rep in range(reps):
            tx_ok, err_code, cu, (tag, val, fee, net) = invoke(kernel, inputs)
            rep_cus.append(cu)
            last_ok = tx_ok
            last_code = err_code

            if tag != out_tag:
                errors.append(f"Vector {vid} rep {rep + 1}: Output discriminator corrupted")

            # Verify against BOTH expected_from_file and live oracle_out
            for src_label, exp in (("fixtures.json", exp_file), ("oracle.py", exp_oracle)):
                if exp["ok"] == 1:
                    if not tx_ok:
                        errors.append(
                            f"Vector {vid} rep {rep + 1} ({src_label}): expected success, got error {err_code}"
                        )
                    elif kernel == "fee_split_bps":
                        if (fee != exp["fee"] or net != exp["net"]
                                or val != SENTINEL_VALUE or fee + net != inputs[0]):
                            errors.append(
                                f"Vector {vid} rep {rep + 1} ({src_label}): "
                                f"expected fee={exp['fee']} net={exp['net']}, "
                                f"got value={val} fee={fee} net={net}"
                            )
                    else:
                        if val != exp["value"] or fee != SENTINEL_FEE or net != SENTINEL_NET:
                            errors.append(
                                f"Vector {vid} rep {rep + 1} ({src_label}): "
                                f"expected value={exp['value']}, "
                                f"got value={val} fee={fee} net={net}"
                            )
                else:
                    if tx_ok:
                        errors.append(
                            f"Vector {vid} rep {rep + 1} ({src_label}): expected refuse, got success "
                            f"with state={(val, fee, net)}"
                        )
                    else:
                        if err_code is None or (err_code != 2 and err_code < 6000):
                            errors.append(
                                f"Vector {vid} rep {rep + 1} ({src_label}): unexpected refuse error code {err_code}"
                            )
                        if (val, fee, net) != (SENTINEL_VALUE, SENTINEL_FEE, SENTINEL_NET):
                            errors.append(
                                f"Vector {vid} rep {rep + 1} ({src_label}): account mutated on refuse: "
                                f"{(val, fee, net)}"
                            )

        if len(set(rep_cus)) != 1:
            errors.append(f"Vector {vid}: non-deterministic CU across reps: {rep_cus}")

        gross_cu = rep_cus[0]
        net_cu = gross_cu - baseline_cu
        adj_net_cu = gross_cu - baseline_cu - dispatch_skip[kernel]
        per_vector.append({
            "id": vid,
            "kernel": kernel,
            "inputs": inputs,
            "expected_ok": exp_file["ok"],
            "tx_ok": last_ok,
            "error_code": last_code,
            "gross_cu": gross_cu,
            "net_cu_vs_noop": net_cu,
            "dispatch_adjusted_net_cu": adj_net_cu,
            "reps_cu": rep_cus,
            "note": vec.get("note", ""),
        })

    # 3. Exhaustive sum_rows check for all n in 0..64 + refuse (65, UINT64_MAX)
    exhaustive_count = 0
    for n in list(range(oracle.SUM_ROWS_CAP + 1)) + [oracle.SUM_ROWS_CAP + 1, oracle.UINT64_MAX]:
        tx_ok, err_code, _cu, (_tag, val, fee, net) = invoke("sum_rows", [n])
        exp = oracle.sum_rows(n)
        exhaustive_count += 1
        if exp["ok"] == 1:
            if not tx_ok or val != exp["value"] or fee != SENTINEL_FEE or net != SENTINEL_NET:
                errors.append(
                    f"sum_rows exhaustive n={n}: expected ok=1 value={exp['value']}, "
                    f"got tx_ok={tx_ok} state={(val, fee, net)}"
                )
        else:
            if tx_ok or (val, fee, net) != (SENTINEL_VALUE, SENTINEL_FEE, SENTINEL_NET):
                errors.append(
                    f"sum_rows exhaustive n={n}: expected refuse & unchanged state, "
                    f"got tx_ok={tx_ok} err={err_code} state={(val, fee, net)}"
                )

    if errors:
        return False, errors, {}

    # Aggregate per-kernel stats
    ix_order = [ins["name"] for ins in idl["instructions"]]
    per_kernel: dict[str, Any] = {}
    for k in KERNEL_ORDER:
        rows = [r for r in per_vector if r["kernel"] == k]
        acc = [r for r in rows if r["expected_ok"] == 1]
        rej = [r for r in rows if r["expected_ok"] == 0]
        per_kernel[k] = {
            "instruction_index": ix_order.index(k),
            "dispatch_skip_cu": dispatch_skip[k],
            "total_vectors": len(rows),
            "accepted_count": len(acc),
            "refused_count": len(rej),
            "accepted": {
                "gross_cu": _summarize_cu([r["gross_cu"] for r in acc]),
                "net_cu_vs_noop": _summarize_cu([r["net_cu_vs_noop"] for r in acc]),
                "dispatch_adjusted_net_cu": _summarize_cu([r["dispatch_adjusted_net_cu"] for r in acc]),
            },
            "refused": {
                "gross_cu": _summarize_cu([r["gross_cu"] for r in rej]),
                "net_cu_vs_noop": _summarize_cu([r["net_cu_vs_noop"] for r in rej]),
                "dispatch_adjusted_net_cu": _summarize_cu([r["dispatch_adjusted_net_cu"] for r in rej]),
                "error_codes": sorted({r["error_code"] for r in rej if r["error_code"] is not None}),
            },
            "all_vectors": {
                "gross_cu": _summarize_cu([r["gross_cu"] for r in rows]),
                "net_cu_vs_noop": _summarize_cu([r["net_cu_vs_noop"] for r in rows]),
                "dispatch_adjusted_net_cu": _summarize_cu([r["dispatch_adjusted_net_cu"] for r in rows]),
            },
        }

    sum_rows_scaling = [
        {
            "n": r["inputs"][0],
            "gross_cu": r["gross_cu"],
            "net_cu_vs_noop": r["net_cu_vs_noop"],
            "dispatch_adjusted_net_cu": r["dispatch_adjusted_net_cu"],
        }
        for r in per_vector
        if r["kernel"] == "sum_rows" and r["expected_ok"] == 1
    ]

    payload = {
        "baseline": {
            "instruction": "noop",
            "instruction_index": ix_order.index("noop"),
            "semantics": "writes out.value = 0 (mut Output account check + dispatch + 1 store + exit)",
            "gross_cu": baseline_cu,
            "reps": reps,
            "reps_cu": noop_cus,
            "all_reps_identical": True,
            "dispatch_skip_cu_by_instruction": dispatch_skip,
        },
        "per_kernel": per_kernel,
        "sum_rows_scaling_cu": sum_rows_scaling,
        "sum_rows_exhaustive_check": {
            "tested_inputs": "0..=64 plus 65 and UINT64_MAX",
            "total_cases": exhaustive_count,
            "all_passed": True,
        },
        "per_vector": per_vector,
    }
    return True, [], payload


def print_summary(result: dict[str, Any]) -> None:
    env = result["environment"]
    print(
        f"Environment: Crust {env['crust_commit'][:12]} ({env['proof_mode']}) | "
        f"Python {env['python_version']} | solders {env['solders_version']} (LiteSVM) | "
        f"reps={env['reps']}"
    )
    if not result["verified"]:
        print("VERIFICATION FAILED — ALL CU AND ELF METRICS SUPPRESSED.")
        for err in result["verification_errors"][:20]:
            print(f"  - {err}")
        return

    elf = result["elf"]
    base = result["baseline"]
    print(
        f"sBPF ELF: {elf['elf_bytes']} B total | {elf['text_bytes']} B text "
        f"({elf['text_source']}, {elf['sbpf_instruction_count']} sBPF insns, sBPF v{elf['sbpf_version']}) | "
        f"sha256={elf['elf_sha256']}"
    )
    print(
        f"Baseline ({base['instruction']}): {base['gross_cu']} CU "
        f"(reps={base['reps_cu']}, deterministic=True)"
    )
    print()

    hdr = (
        f"{'Kernel':<15} {'Skip':>4} {'Acc(n)':>6} {'Acc Gross (min/mean/max)':>24} "
        f"{'Acc Net':>11} {'Rej(n)':>6} {'Rej Gross (min/mean/max)':>24}"
    )
    print(hdr)
    print("-" * len(hdr))
    for k in KERNEL_ORDER:
        pk = result["per_kernel"][k]
        ag = pk["accepted"]["gross_cu"]
        an = pk["accepted"]["net_cu_vs_noop"]
        rg = pk["refused"]["gross_cu"]
        acc_str = f"{ag['min']}/{ag['mean']:.2f}/{ag['max']}"
        an_str = f"{an['min']}..{an['max']}"
        rej_str = f"{rg['min']}/{rg['mean']:.2f}/{rg['max']}"
        print(
            f"{k:<15} {pk['dispatch_skip_cu']:>4} {pk['accepted_count']:>6} {acc_str:>24} "
            f"{an_str:>11} {pk['refused_count']:>6} {rej_str:>24}"
        )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Compile pl04_kernels.crust with Crust and measure LiteSVM CU + sBPF ELF size."
    )
    parser.add_argument("--crust-dir", default=None, help="Path to Crust repo checkout")
    parser.add_argument("--source", default="pl04_kernels.crust", help="Crust source file")
    parser.add_argument("--fixtures", default="fixtures.json", help="Fixtures JSON file")
    parser.add_argument("--reps", type=int, default=2, help="LiteSVM repetitions per vector (min 2)")
    parser.add_argument("--network", default="both", choices=["both", "devnet", "mainnet"])
    parser.add_argument("--optimize", action="store_true", help="Pass --optimize to crust program")
    parser.add_argument("--no-proof", action="store_true", help="Compile only, skip Z3 proving (default: proved compile)")
    parser.add_argument("--out", default="cu-results.json", help="Output JSON path")
    args = parser.parse_args(argv[1:])

    if args.reps < 2:
        print("ERROR: --reps must be >= 2 to assert determinism across runs", file=sys.stderr)
        return 2

    solders_mod = _import_solders()
    crust_dir = detect_crust_dir(args.crust_dir)

    source_path = Path(args.source)
    if not source_path.is_absolute():
        source_path = BASE_DIR / source_path
    fixtures_path = Path(args.fixtures)
    if not fixtures_path.is_absolute():
        fixtures_path = BASE_DIR / fixtures_path
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = BASE_DIR / out_path

    if not source_path.exists():
        print(f"ERROR: source file not found: {source_path}", file=sys.stderr)
        return 1
    if not fixtures_path.exists():
        print(f"ERROR: fixtures file not found: {fixtures_path}", file=sys.stderr)
        return 1

    # Check source matches deterministic generator
    gen_expected = gen_crust_kernels.render_crust_source()
    source_text = source_path.read_text(encoding="utf-8")
    gen_matches = source_text == gen_expected

    crust_commit = get_crust_commit(crust_dir)
    fixtures = json.loads(fixtures_path.read_text(encoding="utf-8"))
    uname_info = platform.uname()

    with tempfile.TemporaryDirectory(prefix="pl04_crust_build_") as tmp:
        build_dir = Path(tmp)
        so_path, idl_path, compile_cmd, compile_stdout, proof_receipt, proof_bytes = compile_crust_program(
            crust_dir=crust_dir,
            source_path=source_path,
            out_dir=build_dir,
            network=args.network,
            optimize=args.optimize,
            proof=not args.no_proof,
        )
        compile_stdout = compile_stdout.replace(str(build_dir), "<tmp_build_dir>")
        elf_bytes = so_path.read_bytes()
        idl_bytes = idl_path.read_bytes()
        idl = json.loads(idl_bytes.decode("utf-8"))

        elf_info, dispatch_skip = analyze_sbpf_elf(crust_dir, elf_bytes, idl)
        elf_info["idl_sha256"] = sha256_bytes(idl_bytes)

        verified, errors, vm_payload = run_litesvm_measurements(
            elf_bytes=elf_bytes,
            idl=idl,
            fixtures=fixtures,
            dispatch_skip=dispatch_skip,
            reps=args.reps,
        )

    result: dict[str, Any] = {
        "schema": "pl04-toy-kernel-cu/v1",
        "upstream_commit_pinned": EXPECTED_CRUST_COMMIT,
        "environment": {
            "crust_commit": crust_commit,
            "crust_commit_matches_pinned": crust_commit == EXPECTED_CRUST_COMMIT,
            "compile_command": [
                "./crust",
                "program",
                source_path.name,
                *(["--no-proof"] if args.no_proof else []),
                "--network",
                args.network,
                *(["--optimize"] if args.optimize else []),
                "--out-dir",
                "<tmp_build_dir>",
            ],
            "compile_stdout": compile_stdout,
            "proof_mode": "no-proof" if args.no_proof else "proved (z3)",
            "proved": bool(proof_receipt and proof_receipt.get("status") == "proved"),
            "proof_receipt": (
                {
                    "schema": proof_receipt.get("schema"),
                    "status": proof_receipt.get("status"),
                    "bytes_status": (proof_receipt.get("bytes") or {}).get("status"),
                    "rules": proof_receipt.get("rules"),
                    "elf_sha256": proof_receipt.get("elf_sha256"),
                    "source_sha256": proof_receipt.get("source_sha256"),
                    "toolchain": proof_receipt.get("toolchain"),
                    "receipt_file": "pl04_kernels.proof.json",
                }
                if proof_receipt
                else None
            ),
            "network": args.network,
            "optimize": args.optimize,
            "python_version": platform.python_version(),
            "solders_version": getattr(solders_mod, "__version__", "unknown"),
            "litesvm_mode": "local LiteSVM (sigverify=True, synthetic fixed-seed payer, offline)",
            "reps": args.reps,
            "uname": {
                "system": uname_info.system,
                "release": uname_info.release,
                "machine": uname_info.machine,
            },
        },
        "source_info": {
            "source_file": source_path.name,
            "source_sha256": sha256_bytes(source_text.encode("utf-8")),
            "generator_file": "gen_crust_kernels.py",
            "matches_generator": gen_matches,
            "disclosures": [
                (
                    "Compiled with --no-proof; correctness rests on 93-vector LiteSVM verification against fixtures.json + live oracle.py recomputation (plus 67-case exhaustive sum_rows verification)."
                    if args.no_proof
                    else "Compiled WITH Z3 proof (z3-solver==5.5.0): receipt pl04_kernels.proof.json status=proved, bytes proved against source meaning, 0 rules written (no ensure/always/once rules, so no rule beyond source semantics is checked). Correctness additionally rests on 93-vector LiteSVM verification against fixtures.json + live oracle.py recomputation (plus 67-case exhaustive sum_rows verification)."
                ),
                "mul_div_ceil: Crust general programs do not support ceildiv natively; implemented using an exact 128-bit muldiv identity (q = muldiv(a,b,d); bump iff muldiv(q,d,b) < a, for b > 0). An earlier form dividing by a % d compiled --no-proof but the Z3 prover could not discharge its division precondition ('division needs a non-negative dividend and a positive divisor'); this form proves.",
                "sum_rows: Crust general programs have no loops or bitwise XOR; implemented as an unrolled conditional sum over i=0..63 with constants C_i precomputed and verified from oracle.py. This is NOT a loop.",
                "Uniform-ABI single-program linear dispatch: instructions later in pl04_kernels.crust pay a fixed dispatch-skip offset (0..48 CU). Both raw net CU (gross - noop) and dispatch-adjusted net CU (gross - noop - dispatch_skip_cu) are reported.",
            ],
        },
        "fixtures_total_vectors": fixtures.get("total_vectors", 0),
        "fixtures_counts_per_kernel": fixtures.get("counts_per_kernel", {}),
        "verified": verified,
        "verification_errors": errors,
    }

    # MANDATORY VERIFICATION GATE: emit ELF/CU metrics ONLY when verified == True
    if verified:
        result["elf"] = elf_info
        result["baseline"] = vm_payload["baseline"]
        result["per_kernel"] = vm_payload["per_kernel"]
        result["sum_rows_scaling_cu"] = vm_payload["sum_rows_scaling_cu"]
        result["sum_rows_exhaustive_check"] = vm_payload["sum_rows_exhaustive_check"]
        result["per_vector"] = vm_payload["per_vector"]

    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if proof_bytes is not None:
        (out_path.parent / "pl04_kernels.proof.json").write_bytes(proof_bytes)
    print_summary(result)

    if not verified:
        print(
            f"ERROR: LiteSVM oracle verification failed ({len(errors)} error(s)). "
            "All CU and ELF metrics suppressed.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
