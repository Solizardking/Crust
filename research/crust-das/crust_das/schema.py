"""Typed schemas, canonical encoding, and strict validation for crustDAS."""
from __future__ import annotations

from dataclasses import dataclass, field
import base64
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

# Reuse validated base58/pubkey helpers from research/lib-02-solana-spl-types
_SPL_TYPES_DIR = Path(__file__).resolve().parents[2] / "lib-02-solana-spl-types"
if _SPL_TYPES_DIR.is_dir() and str(_SPL_TYPES_DIR) not in sys.path:
    sys.path.insert(0, str(_SPL_TYPES_DIR))

from solana_spl_types import (  # type: ignore  # noqa: E402
    PUBKEY_LEN,
    U64_MAX,
    base58_decode,
    base58_encode,
    pubkey_from_base58,
    pubkey_to_base58,
)

SCHEMA_VERSION = "crust/das-index/v1"
RECEIPT_SCHEMA_VERSION = "crust/das-query/v2"
EVENT_SCHEMA_VERSION = "crust/das-event/v1"

SYSTEM_PROGRAM_ID = "11111111111111111111111111111111"
SPL_TOKEN_PROGRAM_ID = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
SPL_TOKEN_2022_PROGRAM_ID = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"

VALID_TRUST_LEVELS = (
    "fixture_replay",
    "local_agave_snapshot",
    "rpc_observed_unauthenticated",
    "independently_replayed_scoped",
    "consensus_authenticated",
)

TRUST_RANK = {
    "rpc_observed_unauthenticated": 0,
    "fixture_replay": 1,
    "local_agave_snapshot": 2,
    "independently_replayed_scoped": 3,
    "consensus_authenticated": 4,
}


class SchemaError(ValueError):
    """Raised when an event, checkpoint, cursor, or receipt fails strict validation."""


def check_u64(value: Any, name: str = "value") -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SchemaError(f"{name} must be an integer u64, got {type(value).__name__}")
    if value < 0 or value > U64_MAX:
        raise SchemaError(f"{name} out of u64 range: {value}")
    return value


def checked_add_u64(a: int, b: int, name: str = "sum") -> int:
    check_u64(a, f"{name}.a")
    check_u64(b, f"{name}.b")
    res = a + b
    if res > U64_MAX:
        raise SchemaError(f"u64 overflow in {name}: {a} + {b}")
    return res


def checked_sub_u64(a: int, b: int, name: str = "diff") -> int:
    check_u64(a, f"{name}.a")
    check_u64(b, f"{name}.b")
    if a < b:
        raise SchemaError(f"u64 underflow in {name}: {a} - {b}")
    return a - b


def validate_pubkey(text: Any, name: str = "pubkey") -> str:
    if not isinstance(text, str) or not text:
        raise SchemaError(f"{name} must be a non-empty base58 string")
    try:
        raw = pubkey_from_base58(text)
    except ValueError as exc:
        raise SchemaError(f"invalid {name}: {exc}") from exc
    canonical = pubkey_to_base58(raw)
    if canonical != text:
        raise SchemaError(f"non-canonical base58 {name}: {text!r} != {canonical!r}")
    return canonical


def validate_hash_b58(text: Any, name: str = "hash") -> str:
    return validate_pubkey(text, name)


def validate_sha256_hex(text: Any, name: str = "sha256") -> str:
    if not isinstance(text, str) or len(text) != 64:
        raise SchemaError(f"{name} must be 64 lowercase hex chars")
    try:
        int(text, 16)
    except ValueError as exc:
        raise SchemaError(f"invalid hex in {name}") from exc
    if text != text.lower():
        raise SchemaError(f"{name} must be lowercase hex")
    return text


