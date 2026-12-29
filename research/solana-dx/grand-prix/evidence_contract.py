"""Executable form of the Grand Prix qualification / evidence contract (#896).

The prose contract lives in docs/dx-grand-prix.md (PR #896, branch
grand-prix/benchmark-contract). This module turns it into a required checklist
for Grand Prix replay runs:

- every run emits one evidence record per workload with the contract fields
  (source revision, compiler / runtime versions, build and replay commands,
  fixture hash, ELF SHA-256 and byte length, raw per-case CU with expected and
  actual outputs, logs, pre/post state, CU summary over matching case sets,
  DX timing, SDK gate results, Blood parity, proof scope, independent replay);
- a fail-closed validator rejects a record when a required field is missing
  or a workload identity does not match the canonical case set below, naming
  every reason.

Honesty markers, per the contract: human DX timing is never invented from CI
duration (NOT_RUN), and Blood has no sBPF program target, so Blood parity for
account-program workloads is NOT_APPLICABLE with a reason -- never a CU
figure. A workload with any not-applicable case is marked non-comparable
rather than ranked, exactly as the contract requires.
"""
from pathlib import Path
import argparse, hashlib, json, statistics, sys

NOT_RUN = "not_run"
NOT_APPLICABLE = "not_applicable"
SCHEMA = "crust-dx/grand-prix-evidence/v1"
CONTRACT_SOURCE = "docs/dx-grand-prix.md (#896)"

# Canonical workload identities. Case order is part of the identity: the
# fixture hash below is computed over exactly this list, so renaming,
# dropping or adding a case changes the identity. The escrow / AMM /
# fictional-lending case sets are the #896 contract table (positive cases and
# negative controls); agent-budget is the remaining #891 template workload
# and is labelled as such.
WORKLOADS = {
    "escrow": {
        "title": "Escrow",
        "source": "#896 contract table",
        "positive": ["initialize", "release", "refund"],
        "negative": ["wrong_authority", "insufficient_balance", "duplicate_release"],
    },
    "amm": {
        "title": "AMM",
        "source": "#896 contract table",
        "positive": ["create", "swap_x_for_y", "swap_y_for_x", "swap_rounding_boundary"],
        "negative": ["zero_input", "overflow", "slippage_rejection"],
    },
    "fictional-lending": {
        "title": "Fictional lending",
        "source": "#896 contract table (deposit/borrow/repay) plus the template's open/withdraw steps",
        "positive": ["open", "deposit", "borrow", "repay", "withdraw"],
        "negative": ["insufficient_collateral", "overflow", "invalid_price"],
    },
    "agent-budget": {
        "title": "Agent budget (starter template)",
        "source": "#891 template set (not a #896 contract-table workload)",
        "positive": ["open", "spend"],
        "negative": ["spend_over_limit", "wrong_agent"],
    },
}

REQUIRED_FIELDS = [
    "workload_id", "implementation", "comparable", "source_revision",
    "compiler_version", "runtime_version", "build_command", "replay_command",
    "fixture_hash", "elf_sha256", "elf_bytes", "cases", "cu_summary",
    "dx_timing", "sdk_gates", "blood_parity", "proof_scope",
    "independent_replay",
]

DX_FIELDS = [
    "setup_seconds", "time_to_first_passing_program_seconds", "assistance",
    "experience_level", "participant_count", "failures",
]

SDK_GATES = ["pda", "cpi", "spl", "offline_pyth"]

_BLOOD_CU_KEYS = {"cu", "mean_cu", "median_cu", "max_cu", "blood_cu", "crust_cu"}


def canonical_cases(workload_id):
    """Ordered [(name, kind)] identity list for a workload."""
    spec = WORKLOADS[workload_id]
    return ([(name, "positive") for name in spec["positive"]]
            + [(name, "negative_control") for name in spec["negative"]])


def identity_hash(workload_id):
    """Fixture hash of the canonical workload identity (id + case set)."""
    payload = {"workload": workload_id,
               "cases": [[name, kind] for name, kind in canonical_cases(workload_id)]}
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def summarize_cu(cases):
    """Mean/median/max over accepted cases only; rejections kept separate."""
    accepted = [c["cu"] for c in cases if c.get("actual_status") == "accepted"]
    rejected = [c["cu"] for c in cases if c.get("actual_status") == "rejected"]
    summary = {"accepted_count": len(accepted), "rejected_count": len(rejected),
               "rejected_cu": rejected}
    if accepted:
        summary.update({"mean": statistics.mean(accepted),
                        "median": statistics.median(accepted),
                        "max": max(accepted)})
    else:
        summary.update({"mean": None, "median": None, "max": None})
    return summary


