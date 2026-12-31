"""Strict schemas, canonical serialization, secret guards, and refusal types for crust/defai-connect/v1.

All amounts are integer base units (u64). Qualified price estimates are strictly separated
from asset amounts and labeled REFERENCE_ONLY when derived from non-production feeds.
Verification results are independent boolean dimensions rather than a single green checkmark.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
from typing import Any

SCHEMA_VERSION = "crust/defai-connect/v1"
PLAN_COMPAT_SCHEMA = "crust/defai05-human-controlled-plan/v1"

U64_MAX = (1 << 64) - 1
MAX_REQUEST_BYTES = 131_072
MAX_PROOF_BYTES = 65_536
DEFAULT_MAX_SLOT_DRIFT = 1000
DEFAULT_MAX_PRICE_AGE_SECS = 30

VALID_CLUSTERS = frozenset({"localnet", "devnet", "synthetic"})
VALID_SOURCE_TRUST_LEVELS = frozenset({
    "synthetic_fixture",
    "pinned_replay",
    "rpc_observation",
    "independently_replayed_modeled_scope",
    "consensus_authenticated",
})
TRUST_RANK: dict[str, int] = {
    "synthetic_fixture": 1,
    "pinned_replay": 2,
    "rpc_observation": 3,
    "independently_replayed_modeled_scope": 4,
    "consensus_authenticated": 5,
}

VALID_ACTIONS = frozenset({"stake", "delegate", "deactivate", "withdraw"})
VALID_STAKE_STATES = frozenset({
    "uninitialized",
    "initialized",
    "activating",
    "active",
    "deactivating",
    "deactivated",
    "rewards_pool",
})

FORBIDDEN_SECRET_KEYS = frozenset({
    "private_key",
    "secret_key",
    "seed_phrase",
    "mnemonic",
    "viewing_key",
    "blinding_nonce",
    "raw_witness",
    "private_witness",
    "passphrase",
    "api_key",
    "jwt",
    "bearer_token",
    "wallet_secret",
    "signing_key",
})

FORBIDDEN_SECRET_VALUE_PATTERNS = (
    re.compile(r"gho_[A-Za-z0-9]{16,}"),
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}"),
)

BASE58_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
ID_RE = re.compile(r"^[A-Za-z0-9._:/-]{1,128}$")

MANDATORY_LIMITATIONS: tuple[str, ...] = (
    "Offline local research integration only; no live signing, custody, broadcasting, or mainnet execution.",
    "crustDAS index_root is a Crust index commitment, NOT a Solana consensus state root.",
    "Native SOL and Stake accounts are read via an explicitly sourced native account reference adapter, not claimed as crustDAS native SOL support.",
    "Percolator M30 price evidence is REFERENCE_ONLY unless independently authenticated on production feeds.",
    "Optional privacy-ring receipts (PR #1371) use a non-ZK SHA-256 reference model and are NOT zero-knowledge proofs.",
    "Lean 4.36.0 proofs verify abstract model invariants only, NOT compiled sBPF ELF refinement.",
    "Adapter correspondence with compiled Crust programs is differential testing only.",
)


class RefusalCode:
    SCHEMA_MISMATCH = "SCHEMA_MISMATCH"
    MIXED_GENESIS_OR_CLUSTER = "MIXED_GENESIS_OR_CLUSTER"
    STALE_CHECKPOINT = "STALE_CHECKPOINT"
    INCOMPLETE_COVERAGE = "INCOMPLETE_COVERAGE"
    PROOF_OR_HASH_MISMATCH = "PROOF_OR_HASH_MISMATCH"
    UNSUPPORTED_INPUT = "UNSUPPORTED_INPUT"
    UNSUPPORTED_STAKE_STATE = "UNSUPPORTED_STAKE_STATE"
    WRONG_AUTHORITY = "WRONG_AUTHORITY"
    LOCKUP_ACTIVE = "LOCKUP_ACTIVE"
    WRONG_ASSET_OR_PROGRAM = "WRONG_ASSET_OR_PROGRAM"
    INSUFFICIENT_BALANCE = "INSUFFICIENT_BALANCE"
    INVALID_AMOUNT = "INVALID_AMOUNT"
    REPLAYED_INVOCATION = "REPLAYED_INVOCATION"
    DUPLICATE_CLAIM = "DUPLICATE_CLAIM"
    POSITION_SUM_MISMATCH = "POSITION_SUM_MISMATCH"
    CLOCK_OR_IDENTITY_SPOOF = "CLOCK_OR_IDENTITY_SPOOF"
    STALE_OR_UNAVAILABLE_PRICE = "STALE_OR_UNAVAILABLE_PRICE"
    UNLISTED_OR_MISSING_ARTIFACT = "UNLISTED_OR_MISSING_ARTIFACT"
    BACKEND_UNAVAILABLE = "BACKEND_UNAVAILABLE"
    PREVIEW_OR_POLICY_MISMATCH = "PREVIEW_OR_POLICY_MISMATCH"
    SECRET_LEAKAGE_BLOCKED = "SECRET_LEAKAGE_BLOCKED"
    FORK_OR_SLOT_GAP = "FORK_OR_SLOT_GAP"
    RESOURCE_LIMIT_EXCEEDED = "RESOURCE_LIMIT_EXCEEDED"
    SCOPE_OR_RUNTIME_MISMATCH = "SCOPE_OR_RUNTIME_MISMATCH"
    CAPABILITY_DENIED = "CAPABILITY_DENIED"


class RefusalError(Exception):
    """Typed fail-closed refusal carrying a deterministic refusal code and details."""

    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "refused": True,
            "refusal_code": self.code,
            "refusal_reason": self.message,
            "details": self.details,
        }


def is_u64(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= U64_MAX


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_json(obj: Any) -> str:
    return sha256_hex(canonical_json_bytes(obj))


def sha256_domain(domain: str, obj: Any) -> str:
    return sha256_hex(domain.encode("utf-8") + b"\x00" + canonical_json_bytes(obj))


def validate_b58(value: Any, field: str) -> str:
    if not isinstance(value, str) or not BASE58_RE.match(value):
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, f"invalid base58 {field}: {value!r}")
    return value


def validate_sha256(value: Any, field: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX_RE.match(value):
        raise RefusalError(RefusalCode.PROOF_OR_HASH_MISMATCH, f"invalid sha256 {field}: {value!r}")
    return value


def validate_id(value: Any, field: str) -> str:
    if not isinstance(value, str) or not ID_RE.match(value):
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, f"invalid identifier {field}: {value!r}")
    return value


def assert_no_secret_fields(obj: Any, path: str = "$") -> None:
    """Recursively reject forbidden secret keys or credential-like string values."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in FORBIDDEN_SECRET_KEYS or any(tok in kl for tok in ("private_key", "secret_key", "mnemonic", "seed_phrase", "passphrase", "blinding_nonce", "raw_witness")):
                raise RefusalError(
                    RefusalCode.SECRET_LEAKAGE_BLOCKED,
                    f"forbidden secret field at {path}.{k}",
                    {"path": f"{path}.{k}"},
                )
            assert_no_secret_fields(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            assert_no_secret_fields(item, f"{path}[{idx}]")
    elif isinstance(obj, str):
        for pat in FORBIDDEN_SECRET_VALUE_PATTERNS:
            if pat.search(obj):
                raise RefusalError(
                    RefusalCode.SECRET_LEAKAGE_BLOCKED,
                    f"secret-like value detected at {path}",
                    {"path": path},
                )


def check_size_bounds(obj: Any, max_bytes: int, label: str) -> int:
    raw = canonical_json_bytes(obj)
    if len(raw) > max_bytes:
        raise RefusalError(
            RefusalCode.RESOURCE_LIMIT_EXCEEDED,
            f"{label} size {len(raw)} exceeds limit {max_bytes}",
            {"size_bytes": len(raw), "limit_bytes": max_bytes},
        )
    return len(raw)


@dataclass(frozen=True)
class VerificationDimensions:
    """Independent verification dimensions — never collapsed into a single green checkmark."""

    proof_verified: bool
    exact_bytes_verified: bool
    state_correspondence_verified: bool
    complete_query_verified: bool
    authorization_verified: bool
    freshness_verified: bool
    no_unsupported_fields: bool
    scope_claims_honest: bool

    def to_dict(self) -> dict[str, bool]:
        return {
            "proof_verified": self.proof_verified,
            "exact_bytes_verified": self.exact_bytes_verified,
            "state_correspondence_verified": self.state_correspondence_verified,
            "complete_query_verified": self.complete_query_verified,
            "authorization_verified": self.authorization_verified,
            "freshness_verified": self.freshness_verified,
            "no_unsupported_fields": self.no_unsupported_fields,
            "scope_claims_honest": self.scope_claims_honest,
        }

    def all_required_for_c1(self) -> bool:
        """C1 requires proof, complete query, authorization, freshness, no unsupported fields, and honest scope.
        Note: exact_bytes_verified and state_correspondence_verified remain explicitly false when only
        offline modeled/differential checks ran (honest scope separation)."""
        return (
            self.proof_verified
            and self.complete_query_verified
            and self.authorization_verified
            and self.freshness_verified
            and self.no_unsupported_fields
            and self.scope_claims_honest
        )
