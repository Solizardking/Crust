"""CLI for Crust Agent Kit (M2): init, inspect, propose, verify, run, prepare, mcp."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = KIT_DIR.parents[1]
for p in (str(REPO_ROOT), str(REPO_ROOT / "sdk/python"), str(KIT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from agent_manifest import verify_agent_manifest
from manifest_validator import canonical_bytes
from mcp_server import serve_workspace_stdio
from prepare import prepare as prepare_preview
from runtime import AgentRuntime
from verify_m1 import run_m1_verification


def cmd_init(args: argparse.Namespace) -> int:
    rt = AgentRuntime.init_workspace(
        workspace_dir=args.dir,
        agent_id=args.name,
        owner_id=args.owner,
        budget_limit=args.limit,
        cluster="local-fixture",
        include_consequential_stub=args.include_consequential_stub,
    )
    out = {
        "status": "initialized",
        "workspace": str(args.dir),
        "agent_id": rt.manifest["agent_id"],
        "owner_id": rt.manifest["owner_id"],
        "manifest_sha256": rt.manifest["manifest_sha256"],
        "constitution_source_sha256": rt.source_sha256,
        "constitution_elf_sha256": rt.elf_sha256,
        "budget_limit": rt.manifest["budget_limit"],
        "network_allowed": False,
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    rt = AgentRuntime.load_workspace(args.dir)
    sensed = rt.sense()
    integrity = rt.journal.verify_integrity(rt.manifest, rt.elf_sha256)
    out = {
        "sense": sensed,
        "journal_integrity": integrity,
        "tools": [
            {"name": t["name"], "version": t["version"], "read_only": t["read_only"], "approval_required": t["approval_required"]}
            for t in rt.manifest["tools"]
        ],
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0 if integrity["ok"] else 1


def cmd_propose(args: argparse.Namespace) -> int:
    rt = AgentRuntime.load_workspace(args.dir)
    proposal = {
        "tool": args.tool,
        "nonce": args.nonce,
        "amount": args.amount,
    }
    if args.expires_slot is not None:
        proposal["expires_slot"] = args.expires_slot
    if args.idempotency_key is not None:
        proposal["idempotency_key"] = args.idempotency_key
    if args.approval_id is not None:
        proposal["approval_id"] = args.approval_id
    receipt = rt.execute_action(proposal)
    print(canonical_bytes(receipt).decode("utf-8"))
    return 0 if receipt["status"] != "refused" else 1


def cmd_verify(args: argparse.Namespace) -> int:
    rt = AgentRuntime.load_workspace(args.dir)
    manifest_sha = verify_agent_manifest(
        rt.manifest,
        expected_source_sha256=rt.source_sha256,
        expected_elf_sha256=rt.elf_sha256,
    )
    integrity = rt.journal.verify_integrity(rt.manifest, rt.elf_sha256)
    out = {
        "manifest_sha256": manifest_sha,
        "journal_integrity": integrity,
        "m1_proof_check": "skipped" if args.skip_m1 else "ran",
    }
    if not args.skip_m1:
        m1 = run_m1_verification()
        out["m1_summary"] = {
            "lean_version": m1["evidence_layers"]["1_lean_source_model"]["lean_version"],
            "m0_theorems": m1["evidence_layers"]["1_lean_source_model"]["m0_model"]["theorem_count"],
            "m1_theorems": m1["evidence_layers"]["1_lean_source_model"]["m1_model"]["theorem_count"],
            "crust_status": m1["evidence_layers"]["2_crust_source_and_elf_proof"]["status"],
            "correspondence_passed": m1["evidence_layers"]["3_interface_correspondence"]["passed"],
        }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0 if integrity["ok"] else 1


def cmd_run(args: argparse.Namespace) -> int:
    if not args.fixture:
        print("error: only --fixture offline execution is permitted in M2", file=sys.stderr)
        return 2
    rt = AgentRuntime.load_workspace(args.dir)
    st = rt.sense()
    base_nonce = st["next_nonce"]
    slot = st["trusted_slot"]
    sequence = [
        {"tool": "fixture_quote", "nonce": base_nonce, "amount": 60, "expires_slot": slot + 50},
        {"tool": "fixture_risk", "nonce": base_nonce, "amount": 1, "expires_slot": slot + 50},
        {"tool": "fixture_risk", "nonce": base_nonce + 1, "amount": 50, "expires_slot": slot + 50},
        {"tool": "fixture_risk", "nonce": base_nonce + 1, "amount": 40, "expires_slot": slot + 50},
    ]
    for prop in sequence:
        rec = rt.execute_action(prop)
        print(canonical_bytes(rec).decode("utf-8"))
    return 0


def cmd_prepare(args: argparse.Namespace) -> int:
    if not args.devnet:
        print("error: --devnet is required; mainnet preparation is forbidden", file=sys.stderr)
        return 2
    receipt = prepare_preview(KIT_DIR / "constitution.crust", args.out)
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


def cmd_mcp(args: argparse.Namespace) -> int:
    return serve_workspace_stdio(args.dir)


def build_parser(subparsers=None) -> argparse.ArgumentParser | None:
    if subparsers is None:
        parser = argparse.ArgumentParser(prog="crust agent", description="Crust Agent Kit M2 local CLI")
        sub = parser.add_subparsers(dest="agent_command", required=True)
    else:
        parser = None
        p = subparsers.add_parser("agent", help="Crust Agent Kit (M2 local runtime, CLI, and stdio MCP)")
        sub = p.add_subparsers(dest="agent_command", required=True)

    a = sub.add_parser("init", help="initialize a local isolated agent workspace")
    a.add_argument("dir", type=Path)
    a.add_argument("--name", required=True, help="unique agent ID")
    a.add_argument("--owner", default="local-owner", help="bound owner ID")
    a.add_argument("--limit", type=int, default=100, help="u64 budget limit")
    a.add_argument("--include-consequential-stub", action="store_true")
    a.set_defaults(func=cmd_init)

    a = sub.add_parser("inspect", help="inspect manifest, constitution hashes, and durable journal")
    a.add_argument("dir", type=Path)
    a.set_defaults(func=cmd_inspect)

    a = sub.add_parser("propose", help="submit a typed proposal through the CLAWD lifecycle")
    a.add_argument("dir", type=Path)
    a.add_argument("--tool", required=True)
    a.add_argument("--nonce", type=int, required=True)
    a.add_argument("--amount", type=int, required=True)
    a.add_argument("--expires-slot", type=int, default=None)
    a.add_argument("--idempotency-key", default=None)
    a.add_argument("--approval-id", default=None)
    a.set_defaults(func=cmd_propose)

    a = sub.add_parser("verify", help="verify manifest, journal receipt chain, and M1 proofs")
    a.add_argument("dir", type=Path)
    a.add_argument("--skip-m1", action="store_true", help="skip Lean/Z3 re-proving for quick journal verification")
    a.set_defaults(func=cmd_verify)

    a = sub.add_parser("run", help="run deterministic offline fixture workload")
    a.add_argument("dir", type=Path)
    a.add_argument("--fixture", action="store_true", required=True)
    a.set_defaults(func=cmd_run)

    a = sub.add_parser("prepare", help="prepare unsigned Devnet artifact preview (no deploy/sign)")
    a.add_argument("--devnet", action="store_true", required=True)
    a.add_argument("--out", type=Path, required=True)
    a.set_defaults(func=cmd_prepare)

    a = sub.add_parser("mcp", help="start conformant local stdio MCP server for workspace")
    a.add_argument("dir", type=Path)
    a.set_defaults(func=cmd_mcp)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    assert parser is not None
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
