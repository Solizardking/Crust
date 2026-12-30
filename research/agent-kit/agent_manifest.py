"""Strict M2 agent manifest schema and validator.

Pins unique agent identity, owner identity, immutable tool capabilities (versions,
schema hashes, implementation hashes, per-tool budgets and invocation limits),
allowed chain/cluster IDs, explicit permissions, and constitution source/ELF hashes.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

from manifest_validator import U64_MAX, canonical_bytes, is_u64, sha256_json

AGENT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ALLOWED_LOCAL_CLUSTERS = frozenset({"local-fixture", "devnet-preview"})


def default_m2_tools() -> list[dict[str, Any]]:
    """Default M2 fixture tool registry separating read-only and consequential tools."""
    base_schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "nonce": {"type": "integer", "minimum": 0, "maximum": U64_MAX},
            "amount": {"type": "integer", "minimum": 1, "maximum": U64_MAX},
            "expires_slot": {"type": "integer", "minimum": 0, "maximum": U64_MAX},
            "idempotency_key": {"type": "string", "minLength": 1, "maxLength": 128},
        },
        "required": ["nonce", "amount"],
    }
    consequential_schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "nonce": {"type": "integer", "minimum": 0, "maximum": U64_MAX},
            "amount": {"type": "integer", "minimum": 1, "maximum": U64_MAX},
            "expires_slot": {"type": "integer", "minimum": 0, "maximum": U64_MAX},
            "idempotency_key": {"type": "string", "minLength": 1, "maxLength": 128},
            "approval_id": {"type": "string", "minLength": 1, "maxLength": 128},
        },
        "required": ["nonce", "amount", "approval_id"],
    }
    return [
        {
            "tool_id": 1,
            "name": "fixture_quote",
            "version": "2.0.0",
            "description": "Offline fictional integer quote fixture (read-only, no network, no funds).",
            "action_kind": "read_only_fixture_quote",
            "action_kind_id": 1,
            "read_only": True,
            "approval_required": False,
            "max_amount": U64_MAX,
            "max_invocations": 1000,
            "schema": base_schema,
            "schema_sha256": sha256_json(base_schema),
            "implementation_sha256": hashlib.sha256(b"fixture_quote:v2:fictional_units=amount*2").hexdigest(),
        },
        {
            "tool_id": 2,
            "name": "fixture_risk",
            "version": "2.0.0",
            "description": "Offline fictional integer risk fixture (read-only, no network, no funds).",
            "action_kind": "read_only_fixture_risk",
            "action_kind_id": 2,
            "read_only": True,
            "approval_required": False,
            "max_amount": U64_MAX,
            "max_invocations": 1000,
            "schema": base_schema,
            "schema_sha256": sha256_json(base_schema),
            "implementation_sha256": hashlib.sha256(b"fixture_risk:v2:fictional_exposure=amount").hexdigest(),
        },
        {
            "tool_id": 3,
            "name": "simulated_settlement_preview",
            "version": "2.0.0",
            "description": "Consequential-class local simulation stub; requires bound owner approval, moves no funds.",
            "action_kind": "consequential_simulated_settlement",
            "action_kind_id": 3,
            "read_only": False,
            "approval_required": True,
            "max_amount": 50,
            "max_invocations": 10,
            "schema": consequential_schema,
            "schema_sha256": sha256_json(consequential_schema),
            "implementation_sha256": hashlib.sha256(b"simulated_settlement_preview:v2:no_funds").hexdigest(),
        },
    ]


def build_agent_manifest(
    agent_id: str,
    owner_id: str,
    budget_limit: int,
    constitution_source_sha256: str,
    constitution_elf_sha256: str,
    cluster: str = "local-fixture",
    include_consequential_stub: bool = False,
) -> dict[str, Any]:
    """Build a strict, self-hashed M2 agent manifest (default offline and read-only)."""
    if type(agent_id) is not str or not AGENT_ID_RE.match(agent_id):
        raise ValueError("agent_id must match ^[A-Za-z0-9_-]{1,64}$")
    if type(owner_id) is not str or not AGENT_ID_RE.match(owner_id):
        raise ValueError("owner_id must match ^[A-Za-z0-9_-]{1,64}$")
    if not is_u64(budget_limit):
        raise ValueError("budget_limit must be a valid u64 integer")
    if cluster not in ALLOWED_LOCAL_CLUSTERS:
        raise ValueError(f"unsupported cluster {cluster!r}; mainnet is forbidden")

    tools = default_m2_tools()
    if not include_consequential_stub:
        tools = [t for t in tools if t["read_only"]]

    body: dict[str, Any] = {
        "schema": "crust.agent-kit.agent-manifest/v2",
        "agent_id": agent_id,
        "owner_id": owner_id,
        "target_cluster": cluster,
        "allowed_chain_ids": [cluster],
        "budget_limit": budget_limit,
        "constitution_source_sha256": constitution_source_sha256,
        "constitution_elf_sha256": constitution_elf_sha256,
        "permissions": {
            "network_allowed": False,
            "filesystem_write_allowed": False,
            "command_exec_allowed": False,
            "wallet_access_allowed": False,
            "self_modify_authority": False,
            "signing_in_llm_env": False,
        },
        "tools": tools,
    }
    body["manifest_sha256"] = sha256_json(body)
    return body


def verify_agent_manifest(
    manifest: dict[str, Any],
    expected_source_sha256: str | None = None,
    expected_elf_sha256: str | None = None,
) -> str:
    """Fail closed on any manifest tamper, forbidden permission, or constitution digest mismatch."""
    if type(manifest) is not dict or manifest.get("schema") != "crust.agent-kit.agent-manifest/v2":
        raise ValueError("invalid agent manifest schema")
    claimed = manifest.get("manifest_sha256")
    if type(claimed) is not str or len(claimed) != 64:
        raise ValueError("missing or malformed manifest_sha256")
    body = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    actual = sha256_json(body)
    if actual != claimed:
        raise ValueError(f"agent manifest tampered: expected {claimed}, computed {actual}")

    if not AGENT_ID_RE.match(str(manifest.get("agent_id", ""))):
        raise ValueError("invalid agent_id")
    if not AGENT_ID_RE.match(str(manifest.get("owner_id", ""))):
        raise ValueError("invalid owner_id")
    if not is_u64(manifest.get("budget_limit")):
        raise ValueError("invalid budget_limit")
    if manifest.get("target_cluster") not in ALLOWED_LOCAL_CLUSTERS:
        raise ValueError(f"forbidden target_cluster: {manifest.get('target_cluster')!r}")
    if "mainnet" in [str(c).lower() for c in manifest.get("allowed_chain_ids", [])]:
        raise ValueError("mainnet is explicitly forbidden in M2")

    perms = manifest.get("permissions")
    if type(perms) is not dict:
        raise ValueError("missing permissions")
    for forbidden_flag in (
        "network_allowed",
        "filesystem_write_allowed",
        "command_exec_allowed",
        "wallet_access_allowed",
        "self_modify_authority",
        "signing_in_llm_env",
    ):
        if perms.get(forbidden_flag) is not False:
            raise ValueError(f"permission {forbidden_flag} must be False in M2")

    if expected_source_sha256 is not None and manifest.get("constitution_source_sha256") != expected_source_sha256:
        raise ValueError("constitution_source_sha256 mismatch")
    if expected_elf_sha256 is not None and manifest.get("constitution_elf_sha256") != expected_elf_sha256:
        raise ValueError("constitution_elf_sha256 mismatch")

    tools = manifest.get("tools")
    if type(tools) is not list or not tools:
        raise ValueError("manifest must declare at least one tool")
    seen_names: set[str] = set()
    seen_ids: set[int] = set()
    for t in tools:
        if type(t) is not dict:
            raise ValueError("malformed tool entry")
        if t.get("name") in seen_names or t.get("tool_id") in seen_ids:
            raise ValueError("duplicate tool name or id")
        if sha256_json(t.get("schema")) != t.get("schema_sha256"):
            raise ValueError(f"tool {t.get('name')!r} schema_sha256 mismatch")
        if not t.get("read_only") and not t.get("approval_required"):
            raise ValueError(f"consequential tool {t.get('name')!r} must require owner approval")
        seen_names.add(t["name"])
        seen_ids.add(t["tool_id"])
    return actual


def get_tool(manifest: dict[str, Any], name: str) -> dict[str, Any]:
    for t in manifest["tools"]:
        if t["name"] == name:
            return t
    raise ValueError(f"unknown tool: {name!r}")
