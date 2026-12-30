"""Lazy wrapper registering `crust agent ...` in crustcli without slowing startup."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

_KIT_DIR = Path(__file__).resolve().parent.parent / "research" / "agent-kit"


def _dispatch(cmd_name: str):
    def _run(args):
        if str(_KIT_DIR) not in sys.path:
            sys.path.insert(0, str(_KIT_DIR))
        mod = importlib.import_module("cli")
        return getattr(mod, cmd_name)(args)
    return _run


def add_parser(sub) -> None:
    p = sub.add_parser("agent", help="Crust Agent Kit (M2 local runtime, CLI, and stdio MCP)")
    asub = p.add_subparsers(dest="agent_command", required=True)

    a = asub.add_parser("init", help="initialize a local isolated agent workspace")
    a.add_argument("dir", type=Path)
    a.add_argument("--name", required=True)
    a.add_argument("--owner", default="local-owner")
    a.add_argument("--limit", type=int, default=100)
    a.add_argument("--include-consequential-stub", action="store_true")
    a.set_defaults(func=_dispatch("cmd_init"))

    a = asub.add_parser("inspect", help="inspect manifest, constitution hashes, and durable journal")
    a.add_argument("dir", type=Path)
    a.set_defaults(func=_dispatch("cmd_inspect"))

    a = asub.add_parser("propose", help="submit a typed proposal through the CLAWD lifecycle")
    a.add_argument("dir", type=Path)
    a.add_argument("--tool", required=True)
    a.add_argument("--nonce", type=int, required=True)
    a.add_argument("--amount", type=int, required=True)
    a.add_argument("--expires-slot", type=int, default=None)
    a.add_argument("--idempotency-key", default=None)
    a.add_argument("--approval-id", default=None)
    a.set_defaults(func=_dispatch("cmd_propose"))

    a = asub.add_parser("verify", help="verify manifest, journal receipt chain, and M1 proofs")
    a.add_argument("dir", type=Path)
    a.add_argument("--skip-m1", action="store_true")
    a.set_defaults(func=_dispatch("cmd_verify"))

    a = asub.add_parser("run", help="run deterministic offline fixture workload")
    a.add_argument("dir", type=Path)
    a.add_argument("--fixture", action="store_true", required=True)
    a.set_defaults(func=_dispatch("cmd_run"))

    a = asub.add_parser("prepare", help="prepare unsigned Devnet artifact preview (no deploy/sign)")
    a.add_argument("--devnet", action="store_true", required=True)
    a.add_argument("--out", type=Path, required=True)
    a.set_defaults(func=_dispatch("cmd_prepare"))

    a = asub.add_parser("mcp", help="start conformant local stdio MCP server for workspace")
    a.add_argument("dir", type=Path)
    a.set_defaults(func=_dispatch("cmd_mcp"))
