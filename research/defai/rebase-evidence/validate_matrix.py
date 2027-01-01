#!/usr/bin/env python3
"""Offline validator for the DEFAI-07 reBase public-claim evidence matrix.

Checks structural honesty rules only; it makes no network requests and
verifies no on-chain state. Exit code 0 means the matrix is internally
consistent with the rules of issue #820.
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATUSES = {"SUPPORTED", "EVIDENCE_LIMITED", "UNKNOWN"}
EVIDENCE_CLASSES = {
    "publisher_statement",
    "publisher_record",
    "model_proof_receipt",
    "independent_reference",
}
REQUIRED_AREAS = {
    "immutability",
    "roles",
    "withdrawal_rights",
    "mint_controls",
    "proof_scope",
    "deployment_identity",
}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


def validate(matrix: dict) -> list[str]:
    errors: list[str] = []

    pinned = matrix.get("pinned_source_repository", {})
    if not COMMIT_RE.match(pinned.get("commit", "")):
        errors.append("pinned_source_repository.commit must be a full 40-hex commit")
    if not matrix.get("review_date_utc"):
        errors.append("review_date_utc is required")

    sources = {}
    for source in matrix.get("sources", []):
        sid = source.get("id")
        if sid in sources:
            errors.append(f"duplicate source id {sid}")
        sources[sid] = source
        if not SHA256_RE.match(source.get("sha256", "")):
            errors.append(f"source {sid}: sha256 must be 64 lowercase hex chars")
        if not source.get("path"):
            errors.append(f"source {sid}: path is required")

    rows = matrix.get("rows", [])
    if not rows:
        errors.append("matrix has no rows")
    seen_ids = set()
    areas = set()
    for row in rows:
        rid = row.get("id", "<missing id>")
        if rid in seen_ids:
            errors.append(f"duplicate row id {rid}")
        seen_ids.add(rid)
        areas.add(row.get("area"))

        if row.get("status") not in STATUSES:
            errors.append(f"{rid}: status must be one of {sorted(STATUSES)}")
        if row.get("evidence_class") not in EVIDENCE_CLASSES:
            errors.append(f"{rid}: unknown evidence_class {row.get('evidence_class')!r}")
        if not row.get("claim"):
            errors.append(f"{rid}: claim is required")
        if not row.get("scope_and_limits"):
            errors.append(f"{rid}: scope_and_limits is required (no bare conclusions)")

        for sid in row.get("sources", []):
            if sid not in sources:
                errors.append(f"{rid}: cites unknown source {sid}")
        # A supported/limited conclusion must trace to a pinned source.
        if row.get("status") in {"SUPPORTED", "EVIDENCE_LIMITED"} and not row.get("sources"):
            errors.append(f"{rid}: {row.get('status')} row cites no source")
        # Missing evidence must say what would resolve it.
        if row.get("status") == "UNKNOWN" and not row.get("resolving_evidence"):
            errors.append(f"{rid}: UNKNOWN row must name resolving_evidence")
        # Model proofs must never be upgraded to implementation claims.
        text = (row.get("claim", "") + " " + row.get("scope_and_limits", "")).lower()
        if row.get("evidence_class") == "model_proof_receipt" and row.get("status") == "SUPPORTED":
            if "model" not in text:
                errors.append(f"{rid}: SUPPORTED proof row must scope itself to the model")
        # TVL / yield figures are never safety evidence.
        if re.search(r"\b(tvl|yield|apy|apr)\b", text) and "not" not in text and "excluded" not in text:
            errors.append(f"{rid}: mentions TVL/yield without excluding it as evidence")

    missing = REQUIRED_AREAS - areas
    if missing:
        errors.append(f"missing required areas: {sorted(missing)}")
    # The matrix must contain honest unknowns; an all-supported matrix fails.
    if rows and not any(r.get("status") == "UNKNOWN" for r in rows):
        errors.append("matrix contains no UNKNOWN rows; missing evidence must be marked UNKNOWN")
    return errors


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "matrix.json"
    matrix = json.loads(path.read_text(encoding="utf-8"))
    errors = validate(matrix)
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    counts = {}
    for row in matrix["rows"]:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    print(
        f"OK: {len(matrix['rows'])} rows, {len(matrix['sources'])} pinned sources, "
        f"status counts {counts}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
