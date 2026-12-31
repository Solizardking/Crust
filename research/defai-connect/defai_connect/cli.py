"""Offline CLI for Crust DeFAI CONNECT (C0/C1).

Zero networking, zero keys, zero signing. Deterministic JSON output.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from .adapters import TrustedConnectManifest
from .journal import ConnectJournal
from .pipeline import build_unsigned_action_preview
from .schema import RefusalError
from .verifier import verify_connect_envelope


def _load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _manifest_from_dict(d: dict[str, Any]) -> TrustedConnectManifest:
    return TrustedConnectManifest(
        manifest_id=d["manifest_id"],
        expected_cluster=d["expected_cluster"],
        genesis_hash=d["genesis_hash"],
        checkpoint_slot=int(d["checkpoint_slot"]),
        das_index_root=d["das_index_root"],
        das_min_trust_level=d["das_min_trust_level"],
        policy_id=d["policy_id"],
        policy_version=d["policy_version"],
        policy_digest=d["policy_digest"],
        allowed_programs=frozenset(d["allowed_programs"]),
        allowed_mints=frozenset(d["allowed_mints"]),
        allowed_owners=frozenset(d["allowed_owners"]),
        trusted_artifact_sha256=dict(d["trusted_artifact_sha256"]),
        allowed_oracle_sources=frozenset(d["allowed_oracle_sources"]),
        runtime_slot=int(d["runtime_slot"]),
        runtime_ts=int(d["runtime_ts"]),
        max_slot_drift=int(d.get("max_slot_drift", 1000)),
        max_price_age_secs=int(d.get("max_price_age_secs", 30)),
        max_price_confidence_bps=int(d.get("max_price_confidence_bps", 100)),
        max_price_spread_bps=int(d.get("max_price_spread_bps", 150)),
        max_proof_bytes=int(d.get("max_proof_bytes", 65_536)),
        require_complete_coverage=bool(d.get("require_complete_coverage", True)),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="defai-connect", description="Offline Crust DeFAI CONNECT (C0/C1) CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_plan = sub.add_parser("plan", help="Assemble and verify an offline C1 unsigned action preview")
    p_plan.add_argument("--manifest", required=True)
    p_plan.add_argument("--request", required=True)
    p_plan.add_argument("--das-fixture", required=True)
    p_plan.add_argument("--native-fixture", required=True)
    p_plan.add_argument("--price-fixture", default=None)
    p_plan.add_argument("--privacy-bundle", default=None)
    p_plan.add_argument("--journal", default=None)
    p_plan.add_argument("--out", default=None)

    p_ver = sub.add_parser("verify", help="Verify a crust/defai-connect/v1 envelope against a trusted manifest")
    p_ver.add_argument("--manifest", required=True)
    p_ver.add_argument("--envelope", required=True)

    args = parser.parse_args(argv)

    if args.cmd == "plan":
        manifest = _manifest_from_dict(_load_json(args.manifest))
        request = _load_json(args.request)
        das_fx = _load_json(args.das_fixture)
        native_fx = _load_json(args.native_fixture)
        price_fx = _load_json(args.price_fixture) if args.price_fixture else None
        priv_fx = _load_json(args.privacy_bundle) if args.privacy_bundle else None
        journal = ConnectJournal(args.journal) if args.journal else None
        try:
            env = build_unsigned_action_preview(
                request=request,
                manifest=manifest,
                das_fixture=das_fx,
                native_fixture=native_fx,
                price_fixture=price_fx,
                privacy_bundle=priv_fx,
                journal=journal,
            )
            out_text = json.dumps(env, indent=2, sort_keys=True) + "\n"
            if args.out:
                Path(args.out).write_text(out_text, encoding="utf-8")
            else:
                sys.stdout.write(out_text)
            return 0
        except RefusalError as exc:
            sys.stdout.write(json.dumps(exc.to_dict(), indent=2, sort_keys=True) + "\n")
            return 2

    if args.cmd == "verify":
        manifest = _manifest_from_dict(_load_json(args.manifest))
        env = _load_json(args.envelope)
        vr = verify_connect_envelope(env, manifest)
        sys.stdout.write(
            json.dumps(
                {
                    "ok": vr.ok,
                    "refusal_code": vr.refusal_code,
                    "reason": vr.reason,
                    "dimensions": vr.dimensions,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )
        return 0 if vr.ok else 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