def canonical_json_bytes(obj: Any) -> bytes:
    """Deterministic compact UTF-8 JSON encoding (no NaN/Inf, sorted keys)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class AccountChangeEvent:
    """Typed account-change event preserving source provenance without guessed clocks."""

    genesis_hash: str
    slot: int
    blockhash: str
    parent_blockhash: str
    session_id: str
    write_version: int
    pubkey: str
    owner: str
    lamports: int
    executable: bool
    rent_epoch: int
    data_b64: str
    data_sha256: str
    tx_signature: str | None = None
    rooted: bool = True
    is_tombstone: bool = False
    schema_version: str = EVENT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != EVENT_SCHEMA_VERSION:
            raise SchemaError(f"unknown event schema_version: {self.schema_version!r}")
        validate_hash_b58(self.genesis_hash, "genesis_hash")
        check_u64(self.slot, "slot")
        validate_hash_b58(self.blockhash, "blockhash")
        validate_hash_b58(self.parent_blockhash, "parent_blockhash")
        if not isinstance(self.session_id, str) or not self.session_id or len(self.session_id) > 128:
            raise SchemaError("session_id must be a non-empty string <= 128 chars")
        check_u64(self.write_version, "write_version")
        validate_pubkey(self.pubkey, "pubkey")
        validate_pubkey(self.owner, "owner")
        check_u64(self.lamports, "lamports")
        if not isinstance(self.executable, bool):
            raise SchemaError("executable must be bool")
        check_u64(self.rent_epoch, "rent_epoch")
        if not isinstance(self.data_b64, str):
            raise SchemaError("data_b64 must be string")
        try:
            raw = base64.b64decode(self.data_b64.encode("ascii"), validate=True)
        except Exception as exc:
            raise SchemaError(f"invalid base64 data_b64: {exc}") from exc
        if base64.b64encode(raw).decode("ascii") != self.data_b64:
            raise SchemaError("non-canonical base64 in data_b64")
        validate_sha256_hex(self.data_sha256, "data_sha256")
        actual = sha256_hex(raw)
        if actual != self.data_sha256:
            raise SchemaError(f"data_sha256 mismatch: declared {self.data_sha256} != actual {actual}")
        if self.tx_signature is not None:
            if not isinstance(self.tx_signature, str) or not self.tx_signature:
                raise SchemaError("tx_signature must be non-empty string or None")
            try:
                sig_bytes = base58_decode(self.tx_signature)
            except ValueError as exc:
                raise SchemaError(f"invalid tx_signature base58: {exc}") from exc
            if len(sig_bytes) != 64:
                raise SchemaError(f"tx_signature must decode to 64 bytes, got {len(sig_bytes)}")
        if not isinstance(self.rooted, bool):
            raise SchemaError("rooted must be bool")
        if not isinstance(self.is_tombstone, bool):
            raise SchemaError("is_tombstone must be bool")
        if self.is_tombstone and (self.lamports != 0 or len(raw) != 0):
            raise SchemaError("tombstone event must have lamports == 0 and empty data")

    @property
    def raw_data(self) -> bytes:
        return base64.b64decode(self.data_b64.encode("ascii"))

    @property
    def effective_tombstone(self) -> bool:
        return self.is_tombstone or (self.lamports == 0 and len(self.data_b64) == 0)

    def order_key(self) -> tuple[int, str, int]:
        return (self.slot, self.session_id, self.write_version)

    def payload_digest(self) -> str:
        return sha256_hex(
            canonical_json_bytes(
                {
                    "owner": self.owner,
                    "lamports": self.lamports,
                    "executable": self.executable,
                    "rent_epoch": self.rent_epoch,
                    "data_sha256": self.data_sha256,
                    "is_tombstone": self.effective_tombstone,
                }
            )
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "genesis_hash": self.genesis_hash,
            "slot": self.slot,
            "blockhash": self.blockhash,
            "parent_blockhash": self.parent_blockhash,
            "session_id": self.session_id,
            "write_version": self.write_version,
            "pubkey": self.pubkey,
            "owner": self.owner,
            "lamports": self.lamports,
            "executable": self.executable,
            "rent_epoch": self.rent_epoch,
            "data_b64": self.data_b64,
            "data_sha256": self.data_sha256,
            "tx_signature": self.tx_signature,
            "rooted": self.rooted,
            "is_tombstone": self.is_tombstone,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AccountChangeEvent":
        if not isinstance(d, dict):
            raise SchemaError("event must be a JSON object")
        allowed = {
            "schema_version", "genesis_hash", "slot", "blockhash", "parent_blockhash",
            "session_id", "write_version", "pubkey", "owner", "lamports", "executable",
            "rent_epoch", "data_b64", "data_sha256", "tx_signature", "rooted", "is_tombstone",
            "step",
        }
        unknown = set(d.keys()) - allowed
        if unknown:
            raise SchemaError(f"unknown event fields: {sorted(unknown)}")
        return cls(
            schema_version=d.get("schema_version", EVENT_SCHEMA_VERSION),
            genesis_hash=d["genesis_hash"],
            slot=d["slot"],
            blockhash=d["blockhash"],
            parent_blockhash=d["parent_blockhash"],
            session_id=d["session_id"],
            write_version=d["write_version"],
            pubkey=d["pubkey"],
            owner=d["owner"],
            lamports=d["lamports"],
            executable=d["executable"],
            rent_epoch=d["rent_epoch"],
            data_b64=d["data_b64"],
            data_sha256=d["data_sha256"],
            tx_signature=d.get("tx_signature"),
            rooted=d.get("rooted", True),
            is_tombstone=d.get("is_tombstone", False),
        )


@dataclass(frozen=True)
class GapMarker:
    from_slot: int
    to_slot: int
    reason: str
    detected_at_seq: int

    def __post_init__(self) -> None:
        check_u64(self.from_slot, "from_slot")
        check_u64(self.to_slot, "to_slot")
        if self.to_slot < self.from_slot:
            raise SchemaError("gap to_slot < from_slot")
        if not isinstance(self.reason, str) or not self.reason:
            raise SchemaError("gap reason must be non-empty string")
        check_u64(self.detected_at_seq, "detected_at_seq")

    def to_dict(self) -> dict[str, Any]:
        return {
            "from_slot": self.from_slot,
            "to_slot": self.to_slot,
            "reason": self.reason,
            "detected_at_seq": self.detected_at_seq,
        }


@dataclass(frozen=True)
class Checkpoint:
    schema_version: str
    genesis_hash: str
    slot: int
    journal_offset: int
    primary_root: str
    owner_index_root: str
    mint_index_root: str
    prev_checkpoint_root: str
    index_root: str
    trust_level: str
    complete_domain: bool
    earliest_complete_slot: int | None
    gap_count: int

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise SchemaError(f"unknown checkpoint schema_version: {self.schema_version!r}")
        validate_hash_b58(self.genesis_hash, "genesis_hash")
        check_u64(self.slot, "slot")
        check_u64(self.journal_offset, "journal_offset")
        for fname in ("primary_root", "owner_index_root", "mint_index_root", "prev_checkpoint_root", "index_root"):
            validate_sha256_hex(getattr(self, fname), fname)
        if self.trust_level not in VALID_TRUST_LEVELS:
            raise SchemaError(f"invalid trust_level: {self.trust_level!r}")
        if not isinstance(self.complete_domain, bool):
            raise SchemaError("complete_domain must be bool")
        if self.earliest_complete_slot is not None:
            check_u64(self.earliest_complete_slot, "earliest_complete_slot")
        check_u64(self.gap_count, "gap_count")

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "genesis_hash": self.genesis_hash,
            "slot": self.slot,
            "journal_offset": self.journal_offset,
            "primary_root": self.primary_root,
            "owner_index_root": self.owner_index_root,
            "mint_index_root": self.mint_index_root,
            "prev_checkpoint_root": self.prev_checkpoint_root,
            "index_root": self.index_root,
            "trust_level": self.trust_level,
            "complete_domain": self.complete_domain,
            "earliest_complete_slot": self.earliest_complete_slot,
            "gap_count": self.gap_count,
        }


def commitment_label(trust_level: str) -> str:
    """Whether the source called the data rooted. It is the source's word, not a proof of finality."""
    return "observed_unverified" if trust_level == "rpc_observed_unauthenticated" else "rooted_by_source"


