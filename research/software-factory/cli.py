#!/usr/bin/env python3
"""Adapter CLI for Crust Solana Software Factory (M0/M1).

Commands:
  cli.py new --template agent-budget --out ./demo
  cli.py plan ./demo/factory.json
  cli.py run ./demo/factory.json --local-only --out ./run
  cli.py verify ./run/receipt.json [--expected-sha256 DIGEST] [--bytes-only] [--promote]
  cli.py status ./run
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from controller import (  # noqa: E402
    FactoryValidationError,
    canonical_pretty,
    sha256_file,
    sha256_json,
    validate_job_manifest,
    validate_passport,
)
from runner import run_factory_job  # noqa: E402
from verify import VerificationError, verify_bundle  # noqa: E402


def _default_repo_root() -> Path:
    return HERE.parents[1]


def _git_rev_parse(repo_root: Path, ref: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", ref],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def cmd_new(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.template != "agent-budget":
        print(f"error: unsupported template {args.template!r}", file=sys.stderr)
        return 2

    commit = _git_rev_parse(repo_root, "HEAD")
    tree_sha = _git_rev_parse(repo_root, "HEAD^{tree}")

    prog_rel = "examples/programs/agent_budget.crust"
    lean_rel = "examples/evidence-set/AgentBudget.lean"
    spec_rel = "research/software-factory/fixtures/SPEC.md"
    fx_rel = "research/software-factory/fixtures/agent_budget_fixtures.json"

    manifest = {
        "schema": "crust/factory-job/v1",
        "job_id": args.job_id,
        "mode": "offline",
        "template": "agent-budget",
        "source": {
            "repository": "Solizardking/Crust",
            "commit": commit,
            "tree_sha": tree_sha,
            "program_path": prog_rel,
            "program_sha256": sha256_file(repo_root / prog_rel),
            "network_target": "both",
        },
        "spec_path": spec_rel,
        "spec_sha256": sha256_file(repo_root / spec_rel),
        "lean_model": {
            "path": lean_rel,
            "sha256": sha256_file(repo_root / lean_rel),
            "theorems": [
                "a_refused_call_changes_nothing",
                "spent_never_passes_the_limit",
            ],
            "allowed_axioms": ["propext", "Classical.choice", "Quot.sound"],
        },
        "fixtures": {
            "path": fx_rel,
            "sha256": sha256_file(repo_root / fx_rel),
        },
        "toolchain": {
            "crust_commit": commit,
            "lean_version": "4.37.1",
            "z3_version": "5.5.0",
            "agave_commit": None,
        },
        "policy": {
            "network": "off",
            "allow_sign": False,
            "allow_broadcast": False,
            "max_cpu_seconds": 120,
            "max_log_bytes": 262144,
        },
        "deliverables": [
            "program",
            "idl",
            "client",
            "proof_receipt",
            "model_receipt",
            "runtime_receipt",
        ],
        "gates": [
            "source_pinned",
            "bytecode_checked",
            "model_checked",
            "reference_replayed",
            "independent_review",
        ],
    }
    validate_job_manifest(manifest)
    (out_dir / "factory.json").write_text(canonical_pretty(manifest), encoding="utf-8")
    shutil.copy2(repo_root / spec_rel, out_dir / "SPEC.md")
    print(f"Wrote {out_dir / 'factory.json'} (job_sha256={sha256_json(manifest)})")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    manifest_path = Path(args.manifest).resolve()
    manifest = validate_job_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    plan = {
        "job_id": manifest["job_id"],
        "job_sha256": sha256_json(manifest),
        "policy_sha256": sha256_json(manifest["policy"]),
        "mode": manifest["mode"],
        "template": manifest["template"],
        "program_path": manifest["source"]["program_path"],
        "program_exists": (repo_root / manifest["source"]["program_path"]).is_file(),
        "gates": manifest["gates"],
        "deliverables": manifest["deliverables"],
        "policy": manifest["policy"],
    }
    print(canonical_pretty(plan), end="")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    if args.sandbox == "e2b":
        from e2b_backend import run_factory_job_e2b
        passport = run_factory_job_e2b(
            Path(args.manifest).resolve(),
            repo_root=repo_root,
            out_dir=Path(args.out).resolve(),
            template=args.e2b_template,
            runner_id=args.runner_id,
        )
    else:
        if not args.local_only:
            print("error: M0/M1 local mode requires --local-only (offline mode only)", file=sys.stderr)
            return 2
        passport = run_factory_job(
            Path(args.manifest).resolve(),
            repo_root=repo_root,
            out_dir=Path(args.out).resolve(),
            runner_id=args.runner_id,
        )
    print(
        f"job={passport['job_id']} state={passport['state']} "
        f"release_candidate={passport['release_candidate']} "
        f"content_sha256={passport['content_sha256']}"
    )
    return 0 if passport["state"] not in ("refused", "failed", "blocked", "unsupported") else 1


def cmd_verify(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    try:
        result = verify_bundle(
            Path(args.receipt).resolve(),
            repo_root=repo_root,
            expected_sha256=args.expected_sha256,
            bytes_only=args.bytes_only,
            verifier_runner_id=args.verifier_id,
            promote=args.promote,
        )
    except (VerificationError, FactoryValidationError) as exc:
        print(f"VERIFY FAILED: {exc}", file=sys.stderr)
        return 1
    print(canonical_pretty(result), end="")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    bundle_dir = Path(args.bundle).resolve()
    receipt_path = bundle_dir / "receipt.json" if bundle_dir.is_dir() else bundle_dir
    passport = validate_passport(json.loads(receipt_path.read_text(encoding="utf-8")))
    summary = {
        "job_id": passport["job_id"],
        "state": passport["state"],
        "release_candidate": passport["release_candidate"],
        "content_sha256": passport["content_sha256"],
        "gates": passport["gates"],
        "refusal_grounds": passport["refusal_grounds"],
    }
    print(canonical_pretty(summary), end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="crust-factory", description="Crust Solana Software Factory M0/M1 CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_new = sub.add_parser("new", help="Create a factory job manifest from a template")
    p_new.add_argument("--template", default="agent-budget")
    p_new.add_argument("--job-id", default="agent_budget_demo")
    p_new.add_argument("--out", required=True)
    p_new.add_argument("--repo-root", default=str(_default_repo_root()))
    p_new.set_defaults(func=cmd_new)

    p_plan = sub.add_parser("plan", help="Validate and display a factory job plan")
    p_plan.add_argument("manifest")
    p_plan.add_argument("--repo-root", default=str(_default_repo_root()))
    p_plan.set_defaults(func=cmd_plan)

    p_run = sub.add_parser("run", help="Run a factory job offline in an isolated sandbox")
    p_run.add_argument("manifest")
    p_run.add_argument("--local-only", action="store_true")
    p_run.add_argument("--sandbox", choices=("local", "e2b"), default="local")
    p_run.add_argument("--e2b-template", default="base")
    p_run.add_argument("--out", required=True)
    p_run.add_argument("--runner-id", default="worker-primary-1")
    p_run.add_argument("--repo-root", default=str(_default_repo_root()))
    p_run.set_defaults(func=cmd_run)

    p_ver = sub.add_parser("verify", help="Verify a factory bundle (full independent re-check by default)")
    p_ver.add_argument("receipt")
    p_ver.add_argument("--expected-sha256", default=None)
    p_ver.add_argument("--bytes-only", action="store_true")
    p_ver.add_argument("--promote", action="store_true")
    p_ver.add_argument("--verifier-id", default="verifier-independent-1")
    p_ver.add_argument("--repo-root", default=str(_default_repo_root()))
    p_ver.set_defaults(func=cmd_verify)

    p_st = sub.add_parser("status", help="Show the status of a factory run bundle")
    p_st.add_argument("bundle")
    p_st.set_defaults(func=cmd_status)

    parsed = parser.parse_args(argv)
    return parsed.func(parsed)


if __name__ == "__main__":
    raise SystemExit(main())
