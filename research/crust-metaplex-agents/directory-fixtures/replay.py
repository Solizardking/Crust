#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic offline replay for MPL-02: Inert agent directory fixtures.

Compares identical synthetic mock directory fixtures across FOUR tracks:
  1. Native Crust tree-walking interpreter (`compiler.interp` on `directory.crust`)
  2. Crust compiler generated Python (`compiler.codegen_py` from `directory.crust`)
  3. Independent clean-room Python reference evaluator (full JSON/SHA-256)
  4. Independent Node.js reference evaluator (`reference_checker.mjs`, separate runtime)

Run from the repository root (Python 3.10+, zero third-party packages):
    python3 -B research/crust-metaplex-agents/directory-fixtures/replay.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from compiler import codegen_py, interp  # noqa: E402

ALLOWED_STATUSES = frozenset({"active", "deprecated", "draft"})
ALLOWED_SERVICES = frozenset({"metadata-lint", "fixture-diff", "receipt-verify", "schema-audit"})


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_file(path: Path) -> str:
    # Normalize CRLF -> LF so hashes match Linux LF checkouts even under Windows autocrlf.
    return sha256_bytes(path.read_bytes().replace(b"\r\n", b"\n"))


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def endpoint_scheme(ep: Any) -> str:
    if not isinstance(ep, str) or "://" not in ep:
        return ""
    return ep.split("://", 1)[0].lower()


def project_record_for_crust(rec: dict[str, Any], seen_ids: set[str], declared_digest: str | None) -> tuple[Any, ...]:
    """Explicit boundary projection from full JSON record into Crust's bounded (u64, bool, str) layer."""
    agent_id = rec.get("agent_id", "").strip() if isinstance(rec.get("agent_id"), str) else ""
    display_name = rec.get("display_name", "").strip() if isinstance(rec.get("display_name"), str) else ""
    revision = rec.get("revision", 0) if isinstance(rec.get("revision"), int) and not isinstance(rec.get("revision"), bool) else 0
    status = rec.get("status", "") if isinstance(rec.get("status"), str) else ""
    service = rec.get("service_kind", "") if isinstance(rec.get("service_kind"), str) else ""
    scheme = endpoint_scheme(rec.get("endpoint"))
    actual_digest = sha256_text(canonical_json(rec))
    digest_ok = True if declared_digest is None else (declared_digest == actual_digest)
    return (
        bool(agent_id),
        bool(display_name),
        revision,
        status,
        service,
        scheme,
        agent_id in seen_ids,
        digest_ok,
    )


def load_crust_backends(source_text: str) -> tuple[Any, dict[str, Any], str]:
    """Load Crust AST module (interpreter) and compile generated Python namespace."""
    module = interp.load_module(source_text)
    py_code = codegen_py.generate_python(module, {})
    ns: dict[str, Any] = {}
    exec(compile(py_code, "<directory.crust:generated_py>", "exec"), ns)
    return module, ns, py_code


