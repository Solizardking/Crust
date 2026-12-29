"""Prepare a content-only Ordinals artifact; no wallet/chain operations."""
import argparse
import hashlib
from pathlib import Path

from compiler.codegen_lean import canonical_json
from .replay_proofs import replay


def prepare(lean, out, *, full_report=False):
    audit = replay(lean)
    report_bytes = canonical_json(audit)
    summary = {
        "schema": "crust/ordinal-proof-anchor/v1",
        "subject": "omni_message",
        "fidelity": "model-level",
        "lean": "4.36.0",
        "audit_sha256": hashlib.sha256(report_bytes).hexdigest(),
        "source_sha256": audit["source_sha256"],
        "targets": {k: {"model_sha256": v["model.lean"], "proved": len(audit["obligations"][k])}
                    for k, v in audit["targets"].items()},
    }
    if full_report:
        summary["audit"] = audit
    folder = Path(out)
    folder.mkdir()
    (folder/"ordinal-payload.json").write_bytes(canonical_json(summary))
    (folder/"proof-audit.json").write_bytes(report_bytes)
    return folder/"ordinal-payload.json"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lean", required=True)
    p.add_argument("--out-dir", required=True, type=Path)
    p.add_argument("--full-report", action="store_true")
    args = p.parse_args()
    print(prepare(args.lean, args.out_dir, full_report=args.full_report))
