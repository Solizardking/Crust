#!/usr/bin/env python3
"""Offline create/build/client-test preview; never signs or deploys."""
from __future__ import annotations
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

TEMPLATES = {"starter": "agent_budget", "escrow": "escrow", "swap": "swap_pool", "lending": "lending_book"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", choices=TEMPLATES)
    parser.add_argument("output", type=Path, help="new directory; existing paths are refused")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--compile-only", action="store_true", help="explicitly skip proof; client smoke test only")
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    name = TEMPLATES[args.template]
    cli = repo / "crust"
    source = Path(__file__).with_name("lending_book.crust") if args.template == "lending" else repo / "examples" / "programs" / f"{name}.crust"
    node = shutil.which("node")
    if not cli.is_file() or not source.is_file() or not node:
        parser.error("Crust checkout, template, and Node.js (22.18+) are required")
    out = args.output.resolve()
    try:
        out.mkdir(parents=False, exist_ok=False)
        program = out / source.name
        shutil.copyfile(source, program)
        build = out / "build"
        command = [sys.executable, str(cli), "program", str(program), "--out-dir", str(build)]
        if args.compile_only:
            command.append("--no-proof")
        subprocess.run(command, cwd=repo, check=True)
        subprocess.run([sys.executable, str(cli), "client-gen", str(build / f"{name}.idl.json"), "--out-dir", str(out / "clients")], cwd=repo, check=True)
        subprocess.run([node, "--experimental-strip-types", str(out / "clients" / "ts" / "client.test.ts")], cwd=out, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Quickstart stopped: {exc}", file=sys.stderr)
        return 1
    print("Build and generated TypeScript client smoke test passed." if args.compile_only else "Build, written-rule proof, and generated TypeScript client smoke test passed.")
    print("No Solana runtime replay or deployment was run.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
