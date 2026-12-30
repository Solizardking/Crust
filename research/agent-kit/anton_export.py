"""Anton-compatible local proof bundle exporter (offline, read-only, no network submission).

Follows the public Anton bundle contract (Solizardking/Anton, Apache-2.0):
- Content hash over sorted relative file paths + NUL + per-file SHA-256 bytes.
- Per-theorem status in {proved, unresolved, not_run, refuted}.
- Statement-identity verification before accepting any independently checked proof.
- No network submission, no API key handling, no paid proving.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Any

STANDARD_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})
VALID_STATUSES = frozenset({"proved", "unresolved", "not_run", "refuted"})

_THEOREM_RE = re.compile(
    r"(?m)^theorem\s+([A-Za-z0-9_']+)\b(.*?):=\s*by\b",
    re.DOTALL,
)


def extract_theorem_statements(lean_source: str, namespace: str | None = None) -> dict[str, dict[str, str]]:
    """Extract normalized theorem statement signatures and their SHA-256 digests."""
    out: dict[str, dict[str, str]] = {}
    for m in _THEOREM_RE.finditer(lean_source):
        short_name = m.group(1)
        full_name = f"{namespace}.{short_name}" if namespace else short_name
        raw_sig = f"theorem {short_name}{m.group(2)}".strip()
        normalized = " ".join(raw_sig.split())
        out[full_name] = {
            "name": full_name,
            "statement": normalized,
            "statement_sha256": hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
        }
    return out


def anton_content_hash(files_dir: Path) -> str:
    """Compute Anton-compatible BundleStore.content_hash over sorted files."""
    h = hashlib.sha256()
    entries = []
    for p in sorted(files_dir.rglob("*")):
        if p.is_dir() or p.is_symlink():
            continue
        rel = p.relative_to(files_dir).as_posix()
        entries.append((rel, p))
    entries.sort(key=lambda item: item[0])
    for rel, p in entries:
        h.update(rel.encode("utf-8") + b"\0")
        h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def judge_theorem_status(
    theorem_name: str,
    axioms: list[str] | None,
    statement_changed: bool,
    kernel_ran: bool,
    refuted: bool = False,
) -> tuple[str, str | None]:
    """Classify a theorem verdict using Anton's fail-closed rules."""
    if refuted:
        return "refuted", "Kernel or negative control refuted the claim."
    if not kernel_ran:
        return "not_run", "Lean kernel was not run on this theorem."
    if statement_changed:
        return "unresolved", "Statement does not match the approved specification."
    if axioms is None:
        return "unresolved", "Lean kernel did not report axioms for this theorem."
    ax_set = set(axioms)
    if "sorryAx" in ax_set:
        return "unresolved", "Proof depends on sorryAx."
    extra = sorted(ax_set - STANDARD_AXIOMS)
    if extra:
        return "unresolved", f"Proof depends on non-standard axioms: {', '.join(extra)}."
    return "proved", None


def export_anton_bundle(
    output_dir: Path,
    spec_path: Path,
    crust_source_path: Path,
    lean_files: list[tuple[Path, str]],
    elf_sha256: str,
    elf_bytes: int,
    tool_manifest: dict[str, Any],
    lean_audit: dict[str, Any],
) -> dict[str, Any]:
    """Export a local, reviewable Anton-compatible bundle directory.

    Refuses to overwrite an existing directory and never contacts a network.
    """
    output_dir = Path(output_dir)
    if output_dir.exists():
        raise ValueError(f"bundle output directory already exists: {output_dir}")
    files_dir = output_dir / "files"
    files_dir.mkdir(parents=True, exist_ok=False)

    shutil.copy2(spec_path, files_dir / "SPEC.md")
    shutil.copy2(crust_source_path, files_dir / crust_source_path.name)

    statements: dict[str, dict[str, Any]] = {}
    lean_digests: dict[str, str] = {}
    for lean_path, namespace in lean_files:
        shutil.copy2(lean_path, files_dir / lean_path.name)
        text = lean_path.read_text(encoding="utf-8")
        lean_digests[lean_path.name] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        extracted = extract_theorem_statements(text, namespace=namespace)
        for full_name, info in extracted.items():
            statements[full_name] = {**info, "file": lean_path.name}

    theorem_records = []
    kernel_ran = bool(lean_audit.get("kernel_ran", False))
    audited_theorems = lean_audit.get("theorems", {})
    for full_name in sorted(statements):
        info = statements[full_name]
        audit_row = audited_theorems.get(full_name)
        axioms = audit_row.get("axioms") if isinstance(audit_row, dict) else None
        status, reason = judge_theorem_status(
            full_name,
            axioms=axioms,
            statement_changed=False,
            kernel_ran=kernel_ran,
        )
        theorem_records.append({
            "name": full_name,
            "file": info["file"],
            "statement": info["statement"],
            "statement_sha256": info["statement_sha256"],
            "axioms": axioms,
            "status": status,
            "reason": reason,
        })

    bundle_manifest = {
        "schema": "crust.agent-kit.anton-bundle/v1",
        "anton_compatible_contract": "Solizardking/Anton (Apache-2.0, local offline export only)",
        "content_hash": anton_content_hash(files_dir),
        "spec_sha256": hashlib.sha256(spec_path.read_bytes()).hexdigest(),
        "source_sha256": hashlib.sha256(crust_source_path.read_bytes()).hexdigest(),
        "elf_sha256": elf_sha256,
        "elf_bytes": elf_bytes,
        "lean_model_sha256": lean_digests,
        "tool_manifest_sha256": tool_manifest["manifest_sha256"],
        "kernel_version": lean_audit.get("lean_version", "NOT RUN"),
        "kernel_ran": kernel_ran,
        "theorems": theorem_records,
        "summary": {
            "total": len(theorem_records),
            "proved": sum(1 for t in theorem_records if t["status"] == "proved"),
            "unresolved": sum(1 for t in theorem_records if t["status"] == "unresolved"),
            "not_run": sum(1 for t in theorem_records if t["status"] == "not_run"),
            "refuted": sum(1 for t in theorem_records if t["status"] == "refuted"),
        },
        "network_submission": False,
        "paid_proving": False,
        "api_keys_used": False,
        "owner_approval_required": True,
        "deployed": False,
    }
    (output_dir / "bundle-manifest.json").write_text(
        json.dumps(bundle_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return bundle_manifest


def verify_statement_identity(
    approved_manifest: dict[str, Any],
    candidate_lean_files: list[tuple[Path, str]],
) -> list[str]:
    """Verify every approved theorem statement is byte-for-byte identical in candidate Lean files.

    Returns a list of mismatches (empty list means exact statement identity holds).
    """
    candidate_statements: dict[str, dict[str, str]] = {}
    for path, namespace in candidate_lean_files:
        extracted = extract_theorem_statements(path.read_text(encoding="utf-8"), namespace=namespace)
        candidate_statements.update(extracted)

    mismatches: list[str] = []
    for row in approved_manifest.get("theorems", []):
        name = row["name"]
        expected_sha = row["statement_sha256"]
        cand = candidate_statements.get(name)
        if cand is None:
            mismatches.append(f"missing approved theorem: {name}")
        elif cand["statement_sha256"] != expected_sha:
            mismatches.append(
                f"statement changed for {name}: expected {expected_sha}, got {cand['statement_sha256']}"
            )
    return mismatches
