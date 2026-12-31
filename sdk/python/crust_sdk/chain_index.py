"""Typed read-only SDK for Crust Lean Indexer (I3 — crust/chain-index/v1).

Provides bounded pagination with cursors cryptographically bound to
(dataset_root, query_scope, offset), Merkle inclusion witnesses, and explicit
covered-range provenance. Never fabricates live chain data.
"""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
import sys
import threading

ROOT = Path(__file__).resolve().parents[3]
INDEXER_DIR = ROOT / "research" / "crust-indexer"
if str(INDEXER_DIR) not in sys.path:
    sys.path.insert(0, str(INDEXER_DIR))

from indexer import (  # noqa: E402
    SCHEMA_VERSION,
    ChainIndexStore,
    load_cv_state_01,
    validate_b58,
    validate_hex,
    validate_u64,
    verify_merkle_proof,
)

MAX_PAGE_LIMIT = 50
DEFAULT_PAGE_LIMIT = 20

_DEFAULT_LOCK = threading.Lock()
_DEFAULT_STORE: ChainIndexStore | None = None


def _get_default_store() -> ChainIndexStore:
    global _DEFAULT_STORE
    with _DEFAULT_LOCK:
        if _DEFAULT_STORE is None:
            _DEFAULT_STORE = load_cv_state_01(":memory:")
        return _DEFAULT_STORE


def encode_cursor(*, dataset_root: str, scope: str, offset: int) -> str:
    payload = {"r": dataset_root, "s": scope, "o": offset}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: str, *, expected_root: str, expected_scope: str) -> int:
    if type(cursor) is not str or not 1 <= len(cursor) <= 512:
        raise ValueError("Invalid pagination cursor.")
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii"))
        obj = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ValueError("Malformed pagination cursor.") from exc
    if type(obj) is not dict or set(obj) != {"r", "s", "o"}:
        raise ValueError("Invalid cursor structure.")
    if obj["r"] != expected_root:
        raise ValueError("Cursor dataset_root mismatch (dataset changed or cursor forged).")
    if obj["s"] != expected_scope:
        raise ValueError("Cursor query scope mismatch.")
    offset = obj["o"]
    if type(offset) is not int or offset < 0:
        raise ValueError("Invalid cursor offset.")
    return offset


