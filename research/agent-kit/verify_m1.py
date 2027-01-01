"""M1 independent verification suite for Crust Agent Kit.

Separates five evidence layers explicitly:
1. lean_source_model: Lean 4.36.0 kernel check + #print axioms audit + mutation negative controls.
2. crust_source_and_elf_proof: crust_sdk.prove (verify/program.py) + 4 negative controls.
3. interface_correspondence: IDL/account/signer/allowlist alignment between .crust, manifest, and Lean model
   (NOT a mechanized Lean refinement proof of compiled sBPF bytes).
4. local_vm_execution: LocalVm synthetic-signer replay with manifest-bound intent digest
   (NOT deployed chain authentication).
5. deployment_evidence: unsigned devnet preview only (NOT deployed, NO real funds).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from crust_sdk import LocalVm, NotProved, address, prove

from anton_export import STANDARD_AXIOMS, export_anton_bundle, extract_theorem_statements, verify_statement_identity
from manifest_validator import (
    bind_intent_digest,
    default_fixture_manifest,
    verify_bound_intent,
    verify_manifest_integrity,
)

ROOT = Path(__file__).resolve().parent
EXPECTED_LEAN_PREFIX = "Lean (version 4.36.0,"
FORBIDDEN_LEAN_PATTERNS = [
    (r"\bsorry\b", "sorry"),
    (r"\badmit\b", "admit"),
    (r"(?m)^\s*axiom\b", "custom axiom"),
    (r"(?m)^\s*unsafe\b", "unsafe declaration"),
    (r"@\[\s*implemented_by\b", "implemented_by override"),
]

_AXIOM_LINE_RE = re.compile(r"^'([^']+)' depends on axioms: \[(.*)\]$")
_NO_AXIOM_LINE_RE = re.compile(r"^'([^']+)' does not depend on any axioms$")


def find_lean_436_cmd() -> tuple[list[str], str]:
    """Return command prefix for pinned Lean 4.36.0 and its version string, or raise RuntimeError."""
    # The bare name first: without elan, Lean reads +VERSION as a second file, and says its version all the same.
    candidates = [
        ["lean"],
        ["lean", "+leanprover/lean4:v4.36.0"],
    ]
    for cmd in candidates:
        try:
            proc = subprocess.run([*cmd, "--version"], capture_output=True, text=True, check=False, timeout=15)
        except OSError:
            continue
        ver = (proc.stdout or "").strip().splitlines()[0] if proc.stdout else ""
        if proc.returncode == 0 and ver.startswith(EXPECTED_LEAN_PREFIX):
            return cmd, ver
    raise RuntimeError("Pinned Lean 4.36.0 toolchain is required and was not found.")


def check_forbidden_lean_tokens(lean_source: str) -> list[str]:
    """Scan Lean source (excluding comments) for sorry/admit/custom axiom/unsafe."""
    stripped = re.sub(r"/-.*?-/", "", lean_source, flags=re.DOTALL)
    stripped = re.sub(r"--[^\n]*", "", stripped)
    hits = []
    for pattern, label in FORBIDDEN_LEAN_PATTERNS:
        if re.search(pattern, stripped):
            hits.append(label)
    return hits


def audit_lean_file(lean_cmd: list[str], lean_path: Path, namespace: str) -> dict[str, Any]:
    """Kernel-check a Lean file under Lean 4.36.0 and run #print axioms on every theorem."""
    source = lean_path.read_text(encoding="utf-8")
    forbidden = check_forbidden_lean_tokens(source)
    if forbidden:
        raise RuntimeError(f"Forbidden Lean constructs in {lean_path.name}: {forbidden}")
    statements = extract_theorem_statements(source, namespace=namespace)
    if not statements:
        raise RuntimeError(f"No theorems found in {lean_path.name}")

    t0 = time.perf_counter()
    direct = subprocess.run([*lean_cmd, str(lean_path)], capture_output=True, text=True, check=False, timeout=120)
    direct_ms = round((time.perf_counter() - t0) * 1000, 1)
    if direct.returncode != 0:
        raise RuntimeError(f"Lean kernel check failed on {lean_path.name}: {direct.stdout}\n{direct.stderr}")

    audit_lines = [source, ""] + [f"#print axioms {name}" for name in sorted(statements)]
    with tempfile.NamedTemporaryFile("w", suffix=".lean", delete=False, encoding="utf-8") as tmp:
        tmp.write("\n".join(audit_lines) + "\n")
        tmp_path = Path(tmp.name)
    try:
        t1 = time.perf_counter()
        proc = subprocess.run([*lean_cmd, str(tmp_path)], capture_output=True, text=True, check=False, timeout=120)
        audit_ms = round((time.perf_counter() - t1) * 1000, 1)
    finally:
        tmp_path.unlink(missing_ok=True)

    if proc.returncode != 0:
        raise RuntimeError(f"Lean axiom audit failed on {lean_path.name}: {proc.stdout}\n{proc.stderr}")

    theorems: dict[str, dict[str, Any]] = {}
    for line in (proc.stdout or "").splitlines():
        line = line.strip()
        m1 = _AXIOM_LINE_RE.match(line)
        m2 = _NO_AXIOM_LINE_RE.match(line)
        if m1:
            name = m1.group(1)
            axioms = [a.strip() for a in m1.group(2).split(",") if a.strip()]
            theorems[name] = {"axioms": axioms, "statement_sha256": statements[name]["statement_sha256"]}
        elif m2:
            name = m2.group(1)
            theorems[name] = {"axioms": [], "statement_sha256": statements[name]["statement_sha256"]}

    missing = sorted(set(statements) - set(theorems))
    if missing:
        raise RuntimeError(f"Missing axiom reports in {lean_path.name}: {missing}")

    non_standard: dict[str, list[str]] = {}
    for name, row in theorems.items():
        extra = sorted(set(row["axioms"]) - STANDARD_AXIOMS)
        if extra:
            non_standard[name] = extra
    if non_standard:
        raise RuntimeError(f"Non-standard axioms detected in {lean_path.name}: {non_standard}")

    return {
        "file": lean_path.name,
        "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "namespace": namespace,
        "theorem_count": len(theorems),
        "direct_check_ms": direct_ms,
        "axiom_audit_ms": audit_ms,
        "all_standard_axioms_only": True,
        "theorems": theorems,
    }


