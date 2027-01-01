"""Build CQ stage 1: host Crust, C++ and musl linked through ThinLTO by pinned Zig 0.15.2."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(REPO / "research/llvm-host/hermetic"), str(REPO)]
import host  # noqa: E402

ZIG_SHA256 = "2858dc89dbbfdd08cceda1b841e7fd0a793a1a67b49f150bc3d0d1de44ed7f51"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(zig, out):
    if sha(zig) != ZIG_SHA256:
        raise SystemExit("this is not the pinned Zig 0.15.2 x86_64-linux binary")
    began = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="cq-stream-") as name:
        root = Path(name)
        # Empty caches, so the recorded time includes building musl.
        env = {"PATH": os.environ["PATH"], "HOME": name, "LC_ALL": "C",
               "ZIG_GLOBAL_CACHE_DIR": str(root / "global"), "ZIG_LOCAL_CACHE_DIR": str(root / "local")}
        (root / "stream.ll").write_text(host.lower((HERE / "stream.crust").read_text(), "stream"), encoding="utf-8")
        (root / "main.cc").write_bytes((HERE / "main.cc").read_bytes())
        (root / "stream.h").write_text(host.c_header((HERE / "stream.crust").read_text()), encoding="utf-8")
        flags = ["-target", "x86_64-linux-musl", "-mcpu=baseline", "-O3", "-flto=thin", "-g0", "-Wno-override-module"]
        for args in (["cc", *flags, "-c", "stream.ll", "-o", "stream.o"],
                     ["c++", *flags, "-fno-exceptions", "-fno-rtti", "-c", "main.cc", "-o", "main.o"],
                     ["cc", *flags, "-static", "-s", "stream.o", "main.o", "-o", str(out)]):
            subprocess.run([str(zig), *args], check=True, cwd=root, env=env)
    return {"build_seconds": round(time.perf_counter() - began, 2), "binary_sha256": sha(out),
            "binary_bytes": Path(out).stat().st_size, "zig_sha256": ZIG_SHA256}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zig", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    options = parser.parse_args()
    print(json.dumps(build(options.zig.resolve(), options.out.resolve()), indent=2))
