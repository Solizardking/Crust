"""Crust client: one local command for compile, fixture runs and model verification."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from compiler.errors import CompileError
from crust_prover import TARGETS, checked_source, prove
from studio.service import compile_source, json_text, policy_fixture

def main(argv=None):
    parser = argparse.ArgumentParser(prog="crust-client", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("compile","fixture","prove","verify"):
        sub = commands.add_parser(command)
        sub.add_argument("source", type=Path)
        if command != "compile":
            sub.add_argument("--target", choices=tuple(TARGETS), default="solana.edgenet")
        if command in {"fixture", "verify"}:
            sub.add_argument("--scenario", default="replay")
        if command in {"prove","verify"}:
            sub.add_argument("--lean", default="lean")
    args = parser.parse_args(argv)
    try:
        source = checked_source(args.source)
        if args.command == "compile":
            # Print exact IR bytes, without lossy JSON number conversions.
            print(compile_source(source)["ir_text"], end="")
            return 0
        if args.command == "fixture":
            print(policy_fixture(source,args.target,args.scenario)["receipt_text"], end="")
            return 0
        if args.command == "prove":
            result = prove(source,args.target,args.lean)
        else:
            ir = compile_source(source)
            fixture = policy_fixture(source,args.target,args.scenario)
            proof = prove(source,args.target,args.lean)
            result = {"schema":"crust/local-verification-run/v1",
                      "typed_ir_sha256": hashlib.sha256(ir["ir_text"].encode()).hexdigest(),
                      "fixture_receipt": json.loads(fixture["receipt_text"]),
                      "model_check":proof, "verified_on_chain":False}
        print(json_text(result),end="")
        return 0
    except (OSError, ValueError, CompileError, NotImplementedError, subprocess.TimeoutExpired) as error:
        parser.exit(1,f"crust-client: {error}\n")

if __name__ == "__main__":
    raise SystemExit(main())
