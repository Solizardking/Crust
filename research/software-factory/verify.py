"""Independent verifier for Crust Solana Software Factory bundles (M0/M1).

Separates offline byte/schema verification (--bytes-only) from full independent
re-execution (physically re-running crust program --receipt, Lean 4 kernel + axioms,
and LiteSVM replay with a distinct runner identity). Never trusts self-reported JSON.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from controller import (
    FactoryJournal,
    FactoryValidationError,
    canonical_pretty,
    compute_passport_content_sha256,
    sha256_file,
    sha256_json,
    validate_job_manifest,
    validate_passport,
)
from runner import (
    _collect_sha256sums,
    build_sanitized_env,
    render_result_md,
    run_approved_tool,
    run_lean_model_check,
    run_litesvm_replay,
)


class VerificationError(ValueError):
    """Raised when bundle verification or independent re-execution fails."""


def _verify_sha256sums(bundle_dir: Path) -> list[str]:
    sums_path = bundle_dir / "SHA256SUMS"
    if not sums_path.is_file():
        raise VerificationError("missing SHA256SUMS in bundle")
    checked: list[str] = []
    for raw_line in sums_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            raise VerificationError(f"malformed SHA256SUMS line: {raw_line!r}")
        expected_sha, rel = parts
        target = (bundle_dir / rel).resolve()
        if not str(target).startswith(str(bundle_dir.resolve())) or not target.is_file():
            raise VerificationError(f"SHA256SUMS target missing or outside bundle: {rel!r}")
        actual = sha256_file(target)
        if actual != expected_sha:
            raise VerificationError(f"SHA256SUMS mismatch for {rel}: expected {expected_sha}, got {actual}")
        checked.append(rel)
    if not checked:
        raise VerificationError("SHA256SUMS is empty")
    return checked


def verify_bundle(
    receipt_path: Path,
    *,
    repo_root: Path,
    expected_sha256: str | None = None,
    bytes_only: bool = False,
    verifier_runner_id: str = "verifier-independent-1",
    promote: bool = False,
) -> dict[str, Any]:
    """Verify a factory bundle. In default mode, physically re-runs all checkers."""
    receipt_path = Path(receipt_path).resolve()
    bundle_dir = receipt_path.parent
    if not receipt_path.is_file():
        raise VerificationError(f"receipt not found: {receipt_path}")

    passport = json.loads(receipt_path.read_text(encoding="utf-8"))
    try:
        validate_passport(passport)
    except FactoryValidationError as exc:
        raise VerificationError(f"passport validation failed: {exc}") from exc

    if expected_sha256 is not None and passport["content_sha256"] != expected_sha256:
        raise VerificationError(
            f"expected content_sha256 {expected_sha256}, got {passport['content_sha256']}"
        )

    # Verify manifest binding
    manifest_path = bundle_dir / "factory.json"
    if not manifest_path.is_file():
        raise VerificationError("missing factory.json in bundle")
    manifest = validate_job_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    if sha256_json(manifest) != passport["job_sha256"]:
        raise VerificationError("factory.json digest does not match passport job_sha256")
    if sha256_json(manifest["policy"]) != passport["policy_sha256"]:
        raise VerificationError("factory.json policy digest does not match passport policy_sha256")

    # Verify SHA256SUMS and every listed artifact
    checked_files = _verify_sha256sums(bundle_dir)
    for aname, aval in passport["artifacts"].items():
        if not isinstance(aval, dict) or "path" not in aval or "sha256" not in aval:
            continue
        ap = (bundle_dir / aval["path"]).resolve()
        if not ap.is_file():
            raise VerificationError(f"artifact {aname!r} missing at {aval['path']!r}")
        if aname == "proof_receipt":
            doc = json.loads(ap.read_text(encoding="utf-8"))
            doc.pop("seconds", None)
            actual_sha = sha256_json(doc)
        else:
            actual_sha = sha256_file(ap)
        if actual_sha != aval["sha256"]:
            raise VerificationError(
                f"artifact {aname!r} hash mismatch: passport has {aval['sha256']}, disk has {actual_sha}"
            )

    # Verify SQLite journal event hash chain if present
    journal_path = bundle_dir / "journal.sqlite3"
    chain_verified = False
    if journal_path.is_file():
        journal = FactoryJournal(journal_path)
        ok_chain, chain_info = journal.verify_event_chain(passport["job_id"])
        if not ok_chain:
            raise VerificationError(f"event chain tampered: {chain_info}")
        if chain_info != passport["event_chain_head_sha256"]:
            raise VerificationError(
                f"event chain head mismatch: passport={passport['event_chain_head_sha256']}, journal={chain_info}"
            )
        chain_verified = True

    if bytes_only:
        if promote:
            raise VerificationError("cannot promote bundle in --bytes-only mode; full re-check required")
        return {
            "ok": True,
            "mode": "offline_byte_check_only",
            "note": "Offline byte/schema verification only; NOT proof replay or independent certification.",
            "job_id": passport["job_id"],
            "content_sha256": passport["content_sha256"],
            "checked_files": len(checked_files),
            "event_chain_verified": chain_verified,
        }

    # Full independent re-verification: refuse self-declared independence
    orig_runner = passport["environment_evidence"].get("runner_id")
    if not verifier_runner_id or verifier_runner_id == orig_runner:
        raise VerificationError(
            f"self-declared independence refused: verifier_runner_id {verifier_runner_id!r} == original {orig_runner!r}"
        )

    net_iso = passport.get("environment_evidence", {}).get("network_isolation")
    if not isinstance(net_iso, dict) or net_iso.get("enforced") is not True:
        raise VerificationError(
            f"cannot independently certify unisolated bundle (network_isolation={net_iso!r})"
        )
    if passport["state"] in ("refused", "failed", "unresolved", "unsupported", "cancelled", "blocked", "superseded"):
        raise VerificationError(
            f"cannot independently certify bundle in non-passing state {passport['state']!r}: {passport['refusal_grounds']}"
        )

    env = build_sanitized_env(repo_root)
    max_cpu = int(manifest["policy"]["max_cpu_seconds"])
    max_log = int(manifest["policy"]["max_log_bytes"])

    # 1. Re-run `crust program <source> --receipt <proof.json>`
    src_art = bundle_dir / passport["artifacts"]["source_crust"]["path"]
    proof_art = bundle_dir / passport["artifacts"]["proof_receipt"]["path"]
    recheck_cmd = [
        sys.executable,
        str(repo_root / "crust"),
        "program",
        str(src_art),
        "--receipt",
        str(proof_art),
    ]
    recheck_res = run_approved_tool(
        recheck_cmd, cwd=repo_root, env=env, timeout_seconds=max_cpu, max_log_bytes=max_log
    )
    if recheck_res.returncode != 0 or "MATCHES:" not in recheck_res.stdout:
        raise VerificationError(
            f"independent crust program --receipt failed (rc={recheck_res.returncode}): {recheck_res.stdout} {recheck_res.stderr}"
        )

    # 2. Re-run Lean 4 kernel + axiom audit if model_checked gate is present
    model_rechecked = False
    if "model_checked" in passport["gates"]:
        lm = manifest.get("lean_model")
        if not lm or "lean_model_source" not in passport["artifacts"]:
            raise VerificationError("model_checked gate present without lean_model_source artifact")
        lean_art = bundle_dir / passport["artifacts"]["lean_model_source"]["path"]
        lm_res = run_lean_model_check(
            lean_art,
            lm["theorems"],
            lm["allowed_axioms"],
            env=env,
            timeout_seconds=max_cpu,
            max_log_bytes=max_log,
        )
        if lm_res["verdict"] != "passed":
            raise VerificationError(f"independent Lean model check failed: {lm_res.get('reason')}")
        if lm_res["theorems"] != passport["model_proof"].get("theorems"):
            raise VerificationError("independent Lean theorem/axiom output diverged from passport")
        model_rechecked = True

    # 3. Re-run LiteSVM replay on the exact ELF bytes in the bundle
    replay_rechecked = False
    if "reference_replayed" in passport["gates"]:
        so_art = bundle_dir / passport["artifacts"]["program_so"]["path"]
        idl_art = bundle_dir / passport["artifacts"]["idl_json"]["path"]
        fx_art = bundle_dir / passport["artifacts"]["replay_fixtures"]["path"]
        rp_res = run_litesvm_replay(
            repo_root=repo_root,
            elf_path=so_art,
            idl_path=idl_art,
            fixtures_path=fx_art,
            program_name=passport["executable_proof"]["program"],
        )
        if rp_res["verdict"] != "passed":
            raise VerificationError(f"independent LiteSVM replay failed: {rp_res.get('reason')}")
        if rp_res["replay_digest"] != passport["runtime_replay"].get("replay_digest"):
            raise VerificationError(
                f"independent LiteSVM replay_digest mismatch: expected {passport['runtime_replay'].get('replay_digest')}, got {rp_res['replay_digest']}"
            )
        replay_rechecked = True

    promoted_passport: dict[str, Any] | None = None
    if promote:
        updated = json.loads(json.dumps(passport))
        updated["independent_review"] = {
            "status": "independently_matched",
            "verdict": "passed",
            "verification_mode": "full_recheck",
            "runner_id": verifier_runner_id,
            "executable_rechecked": True,
            "model_rechecked": model_rechecked,
            "replay_rechecked": replay_rechecked,
        }
        updated["gates"]["independent_review"] = {
            "verdict": "passed",
            "evidence_status": "independently_matched",
        }
        if journal_path.is_file():
            journal = FactoryJournal(journal_path)
            cur_state = journal.get_job(passport["job_id"])["state"]
            if cur_state == "REFERENCE_REPLAYED":
                journal.append_transition(
                    passport["job_id"],
                    "INDEPENDENT_REVIEWED",
                    runner_id=verifier_runner_id,
                    scope="independent_review",
                    artifact_hashes={"program_so": passport["artifacts"]["program_so"]["sha256"]},
                )
                chain_head = journal.append_transition(
                    passport["job_id"],
                    "RELEASE_CANDIDATE",
                    runner_id=verifier_runner_id,
                    scope="release_candidate",
                    artifact_hashes={"program_so": passport["artifacts"]["program_so"]["sha256"]},
                )
                updated["event_chain_head_sha256"] = chain_head
        updated["state"] = "RELEASE_CANDIDATE"
        updated["release_candidate"] = all(g["verdict"] == "passed" for g in updated["gates"].values())
        updated["content_sha256"] = compute_passport_content_sha256(updated)
        validate_passport(updated)

        receipt_path.write_text(canonical_pretty(updated), encoding="utf-8")
        (bundle_dir / "RESULT.md").write_text(render_result_md(updated), encoding="utf-8")
        sum_paths = ["factory.json", "receipt.json", "RESULT.md"] + [
            v["path"] for v in updated["artifacts"].values() if isinstance(v, dict) and "path" in v
        ]
        (bundle_dir / "SHA256SUMS").write_text(_collect_sha256sums(bundle_dir, sum_paths), encoding="utf-8")
        promoted_passport = updated

    return {
        "ok": True,
        "mode": "full_recheck",
        "status": "independently_matched",
        "verifier_runner_id": verifier_runner_id,
        "job_id": passport["job_id"],
        "content_sha256": promoted_passport["content_sha256"] if promoted_passport else passport["content_sha256"],
        "executable_rechecked": True,
        "model_rechecked": model_rechecked,
        "replay_rechecked": replay_rechecked,
        "event_chain_verified": chain_verified,
        "promoted": bool(promoted_passport),
    }
