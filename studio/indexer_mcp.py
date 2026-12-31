"""Read-only MCP tools for Crust Lean Indexer (I3 — crust/chain-index/v1)."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SDK_PATH = ROOT / "sdk" / "python"
if str(SDK_PATH) not in sys.path:
    sys.path.insert(0, str(SDK_PATH))

from crust_sdk.chain_index import ChainIndexClient  # noqa: E402


def tools(make_tool) -> list[dict]:
    return [
        make_tool(
            "crust_index_status",
            "Read-only status, covered slot range, dataset Merkle root, excluded simulation count, and honest limitations for the Crust Lean Indexer.",
        ),
        make_tool(
            "crust_index_get_block",
            "Fetch an indexed block by slot with Merkle inclusion witness, distinguishing indexed vs slot_skip_gap vs outside_covered_range.",
            {"slot": {"type": "integer", "minimum": 0, "description": "Solana slot number (u64)."}},
            ["slot"],
        ),
        make_tool(
            "crust_index_get_transaction",
            "Fetch an indexed transaction by 64-byte lowercase hex signature with block inclusion witness, or report excluded simulation refusal / missing.",
            {"signature": {"type": "string", "description": "64-byte lowercase hex transaction wire signature."}},
            ["signature"],
        ),
        make_tool(
            "crust_index_get_program_activity",
            "Bounded paginated program activity query with cursor bound to dataset_root and query scope.",
            {
                "program_id": {"type": "string", "description": "Base58 Solana program ID."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "description": "Page size (1-50, default 20)."},
                "cursor": {"type": "string", "description": "Opaque cursor bound to dataset_root and query scope."},
            },
            ["program_id"],
        ),
        make_tool(
            "crust_index_verify_query",
            "Independently verify a crust/chain-index/v1 Merkle inclusion proof against a dataset root (membership only, not consensus).",
            {
                "leaf_hash": {"type": "string", "description": "32-byte lowercase hex leaf SHA-256."},
                "proof": {"type": "array", "description": "Merkle proof path [{position: left|right, hash: hex}]."},
                "dataset_root": {"type": "string", "description": "32-byte lowercase hex expected dataset root."},
            },
            ["leaf_hash", "proof", "dataset_root"],
        ),
        make_tool(
            "crust_index_get_checkpoint",
            "Return the latest durable monotonic SQLite WAL checkpoint and dataset root for the covered range.",
        ),
    ]


def call(name: str, args: dict, client: ChainIndexClient | None = None) -> dict:
    cli = client or ChainIndexClient()
    if name == "crust_index_status":
        return cli.status()
    if name == "crust_index_get_block":
        return cli.get_block(args["slot"])
    if name == "crust_index_get_transaction":
        return cli.get_transaction(args["signature"])
    if name == "crust_index_get_program_activity":
        return cli.get_program_activity(
            args["program_id"],
            limit=args.get("limit", 20),
            cursor=args.get("cursor"),
        )
    if name == "crust_index_verify_query":
        return cli.verify_query(
            leaf_hash=args["leaf_hash"],
            proof=args["proof"],
            dataset_root=args["dataset_root"],
        )
    if name == "crust_index_get_checkpoint":
        return cli.get_checkpoint()
    raise ValueError(f"Unknown indexer_mcp tool: {name}")
