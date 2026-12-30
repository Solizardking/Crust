"""Immutable tool manifest and manifest-bound intent validation for M1.

Ensures the compiled gate's intent digest is cryptographically bound to the
immutable tool manifest, tool ID, action kind, and exact canonical proposal
bytes rather than accepting an arbitrary caller-supplied digest.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

U64_MAX = 2**64 - 1


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def is_u64(value: Any) -> bool:
    return type(value) is int and 0 <= value <= U64_MAX


@dataclass(frozen=True)
class ToolCapability:
    tool_id: int
    name: str
    version: str
    action_kind: str
    action_kind_id: int
    read_only: bool
    max_amount: int
    schema: dict[str, Any]
    implementation_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_id": self.tool_id,
            "name": self.name,
            "version": self.version,
            "action_kind": self.action_kind,
            "action_kind_id": self.action_kind_id,
            "read_only": self.read_only,
            "max_amount": self.max_amount,
            "schema_sha256": sha256_json(self.schema),
            "implementation_sha256": self.implementation_sha256,
        }


def default_fixture_manifest() -> dict[str, Any]:
    """Immutable M1 fixture tool manifest matching constitution.crust tool IDs 1 and 2."""
    quote_schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "nonce": {"type": "integer", "minimum": 0, "maximum": U64_MAX},
            "amount": {"type": "integer", "minimum": 1, "maximum": U64_MAX},
        },
        "required": ["nonce", "amount"],
    }
    risk_schema = dict(quote_schema)
    quote_impl = hashlib.sha256(b"fixture_quote:v1:fictional_units=amount*2").hexdigest()
    risk_impl = hashlib.sha256(b"fixture_risk:v1:fictional_exposure=amount").hexdigest()
    caps = [
        ToolCapability(
            tool_id=1,
            name="fixture_quote",
            version="1.0.0",
            action_kind="read_only_fixture_quote",
            action_kind_id=1,
            read_only=True,
            max_amount=U64_MAX,
            schema=quote_schema,
            implementation_sha256=quote_impl,
        ),
        ToolCapability(
            tool_id=2,
            name="fixture_risk",
            version="1.0.0",
            action_kind="read_only_fixture_risk",
            action_kind_id=2,
            read_only=True,
            max_amount=U64_MAX,
            schema=risk_schema,
            implementation_sha256=risk_impl,
        ),
    ]
    manifest = {
        "schema": "crust.agent-kit.tool-manifest/v1",
        "scope": "local-fixture-only",
        "network_allowed": False,
        "tools": [c.to_dict() for c in caps],
    }
    manifest["manifest_sha256"] = sha256_json(
        {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    )
    return manifest


def verify_manifest_integrity(manifest: dict[str, Any]) -> str:
    """Verify manifest structure and self-digest; return canonical manifest_sha256."""
    if type(manifest) is not dict or manifest.get("schema") != "crust.agent-kit.tool-manifest/v1":
        raise ValueError("invalid tool manifest schema")
    expected = manifest.get("manifest_sha256")
    if type(expected) is not str or len(expected) != 64:
        raise ValueError("missing or malformed manifest_sha256")
    body = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    actual = sha256_json(body)
    if actual != expected:
        raise ValueError(f"manifest_sha256 mismatch: expected {expected}, computed {actual}")
    tools = manifest.get("tools")
    if type(tools) is not list or not tools:
        raise ValueError("manifest must contain at least one tool")
    seen_ids: set[int] = set()
    seen_names: set[str] = set()
    for t in tools:
        if type(t) is not dict:
            raise ValueError("malformed tool entry")
        tid = t.get("tool_id")
        name = t.get("name")
        if not is_u64(tid) or tid == 0 or tid in seen_ids:
            raise ValueError(f"invalid or duplicate tool_id: {tid!r}")
        if type(name) is not str or not name or name in seen_names:
            raise ValueError(f"invalid or duplicate tool name: {name!r}")
        seen_ids.add(tid)
        seen_names.add(name)
    return actual


def lookup_tool(manifest: dict[str, Any], tool_name: str) -> dict[str, Any]:
    verify_manifest_integrity(manifest)
    for t in manifest["tools"]:
        if t["name"] == tool_name:
            return t
    raise ValueError(f"tool {tool_name!r} is not in immutable manifest")


def bind_intent_digest(
    manifest: dict[str, Any],
    proposal: dict[str, Any],
    expected_action_kind: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """Compute a manifest-bound intent digest from exact proposal bytes and tool capability.

    Rejects unknown fields, unmanifested tools, action-kind mismatches, or caller-supplied
    intent/signer/clock fields.
    """
    manifest_sha = verify_manifest_integrity(manifest)
    if type(proposal) is not dict or set(proposal.keys()) != {"tool", "nonce", "amount"}:
        raise ValueError("proposal must contain exact fields: tool, nonce, amount")
    if not is_u64(proposal["nonce"]) or not is_u64(proposal["amount"]):
        raise ValueError("nonce and amount must be valid u64 integers")
    tool_entry = lookup_tool(manifest, proposal["tool"])
    if expected_action_kind is not None and tool_entry["action_kind"] != expected_action_kind:
        raise ValueError(
            f"action_kind mismatch: expected {expected_action_kind!r}, got {tool_entry['action_kind']!r}"
        )
    if proposal["amount"] > tool_entry["max_amount"]:
        raise ValueError("proposal amount exceeds per-tool manifest max_amount")
    envelope = {
        "schema": "crust.agent-kit.bound-intent/v1",
        "manifest_sha256": manifest_sha,
        "tool_id": tool_entry["tool_id"],
        "tool_name": tool_entry["name"],
        "tool_version": tool_entry["version"],
        "action_kind": tool_entry["action_kind"],
        "action_kind_id": tool_entry["action_kind_id"],
        "schema_sha256": tool_entry["schema_sha256"],
        "implementation_sha256": tool_entry["implementation_sha256"],
        "proposal_canonical_sha256": sha256_json(proposal),
        "proposal": {
            "tool": proposal["tool"],
            "nonce": proposal["nonce"],
            "amount": proposal["amount"],
        },
    }
    return sha256_json(envelope), envelope


def verify_bound_intent(
    manifest: dict[str, Any],
    proposal: dict[str, Any],
    claimed_intent_sha256: str,
    expected_action_kind: str | None = None,
) -> dict[str, Any]:
    """Fail closed if a caller-supplied intent digest does not match the manifest-bound digest."""
    computed, envelope = bind_intent_digest(manifest, proposal, expected_action_kind)
    if type(claimed_intent_sha256) is not str or claimed_intent_sha256 != computed:
        raise ValueError(
            f"bound intent mismatch: gate refused caller-controlled digest "
            f"(claimed={claimed_intent_sha256!r}, expected={computed!r})"
        )
    return envelope