def receipt_claims(complete: bool) -> dict[str, bool]:
    """All that a receipt may claim. Nothing here says that Solana's consensus vouched for the data."""
    return {
        "index_inclusion": True,
        "query_completeness": bool(complete),
        "source_authenticated_by_consensus": False,
        "solana_bank_hash_bound": False,
    }


@dataclass(frozen=True)
class QueryReceipt:
    """Proof-carrying receipt schema: crust/das-query/v2.

    v2 adds `rows`: for each account that the answer speaks of, the proof of its committed row (or of its
    absence) and the account's bytes. The verifier computes the answer again from them.
    """

    schema_version: str
    request_hash: str
    method: str
    normalized_params: dict[str, Any]
    cursor: str | None
    genesis_hash: str
    cluster: str
    checkpoint_slot: int
    commitment: str
    source_trust_level: str
    coverage: dict[str, Any]
    index_root: str
    primary_root: str
    owner_index_root: str
    mint_index_root: str
    prev_checkpoint_root: str
    proof_type: str
    proof: dict[str, Any]
    result_digest: str
    toolchain_hashes: dict[str, str]
    freshness: dict[str, Any]
    claims: dict[str, bool]
    limitations: list[str] = field(default_factory=list)
    rows: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "request_hash": self.request_hash,
            "method": self.method,
            "normalized_params": self.normalized_params,
            "cursor": self.cursor,
            "genesis_hash": self.genesis_hash,
            "cluster": self.cluster,
            "checkpoint_slot": self.checkpoint_slot,
            "commitment": self.commitment,
            "source_trust_level": self.source_trust_level,
            "coverage": self.coverage,
            "index_root": self.index_root,
            "primary_root": self.primary_root,
            "owner_index_root": self.owner_index_root,
            "mint_index_root": self.mint_index_root,
            "prev_checkpoint_root": self.prev_checkpoint_root,
            "proof_type": self.proof_type,
            "proof": self.proof,
            "result_digest": self.result_digest,
            "toolchain_hashes": self.toolchain_hashes,
            "freshness": self.freshness,
            "claims": self.claims,
            "limitations": list(self.limitations),
            "rows": self.rows,
        }
