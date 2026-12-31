"""Typed schemas, constants, and canonical digest encoding for Crust Epoch-Stakes."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

# Reuse validated Base58/pubkey helpers from research/lib-02-solana-spl-types
_SPL_TYPES_DIR = Path(__file__).resolve().parents[2] / "lib-02-solana-spl-types"
if _SPL_TYPES_DIR.is_dir() and str(_SPL_TYPES_DIR) not in sys.path:
    sys.path.insert(0, str(_SPL_TYPES_DIR))

from solana_spl_types import (  # type: ignore  # noqa: E402
    PUBKEY_LEN,
    U64_MAX,
    pubkey_from_base58,
    pubkey_to_base58,
)

SCHEMA_VERSION = "crust/epoch-stakes/v1"
SUPPORTED_VERSIONS = (SCHEMA_VERSION,)
DIGEST_DOMAIN = b"crust/epoch-stakes/snapshot-digest/v1"
VOTE_MESSAGE_DOMAIN = b"crust/epoch-stakes/offline-vote-quorum/v1"

UPSTREAM_REPO = "https://github.com/blueshift-gg/epoch-stakes-program"
UPSTREAM_PIN = "2db3670bda2de58e4b90d52e513186f20f2ecadd"
UPSTREAM_BASELINE_PIN = "a14dd59be23ca8c1610836f0a4c4910ffab7b1e6"

# Documented upstream identifiers (NOT independently verified live deployments).
PROGRAM_ID = "Stakes3chUwJJn6hX3Ts5oBP9nJCjd6HRRLyFa1mzYH"
CURRENT_PDA = "9rWmn3hLqDRk1o336UPsqCi7hsBys2mAdRcDtMPWDQVa"
PREVIOUS_PDA = "526DWBGBhZJDnsXDNJGHsroXbtQ9TN82WCNLZN4efk7Y"
SEED_PREFIX = b"stake"
SEED_CURRENT = b"current"
SEED_PREVIOUS = b"previous"
CURRENT_PDA_BUMP = 255
PREVIOUS_PDA_BUMP = 252

HEADER_LEN = 24
ENTRY_LEN = 40  # 8-byte u64 LE stake + 32-byte Pubkey
MAX_ENTRIES = 65535  # u16::MAX
U16_MAX = 65535
U128_MAX = (1 << 128) - 1

VALID_SLOT_KINDS = ("current", "previous")

# Distinct provenance / verification classes (never conflated).
PROVENANCE_CLASSES = (
    "synthetic",
    "live_rpc_observed",
    "independently_replayed",
    "mathematical_proof",
    "executable_refinement",
    "cryptographic_finality_certification",
)

# Classes that are NOT authenticated runtime consensus.
UNAUTHENTICATED_PROVENANCE = (
    "synthetic",
    "live_rpc_observed",
)


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_u64(val: Any, name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0 or val > U64_MAX:
        raise ValueError(f"{name} must be u64, got {val!r}")
    return val


def check_u128(val: Any, name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0 or val > U128_MAX:
        raise ValueError(f"{name} must be u128, got {val!r}")
    return val


def check_pubkey_b58(val: str, name: str) -> bytes:
    if not isinstance(val, str) or not val:
        raise ValueError(f"{name} must be a non-empty Base58 pubkey")
    raw = pubkey_from_base58(val)
    if len(raw) != PUBKEY_LEN:
        raise ValueError(f"{name} must decode to 32 bytes")
    return raw


def expected_pda_for_slot(slot_kind: str) -> str:
    if slot_kind == "current":
        return CURRENT_PDA
    if slot_kind == "previous":
        return PREVIOUS_PDA
    raise ValueError(f"unsupported slot_kind: {slot_kind!r}")


@dataclass(frozen=True)
class ThresholdSummary:
    total_stake: int
    ag_slow_target: int
    supermajority_target: int
    ag_fast_target: int
    ag_slow_index: int
    supermajority_index: int
    ag_fast_index: int
    ag_slow_cumulative: int
    supermajority_cumulative: int
    ag_fast_cumulative: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_stake": self.total_stake,
            "ag_slow_target": self.ag_slow_target,
            "supermajority_target": self.supermajority_target,
            "ag_fast_target": self.ag_fast_target,
            "ag_slow_index": self.ag_slow_index,
            "supermajority_index": self.supermajority_index,
            "ag_fast_index": self.ag_fast_index,
            "ag_slow_cumulative": self.ag_slow_cumulative,
            "supermajority_cumulative": self.supermajority_cumulative,
            "ag_fast_cumulative": self.ag_fast_cumulative,
        }


@dataclass(frozen=True)
class EpochSnapshot:
    slot_kind: str
    epoch: int
    total_stake: int
    count: int
    supermajority_index: int
    ag_slow_index: int
    ag_fast_index: int
    stakes: tuple[int, ...]
    addresses: tuple[bytes, ...]
    used_len: int
    raw_len: int
    padding_all_zero: bool
    is_empty_previous: bool
    payload_sha256: str

    def addresses_b58(self) -> tuple[str, ...]:
        return tuple(pubkey_to_base58(a) for a in self.addresses)

    def to_dict(self) -> dict[str, Any]:
        return {
            "slot_kind": self.slot_kind,
            "epoch": self.epoch,
            "total_stake": self.total_stake,
            "count": self.count,
            "supermajority_index": self.supermajority_index,
            "ag_slow_index": self.ag_slow_index,
            "ag_fast_index": self.ag_fast_index,
            "stakes": list(self.stakes),
            "addresses": list(self.addresses_b58()),
            "used_len": self.used_len,
            "raw_len": self.raw_len,
            "padding_all_zero": self.padding_all_zero,
            "is_empty_previous": self.is_empty_previous,
            "payload_sha256": self.payload_sha256,
        }


@dataclass(frozen=True)
class DecodeResult:
    ok: bool
    schema_version: str
    slot_kind: str
    snapshot: EpochSnapshot | None
    errors: tuple[str, ...]
    unsafe_or_unverified: bool = True  # Structural decode NEVER authenticates semantics or runtime.
    authorization: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "schema_version": self.schema_version,
            "slot_kind": self.slot_kind,
            "snapshot": self.snapshot.to_dict() if self.snapshot else None,
            "errors": list(self.errors),
            "unsafe_or_unverified": self.unsafe_or_unverified,
            "authorization": False,
        }


@dataclass(frozen=True)
class SnapshotContext:
    """Caller-provided observation context. Must be verified against trusted runtime/replay."""

    cluster_genesis: str
    slot_kind: str = "current"
    expected_epoch: int | None = None
    observed_slot: int | None = None
    account_address: str = CURRENT_PDA
    owner_program: str = PROGRAM_ID
    program_data_address: str | None = None
    upgrade_authority: str | None = None
    provenance_class: str = "synthetic"
    timestamp_utc: str = "1970-01-01T00:00:00Z"
    reference_pin: str = UPSTREAM_PIN
    schema_version: str = SCHEMA_VERSION
    runtime_clock_authenticated: bool = False
    runtime_stake_map_authenticated: bool = False


@dataclass(frozen=True)
class SnapshotDigest:
    domain: str
    digest_sha256: str
    cluster_genesis: str
    epoch: int
    observed_slot: int | None
    slot_kind: str
    account_address: str
    owner_program: str
    program_data_address: str | None
    payload_sha256: str
    reference_pin: str
    validation_status: str
    provenance_class: str
    timestamp_utc: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "domain": self.domain,
            "digest_sha256": self.digest_sha256,
            "cluster_genesis": self.cluster_genesis,
            "epoch": self.epoch,
            "observed_slot": self.observed_slot,
            "slot_kind": self.slot_kind,
            "account_address": self.account_address,
            "owner_program": self.owner_program,
            "program_data_address": self.program_data_address,
            "payload_sha256": self.payload_sha256,
            "reference_pin": self.reference_pin,
            "validation_status": self.validation_status,
            "provenance_class": self.provenance_class,
            "timestamp_utc": self.timestamp_utc,
        }


def compute_snapshot_digest(
    *,
    cluster_genesis: str,
    epoch: int,
    observed_slot: int | None,
    slot_kind: str,
    account_address: str,
    owner_program: str,
    program_data_address: str | None,
    payload_sha256: str,
    reference_pin: str,
    validation_status: str,
    provenance_class: str,
    timestamp_utc: str,
) -> SnapshotDigest:
    fields = {
        "cluster_genesis": cluster_genesis,
        "epoch": epoch,
        "observed_slot": observed_slot,
        "slot_kind": slot_kind,
        "account_address": account_address,
        "owner_program": owner_program,
        "program_data_address": program_data_address,
        "payload_sha256": payload_sha256,
        "reference_pin": reference_pin,
        "validation_status": validation_status,
        "provenance_class": provenance_class,
        "timestamp_utc": timestamp_utc,
    }
    preimage = DIGEST_DOMAIN + b"\x00" + canonical_json(fields).encode("utf-8")
    digest = sha256_hex(preimage)
    return SnapshotDigest(
        domain=DIGEST_DOMAIN.decode("ascii"),
        digest_sha256=digest,
        **fields,
    )


@dataclass(frozen=True)
class VerificationEnvelope:
    valid: bool
    schema_version: str
    validation_status: str
    provenance_class: str
    runtime_authenticated: bool
    unsafe_or_unverified: bool
    snapshot: EpochSnapshot | None
    thresholds: ThresholdSummary | None
    digest: SnapshotDigest | None
    errors: tuple[str, ...]
    warnings: tuple[str, ...] = field(default_factory=tuple)
    authorization: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "schema_version": self.schema_version,
            "validation_status": self.validation_status,
            "provenance_class": self.provenance_class,
            "runtime_authenticated": self.runtime_authenticated,
            "unsafe_or_unverified": self.unsafe_or_unverified,
            "snapshot": self.snapshot.to_dict() if self.snapshot else None,
            "thresholds": self.thresholds.to_dict() if self.thresholds else None,
            "digest": self.digest.to_dict() if self.digest else None,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "authorization": False,
        }


@dataclass(frozen=True)
class ComparisonResult:
    match: bool
    schema_version: str
    left_epoch: int | None
    right_epoch: int | None
    left_count: int
    right_count: int
    left_total_stake: int
    right_total_stake: int
    only_in_left: tuple[str, ...]
    only_in_right: tuple[str, ...]
    stake_mismatches: tuple[dict[str, Any], ...]
    header_mismatches: tuple[str, ...]
    unsafe_or_unverified: bool = True
    authorization: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "match": self.match,
            "schema_version": self.schema_version,
            "left_epoch": self.left_epoch,
            "right_epoch": self.right_epoch,
            "left_count": self.left_count,
            "right_count": self.right_count,
            "left_total_stake": self.left_total_stake,
            "right_total_stake": self.right_total_stake,
            "only_in_left": list(self.only_in_left),
            "only_in_right": list(self.only_in_right),
            "stake_mismatches": list(self.stake_mismatches),
            "header_mismatches": list(self.header_mismatches),
            "unsafe_or_unverified": self.unsafe_or_unverified,
            "authorization": False,
        }


@dataclass(frozen=True)
class QuorumPreview:
    ok: bool
    schema_version: str
    epoch: int
    snapshot_digest: str
    signer_count: int
    weighted_stake: int
    total_stake: int
    ag_slow_met: bool
    supermajority_met: bool
    ag_fast_met: bool
    signatures_verified: bool
    consensus_finalized: bool  # Always False: threshold quorum != consensus finality.
    unsafe_or_unverified: bool
    errors: tuple[str, ...]
    warnings: tuple[str, ...] = field(default_factory=tuple)
    authorization: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "schema_version": self.schema_version,
            "epoch": self.epoch,
            "snapshot_digest": self.snapshot_digest,
            "signer_count": self.signer_count,
            "weighted_stake": self.weighted_stake,
            "total_stake": self.total_stake,
            "ag_slow_met": self.ag_slow_met,
            "supermajority_met": self.supermajority_met,
            "ag_fast_met": self.ag_fast_met,
            "signatures_verified": self.signatures_verified,
            "consensus_finalized": False,
            "unsafe_or_unverified": self.unsafe_or_unverified,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "authorization": False,
        }