def run_lean_mutation_negative_controls(lean_cmd: list[str]) -> list[dict[str, Any]]:
    """Mutate budget guards in copies of M0 and M1 Lean models and verify Lean 4.36.0 rejects them."""
    cases = [
        (
            "m0_remove_budget_guard",
            ROOT / "Constitution.lean",
            "0 < p.amount ∧ p.amount ≤ s.limit - s.spent",
            "0 < p.amount",
        ),
        (
            "m1_remove_budget_guard",
            ROOT / "ConstitutionM1.lean",
            "s.spent + s.reserved + p.amount ≤ s.limit",
            "0 ≤ s.limit",
        ),
    ]
    results = []
    for name, src_path, old, new in cases:
        text = src_path.read_text(encoding="utf-8")
        if old not in text:
            raise RuntimeError(f"Mutation target not found in {src_path.name} for {name}")
        mutated = text.replace(old, new, 1)
        with tempfile.NamedTemporaryFile("w", suffix=".lean", delete=False, encoding="utf-8") as tmp:
            tmp.write(mutated)
            tmp_path = Path(tmp.name)
        try:
            proc = subprocess.run([*lean_cmd, str(tmp_path)], capture_output=True, text=True, check=False, timeout=120)
        finally:
            tmp_path.unlink(missing_ok=True)
        rejected = proc.returncode != 0
        results.append({
            "control": name,
            "file": src_path.name,
            "rejected_as_expected": rejected,
            "exit_code": proc.returncode,
            "first_error": next((ln for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if "error:" in ln), ""),
        })
        if not rejected:
            raise RuntimeError(f"Lean mutation negative control {name} unexpectedly passed!")
    return results


