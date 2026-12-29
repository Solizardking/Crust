#!/usr/bin/env python3
"""Build CQ Full (stream.crust + cq_full.crust + main.c) via host.py -> emit_c.py -> gcc."""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(REPO / "research/llvm-host/hermetic"), str(REPO)]
import host  # noqa: E402
import emit_c  # noqa: E402


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def assemble():
    parts = sorted((HERE / "src").glob("*.crust"))
    return "\n\n".join(p.read_text(encoding="utf-8") for p in parts)


def build(out_path, debug_trap=False):
    t0 = time.perf_counter()
    full_src = assemble()
    full_crust = HERE / "cq_full.crust"
    full_crust.write_text(full_src, encoding="utf-8")

    # Validate BOTH modules strictly with host.load() unchanged!
    stream_src = (REPO / "research/crust-query/stream/stream.crust").read_text(encoding="utf-8")
    stream_fns = host.load(stream_src)
    full_fns = host.load(full_src)

    with tempfile.TemporaryDirectory(prefix="cq-full-build-") as tmp:
        d = Path(tmp)
        sh, sc = emit_c.lower_c(stream_src, "stream.h")
        fh, fc = emit_c.lower_c(full_src, "cq_full.h")
        (d / "stream.h").write_text(sh, encoding="utf-8")
        (d / "stream.c").write_text(sc, encoding="utf-8")
        (d / "cq_full.h").write_text(fh, encoding="utf-8")
        (d / "cq_full.c").write_text(fc, encoding="utf-8")
        flags = ["-std=c11", "-D_POSIX_C_SOURCE=200809L", "-O3", "-Wno-unused-parameter", f"-I{d}"]
        if debug_trap:
            flags = ["-std=c11", "-D_POSIX_C_SOURCE=200809L", "-DCQ_DEBUG_TRAP", "-O1", "-g", "-Wno-unused-parameter", f"-I{d}"]
        subprocess.run(["gcc", *flags, str(d / "stream.c"), str(d / "cq_full.c"), str(HERE / "main.c"), "-o", str(out_path)], check=True)

    return {
        "build_seconds": round(time.perf_counter() - t0, 2),
        "backend": "emit_c.py + gcc 14.2.0 (-O3 -std=c11)",
        "stream_functions": len(stream_fns),
        "full_functions": len(full_fns),
        "cq_full_crust_lines": len(full_src.splitlines()),
        "binary_bytes": Path(out_path).stat().st_size,
        "binary_sha256": sha256_file(out_path),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="/tmp/cq-full")
    parser.add_argument("--debug-trap", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(Path(args.out).resolve(), debug_trap=args.debug_trap), indent=2))
