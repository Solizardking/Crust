#!/usr/bin/env python3
"""Feature-flagged, non-payment preview of proposed fellowship records.

Does not read or write bounties/ledger.json. Canonical board counts stay
unchanged. Enable only with CRUST_FELLOWSHIP_PROPOSAL_PREVIEW=1.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "fixtures" / "fellowship" / "status-schema.example.json"
FLAG = "CRUST_FELLOWSHIP_PROPOSAL_PREVIEW"
PROPOSAL_STATUSES = ("proposed", "approved", "reserved", "accepted", "paid")


def preview_enabled(env: dict | None = None) -> bool:
    source = env if env is not None else os.environ
    return source.get(FLAG) == "1"


def load_preview(env: dict | None = None) -> dict:
    if not preview_enabled(env):
        return {
            "schema": "crust-fellowship-proposal-preview/v1",
            "status": "disabled",
            "feature_flag": FLAG,
            "canonical_ledger_unchanged": True,
            "funded_slots_added": 0,
        }
    data = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    if data.get("schema") != "crust-fellowship-proposal-status/v1":
        raise ValueError("unknown proposal schema")
    for row in data.get("records", []):
        if row.get("status") not in PROPOSAL_STATUSES:
            raise ValueError("invalid proposal status")
        if row.get("status") == "paid" and not row.get("finalized_receipt"):
            raise ValueError("paid requires a finalized receipt")
    return {
        "schema": "crust-fellowship-proposal-preview/v1",
        "status": "preview",
        "feature_flag": FLAG,
        "canonical_ledger_unchanged": True,
        "funded_slots_added": 0,
        "payment_authorized": False,
        "records": data["records"],
        "sponsor_cost_records": data["sponsor_cost_records"],
    }


def main() -> int:
    print(json.dumps(load_preview(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
