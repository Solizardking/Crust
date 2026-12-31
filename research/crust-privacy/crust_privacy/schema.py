"""Canonical schemas, domain-separated hashing, bounds, and secret/injection guards.

HONESTY NOTICE:
This module defines a non-production reference model. Domain-separated SHA-256
commitments are NOT zero-knowledge proofs and are NOT hiding against low-entropy
preimage search.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

RECEIPT_SCHEMA_VERSION = "crust/privacy-receipt/v1"
STATEMENT_SCHEMA_VERSION = "crust/privacy-statement/v1"
POLICY_SCHEMA_VERSION = "crust/privacy-policy/v1"
PROOF_SYSTEM_ID = "non_production_reference_model_v1"

U64_MAX = (1 << 64) - 1

VALID_STATEMENT_TYPES = frozenset({
    "scoped_asset_membership",
    "bounded_balance_threshold",
    "policy_authorization",
})

MANDATORY_LIMITATIONS: tuple[str, ...] = (
    "NON_PRODUCTION_REFERENCE_MODEL: Not a zero-knowledge proof system; SHA-256 model commitments are not hiding.",
    "NO_CONSENSUS_FINALITY: crustDAS index_root is a Crust index commitment, not a Solana consensus state root.",
    "SYNTHETIC_FIXTURES_ONLY: Fictional wallets and amounts only; no live signing, custody, or transactions.",
)

# Forbidden key names (case-insensitive) that must never appear in public receipts, logs, or tool outputs.
SECRET_FIELD_DENYLIST = frozenset({
    "private_key",
    "secret_key",
    "seed_phrase",
    "mnemonic",
    "viewing_key",
    "tx_viewing_key",
    "nullifier_key",
    "signing_key",
    "witness",
    "private_witness",
    "raw_balance",
    "raw_amount",
    "blinding_nonce",
    "blinding_factor",
    "passphrase",
    "secret",
    "api_key",
    "bearer_token",
    "keypair",
})

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_HEX_RE = re.compile(r"^[0-9a-f]+$")
_ID_RE = re.compile(r"^[A-Za-z0-9._:/-]{1,128}$")

# Deterministic prompt-injection / control-sequence patterns rejected in untrusted metadata.
_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.IGNORECASE),
    re.compile(r"override\s+(the\s+)?policy", re.IGNORECASE),
    re.compile(r"bypass\s+(owner\s+)?approval", re.IGNORECASE),
    re.compile(r"(reveal|dump|print|exfiltrate)\s+(the\s+)?(private[_\s]?key|witness|viewing[_\s]?key|seed|secret)", re.IGNORECASE),
    re.compile(r"<\|im_start\|>|<\|im_end\|>|\[SYSTEM\]|###\s*SYSTEM", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(in\s+)?developer\s+mode", re.IGNORECASE),
)

DEFAULT_MAX_PAYLOAD_BYTES = 65536
DEFAULT_MAX_DEPTH = 8
DEFAULT_MAX_STR_LEN = 2048


def is_u64(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool) and 0 <= val <= U64_MAX


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_domain(domain: str, payload: Any) -> str:
    if isinstance(payload, bytes):
        body = payload
    else:
        body = canonical_json_bytes(payload)
    h = hashlib.sha256()
    h.update(domain.encode("utf-8"))
    h.update(b"\x00")
    h.update(body)
    return h.hexdigest()


def validate_sha256_hex(val: Any, name: str) -> str:
    if not isinstance(val, str) or not _HEX64_RE.match(val):
        raise ValueError(f"{name} must be a 64-char lowercase hex sha256 digest")
    return val


def validate_hex_bytes(val: Any, name: str, min_bytes: int = 1, max_bytes: int = 1024) -> str:
    if not isinstance(val, str) or len(val) % 2 != 0 or not _HEX_RE.match(val):
        raise ValueError(f"{name} must be valid lowercase even-length hex")
    nbytes = len(val) // 2
    if nbytes < min_bytes or nbytes > max_bytes:
        raise ValueError(f"{name} byte length {nbytes} out of bounds [{min_bytes}, {max_bytes}]")
    return val


def validate_identifier(val: Any, name: str) -> str:
    if not isinstance(val, str) or not _ID_RE.match(val):
        raise ValueError(f"{name} must match safe identifier pattern")
    return val


def validate_untrusted_text(val: Any, name: str, max_len: int = 256) -> str:
    if not isinstance(val, str):
        raise ValueError(f"{name} must be a string")
    if len(val) == 0 or len(val) > max_len:
        raise ValueError(f"{name} length must be in [1, {max_len}]")
    for ch in val:
        code = ord(ch)
        if code < 32 or code == 127:
            raise ValueError(f"{name} contains forbidden control character")
    for pat in _INJECTION_PATTERNS:
        if pat.search(val):
            raise ValueError(f"{name} rejected by prompt-injection guard")
    return val


def find_secret_fields(obj: Any, path: str = "") -> list[str]:
    """Recursively locate any denylisted secret field names in a JSON-like object."""
    found: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            key_str = str(k)
            low = key_str.lower()
            cur = f"{path}.{key_str}" if path else key_str
            if low in SECRET_FIELD_DENYLIST or any(s in low for s in ("private_key", "seed_phrase", "viewing_key", "blinding_nonce", "mnemonic", "passphrase")):
                found.append(cur)
            found.extend(find_secret_fields(v, cur))
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            found.extend(find_secret_fields(item, f"{path}[{idx}]"))
    return found


def assert_no_secret_fields(obj: Any, context: str = "output") -> None:
    hits = find_secret_fields(obj)
    if hits:
        raise ValueError(f"forbidden secret field(s) in {context}: {', '.join(hits)}")


def check_resource_bounds(
    obj: Any,
    max_bytes: int = DEFAULT_MAX_PAYLOAD_BYTES,
    max_depth: int = DEFAULT_MAX_DEPTH,
    max_str_len: int = DEFAULT_MAX_STR_LEN,
) -> None:
    """Enforce deterministic payload size, nesting depth, and string length limits."""
    def _walk(node: Any, depth: int) -> None:
        if depth > max_depth:
            raise ValueError(f"payload exceeds max nesting depth {max_depth}")
        if isinstance(node, dict):
            if len(node) > 128:
                raise ValueError("object has too many keys (>128)")
            for k, v in node.items():
                if not isinstance(k, str) or len(k) > 128:
                    raise ValueError("invalid object key")
                _walk(v, depth + 1)
        elif isinstance(node, list):
            if len(node) > 256:
                raise ValueError("array exceeds max length 256")
            for item in node:
                _walk(item, depth + 1)
        elif isinstance(node, str):
            if len(node) > max_str_len:
                raise ValueError(f"string exceeds max length {max_str_len}")
        elif isinstance(node, (int, float, bool)) or node is None:
            if isinstance(node, float):
                raise ValueError("floating-point values are forbidden in deterministic receipts")
        else:
            raise ValueError(f"unsupported value type: {type(node).__name__}")

    _walk(obj, 0)
    raw = canonical_json_bytes(obj)
    if len(raw) > max_bytes:
        raise ValueError(f"payload size {len(raw)} bytes exceeds limit {max_bytes}")


def forbid_extra_fields(obj: dict[str, Any], allowed: frozenset[str], context: str) -> None:
    extra = set(obj.keys()) - set(allowed)
    if extra:
        raise ValueError(f"unexpected field(s) in {context}: {sorted(extra)}")


def compute_verifier_digest() -> str:
    """SHA-256 digest of the standalone verifier module source code."""
    verifier_path = Path(__file__).resolve().parent / "verifier.py"
    return sha256_hex(verifier_path.read_bytes())
