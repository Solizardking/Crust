"""Build twice from clean copies and compare all deterministic outputs."""
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPARE = [
    "native/checked_debit_x86_64.o",
    "native/libchecked_debit.so",
    "wasm/checked_debit.wasm",
    "results/vectors.json",
    "results/native-differential.jsonl",
    "results/wasm-differential.jsonl",
    "results/differential-summary.json",
    "results/toolchain-validation.log",
    "results/wasm-module-inspection.json",
    "results/native-disassembly.txt",
    "results/wasm-disassembly.txt",
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_for_build(dst):
    ignore = shutil.ignore_patterns("*.o", "*.so", "*.wasm", "__pycache__", ".git", "results", "*.zip")
    shutil.copytree(ROOT, dst, ignore=ignore)


def main():
    with tempfile.TemporaryDirectory(prefix="asm-wasm-repro-") as tmp:
        hashes = []
        for run in (1, 2):
            base = Path(tmp) / f"run{run}"
            copy_for_build(base)
            subprocess.run(["bash", "scripts/build_once.sh"], cwd=base, check=True, stdout=subprocess.DEVNULL)
            hashes.append({rel: sha(base / rel) for rel in COMPARE})
        differences = [rel for rel in COMPARE if hashes[0][rel] != hashes[1][rel]]
        result = {
            "schema": "crust-asm-wasm-repro/v1",
            "clean_builds": 2,
            "compared_outputs": len(COMPARE),
            "outputs": {rel: hashes[0][rel] for rel in COMPARE},
            "all_identical": not differences,
            "differences": differences,
        }
        out = ROOT / "results/reproducibility-check.json"
        out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"all_identical": result["all_identical"], "compared_outputs": len(COMPARE), "differences": differences}))
        if differences:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