def eval_crust_track(data: dict[str, Any], call_fn: Any, track_name: str) -> dict[str, Any]:
    seen: set[str] = set()
    valid_results: list[dict[str, Any]] = []
    for rec in data["valid_directory"]:
        args = project_record_for_crust(rec, seen, None)
        verdict = call_fn("validate_record", *args)
        if verdict == "ok":
            seen.add(rec["agent_id"].strip())
        grants = call_fn("grants_authority", rec["status"])
        valid_results.append({
            "agent_id": rec["agent_id"],
            "verdict": verdict,
            "record_sha256": sha256_text(canonical_json(rec)),
            "grants_authority": grants,
        })

    sorted_records = sorted(data["valid_directory"], key=lambda r: r["agent_id"])
    shuffled_records = [
        dict(reversed(list(data["valid_directory"][idx].items())))
        for idx in data["shuffled_order_indices"]
    ]
    shuffled_sorted = sorted(shuffled_records, key=lambda r: r["agent_id"])
    canon_root = sha256_text(canonical_json(sorted_records))
    shuffled_root = sha256_text(canonical_json(shuffled_sorted))

    invalid_results: list[dict[str, Any]] = []
    for item in data["invalid_fixtures"]:
        declared = item.get("tamper_declared_digest")
        args = project_record_for_crust(item["record"], seen, declared)
        verdict = call_fn("validate_record", *args)
        invalid_results.append({
            "case_id": item["case_id"],
            "expected_verdict": item["expected_verdict"],
            "verdict": verdict,
            "matched_expected": verdict == item["expected_verdict"],
            "record_sha256": sha256_text(canonical_json(item["record"])),
        })

    by_id = {r["agent_id"]: r for r in sorted_records}
    lookup_results: list[dict[str, Any]] = []
    for q in data["lookup_queries"]:
        rec = by_id.get(q["agent_id"])
        verdict = call_fn("lookup_verdict", rec is not None, rec["status"] if rec else "", bool(q["include_inactive"]))
        lookup_results.append({
            "query_id": q["query_id"],
            "agent_id": q["agent_id"],
            "include_inactive": bool(q["include_inactive"]),
            "verdict": verdict,
        })

    filter_results: list[dict[str, Any]] = []
    for q in data["filter_queries"]:
        matched_ids = [
            rec["agent_id"]
            for rec in sorted_records
            if call_fn("filter_matches", True, rec["status"], rec["service_kind"], q["want_service"], bool(q["active_only"]))
        ]
        filter_results.append({
            "query_id": q["query_id"],
            "want_service": q["want_service"],
            "active_only": bool(q["active_only"]),
            "matched_ids": matched_ids,
        })

    return {
        "track": track_name,
        "ordering_invariant": canon_root == shuffled_root,
        "canonical_order": [r["agent_id"] for r in sorted_records],
        "canonical_root_sha256": canon_root,
        "shuffled_root_sha256": shuffled_root,
        "valid_results": valid_results,
        "invalid_results": invalid_results,
        "lookup_results": lookup_results,
        "filter_results": filter_results,
    }


def eval_python_reference(data: dict[str, Any]) -> dict[str, Any]:
    """Independent clean-room Python reference evaluator (does not call Crust compiler)."""
    seen: set[str] = set()

    def check_rec(rec: dict[str, Any], declared_digest: str | None) -> tuple[str, str]:
        digest = sha256_text(canonical_json(rec))
        aid = rec.get("agent_id", "").strip() if isinstance(rec.get("agent_id"), str) else ""
        name = rec.get("display_name", "").strip() if isinstance(rec.get("display_name"), str) else ""
        rev = rec.get("revision", -1)
        status = rec.get("status", "")
        svc = rec.get("service_kind", "")
        if not aid:
            return "err_missing_id", digest
        if aid in seen:
            return "err_duplicate_id", digest
        if not name:
            return "err_missing_name", digest
        if not isinstance(rev, int) or isinstance(rev, bool) or rev <= 0:
            return "err_zero_revision", digest
        if status not in ALLOWED_STATUSES:
            return "err_bad_status", digest
        if svc not in ALLOWED_SERVICES:
            return "err_unknown_service", digest
        if endpoint_scheme(rec.get("endpoint")) != "inert":
            return "err_non_inert_endpoint", digest
        if declared_digest is not None and declared_digest != digest:
            return "err_digest_mismatch", digest
        return "ok", digest

    valid_results = []
    for rec in data["valid_directory"]:
        v, d = check_rec(rec, None)
        if v == "ok":
            seen.add(rec["agent_id"].strip())
        valid_results.append({
            "agent_id": rec["agent_id"],
            "verdict": v,
            "record_sha256": d,
            "grants_authority": False,
        })

    sorted_records = sorted(data["valid_directory"], key=lambda r: r["agent_id"])
    shuffled_records = [
        dict(reversed(list(data["valid_directory"][idx].items())))
        for idx in data["shuffled_order_indices"]
    ]
    shuffled_sorted = sorted(shuffled_records, key=lambda r: r["agent_id"])
    canon_root = sha256_text(canonical_json(sorted_records))
    shuffled_root = sha256_text(canonical_json(shuffled_sorted))

    invalid_results = []
    for item in data["invalid_fixtures"]:
        v, d = check_rec(item["record"], item.get("tamper_declared_digest"))
        invalid_results.append({
            "case_id": item["case_id"],
            "expected_verdict": item["expected_verdict"],
            "verdict": v,
            "matched_expected": v == item["expected_verdict"],
            "record_sha256": d,
        })

    by_id = {r["agent_id"]: r for r in sorted_records}
    lookup_results = []
    for q in data["lookup_queries"]:
        rec = by_id.get(q["agent_id"])
        if rec is None:
            v = "not_found"
        elif rec["status"] == "active":
            v = "found_active"
        elif rec["status"] == "deprecated":
            v = "found_deprecated" if q["include_inactive"] else "hidden_inactive"
        elif rec["status"] == "draft":
            v = "found_draft" if q["include_inactive"] else "hidden_inactive"
        else:
            v = "err_bad_status"
        lookup_results.append({
            "query_id": q["query_id"],
            "agent_id": q["agent_id"],
            "include_inactive": bool(q["include_inactive"]),
            "verdict": v,
        })

    filter_results = []
    for q in data["filter_queries"]:
        matched_ids = [
            rec["agent_id"]
            for rec in sorted_records
            if (not q["active_only"] or rec["status"] == "active")
            and (q["want_service"] == "*" or rec["service_kind"] == q["want_service"])
        ]
        filter_results.append({
            "query_id": q["query_id"],
            "want_service": q["want_service"],
            "active_only": bool(q["active_only"]),
            "matched_ids": matched_ids,
        })

    return {
        "track": "python_reference",
        "ordering_invariant": canon_root == shuffled_root,
        "canonical_order": [r["agent_id"] for r in sorted_records],
        "canonical_root_sha256": canon_root,
        "shuffled_root_sha256": shuffled_root,
        "valid_results": valid_results,
        "invalid_results": invalid_results,
        "lookup_results": lookup_results,
        "filter_results": filter_results,
    }