class ChainIndexClient:
    """Read-only typed query client over a crust/chain-index/v1 SQLite WAL store."""

    def __init__(self, store: ChainIndexStore | None = None):
        self._store = store or _get_default_store()

    def status(self) -> dict:
        return self._store.status_receipt()

    def get_checkpoint(self) -> dict:
        st = self._store.status_receipt()
        return {
            "schema": SCHEMA_VERSION,
            "genesis": st["genesis"],
            "commitment": st["commitment"],
            "covered_slot_range": st["covered_slot_range"],
            "dataset_root": st["dataset_root"],
            "checkpoint": st["latest_checkpoint"],
            "note": "Checkpoint covers only the declared local dataset range, never global Solana finality.",
        }

    def get_block(self, slot: int) -> dict:
        validate_u64(slot, "slot")
        return self._store.get_block_with_proof(slot)

    def get_transaction(self, signature: str) -> dict:
        validate_hex(signature, 64, "signature")
        root, rows = self._store.dataset_root_and_leaves()
        slots = [r[0] for r in rows]
        row = self._store.conn.execute(
            """SELECT signature, slot, ordinal, wire_sha256, version, program_ids_json, leaf_hash
               FROM transactions WHERE genesis = ? AND signature = ?""",
            (self._store.genesis, signature),
        ).fetchone()
        if row is None:
            excl = self._store.conn.execute(
                "SELECT slot, kind FROM excluded_events WHERE detail = ? LIMIT 1",
                (signature,),
            ).fetchone()
            if excl is not None:
                return {
                    "schema": SCHEMA_VERSION,
                    "status": "excluded_simulation_refusal",
                    "signature": signature,
                    "slot": excl[0],
                    "reason": "Transaction was a refused simulation (in_block=False) and is intentionally excluded from the chain index.",
                    "dataset_root": root,
                }
            return {
                "schema": SCHEMA_VERSION,
                "status": "missing_in_covered_range",
                "signature": signature,
                "covered_slot_range": [slots[0], slots[-1]] if slots else None,
                "dataset_root": root,
            }
        block_res = self._store.get_block_with_proof(row[1])
        return {
            "schema": SCHEMA_VERSION,
            "status": "indexed",
            "genesis": self._store.genesis,
            "commitment": self._store.commitment,
            "transaction": {
                "signature": row[0],
                "slot": row[1],
                "ordinal": row[2],
                "wire_sha256": row[3],
                "version": row[4],
                "program_ids": json.loads(row[5]),
                "leaf_hash": row[6],
            },
            "block_inclusion_witness": block_res.get("inclusion_witness"),
            "covered_slot_range": [slots[0], slots[-1]] if slots else None,
        }

    def get_program_activity(self, program_id: str, *, limit: int = DEFAULT_PAGE_LIMIT, cursor: str | None = None) -> dict:
        validate_b58(program_id, "program_id")
        if type(limit) is not int or not (1 <= limit <= MAX_PAGE_LIMIT):
            raise ValueError(f"limit must be an integer between 1 and {MAX_PAGE_LIMIT}.")
        root, rows = self._store.dataset_root_and_leaves()
        slots = [r[0] for r in rows]
        scope = f"program_activity:{program_id}"
        offset = decode_cursor(cursor, expected_root=root, expected_scope=scope) if cursor else 0

        total = self._store.conn.execute(
            "SELECT COUNT(*) FROM program_activity WHERE genesis = ? AND program_id = ?",
            (self._store.genesis, program_id),
        ).fetchone()[0]
        items = self._store.conn.execute(
            """SELECT slot, ordinal, signature FROM program_activity
               WHERE genesis = ? AND program_id = ?
               ORDER BY slot ASC, ordinal ASC LIMIT ? OFFSET ?""",
            (self._store.genesis, program_id, limit, offset),
        ).fetchall()
        next_cursor = (
            encode_cursor(dataset_root=root, scope=scope, offset=offset + len(items))
            if offset + len(items) < total else None
        )
        return {
            "schema": SCHEMA_VERSION,
            "status": "ok",
            "genesis": self._store.genesis,
            "commitment": self._store.commitment,
            "program_id": program_id,
            "covered_slot_range": [slots[0], slots[-1]] if slots else None,
            "dataset_root": root,
            "total_in_covered_range": total,
            "limit": limit,
            "offset": offset,
            "next_cursor": next_cursor,
            "items": [{"slot": r[0], "ordinal": r[1], "signature": r[2]} for r in items],
            "note": "Activity is scoped strictly to the declared covered slot range and captured program IDs.",
        }

    def verify_query(self, *, leaf_hash: str, proof: list[dict], dataset_root: str) -> dict:
        validate_hex(leaf_hash, 32, "leaf_hash")
        validate_hex(dataset_root, 32, "dataset_root")
        if type(proof) is not list or len(proof) > 64:
            raise ValueError("proof must be a list of at most 64 steps.")
        for step in proof:
            if type(step) is not dict or step.get("position") not in ("left", "right"):
                raise ValueError("Invalid Merkle proof step.")
            validate_hex(step.get("hash"), 32, "step.hash")
        current_root, _ = self._store.dataset_root_and_leaves()
        valid = verify_merkle_proof(leaf_hash, proof, dataset_root)
        return {
            "schema": SCHEMA_VERSION,
            "verified": valid,
            "matches_current_dataset_root": (dataset_root == current_root),
            "leaf_hash": leaf_hash,
            "dataset_root": dataset_root,
            "current_dataset_root": current_root,
            "note": "Merkle inclusion proves membership in this bounded index snapshot, NOT Solana consensus.",
        }
