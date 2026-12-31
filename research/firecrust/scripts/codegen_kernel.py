#!/usr/bin/env python3
"""Regenerate or verify research/firecrust/engine/src/crust_kernel.rs from firecrust_kernel.crust."""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from compiler.codegen_rust import generate_rust  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="Verify generated file matches without writing")
    args = ap.parse_args()

    src_path = HERE / "firecrust_kernel.crust"
    out_path = HERE / "engine" / "src" / "crust_kernel.rs"
    expected = generate_rust(src_path.read_text(encoding="utf-8"))

    if args.check:
        actual = out_path.read_text(encoding="utf-8")
        if actual != expected:
            print("ERROR: crust_kernel.rs is out of sync with firecrust_kernel.crust", file=sys.stderr)
            return 1
        print(f"OK: crust_kernel.rs matches firecrust_kernel.crust ({len(expected)} bytes)")
        return 0

    out_path.write_text(expected, encoding="utf-8")
    print(f"Wrote {out_path} ({len(expected)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
