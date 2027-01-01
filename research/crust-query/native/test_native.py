"""Correctness gate for native CQ. Run it before any timing.

    python3 test_native.py /path/to/cq --jq /usr/bin/jq

The reference is Python's exact-integer JSON reader limited to CQ's domain.
"""
import argparse
import json
import random
import subprocess
import tempfile
from pathlib import Path

LIMIT = 2**53
ACCEPTED = ["[]", " [ ] ", "[0]", "[0,0]", "[1,2,3]", "\t[1 ,\r\n2 , 3]\n", "[9007199254740991]",
            "[0,9007199254740991]", "[10,100,1000]"]
REFUSED = ["", " ", "[", "]", "[,]", "[1", "[1,", "[1,]", "[,1]", "[1 2]", "[1,,2]", "[1]]", "[1] 2", "[1][2]",
           "[[1]]", "[-1]", "[-0]", "[+1]", "[01]", "[00]", "[0 0]", "[1.0]", "[1e3]", "[.5]", "[true]", "[null]",
           '["1"]', "{}", "null", "7", "[9007199254740992]", "[9007199254740991,1]", "[99999999999999999999999999]",
           "[1]\0", "\0", "\ufeff[1]", "[\u00a01]", "[1]x", "[NaN]", "[1,/**/2]", "['1']", "[1\x0b]", "[1\x0c]"]


def reference(raw):
    """The exact answer, or None when the document is outside CQ's domain."""
    def integer(text):
        if text.startswith("-"):
            raise ValueError("negative")
        return int(text)

    try:
        data = json.loads(raw.decode("utf-8"), parse_int=integer)
    except (ValueError, RecursionError):
        return None
    if not isinstance(data, list) or any(type(x) is not int or x >= LIMIT for x in data) or sum(data) >= LIMIT:
        return None
    return str(sum(data)) if data else "null"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cq", type=Path)
    parser.add_argument("--jq", type=Path)
    parser.add_argument("--cases", type=int, default=6000)
    parser.add_argument("--seed", type=int, default=20261225)
    options = parser.parse_args()
    counts = {"accepted": 0, "refused": 0, "jq_agreements": 0}
    with tempfile.TemporaryDirectory() as name:
        path = Path(name) / "case.json"

        def check(raw, jq=False):
            path.write_bytes(raw)
            got = subprocess.run([options.cq.resolve(), "add", path], capture_output=True, text=True, timeout=30)
            want = reference(raw)
            if want is None:
                assert got.returncode == 2 and got.stdout == "" and got.stderr.startswith("cq: "), (raw[:80], got)
                counts["refused"] += 1
                return
            assert (got.returncode, got.stdout, got.stderr) == (0, want + "\n", ""), (raw[:80], want, got)
            counts["accepted"] += 1
            if jq and options.jq:
                other = subprocess.run([options.jq, "add", path], capture_output=True, text=True, timeout=30)
                assert (other.returncode, other.stdout) == (0, got.stdout), (raw[:80], other)
                counts["jq_agreements"] += 1

        for text in ACCEPTED:
            assert reference(text.encode()) is not None, text
            check(text.encode(), jq=True)
        for text in REFUSED:
            assert reference(text.encode()) is None, text
            check(text.encode())

        rng = random.Random(options.seed)
        space = lambda: "".join(rng.choice(" \t\r\n") for _ in range(rng.choice([0, 0, 0, 1, 3])))  # noqa: E731
        alphabet = b"0123456789[],,  \n\t-+.eE\"{}:ntfx\0\xff"
        for index in range(options.cases):
            values = [rng.randrange(10 ** rng.randint(1, 17)) for _ in range(rng.randrange(7))]
            raw = (space() + "[" + ",".join(f"{space()}{v}{space()}" for v in values) + space() + "]" + space()).encode()
            if index % 3:
                raw = bytearray(raw)
                for _ in range(rng.randint(1, 2)):
                    at, kind = rng.randrange(len(raw) + 1), rng.randrange(3)
                    if kind == 0:
                        raw[at:at] = bytes([rng.choice(alphabet)])
                    elif raw:
                        raw[at:at + 1] = b"" if kind == 1 else bytes([rng.choice(alphabet)])
                raw = bytes(raw)
            check(raw, jq=index % 10 == 0)

        # Put every kind of token across the 64 KiB read boundary.
        for shift in range(-12, 13):
            check(b" " * (65536 + shift) + b"[12345, 0 ,67890]", jq=True)
            check(b" " * (65536 + shift) + b"[12345, 01]")
        for size in (1, 1000, 250000):
            check(json.dumps([rng.randrange(10**9) for _ in range(size)], separators=(",", ":")).encode(), jq=True)
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
