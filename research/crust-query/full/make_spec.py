#!/usr/bin/env python3
"""Write the file that race38_local.py reads as --spec, from checkouts of the two pinned example sources."""
import argparse
import json
from pathlib import Path
import subprocess

PINS = {"jaq": "6ff4cef8c8ed6ad4bcf6684771e5776786896cfc", "zq": "794f544380df7be5ffae9ac192dbfffd5392580c"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in PINS:
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    for name, commit in PINS.items():
        folder = getattr(options, name)
        head = subprocess.check_output(["git", "-C", folder, "rev-parse", "HEAD"], text=True).strip()
        if head != commit or subprocess.check_output(["git", "-C", folder, "status", "--porcelain"]):
            raise SystemExit(f"{name} must be a clean checkout of {commit}")
    examples, data = options.jaq / "examples", options.zq / "benchmarks/data"
    benches = [json.loads(line) for line in (examples / "benches.json").read_text().splitlines()]
    spec = {
        "tinyJson": (data / "tiny.json").read_text(), "bfJq": (examples / "bf.jq").read_text(), "fibBf": (examples / "fib.bf").read_text(),
        "hugeSh": (data / "huge.generator.sh").read_text(), "wideSh": (data / "huge_wide.generator.sh").read_text(), "benches": benches,
        "queries": {b["name"]: (examples / "benches" / f"{b['name']}.jq").read_text().rstrip("\n") for b in benches},
    }
    options.out.write_text(json.dumps(spec, indent=2))


if __name__ == "__main__":
    main()