def dx_timing_not_run(setup_seconds=None, failures=0):
    """DX timing block: machine-measured setup may be real; human fields are
    NOT_RUN -- the contract forbids inventing human timing from CI duration."""
    return {"setup_seconds": setup_seconds if setup_seconds is not None else NOT_RUN,
            "time_to_first_passing_program_seconds": NOT_RUN,
            "assistance": NOT_RUN, "experience_level": NOT_RUN,
            "participant_count": NOT_RUN, "failures": failures}


def blood_parity_not_applicable(reason):
    return {"status": NOT_APPLICABLE, "reason": reason}


def independent_replay_not_run(reason):
    return {"status": NOT_RUN, "reason": reason}


def sdk_gates_not_run(reason):
    return {gate: {"status": NOT_RUN, "reason": reason} for gate in SDK_GATES}


def validate_sdk_gates(gates, where="sdk_gates"):
    reasons = []
    if not isinstance(gates, dict):
        return [f"{where}: must be an object keyed by {SDK_GATES}"]
    for gate in SDK_GATES:
        entry = gates.get(gate)
        if entry is None:
            reasons.append(f"{where}: missing SDK gate '{gate}'")
            continue
        status = entry.get("status") if isinstance(entry, dict) else None
        if status not in ("pass", "fail", NOT_RUN):
            reasons.append(f"{where}: gate '{gate}' has invalid status {status!r}")
        elif status in ("pass", "fail") and not entry.get("evidence"):
            reasons.append(f"{where}: gate '{gate}' is '{status}' without evidence")
        elif status == NOT_RUN and not entry.get("reason"):
            reasons.append(f"{where}: gate '{gate}' is not_run without a reason")
    return reasons


def _check_blood_parity(bp, wid, reasons):
    if not isinstance(bp, dict) or "status" not in bp:
        reasons.append(f"workload '{wid}': blood_parity missing 'status'")
        return
    status = bp["status"]
    if status == NOT_APPLICABLE:
        if not bp.get("reason"):
            reasons.append(f"workload '{wid}': blood_parity is not_applicable without a reason")
        leaked = _BLOOD_CU_KEYS & set(bp)
        if leaked:
            reasons.append(
                f"workload '{wid}': blood_parity is not_applicable but carries "
                f"CU field(s) {sorted(leaked)} -- Blood has no sBPF program "
                "target; a Blood CU figure must never be attached to this workload")
    elif status == "measured":
        for key in ("supported_syntax", "differential_parity", "rejection_parity"):
            if key not in bp:
                reasons.append(f"workload '{wid}': blood_parity 'measured' without '{key}'")
        leaked = {"blood_cu"} & set(bp)
        if leaked:
            reasons.append(f"workload '{wid}': blood_parity uses 'blood_cu'; "
                           "report per-case CU in cases, not a single invented figure")
    elif status == NOT_RUN:
        if not bp.get("reason"):
            reasons.append(f"workload '{wid}': blood_parity is not_run without a reason")
    else:
        reasons.append(f"workload '{wid}': blood_parity has invalid status {status!r}")


