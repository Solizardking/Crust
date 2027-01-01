"""Validate the scoped public program-identity coverage register offline."""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "research/solana-library/coverage.json"
IDENTITIES = ROOT / "research/solana-usage/programs.json"
STATUSES = {"identity_only", "interface_only", "native_slice", "complete_port"}
# A complete claim requires a separate reviewed schema and gate; v1 deliberately rejects it.
SCOPED = STATUSES - {"complete_port"}


def check(matrix, catalog, root=ROOT):
    if matrix.get("schema") != "crust/solana-port-coverage/v1":
        raise ValueError("unknown schema")
    names = {x["program_id"]: x["name"] for x in catalog["programs"]}
    rows = matrix["rows"]
    observed = [r["program_id"] for r in rows]
    if len(names) != len(catalog["programs"]) or len(set(observed)) != len(observed):
        raise ValueError("duplicate program ID")
    if set(observed) != set(names):
        raise ValueError("catalog coverage is incomplete or has unexpected IDs")
    for row in rows:
        if row["name"] != names[row["program_id"]]:
            raise ValueError("name/identity mismatch")
        if row["status"] not in SCOPED:
            raise ValueError("unsupported status; full ports require separately reviewed gate")
        if not row["next"].strip():
            raise ValueError("next step missing")
        evidence = row["evidence"]
        if row["status"] != "identity_only" and not evidence:
            raise ValueError("implementation claim requires evidence pointers")
        for item in evidence:
            if (Path(item).is_absolute() or ".." in Path(item).parts or
                    not (root / item).is_file() or
                    not (root / item).resolve().is_relative_to(root.resolve())):
                raise ValueError(f"invalid evidence pointer: {item}")
    counts = Counter(r["status"] for r in rows)
    return {"catalog_programs": len(names),
            "complete_ports_confirmed": 0,
            "statuses": {k: counts[k] for k in sorted(SCOPED)},
            "audit_commit": matrix["audited_commit"],
            "does_not_attest_runtime_parity": True}


def main():
    result = check(json.loads(MATRIX.read_text()), json.loads(IDENTITIES.read_text()))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