def check_interface_correspondence(crust_source: str, build_idl: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    """Check structural interface correspondence between constitution.crust IDL, manifest, and Lean model.

    Explicitly does NOT claim mechanized Lean-to-sBPF refinement.
    """
    verify_manifest_integrity(manifest)
    issues: list[str] = []

    accounts = {a["name"]: a for a in build_idl.get("accounts", [])}
    types = {t["name"]: t for t in build_idl.get("types", [])}
    if "Constitution" not in accounts:
        issues.append("missing Constitution account in IDL")
    else:
        raw_fields = accounts["Constitution"].get("fields") or types.get("Constitution", {}).get("type", {}).get("fields", [])
        fields = {f["name"]: f["type"] for f in raw_fields}
        expected_fields = {
            "owner": "pubkey",
            "agent": "pubkey",
            "limit": "u64",
            "spent": "u64",
            "next_nonce": "u64",
            "last_intent": "pubkey",
        }
        for fname, ftype in expected_fields.items():
            if fields.get(fname) != ftype:
                issues.append(f"field {fname}: expected {ftype}, got {fields.get(fname)!r}")

    ixs = {ix["name"]: ix for ix in build_idl.get("instructions", [])}
    for req_ix in ("open", "admit"):
        if req_ix not in ixs:
            issues.append(f"missing instruction {req_ix}")

    if "admit" in ixs:
        admit_ix = ixs["admit"]
        admit_accts = {a["name"]: a for a in admit_ix.get("accounts", [])}
        if not admit_accts.get("agent", {}).get("signer"):
            issues.append("admit instruction must require agent as signer")
        if not admit_accts.get("gate", {}).get("writable"):
            issues.append("admit instruction must mark gate as writable")
        admit_args = {a["name"]: a["type"] for a in admit_ix.get("args", [])}
        expected_args = {"tool": "u64", "nonce": "u64", "amount": "u64", "intent": "pubkey"}
        for aname, atype in expected_args.items():
            if admit_args.get(aname) != atype:
                issues.append(f"admit arg {aname}: expected {atype}, got {admit_args.get(aname)!r}")

    manifest_ids = sorted(t["tool_id"] for t in manifest["tools"])
    m = re.search(r"require\s+([^;]*tool\s*==[^;]*);", crust_source)
    if not m:
        issues.append("missing explicit tool allowlist require in constitution.crust")
        crust_tool_ids: list[int] = []
    else:
        crust_tool_ids = sorted(int(x) for x in re.findall(r"tool\s*==\s*(\d+)", m.group(1)))
        if crust_tool_ids != manifest_ids:
            issues.append(
                f"tool allowlist mismatch: constitution.crust allows {crust_tool_ids}, manifest allows {manifest_ids}"
            )

    return {
        "schema": "crust.agent-kit.interface-correspondence/v1",
        "scope": "IDL + account layout + signer + tool allowlist structural check; NOT mechanized sBPF refinement",
        "passed": len(issues) == 0,
        "issues": issues,
        "crust_tool_ids": crust_tool_ids,
        "manifest_tool_ids": manifest_ids,
    }


def run_crust_negative_controls(crust_source: str, manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """Run negative controls against verify/program.py (crust_sdk.prove) and correspondence checker."""
    results = []

    mut1 = crust_source.replace("require amount <= gate.limit - gate.spent;", "// MUTATED: budget guard removed")
    try:
        prove(mut1)
        results.append({"control": "remove_budget_guard", "caught_by": None, "passed_negative_control": False})
    except NotProved as exc:
        broken = [r["rule"] for r in exc.receipt["rules"] if r["status"] != "proved"]
        results.append({
            "control": "remove_budget_guard",
            "caught_by": "verify/program.py",
            "passed_negative_control": True,
            "broken_rules": broken,
        })

    mut2 = crust_source.replace("gate.next_nonce = gate.next_nonce + 1;", "gate.next_nonce = gate.next_nonce;")
    try:
        prove(mut2)
        results.append({"control": "alter_nonce_update", "caught_by": None, "passed_negative_control": False})
    except NotProved as exc:
        broken = [r["rule"] for r in exc.receipt["rules"] if r["status"] != "proved"]
        results.append({
            "control": "alter_nonce_update",
            "caught_by": "verify/program.py",
            "passed_negative_control": True,
            "broken_rules": broken,
        })

    mut3 = crust_source.replace("gate.last_intent = intent;", "gate.owner = agent;\n    gate.last_intent = intent;")
    try:
        prove(mut3)
        results.append({"control": "alter_owner_immutability", "caught_by": None, "passed_negative_control": False})
    except NotProved as exc:
        broken = [r["rule"] for r in exc.receipt["rules"] if r["status"] != "proved"]
        results.append({
            "control": "alter_owner_immutability",
            "caught_by": "verify/program.py",
            "passed_negative_control": True,
            "broken_rules": broken,
        })

    mut4 = crust_source.replace("require tool == 1 || tool == 2;", "require tool == 1 || tool == 2 || tool == 3;")
    mut4_build = prove(mut4)
    corr4 = check_interface_correspondence(mut4, mut4_build.idl, manifest)
    results.append({
        "control": "widened_tool_allowlist_without_rule",
        "verify_program_status": mut4_build.receipt["status"],
        "documented_verify_program_limit": "A rule you did not write is not checked (LIMITS_PROGRAM)",
        "caught_by": "interface_correspondence" if not corr4["passed"] else None,
        "correspondence_issues": corr4["issues"],
        "passed_negative_control": not corr4["passed"],
    })

    for row in results:
        if not row["passed_negative_control"]:
            raise RuntimeError(f"Crust negative control failed: {row}")
    return results


def run_local_vm_bound_intent_check(build, manifest: dict[str, Any]) -> dict[str, Any]:
    """Verify manifest-bound intent digest is enforced before LocalVm gate admission."""
    vm = LocalVm(build)
    owner = vm.wallet("m1-owner")
    agent = vm.wallet("m1-agent")
    gate = vm.address("m1-gate")
    res_open = vm.send(
        vm.app.create("Constitution", gate, payer=owner),
        vm.app.instruction("open", {"gate": gate, "owner": owner}, {"agent": agent, "limit": 100}),
    )
    if not res_open.ok:
        raise RuntimeError(f"LocalVm open failed: {res_open.error}")

    proposal = {"tool": "fixture_quote", "nonce": 0, "amount": 25}
    bound_sha, _ = bind_intent_digest(manifest, proposal, expected_action_kind="read_only_fixture_quote")

    forged_rejected = False
    try:
        verify_bound_intent(manifest, proposal, "00" * 32, expected_action_kind="read_only_fixture_quote")
    except ValueError:
        forged_rejected = True
    if not forged_rejected:
        raise RuntimeError("Forged caller-supplied intent digest was not rejected")

    verify_bound_intent(manifest, proposal, bound_sha, expected_action_kind="read_only_fixture_quote")
    res_admit = vm.send(
        vm.app.instruction(
            "admit",
            {"gate": gate, "agent": agent},
            {"tool": 1, "nonce": 0, "amount": 25, "intent": address(bytes.fromhex(bound_sha))},
        )
    )
    if not res_admit.ok:
        raise RuntimeError(f"LocalVm admit failed: {res_admit.error}")
    state = vm.read("Constitution", gate)
    stored_intent = state["last_intent"]
    expected_addr = address(bytes.fromhex(bound_sha))
    if stored_intent != expected_addr:
        raise RuntimeError(f"Stored intent mismatch: {stored_intent} != {expected_addr}")

    return {
        "scope": "LocalVm synthetic-signer replay (NOT real chain signature verification)",
        "forged_caller_digest_rejected": forged_rejected,
        "bound_intent_sha256": bound_sha,
        "stored_intent_matches_bound": True,
        "compute_units": res_admit.units,
        "spent_after": state["spent"],
        "next_nonce_after": state["next_nonce"],
        "network_used": False,
        "funds_moved": False,
    }


def run_m1_verification(anton_bundle_dir: Path | None = None) -> dict[str, Any]:
    lean_cmd, lean_version = find_lean_436_cmd()
    m0_audit = audit_lean_file(lean_cmd, ROOT / "Constitution.lean", "CrustAgent")
    m1_audit = audit_lean_file(lean_cmd, ROOT / "ConstitutionM1.lean", "CrustAgentM1")
    lean_mutations = run_lean_mutation_negative_controls(lean_cmd)

    crust_path = ROOT / "constitution.crust"
    crust_source = crust_path.read_text(encoding="utf-8")
    t0 = time.perf_counter()
    build = prove(crust_path)
    crust_prove_ms = round((time.perf_counter() - t0) * 1000, 1)

    manifest = default_fixture_manifest()
    correspondence = check_interface_correspondence(crust_source, build.idl, manifest)
    if not correspondence["passed"]:
        raise RuntimeError(f"Interface correspondence failed: {correspondence['issues']}")

    crust_negatives = run_crust_negative_controls(crust_source, manifest)
    vm_check = run_local_vm_bound_intent_check(build, manifest)

    combined_theorems = {**m0_audit["theorems"], **m1_audit["theorems"]}
    lean_audit_summary = {
        "kernel_ran": True,
        "lean_version": lean_version,
        "standard_axioms_allowed": sorted(STANDARD_AXIOMS),
        "m0_model": m0_audit,
        "m1_model": m1_audit,
        "theorems": combined_theorems,
        "mutation_negative_controls": lean_mutations,
    }

    anton_summary: dict[str, Any] | None = None
    if anton_bundle_dir is not None:
        anton_manifest = export_anton_bundle(
            output_dir=anton_bundle_dir,
            spec_path=ROOT / "SPEC-M1.md",
            crust_source_path=crust_path,
            lean_files=[(ROOT / "Constitution.lean", "CrustAgent"), (ROOT / "ConstitutionM1.lean", "CrustAgentM1")],
            elf_sha256=build.sha256,
            elf_bytes=len(build.elf),
            tool_manifest=manifest,
            lean_audit=lean_audit_summary,
        )
        mismatches = verify_statement_identity(
            anton_manifest,
            [(ROOT / "Constitution.lean", "CrustAgent"), (ROOT / "ConstitutionM1.lean", "CrustAgentM1")],
        )
        if mismatches:
            raise RuntimeError(f"Statement identity check failed on exported bundle: {mismatches}")
        anton_summary = {
            "content_hash": anton_manifest["content_hash"],
            "summary": anton_manifest["summary"],
            "statement_identity_verified": True,
            "network_submission": False,
            "paid_proving": False,
            "owner_approval_required": True,
        }

    return {
        "schema": "crust.agent-kit.m1-evidence/v1",
        "evidence_layers": {
            "1_lean_source_model": lean_audit_summary,
            "2_crust_source_and_elf_proof": {
                "source_sha256": build.receipt["source_sha256"],
                "elf_sha256": build.sha256,
                "elf_bytes": len(build.elf),
                "status": build.receipt["status"],
                "rules_proved": sum(1 for r in build.receipt["rules"] if r["status"] == "proved"),
                "rules_total": len(build.receipt["rules"]),
                "prove_ms": crust_prove_ms,
                "limits": build.receipt["limits"],
                "negative_controls": crust_negatives,
            },
            "3_interface_correspondence": correspondence,
            "4_local_vm_execution": vm_check,
            "5_deployment_evidence": {
                "deployed": False,
                "real_chain_signature_verification": False,
                "real_funds_used": False,
                "production_or_mainnet_go": False,
                "owner_approval_required": True,
            },
        },
        "tool_manifest_sha256": manifest["manifest_sha256"],
        "anton_local_bundle": anton_summary,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, help="Write M1 evidence JSON to this path")
    ap.add_argument("--anton-bundle", type=Path, help="Export local Anton-compatible bundle to this new directory")
    args = ap.parse_args()
    receipt = run_m1_verification(anton_bundle_dir=args.anton_bundle)
    text = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