def validate_workload(w):
    """Fail-closed checks for one workload record; returns named reasons."""
    reasons = []
    if not isinstance(w, dict):
        return ["workload record is not an object"]
    wid = w.get("workload_id")
    if wid is None:
        return ["workload record: missing required evidence field 'workload_id'"]
    if wid not in WORKLOADS:
        return [f"workload '{wid}': unknown workload identity "
                f"(canonical set: {sorted(WORKLOADS)})"]
    for field in REQUIRED_FIELDS:
        value = w.get(field)
        if value is None or value == "" or value == [] or value == {}:
            reasons.append(f"workload '{wid}': missing required evidence field '{field}'")
    if reasons:
        return reasons

    if w["fixture_hash"] != identity_hash(wid):
        reasons.append(
            f"workload '{wid}': workload identity mismatch -- fixture_hash "
            f"{w['fixture_hash']} does not match the canonical #896 identity "
            f"{identity_hash(wid)} for this workload's case set")
    if len(str(w["source_revision"])) < 7 or any(
            c not in "0123456789abcdef" for c in str(w["source_revision"]).lower()):
        reasons.append(f"workload '{wid}': source_revision {w['source_revision']!r} "
                       "is not a pinned revision (hex)")
    if len(str(w["elf_sha256"])) != 64 or any(
            c not in "0123456789abcdef" for c in str(w["elf_sha256"]).lower()):
        reasons.append(f"workload '{wid}': elf_sha256 is not a SHA-256 hex digest")
    if not isinstance(w["elf_bytes"], int) or w["elf_bytes"] <= 0:
        reasons.append(f"workload '{wid}': elf_bytes must be a positive integer")

    cases = w["cases"]
    if not isinstance(cases, list):
        reasons.append(f"workload '{wid}': 'cases' must be a list")
        return reasons
    by_name = {}
    for case in cases:
        if isinstance(case, dict) and "name" in case:
            by_name[case["name"]] = case
    canonical = canonical_cases(wid)
    canonical_names = {name for name, _ in canonical}
    for name in by_name:
        if name not in canonical_names:
            reasons.append(f"workload '{wid}': case '{name}' is not part of the "
                           "canonical workload identity (workload identity mismatch)")
    any_not_applicable = False
    for name, kind in canonical:
        case = by_name.get(name)
        if case is None:
            reasons.append(f"workload '{wid}': missing required case '{name}' ({kind})")
            continue
        if case.get("kind") != kind:
            reasons.append(f"workload '{wid}': case '{name}' has kind "
                           f"{case.get('kind')!r}, expected '{kind}' "
                           "(workload identity mismatch)")
            continue
        status = case.get("actual_status")
        if status == NOT_APPLICABLE:
            any_not_applicable = True
            if not case.get("reason"):
                reasons.append(f"workload '{wid}': case '{name}' is "
                               "not_applicable without a reason")
            continue
        if kind == "positive":
            if status != "accepted":
                reasons.append(f"workload '{wid}': positive case '{name}' has "
                               f"actual_status {status!r}, expected 'accepted'")
            if "expected_output" not in case or "actual_output" not in case:
                reasons.append(f"workload '{wid}': case '{name}' lacks "
                               "expected/actual outputs")
            elif case["expected_output"] != case["actual_output"]:
                reasons.append(f"workload '{wid}': case '{name}' output mismatch: "
                               f"expected {case['expected_output']!r}, "
                               f"actual {case['actual_output']!r}")
        else:
            if status != "rejected":
                reasons.append(f"workload '{wid}': negative control '{name}' has "
                               f"actual_status {status!r}, expected 'rejected'")
            elif case.get("state_unchanged") is not True:
                reasons.append(f"workload '{wid}': negative control '{name}' was "
                               "rejected but state_unchanged is not true -- the "
                               "contract requires rejections to leave modeled "
                               "state unchanged")
        if status in ("accepted", "rejected") and not isinstance(case.get("cu"), int):
            reasons.append(f"workload '{wid}': case '{name}' lacks raw per-case CU")
    if any_not_applicable and w["comparable"] is not False:
        reasons.append(f"workload '{wid}': has not-applicable case(s) but "
                       "comparable is not false -- the contract marks such a "
                       "workload non-comparable rather than ranking it")
    if not any_not_applicable and w["comparable"] is not True:
        reasons.append(f"workload '{wid}': all cases ran but comparable is not true")

    expected_summary = summarize_cu(cases)
    summary = w["cu_summary"]
    if not isinstance(summary, dict):
        reasons.append(f"workload '{wid}': cu_summary must be an object")
    else:
        for key in ("mean", "median", "max", "accepted_count", "rejected_count"):
            if key not in summary:
                reasons.append(f"workload '{wid}': cu_summary missing '{key}'")
            elif summary[key] != expected_summary[key]:
                reasons.append(f"workload '{wid}': cu_summary '{key}' is "
                               f"{summary[key]!r} but the case list gives "
                               f"{expected_summary[key]!r} (summary must cover "
                               "exactly the matching case set, success and "
                               "rejection distinguished)")

    dx = w["dx_timing"]
    if not isinstance(dx, dict):
        reasons.append(f"workload '{wid}': dx_timing must be an object")
    else:
        for field in DX_FIELDS:
            if field not in dx:
                reasons.append(f"workload '{wid}': dx_timing missing '{field}'")
            elif field != "failures" and not (
                    isinstance(dx[field], (int, float)) or dx[field] == NOT_RUN):
                reasons.append(f"workload '{wid}': dx_timing '{field}' must be a "
                               f"measured number or the {NOT_RUN!r} marker -- "
                               "human timing is never invented from CI duration")

    reasons += [f"workload '{wid}': {r}" for r in
                validate_sdk_gates(w["sdk_gates"], where="sdk_gates")]
    _check_blood_parity(w["blood_parity"], wid, reasons)

    proof = w["proof_scope"]
    if not isinstance(proof, dict):
        reasons.append(f"workload '{wid}': proof_scope must be an object")
    elif proof.get("status") == NOT_RUN:
        if not proof.get("reason"):
            reasons.append(f"workload '{wid}': proof_scope is not_run without a reason")
    else:
        for key in ("rule_names", "solver", "artifact_sha256"):
            if key not in proof:
                reasons.append(f"workload '{wid}': proof_scope missing '{key}'")
        if proof.get("artifact_sha256") != w["elf_sha256"]:
            reasons.append(f"workload '{wid}': proof_scope artifact binding "
                           "mismatch -- artifact_sha256 does not equal elf_sha256")

    replay = w["independent_replay"]
    if not isinstance(replay, dict) or "status" not in replay:
        reasons.append(f"workload '{wid}': independent_replay missing 'status'")
    elif replay["status"] == NOT_RUN and not replay.get("reason"):
        reasons.append(f"workload '{wid}': independent_replay is not_run "
                       "without a reason")
    elif replay["status"] not in (NOT_RUN, "reproduced", "discrepancies_found"):
        reasons.append(f"workload '{wid}': independent_replay has invalid "
                       f"status {replay['status']!r}")
    return reasons