def eval_nodejs_reference(fixtures_path: Path) -> tuple[dict[str, Any] | None, str]:
    node_exe = shutil.which("node")
    if not node_exe:
        return None, "skipped_node_not_installed"
    script_path = HERE / "reference_checker.mjs"
    proc = subprocess.run(
        [node_exe, str(script_path), str(fixtures_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    raw = json.loads(proc.stdout.strip())
    node_ver = raw.pop("node_version", "unknown")
    raw.pop("runtime", None)
    raw["track"] = "nodejs_reference"
    return raw, f"ok ({node_ver})"


def normalized_comparison_payload(track_res: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in track_res.items() if k != "track"}


def run_seeded_negative_controls(crust_source: str, data: dict[str, Any], baseline: dict[str, Any]) -> list[dict[str, Any]]:
    """Inject 6 deliberate single-rule faults into `.crust` to prove differential checks catch every fault."""
    mutations = [
        (
            "ctrl_01_accept_duplicate_id",
            'else if is_duplicate {\n        "err_duplicate_id"',
            'else if is_duplicate {\n        "ok"',
            "neg_02_duplicate_id",
        ),
        (
            "ctrl_02_accept_zero_revision",
            'else if revision == 0 {\n        "err_zero_revision"',
            'else if revision == 0 {\n        "ok"',
            "neg_04_zero_revision",
        ),
        (
            "ctrl_03_accept_https_endpoint",
            '"inert" => true,\n        _ => false,',
            '"inert" => true,\n        "https" => true,\n        _ => false,',
            "neg_07_non_inert_endpoint",
        ),
        (
            "ctrl_04_ignore_digest_mismatch",
            'else if !digest_ok {\n        "err_digest_mismatch"',
            'else if !digest_ok {\n        "ok"',
            "neg_08_digest_mismatch",
        ),
        (
            "ctrl_05_leak_draft_on_active_lookup",
            '"draft" => if include_inactive { "found_draft" } else { "hidden_inactive" },',
            '"draft" => "found_draft",',
            "q_04_draft_hidden",
        ),
        (
            "ctrl_06_false_authority_grant",
            "fn grants_authority(status: str) -> bool {\n    assert(is_valid_status(status));\n    false\n}",
            "fn grants_authority(status: str) -> bool {\n    assert(is_valid_status(status));\n    true\n}",
            "mock:agent:alder-01:grants_authority",
        ),
    ]
    results = []
    for ctrl_id, old_snip, new_snip, expected_catch in mutations:
        assert old_snip in crust_source, f"Negative control target snippet missing: {ctrl_id}"
        mutated_src = crust_source.replace(old_snip, new_snip, 1)
        mod, py_ns, _ = load_crust_backends(mutated_src)
        interp_res = normalized_comparison_payload(
            eval_crust_track(data, lambda fn, *a, _m=mod: interp.call(_m, fn, *a), "mut_interp")
        )
        gen_res = normalized_comparison_payload(
            eval_crust_track(data, lambda fn, *a, _ns=py_ns: _ns[fn](*a), "mut_gen")
        )
        caught_by_interp = interp_res != baseline
        caught_by_gen = gen_res != baseline
        backends_agree_on_mutant = interp_res == gen_res
        results.append({
            "control_id": ctrl_id,
            "expected_catch_point": expected_catch,
            "caught_vs_reference_interp": caught_by_interp,
            "caught_vs_reference_codegen": caught_by_gen,
            "crust_backends_agree_on_mutant": backends_agree_on_mutant,
            "passed": caught_by_interp and caught_by_gen and backends_agree_on_mutant,
        })
    return results


def build_receipt(require_node: bool = False) -> dict[str, Any]:
    fixtures_path = HERE / "fixtures.json"
    crust_path = HERE / "directory.crust"
    node_script_path = HERE / "reference_checker.mjs"
    replay_path = HERE / "replay.py"

    data = json.loads(fixtures_path.read_text(encoding="utf-8"))
    crust_source = crust_path.read_text(encoding="utf-8")

    mod, py_ns, generated_py = load_crust_backends(crust_source)

    t_interp = eval_crust_track(data, lambda fn, *a: interp.call(mod, fn, *a), "crust_interpreter")
    t_codegen = eval_crust_track(data, lambda fn, *a: py_ns[fn](*a), "crust_codegen_py")
    t_pyref = eval_python_reference(data)
    t_noderef, node_status = eval_nodejs_reference(fixtures_path)

    if require_node and t_noderef is None:
        raise RuntimeError("--require-node set, but `node` executable was not found on PATH")

    base_payload = normalized_comparison_payload(t_pyref)
    tracks_compared: dict[str, bool] = {
        "crust_interpreter_matches_python_ref": normalized_comparison_payload(t_interp) == base_payload,
        "crust_codegen_py_matches_python_ref": normalized_comparison_payload(t_codegen) == base_payload,
        "crust_interpreter_matches_crust_codegen_py": normalized_comparison_payload(t_interp) == normalized_comparison_payload(t_codegen),
    }
    if t_noderef is not None:
        tracks_compared["nodejs_reference_matches_python_ref"] = normalized_comparison_payload(t_noderef) == base_payload
        tracks_compared["all_4_tracks_byte_identical"] = all(tracks_compared.values())
    else:
        tracks_compared["nodejs_reference_matches_python_ref"] = None  # type: ignore[assignment]
        tracks_compared["all_3_python_crust_tracks_byte_identical"] = all(
            v for k, v in tracks_compared.items() if isinstance(v, bool)
        )

    neg_controls = run_seeded_negative_controls(crust_source, data, base_payload)
    all_valid_ok = all(r["verdict"] == "ok" and r["grants_authority"] is False for r in t_pyref["valid_results"])
    all_invalid_caught = all(r["matched_expected"] for r in t_pyref["invalid_results"])
    all_neg_controls_passed = all(c["passed"] for c in neg_controls)
    all_tracks_ok = all(v is True for v in tracks_compared.values() if v is not None)

    return {
        "schema_version": "mpl02-replay-receipt-v1",
        "slot": "MPL-02 (#587)",
        "pinned_references": data["pinned_references"],
        "artifact_sha256": {
            "fixtures.json": sha256_file(fixtures_path),
            "directory.crust": sha256_file(crust_path),
            "reference_checker.mjs": sha256_file(node_script_path),
            "replay.py": sha256_file(replay_path),
            "generated_python_from_crust": sha256_text(generated_py),
        },
        "summary": {
            "valid_records_checked": len(t_pyref["valid_results"]),
            "invalid_fixtures_checked": len(t_pyref["invalid_results"]),
            "lookup_queries_checked": len(t_pyref["lookup_results"]),
            "filter_queries_checked": len(t_pyref["filter_results"]),
            "seeded_negative_controls_checked": len(neg_controls),
            "ordering_invariance_passed": t_pyref["ordering_invariant"],
            "all_valid_records_ok_and_zero_authority": all_valid_ok,
            "all_invalid_fixtures_caught": all_invalid_caught,
            "all_seeded_negative_controls_passed": all_neg_controls_passed,
            "all_active_tracks_agreed": all_tracks_ok,
            "canonical_directory_root_sha256": t_pyref["canonical_root_sha256"],
            "comparison_output_sha256": sha256_text(canonical_json(base_payload)),
            "nodejs_track_available": t_noderef is not None,
        },
        "differential_agreement": tracks_compared,
        "boundary_gaps_disclosed": [
            "Crust fn layer supports u64, bool, and str equality/match, without built-in JSON parsing, SHA-256, dynamic collections, or URI scheme slicing.",
            "Consequently, canonical sorting, SHA-256 computation, duplicate-set membership, and endpoint scheme extraction run in the host projection adapter for the Crust tracks, while the Python and Node.js reference implementations execute all steps end-to-end independently.",
            "All fixtures are offline fictional mock records; passing checks make no claim about live Metaplex discovery, on-chain registration, authentication, or execution authority.",
        ],
        "results": base_payload,
        "seeded_negative_controls": neg_controls,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic offline replay for MPL-02 inert agent directory fixtures.")
    parser.add_argument("--write-receipt", action="store_true", help="Write/refresh receipt.json from current replay output.")
    parser.add_argument("--require-node", action="store_true", help="Fail if Node.js is not installed.")
    parser.add_argument("--json", action="store_true", help="Print full receipt JSON to stdout.")
    args = parser.parse_args(argv)

    receipt = build_receipt(require_node=args.require_node)
    receipt_path = HERE / "receipt.json"

    s = receipt["summary"]
    assert s["ordering_invariance_passed"], "Canonical ordering invariance failed"
    assert s["all_valid_records_ok_and_zero_authority"], "Valid record or zero-authority check failed"
    assert s["all_invalid_fixtures_caught"], "Invalid fixture check failed"
    assert s["all_seeded_negative_controls_passed"], "Seeded negative controls failed"
    assert s["all_active_tracks_agreed"], f"Cross-implementation mismatch: {receipt['differential_agreement']}"

    if args.write_receipt:
        receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        if not args.json:
            print(f"[OK] Wrote pinned receipt: {receipt_path}")
    else:
        if not receipt_path.is_file():
            print(f"[FAIL] Missing committed receipt: {receipt_path}", file=sys.stderr)
            return 1
        committed = json.loads(receipt_path.read_text(encoding="utf-8"))
        # If reviewer machine lacks node, ignore only the node-availability fields while checking core digests/results
        def _comparable(obj: dict[str, Any]) -> dict[str, Any]:
            cp = json.loads(json.dumps(obj))
            if not s["nodejs_track_available"]:
                cp["summary"].pop("nodejs_track_available", None)
                cp["differential_agreement"].pop("nodejs_reference_matches_python_ref", None)
                cp["differential_agreement"].pop("all_4_tracks_byte_identical", None)
                cp["differential_agreement"].pop("all_3_python_crust_tracks_byte_identical", None)
            return cp
        if _comparable(receipt) != _comparable(committed):
            print("[FAIL] Replay output drifted from committed receipt.json!", file=sys.stderr)
            return 1

    if args.json:
        print(json.dumps(receipt, indent=2, ensure_ascii=False))
    else:
        print("=== MPL-02 Inert Agent Directory Fixtures Replay: PASS ===")
        print(f"Valid records checked      : {s['valid_records_checked']}/{s['valid_records_checked']} ok (grants_authority=false)")
        print(f"Invalid fixtures caught    : {s['invalid_fixtures_checked']}/{s['invalid_fixtures_checked']}")
        print(f"Lookup & filter queries    : {s['lookup_queries_checked']} lookups + {s['filter_queries_checked']} filters")
        print(f"Seeded negative controls   : {s['seeded_negative_controls_checked']}/{s['seeded_negative_controls_checked']} caught")
        print(f"Canonical ordering check   : PASS (root SHA-256 = {s['canonical_directory_root_sha256']})")
        print(f"Cross-implementation agree : {receipt['differential_agreement']}")
        print(f"Receipt match              : {'WRITTEN' if args.write_receipt else 'VERIFIED IDENTICAL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
