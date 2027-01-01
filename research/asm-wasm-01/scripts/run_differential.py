"""Run native and WebAssembly results against the pinned Crust interpreter."""
import ctypes
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from reference.interp import load_module  # noqa: E402
from reference.guard import checked_call  # noqa: E402
from scripts.vectors import build_vectors, PERMUTATIONS  # noqa: E402


def stable_row(index, permutation, reference, actual):
    return f"{index}\t{permutation}\t{int(reference)}\t{int(actual)}\n"


def main():
    source = (ROOT / "native/PINNED_SOURCE.crust").read_text(encoding="utf-8")
    vectors = build_vectors()
    role_decl = {"b": "balance: u64", "a": "amount: u64", "e": "expected: u64"}
    modules = {}
    for perm, order in PERMUTATIONS.items():
        permuted_source = source.replace(
            "fn checked_debit(balance: u64, amount: u64, expected: u64)",
            "fn checked_debit(" + ", ".join(role_decl[k] for k in perm) + ")",
            1,
        )
        modules[perm] = load_module(permuted_source)
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    vector_path = results_dir / "vectors.json"
    vector_path.write_text(json.dumps([{k: f"0x{v:016x}" for k, v in row.items()} for row in vectors], separators=(",", ":")) + "\n", encoding="utf-8")

    expected = []
    native_lines = []
    lib = ctypes.CDLL(str(ROOT / "native/libchecked_debit.so"))
    for perm, order in PERMUTATIONS.items():
        fn = getattr(lib, f"checked_debit_{perm}")
        fn.argtypes = [ctypes.c_uint64] * 3
        fn.restype = ctypes.c_uint32
        for index, vector in enumerate(vectors):
            args = [vector[name] for name in order]
            reference = checked_call(modules[perm], "checked_debit", *args)
            actual = int(fn(*args))
            expected.append((index, perm, int(reference)))
            native_lines.append(stable_row(index, perm, reference, actual))
            if actual != reference:
                raise SystemExit(f"native mismatch: vector={index} permutation={perm} expected={reference} actual={actual}")
    (results_dir / "native-differential.jsonl").write_text("".join(native_lines), encoding="ascii")

    cmd = ["node", str(ROOT / "wasm/run.js"), str(ROOT / "wasm/checked_debit.wasm"), str(vector_path)]
    proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
    wasm_lines = []
    wasm_rows = proc.stdout.splitlines()
    if len(wasm_rows) != len(expected):
        raise SystemExit(f"wasm row count mismatch: {len(wasm_rows)} != {len(expected)}")
    for row, exp in zip(wasm_rows, expected, strict=True):
        index_s, perm, actual_s = row.split("\t")
        index, expected_index_perm, reference = exp
        if int(index_s) != index or perm != expected_index_perm:
            raise SystemExit("wasm output order mismatch")
        actual = int(actual_s)
        if actual != reference:
            raise SystemExit(f"wasm mismatch: vector={index} permutation={perm} expected={reference} actual={actual}")
        wasm_lines.append(f"{index}\t{perm}\t{reference}\t{actual}\n")
    (results_dir / "wasm-differential.jsonl").write_text("".join(wasm_lines), encoding="ascii")

    summary = {
        "fixed_vectors": 20,
        "deterministic_pseudorandom_vectors": 8192,
        "vectors_total": len(vectors),
        "parameter_permutations": list(PERMUTATIONS),
        "comparisons_per_backend": len(expected),
        "native_vs_interpreter": {"comparisons": len(native_lines), "mismatches": 0},
        "wasm_vs_interpreter": {"comparisons": len(wasm_lines), "mismatches": 0},
        "total_backend_comparisons": len(native_lines) + len(wasm_lines),
        "random_seed_hex": f"0x{__import__('scripts.vectors', fromlist=['SEED']).SEED:016x}",
    }
    (results_dir / "differential-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