def validate_evidence(record):
    """Fail-closed validation of a whole evidence document."""
    reasons = []
    if not isinstance(record, dict):
        return ["evidence record is not an object"]
    if record.get("schema") != SCHEMA:
        reasons.append(f"evidence record: schema {record.get('schema')!r} "
                       f"!= {SCHEMA!r}")
    workloads = record.get("workloads")
    if not isinstance(workloads, list) or not workloads:
        reasons.append("evidence record: 'workloads' must be a non-empty list")
        return reasons
    seen = set()
    for w in workloads:
        reasons += validate_workload(w)
        if isinstance(w, dict) and w.get("workload_id") in seen:
            reasons.append(f"workload '{w.get('workload_id')}': duplicate record")
        if isinstance(w, dict):
            seen.add(w.get("workload_id"))
    return reasons


def workload_record(*, workload_id, implementation, source_revision,
                    compiler_version, runtime_version, build_command,
                    replay_command, elf_sha256, elf_bytes, cases, dx_timing,
                    sdk_gates, blood_parity, proof_scope, independent_replay):
    """Assemble one workload record with identity hash and CU summary filled
    in from the canonical registry and the actual case list."""
    comparable = all(c.get("actual_status") != NOT_APPLICABLE for c in cases)
    return {
        "workload_id": workload_id,
        "implementation": implementation,
        "comparable": comparable,
        "source_revision": source_revision,
        "compiler_version": compiler_version,
        "runtime_version": runtime_version,
        "build_command": build_command,
        "replay_command": replay_command,
        "fixture_hash": identity_hash(workload_id),
        "elf_sha256": elf_sha256,
        "elf_bytes": elf_bytes,
        "cases": cases,
        "cu_summary": summarize_cu(cases),
        "dx_timing": dx_timing,
        "sdk_gates": sdk_gates,
        "blood_parity": blood_parity,
        "proof_scope": proof_scope,
        "independent_replay": independent_replay,
    }


def evidence_document(workloads):
    return {"schema": SCHEMA,
            "contract": {"source": CONTRACT_SOURCE,
                         "workloads": sorted(WORKLOADS)},
            "workloads": workloads}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="fail-closed validation of an evidence record")
    v.add_argument("path", type=Path)
    i = sub.add_parser("identity", help="print the canonical fixture hash of a workload")
    i.add_argument("workload", choices=sorted(WORKLOADS))
    a = p.parse_args(argv)
    if a.cmd == "identity":
        print(identity_hash(a.workload))
        return 0
    record = json.loads(a.path.read_text())
    reasons = validate_evidence(record)
    if reasons:
        for reason in reasons:
            print(f"REJECTED: {reason}")
        return 1
    print(f"VALID: {len(record['workloads'])} workload record(s) satisfy {CONTRACT_SOURCE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
