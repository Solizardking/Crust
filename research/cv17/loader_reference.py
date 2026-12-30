"""Compares ``sbpf.load`` with the loader in the pinned solana-sbpf, on real v3 files and on files with changed headers. Nothing is run.

    cargo build --release --locked --manifest-path research/cv17/loader/Cargo.toml
    python -m research.cv17.loader_reference --loader PATH/TO/crust-cv17-loader [FILE.so ...]
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from research.cv14.m1.bank import Unsupported
from research.cv16 import sbpf

VALUES = (0, 1, 2, 3, 4, 5, 6, 7, 8, 56, 64, 120, 176, 232, 247, 1 << 32, (1 << 32) + 8, 2 << 32, (1 << 63) + 1, (1 << 64) - 1)
HEAD = ((16, 2), (18, 2), (20, 4), (24, 8), (32, 8), (40, 8), (48, 4), (52, 2), (54, 2), (56, 2), (58, 2), (60, 2), (62, 2))
PART = ((0, 4), (4, 4), (8, 8), (16, 8), (24, 8), (32, 8), (40, 8), (48, 8))


def build(parts, more=0, entry=0, kind=3):
    """A small v3 file: the given parts as (access, address, bytes), and ``more`` further program headers full of noise."""
    count = len(parts) + more
    at, heads, body = 64 + 56 * count, b"", b""
    for access, address, data in parts:
        heads += struct.pack("<IIQQQQQQ", 1, access, at + len(body), address, address, len(data), len(data), 8)
        body += data
    heads += b"\xa5" * 56 * more
    return struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\2\1\1" + bytes(9), kind, 247, 1, sbpf.CODE + entry, 64, 0, 3, 64, 56, count, 0, 0, 0) + heads + body


def cases(files):
    code, data, rng = bytes(range(8)) * 4, bytes(16), random.Random(17)
    bases = [build([(1, sbpf.CODE, code)]), build([(4, 0, data), (1, sbpf.CODE, code)]), build([(4, 0, b""), (1, sbpf.CODE, code)]), build([(4, 0, data)]),
             *(build(parts, more, 8, kind) for parts in ([(1, sbpf.CODE, code)], [(4, 0, data), (1, sbpf.CODE, code)]) for more in (0, 1, 2, 5) for kind in (0, 2, 3))]
    yield from bases
    yield from files
    for base in bases:
        count = struct.unpack_from("<H", base, 56)[0]
        fields = [*HEAD, *((64 + 56 * n + at, size) for n in range(count) for at, size in PART)]
        for at, size in fields:
            for value in (*VALUES, *(struct.unpack_from({2: "<H", 4: "<I", 8: "<Q"}[size], base, at)[0] + d for d in (-8, -1, 1, 8))):
                changed = bytearray(base)
                changed[at:at + size] = (value & (1 << 8 * size) - 1).to_bytes(size, "little")
                yield bytes(changed)
        for n in range(16):
            changed = bytearray(base)
            changed[n] ^= 1
            yield bytes(changed)
        for _ in range(300):
            changed = bytearray(base)
            for _ in range(rng.randint(1, 3)):
                at, size = rng.choice(fields)
                changed[at:at + size] = (rng.choice(VALUES) & (1 << 8 * size) - 1).to_bytes(size, "little")
            yield bytes(changed[:rng.choice([len(base)] * 5 + [0, 47, 63, 64, 119, 120, 127, 128, 175, 176, len(base) - 8])])


def ours(raw):
    try:
        code, entry, constants = sbpf.load(raw)
        return f"{entry} {len(code)} {len(constants)}"
    except Unsupported:
        return "no"


def run(loader, paths):
    listed = list(cases([Path(p).read_bytes() for p in paths]))
    answer = subprocess.run([loader], input="\n".join(c.hex() for c in listed) + "\n", capture_output=True, text=True, check=True, timeout=120).stdout.splitlines()
    for raw, theirs in zip(listed, answer, strict=True):
        if ours(raw) != theirs:
            raise AssertionError(f"we say {ours(raw)}, the reference says {theirs}: {raw[:300].hex()}")
    return {"schema": "crust/cv17/loader-reference/v1", "reference": "solana-sbpf 0.27.0 Executable::load, SBPF v3 only", "files": len(listed), "accepted": sum(a != "no" for a in answer),
            "refused": answer.count("no"), "differences": 0, "real_files": [{"sha256": hashlib.sha256(Path(p).read_bytes()).hexdigest(), "bytes": Path(p).stat().st_size} for p in paths],
            "cases_sha256": hashlib.sha256(b"".join(len(c).to_bytes(4, "little") + c for c in listed)).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--loader", required=True)
    parser.add_argument("files", nargs="*")
    args = parser.parse_args()
    print(json.dumps(run(args.loader, args.files), indent=2))
