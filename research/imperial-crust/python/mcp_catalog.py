# SPDX-License-Identifier: Apache-2.0
"""Read-only schema and evidence lookup over bundled fictional snapshots."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import json
import allowlist

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
ALLOWED_SCHEMAS = {
    "crust-imp-market-record/v1": HERE / "schema" / "market-record.schema.json",
    "crust-imp-cost-display/v1": HERE / "schema" / "cost-display.schema.json",
    "crust-perps-accounting-record/v1": REPO / "research" / "crust-perps" / "schemas" / "accounting-record.schema.json",
}
ALLOWED_LANES = {"IMP-01", "IMP-02", "IMP-03", "IMP-04", "IMP-05"}
FORBIDDEN = (
    "account", "credential", "wallet", "order", "route", "sign", "secret",
    "jwt", "private", "withdraw", "deposit",
)


def _freshness() -> dict:
    mocks = json.loads(allowlist.strip_allowlist((HERE / "fixtures" / "mcp-mocks.json").read_text(encoding="utf-8")))
    evidence = HERE / "showcase" / "evidence.json"
    digest = sha256(evidence.read_bytes()).hexdigest() if evidence.exists() else None
    return {
        **mocks["freshness"],
        "evidence_sha256": digest,
        "status_meaning": "bundled snapshot; not a live Imperial or Crust hosted fetch",
    }


def schema_lookup(schema_id: str) -> dict:
    if not isinstance(schema_id, str) or not schema_id:
        return {"status": "error", "error": "invalid_schema_id", "freshness": _freshness()}
    path = ALLOWED_SCHEMAS.get(schema_id)
    if path is None:
        return {"status": "not_found", "schema_id": schema_id, "freshness": _freshness()}
    raw = path.read_bytes()
    return {
        "status": "ok",
        "schema_id": schema_id,
        "sha256": sha256(raw).hexdigest(),
        "schema": json.loads(allowlist.strip_allowlist(raw.decode("utf-8"))),
        "freshness": _freshness(),
        "live_api_called": False,
    }


def evidence_lookup(lane: str) -> dict:
    if not isinstance(lane, str) or lane not in ALLOWED_LANES:
        return {"status": "error", "error": "unknown_lane", "freshness": _freshness()}
    evidence_path = HERE / "showcase" / "evidence.json"
    if not evidence_path.exists():
        return {"status": "unavailable", "lane": lane, "freshness": _freshness()}
    data = json.loads(allowlist.strip_allowlist(evidence_path.read_text(encoding="utf-8")))
    lane_row = next((row for row in data["lanes"] if row["id"] == lane), None)
    if lane_row is None:
        return {"status": "not_found", "lane": lane, "freshness": _freshness()}
    return {
        "status": "ok",
        "lane": lane_row,
        "freshness": _freshness(),
        "live_api_called": False,
        "orders": None,
        "accounts": None,
    }


def refuse_forbidden(name: str) -> dict:
    lowered = name.casefold()
    if any(token in lowered for token in FORBIDDEN):
        return {"status": "error", "error": "forbidden_tool", "tool": name}
    return {"status": "error", "error": "unknown_tool", "tool": name}
