"""Go through all the accounts of a checkpoint and make its three trees again.

A receipt proves that a page has every entry of the owner or mint index for its key. It cannot show that an account got an entry in the
first place (`Follows` in lean/CrustDas/Consistency.lean). Who has all the accounts can check that, once for each checkpoint, and then say
so in `TrustedCheckpointPolicy.checkpoint_indexes_checked`.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any, Iterable

from .merkle import SortedMerkleTree, compute_checkpoint_root
from .projection import PRIMARY_FIELDS, index_entry, is_token_account
from .decoders import classify_account
from .schema import SCHEMA_VERSION, canonical_json_bytes, sha256_hex


class AuditError(ValueError):
    """The accounts are not what the checkpoint says, or an index is not what the accounts say."""


@dataclass(frozen=True)
class IndexAudit:
    accounts: int
    entries: int
    index_root: str


def index_items(rows: Iterable[dict[str, Any]], index: str) -> list[tuple[bytes, bytes]]:
    """The leaves of the `owner` or `mint` index, from the accounts alone."""
    return sorted(
        ((row["decoded"][index] + "\x00" + row["pubkey"]).encode("utf-8"), canonical_json_bytes(index_entry(row)))
        for row in rows if is_token_account(row)
    )


def audit_checkpoint(accounts: Iterable[tuple[dict[str, Any], str]], checkpoint: Any) -> IndexAudit:
    """`accounts` are all primary rows with their bytes in base64. Nothing of a row is believed: the bytes are hashed and decoded again."""
    rows = []
    for row, data_b64 in accounts:
        raw = base64.b64decode(data_b64, validate=True)
        if set(row) != set(PRIMARY_FIELDS) or sha256_hex(raw) != row["data_sha256"]:
            raise AuditError(f"the bytes of {row.get('pubkey')} are not the ones in its row")
        kind, decoded, _ = classify_account(row["pubkey"], row["owner"], raw, row["is_tombstone"])
        if canonical_json_bytes([kind, decoded]) != canonical_json_bytes([row["asset_kind"], row["decoded"]]):
            raise AuditError(f"the row of {row['pubkey']} does not say what its bytes say")
        rows.append(row)
    rows.sort(key=lambda row: row["pubkey"])
    if len({row["pubkey"] for row in rows}) != len(rows):
        raise AuditError("one account twice")
    entries = {index: index_items(rows, index) for index in ("owner", "mint")}
    roots = {
        "primary_root": SortedMerkleTree([(row["pubkey"].encode("utf-8"), canonical_json_bytes(row)) for row in rows]).root_hex,
        "owner_index_root": SortedMerkleTree(entries["owner"]).root_hex,
        "mint_index_root": SortedMerkleTree(entries["mint"]).root_hex,
    }
    for name, root in roots.items():
        if getattr(checkpoint, name) != root:
            raise AuditError(f"{name} is not the one that these accounts give")
    index_root = compute_checkpoint_root(
        genesis_hash=checkpoint.genesis_hash, schema_version=SCHEMA_VERSION, slot=checkpoint.slot,
        prev_checkpoint_root=checkpoint.prev_checkpoint_root, **roots)
    if index_root != checkpoint.index_root:
        raise AuditError("index_root does not follow from the parts of the checkpoint")
    return IndexAudit(len(rows), len(entries["owner"]), index_root)
