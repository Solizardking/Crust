"""Isolated local worker for Crust Solana Software Factory (M0/M1).

Executes real local Crust toolchain commands (crust program, crust client-gen,
Lean 4 kernel + axiom audit, and crust_sdk.LocalVm LiteSVM replay) inside a
read-only input staging sandbox with sanitized environment, bounded & redacted logs,
timeout enforcement, and transactional CAS journal tracking.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from controller import (
    FactoryJournal,
    FactoryValidationError,
    Lease,
    canonical_pretty,
    compute_passport_content_sha256,
    sha256_file,
    sha256_json,
    validate_job_manifest,
    validate_passport,
)

APPROVED_TOOL_BASENAMES = frozenset({"python", "python3", "lean"})

_SECRET_ENV_SUBSTRINGS = (
    "TOKEN",
    "SECRET",
    "KEY",
    "PASS",
    "AUTH",
    "CREDENTIAL",
    "COOKIE",
    "AWS_",
    "SSH_",
    "GITHUB_",
    "GH_",
    "OPENAI_",
    "OPENROUTER_",
    "FIRECRAWL_",
    "HF_",
    "CLOUDFLARE_",
    "VULTR_",
    "RENDER_",
    "SOLANA_",
    "OWS_",
    "NPM_",
    "PYPI_",
)

_REDACT_PATTERNS = (
    re.compile(r"(gh[pousr]_[A-Za-z0-9_]{16,})"),
    re.compile(r"(github_pat_[A-Za-z0-9_]{20,})"),
    re.compile(r"(sk-[A-Za-z0-9_-]{16,})"),
    re.compile(r"(fc-[A-Za-z0-9_-]{16,})"),
    re.compile(r"(AKIA[0-9A-Z]{16})"),
    re.compile(r"(Bearer\s+[A-Za-z0-9._-]{16,})", re.IGNORECASE),
)

_AXIOM_LINE_RE = re.compile(r"^'([^']+)' depends on axioms: \[(.*)\]$")


@dataclass(frozen=True)
class ToolResult:
    command: list[str]
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool
    truncated: bool
    elapsed_seconds: float


def redact_secrets(text: str) -> str:
    """Redact common credential/token patterns from logs before persisting."""
    out = text
    for pat in _REDACT_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out


def build_sanitized_env(repo_root: Path) -> dict[str, str]:
    """Construct a minimal, network-disabled, secret-free environment for worker subprocesses."""
    safe_path = os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin")
    elan_bin = "/home/box/.elan/bin"
    if elan_bin not in safe_path.split(":") and Path(elan_bin).is_dir():
        safe_path = f"{elan_bin}:{safe_path}"

    env: dict[str, str] = {
        "PATH": safe_path,
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONHASHSEED": "0",
        "PYTHONPATH": f"{repo_root / 'sdk' / 'python'}:{repo_root}",
        "CRUST_NETWORK": "off",
        "NO_PROXY": "*",
        "HTTP_PROXY": "http://127.0.0.1:0",
        "HTTPS_PROXY": "http://127.0.0.1:0",
    }
    if "HOME" in os.environ:
        env["HOME"] = os.environ["HOME"]
    if "TMPDIR" in os.environ:
        env["TMPDIR"] = os.environ["TMPDIR"]

    for k in list(env.keys()):
        ku = k.upper()
        if any(s in ku for s in _SECRET_ENV_SUBSTRINGS):
            env.pop(k, None)
    return env


def run_approved_tool(
    argv: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout_seconds: int,
    max_log_bytes: int,
) -> ToolResult:
    """Run an approved local tool executable without a shell, enforcing timeout and bounded logs."""
    if not argv or not isinstance(argv, list) or not all(isinstance(a, str) for a in argv):
        raise FactoryValidationError("argv must be a non-empty list of strings")

    exe = Path(argv[0])
    base = exe.name
    if base not in APPROVED_TOOL_BASENAMES and not re.fullmatch(r"python3(?:\.\d+)?", base):
        raise FactoryValidationError(f"unapproved executable {base!r}; only {sorted(APPROVED_TOOL_BASENAMES)} allowed")

    start = time.monotonic()
    timed_out = False
    try:
        proc = subprocess.run(
            argv,
            cwd=str(cwd),
            env=env,
            shell=False,
            capture_output=True,
            timeout=timeout_seconds,
            check=False,
        )
        rc = proc.returncode
        raw_out = proc.stdout
        raw_err = proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = -9
        raw_out = exc.stdout if isinstance(exc.stdout, bytes) else (exc.stdout or "").encode("utf-8")
        raw_err = exc.stderr if isinstance(exc.stderr, bytes) else (exc.stderr or "").encode("utf-8")

    elapsed = round(time.monotonic() - start, 4)
    truncated = False
    if len(raw_out) > max_log_bytes:
        raw_out = raw_out[:max_log_bytes] + b"\n[TRUNCATED]\n"
        truncated = True
    if len(raw_err) > max_log_bytes:
        raw_err = raw_err[:max_log_bytes] + b"\n[TRUNCATED]\n"
        truncated = True

    out_text = redact_secrets(raw_out.decode("utf-8", errors="replace"))
    err_text = redact_secrets(raw_err.decode("utf-8", errors="replace"))
    return ToolResult(
        command=argv,
        returncode=rc,
        stdout=out_text,
        stderr=err_text,
        timed_out=timed_out,
        truncated=truncated,
        elapsed_seconds=elapsed,
    )


def _find_lean_binary() -> str | None:
    found = shutil.which("lean")
    if found:
        return found
    candidate = Path("/home/box/.elan/bin/lean")
    if candidate.is_file():
        return str(candidate)
    return None


def _make_tree_readonly(root: Path) -> None:
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            os.chmod(Path(dirpath) / fn, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    for dirpath, _dirnames, _filenames in os.walk(root, topdown=False):
        os.chmod(Path(dirpath), stat.S_IRUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP)


def _make_tree_writable(root: Path) -> None:
    if not root.exists():
        return
    for dirpath, _dirnames, filenames in os.walk(root):
        os.chmod(Path(dirpath), stat.S_IRWXU)
        for fn in filenames:
            os.chmod(Path(dirpath) / fn, stat.S_IRUSR | stat.S_IWUSR)


def run_lean_model_check(
    lean_source: Path,
    theorems: list[str],
    allowed_axioms: list[str],
    *,
    env: dict[str, str],
    timeout_seconds: int,
    max_log_bytes: int,
) -> dict[str, Any]:
    """Run Lean 4 kernel + #print axioms audit on a hand-written Lean model.

    Always sets implies_program_equivalence=False to prevent silent elevation.
    """
    lean_bin = _find_lean_binary()
    if lean_bin is None:
        return {
            "status": "unsupported",
            "verdict": "unsupported",
            "implies_program_equivalence": False,
            "scope": "hand-written Lean model only; says nothing about compiled sBPF bytes",
            "lean_version": None,
            "theorems": {},
            "reason": "lean binary not found on host",
        }

    ver_res = run_approved_tool(
        [lean_bin, "--version"],
        cwd=lean_source.parent,
        env=env,
        timeout_seconds=min(30, timeout_seconds),
        max_log_bytes=max_log_bytes,
    )
    lean_ver_line = ver_res.stdout.strip().splitlines()[0] if ver_res.stdout.strip() else "unknown"

    src_text = lean_source.read_text(encoding="utf-8")
    audit_lines = [src_text, ""] + [f"#print axioms {thm}" for thm in theorems]
    with tempfile.TemporaryDirectory(prefix="crust-factory-lean-") as tmpdir:
        audit_file = Path(tmpdir) / lean_source.name
        audit_file.write_text("\n".join(audit_lines) + "\n", encoding="utf-8")
        res = run_approved_tool(
            [lean_bin, str(audit_file)],
            cwd=Path(tmpdir),
            env=env,
            timeout_seconds=timeout_seconds,
            max_log_bytes=max_log_bytes,
        )

    if res.timed_out:
        return {
            "status": "blocked",
            "verdict": "failed",
            "implies_program_equivalence": False,
            "scope": "hand-written Lean model only; says nothing about compiled sBPF bytes",
            "lean_version": lean_ver_line,
            "theorems": {},
            "reason": f"lean timed out after {timeout_seconds}s",
            "stdout": res.stdout,
            "stderr": res.stderr,
        }

    if res.returncode != 0:
        return {
            "status": "blocked",
            "verdict": "failed",
            "implies_program_equivalence": False,
            "scope": "hand-written Lean model only; says nothing about compiled sBPF bytes",
            "lean_version": lean_ver_line,
            "theorems": {},
            "reason": f"lean exited with code {res.returncode}",
            "stdout": res.stdout,
            "stderr": res.stderr,
        }

    parsed: dict[str, list[str]] = {}
    for line in res.stdout.splitlines():
        m = _AXIOM_LINE_RE.match(line.strip())
        if m:
            thm_name = m.group(1)
            raw_ax = m.group(2).strip()
            axioms = [a.strip() for a in raw_ax.split(",") if a.strip()] if raw_ax else []
            parsed[thm_name] = axioms
        elif "does not depend on any axioms" in line:
            m2 = re.match(r"^'([^']+)' does not depend on any axioms", line.strip())
            if m2:
                parsed[m2.group(1)] = []

    allowed_set = set(allowed_axioms)
    thm_results: dict[str, Any] = {}
    failures: list[str] = []
    for thm in theorems:
        if thm not in parsed:
            thm_results[thm] = {"verdict": "failed", "axioms": None, "reason": "theorem not found in #print axioms"}
            failures.append(f"missing theorem {thm}")
            continue
        used = parsed[thm]
        disallowed = [a for a in used if a not in allowed_set]
        if disallowed or "sorryAx" in used:
            thm_results[thm] = {
                "verdict": "refused",
                "axioms": used,
                "reason": f"disallowed axioms: {disallowed}",
            }
            failures.append(f"{thm} uses disallowed axioms {disallowed}")
        else:
            thm_results[thm] = {"verdict": "proved", "axioms": used, "reason": None}

    if failures:
        return {
            "status": "blocked",
            "verdict": "refused",
            "implies_program_equivalence": False,
            "scope": "hand-written Lean model only; says nothing about compiled sBPF bytes",
            "lean_version": lean_ver_line,
            "theorems": thm_results,
            "reason": "; ".join(failures),
            "stdout": res.stdout,
            "stderr": res.stderr,
        }

    return {
        "status": "kernel_checked",
        "verdict": "passed",
        "implies_program_equivalence": False,
        "scope": "hand-written Lean model only; says nothing about compiled sBPF bytes",
        "lean_version": lean_ver_line,
        "theorems": thm_results,
        "proved_count": len(theorems),
        "total_count": len(theorems),
        "reason": None,
        "stdout": res.stdout,
        "stderr": res.stderr,
    }


def run_litesvm_replay(
    *,
    repo_root: Path,
    elf_path: Path,
    idl_path: Path,
    fixtures_path: Path,
    program_name: str,
) -> dict[str, Any]:
    """Replay deterministic accepted and refused fixtures against the exact compiled sBPF ELF
    using crust_sdk.LocalVm (LiteSVM, offline, no keys, sigverify=False).
    """
    sdk_dir = str(repo_root / "sdk" / "python")
    if sdk_dir not in sys.path:
        sys.path.insert(0, sdk_dir)
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    try:
        from crust_sdk.programs import Build
        from crust_sdk.vm import LocalVm
    except Exception as exc:
        return {
            "status": "unsupported",
            "verdict": "unsupported",
            "reason": f"crust_sdk.LocalVm unavailable: {exc}",
            "steps": [],
            "passed_count": 0,
            "total_count": 0,
        }

    idl = json.loads(idl_path.read_text(encoding="utf-8"))
    elf_bytes = elf_path.read_bytes()
    fixtures = json.loads(fixtures_path.read_text(encoding="utf-8"))

    build = Build(name=program_name, source="", elf=elf_bytes, idl=idl, receipt=None)
    vm = LocalVm(build)
    app = vm.app
    owner = vm.wallet("owner")
    agent = vm.wallet("agent")
    budget = vm.address("budget")

    step_results: list[dict[str, Any]] = []
    failures: list[str] = []

    for step in fixtures["steps"]:
        sid = step["id"]
        ix_name = step["instruction"]
        signer_role = step["signer"]
        signer_addr = owner if signer_role == "owner" else agent
        args = dict(step["args"])

        if ix_name == "open":
            res = vm.send(
                app.create("Budget", budget, payer=owner),
                app.instruction("open", {"budget": budget, "owner": signer_addr}, {"agent": agent, "limit": args["limit"]}),
            )
        elif ix_name == "spend":
            res = vm.send(
                app.instruction("spend", {"budget": budget, "agent": signer_addr}, {"amount": args["amount"]}),
            )
        elif ix_name == "set_limit":
            res = vm.send(
                app.instruction("set_limit", {"budget": budget, "owner": signer_addr}, {"limit": args["limit"]}),
            )
        else:
            failures.append(f"unknown fixture instruction {ix_name!r}")
            continue

        decoded = vm.read("Budget", budget)
        state_after = {"limit": int(decoded["limit"]), "spent": int(decoded["spent"])}
        step_ok = True
        step_reason = None

        if res.ok != step["expect_ok"]:
            step_ok = False
            step_reason = f"expected ok={step['expect_ok']}, got ok={res.ok} (error={res.error!r})"
        elif not step["expect_ok"] and "expect_error_contains" in step:
            needle = step["expect_error_contains"]
            if not res.error or needle not in res.error:
                step_ok = False
                step_reason = f"expected error containing {needle!r}, got {res.error!r}"
        if step_ok and state_after != step["expect_state"]:
            step_ok = False
            step_reason = f"expected state {step['expect_state']}, got {state_after}"

        if not step_ok:
            failures.append(f"{sid}: {step_reason}")

        step_results.append({
            "id": sid,
            "instruction": ix_name,
            "signer_role": signer_role,
            "expect_ok": step["expect_ok"],
            "actual_ok": res.ok,
            "error_code": res.code,
            "error": res.error,
            "compute_units": int(res.units),
            "state_after": state_after,
            "matched": step_ok,
            "reason": step_reason,
        })

    normalized_steps = [
        {
            "id": s["id"],
            "instruction": s["instruction"],
            "actual_ok": s["actual_ok"],
            "error_code": s["error_code"],
            "compute_units": s["compute_units"],
            "state_after": s["state_after"],
            "matched": s["matched"],
        }
        for s in step_results
    ]
    replay_digest = sha256_json({
        "elf_sha256": hashlib.sha256(elf_bytes).hexdigest(),
        "fixtures_sha256": sha256_file(fixtures_path),
        "steps": normalized_steps,
    })

    passed_count = sum(1 for s in step_results if s["matched"])
    total_count = len(step_results)
    if failures:
        return {
            "status": "locally_replayed",
            "verdict": "failed",
            "engine": "solders.litesvm.LiteSVM (offline, sigverify=False)",
            "elf_sha256": hashlib.sha256(elf_bytes).hexdigest(),
            "replay_digest": replay_digest,
            "passed_count": passed_count,
            "total_count": total_count,
            "steps": step_results,
            "reason": "; ".join(failures),
        }

    return {
        "status": "locally_replayed",
        "verdict": "passed",
        "engine": "solders.litesvm.LiteSVM (offline, sigverify=False)",
        "elf_sha256": hashlib.sha256(elf_bytes).hexdigest(),
        "replay_digest": replay_digest,
        "passed_count": passed_count,
        "total_count": total_count,
        "steps": step_results,
        "reason": None,
    }


def _collect_sha256sums(out_dir: Path, artifact_relpaths: list[str]) -> str:
    out_lines: list[str] = []
    for rel in sorted(set(artifact_relpaths)):
        p = out_dir / rel
        if p.is_file():
            out_lines.append(f"{sha256_file(p)}  {rel}")
    return "\n".join(out_lines) + ("\n" if out_lines else "")


def render_result_md(passport: dict[str, Any]) -> str:
    bt = chr(96)
    fence = bt * 3
    out: list[str] = [
        f"# RESULT.md — Crust Factory Run: {bt}{passport['job_id']}{bt}",
        "",
        f"- **Schema:** {bt}{passport['schema']}{bt} (vocabulary: {bt}{passport['evidence_vocabulary_schema']}{bt})",
        f"- **State:** {bt}{passport['state']}{bt}",
        f"- **Release candidate:** {bt}{passport['release_candidate']}{bt}",
        f"- **Job SHA-256:** {bt}{passport['job_sha256']}{bt}",
        f"- **Passport content SHA-256:** {bt}{passport['content_sha256']}{bt}",
        f"- **Event chain head SHA-256:** {bt}{passport['event_chain_head_sha256']}{bt}",
        "",
        "## Gate Summary",
        "",
        "| Gate | Verdict | Evidence Status |",
        "|---|---|---|",
    ]
    for gname, gval in sorted(passport["gates"].items()):
        out.append(f"| {bt}{gname}{bt} | {bt}{gval['verdict']}{bt} | {bt}{gval['evidence_status']}{bt} |")

    out.extend(["", "## Artifacts", "", "| Artifact | Path | Bytes | SHA-256 |", "|---|---|---:|---|"])
    for aname, aval in sorted(passport["artifacts"].items()):
        if isinstance(aval, dict) and "sha256" in aval:
            out.append(
                f"| {bt}{aname}{bt} | {bt}{aval.get('path', '')}{bt} | {aval.get('bytes', '')} | {bt}{aval['sha256']}{bt} |"
            )

    ep = passport["executable_proof"]
    out.extend([
        "",
        "## Executable Proof (Z3 Compiled-Byte Scope)",
        "",
        f"- Status: {bt}{ep['status']}{bt} | Verdict: {bt}{ep.get('verdict')}{bt}",
        f"- Proved obligations: {ep.get('proved_count', 0)}/{ep.get('total_count', 0)}",
        f"- Scope: {ep.get('scope', '')}",
    ])

    mp = passport["model_proof"]
    out.extend([
        "",
        "## Hand-Written Lean Model Proof (Separate from Executable Bytes)",
        "",
        f"- Status: {bt}{mp['status']}{bt} | Verdict: {bt}{mp.get('verdict')}{bt}",
        f"- Implies program equivalence: {bt}{mp.get('implies_program_equivalence')}{bt}",
        f"- Proved theorems: {mp.get('proved_count', 0)}/{mp.get('total_count', 0)}",
    ])

    rr = passport["runtime_replay"]
    out.extend([
        "",
        "## Reference Runtime Replay (LiteSVM Offline)",
        "",
        f"- Status: {bt}{rr['status']}{bt} | Verdict: {bt}{rr.get('verdict')}{bt}",
        f"- Matched fixtures: {rr.get('passed_count', 0)}/{rr.get('total_count', 0)}",
        f"- Replay digest: {bt}{rr.get('replay_digest', 'none')}{bt}",
    ])
    if rr.get("steps"):
        out.extend([
            "",
            "| Step | Instruction | Signer | Expected OK | Actual OK | CU | State After |",
            "|---|---|---|---:|---:|---:|---|",
        ])
        for st in rr["steps"]:
            out.append(
                f"| {bt}{st['id']}{bt} | {bt}{st['instruction']}{bt} | {bt}{st['signer_role']}{bt} | "
                f"{st['expect_ok']} | {st['actual_ok']} | {st['compute_units']} | "
                f"{bt}limit={st['state_after']['limit']}, spent={st['state_after']['spent']}{bt} |"
            )

    if passport["refusal_grounds"]:
        out.extend(["", "## Refusal / Failure Grounds", ""])
        for r in passport["refusal_grounds"]:
            out.append(f"- {r}")

    out.extend(["", "## Explicit Limits", ""])
    for lim in passport["limits"]:
        out.append(f"- {lim}")

    out.extend(["", "## Reproducible Verification Commands", "", f"{fence}sh"])
    for cmd in passport["verification_commands"]:
        out.append(cmd)
    out.extend([fence, ""])
    return "\n".join(out)


def run_factory_job(
    manifest_path: Path,
    *,
    repo_root: Path,
    out_dir: Path,
    runner_id: str = "worker-primary-1",
    journal_path: Path | None = None,
    lease_ttl_seconds: float = 120.0,
) -> dict[str, Any]:
    """Execute one offline M0/M1 factory job end-to-end inside an isolated staging sandbox."""
    manifest_raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = validate_job_manifest(manifest_raw)

    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    artifacts_dir = out_dir / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = out_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "factory.json").write_text(canonical_pretty(manifest), encoding="utf-8")

    jpath = journal_path if journal_path is not None else (out_dir / "journal.sqlite3")
    journal = FactoryJournal(jpath)
    job_id = manifest["job_id"]
    job_sha, existed = journal.register_job(manifest, runner_id=runner_id)
    policy_sha = sha256_json(manifest["policy"])
    lease: Lease = journal.acquire_lease(job_id, worker_id=runner_id, ttl_seconds=lease_ttl_seconds)

    start_wall = time.monotonic()
    env = build_sanitized_env(repo_root)
    max_cpu = int(manifest["policy"]["max_cpu_seconds"])
    max_log = int(manifest["policy"]["max_log_bytes"])

    gates: dict[str, dict[str, str]] = {
        g: {"verdict": "not_run", "evidence_status": "not_run"} for g in manifest["gates"]
    }
    artifacts: dict[str, Any] = {}
    refusal_grounds: list[str] = []
    stage_timings: dict[str, float] = {}

    executable_proof: dict[str, Any] = {
        "status": "not_run",
        "verdict": "not_run",
        "scope": "compiled sBPF bytes against source semantics and written rules; says nothing about Lean model or deployment",
        "proved_count": 0,
        "total_count": 0,
    }
    model_proof: dict[str, Any] = {
        "status": "not_run",
        "verdict": "not_run",
        "implies_program_equivalence": False,
        "scope": "hand-written Lean model only; says nothing about compiled sBPF bytes",
        "proved_count": 0,
        "total_count": 0,
    }
    runtime_replay: dict[str, Any] = {
        "status": "not_run",
        "verdict": "not_run",
        "passed_count": 0,
        "total_count": 0,
    }
    independent_review: dict[str, Any] = {
        "status": "not_run",
        "verdict": "not_run",
        "verification_mode": None,
        "runner_id": None,
        "note": "Requires separate independent verifier with distinct runner_id; worker never self-certifies.",
    }

    staging_root = Path(tempfile.mkdtemp(prefix=f"crust-factory-stage-{job_id}-"))
    work_tmp = Path(tempfile.mkdtemp(prefix=f"crust-factory-work-{job_id}-"))

    try:
        cur = journal.get_job(job_id)["state"]
        if cur == "IDEA":
            journal.append_transition(
                job_id, "SPECIFIED", runner_id=runner_id, scope="intake", artifact_hashes={}, lease=lease
            )
            journal.append_transition(
                job_id, "PLAN_REVIEWED", runner_id=runner_id, scope="plan", artifact_hashes={}, lease=lease
            )
            journal.append_transition(
                job_id, "BUILD_QUEUED", runner_id=runner_id, scope="queue", artifact_hashes={}, lease=lease
            )
        elif cur in ("blocked", "failed"):
            journal.append_transition(
                job_id, "BUILD_QUEUED", runner_id=runner_id, scope="retry", artifact_hashes={}, lease=lease
            )

        t0 = time.monotonic()
        src = manifest["source"]
        prog_src = (repo_root / src["program_path"]).resolve()
        spec_src = (repo_root / manifest["spec_path"]).resolve()
        if not prog_src.is_file():
            refusal_grounds.append(f"source program not found: {src['program_path']}")
        elif sha256_file(prog_src) != src["program_sha256"]:
            refusal_grounds.append(
                f"source program sha256 mismatch: expected {src['program_sha256']}, got {sha256_file(prog_src)}"
            )
        if not spec_src.is_file():
            refusal_grounds.append(f"spec file not found: {manifest['spec_path']}")
        elif sha256_file(spec_src) != manifest["spec_sha256"]:
            refusal_grounds.append(
                f"spec sha256 mismatch: expected {manifest['spec_sha256']}, got {sha256_file(spec_src)}"
            )

        lean_src: Path | None = None
        if manifest.get("lean_model"):
            lm = manifest["lean_model"]
            lean_src = (repo_root / lm["path"]).resolve()
            if not lean_src.is_file():
                refusal_grounds.append(f"lean model not found: {lm['path']}")
            elif sha256_file(lean_src) != lm["sha256"]:
                refusal_grounds.append(
                    f"lean model sha256 mismatch: expected {lm['sha256']}, got {sha256_file(lean_src)}"
                )

        fx_src: Path | None = None
        if manifest.get("fixtures"):
            fx = manifest["fixtures"]
            fx_src = (repo_root / fx["path"]).resolve()
            if not fx_src.is_file():
                refusal_grounds.append(f"fixtures file not found: {fx['path']}")
            elif sha256_file(fx_src) != fx["sha256"]:
                refusal_grounds.append(
                    f"fixtures sha256 mismatch: expected {fx['sha256']}, got {sha256_file(fx_src)}"
                )

        stage_timings["source_pinned"] = round(time.monotonic() - t0, 4)

        if refusal_grounds:
            gates["source_pinned"] = {"verdict": "refused", "evidence_status": "blocked"}
            journal.append_transition(
                job_id,
                "refused",
                runner_id=runner_id,
                scope="source_pinned",
                artifact_hashes={},
                note="; ".join(refusal_grounds),
                lease=lease,
            )
        else:
            gates["source_pinned"] = {"verdict": "passed", "evidence_status": "observed"}
            staged_prog = staging_root / prog_src.name
            staged_spec = staging_root / "SPEC.md"
            shutil.copy2(prog_src, staged_prog)
            shutil.copy2(spec_src, staged_spec)
            shutil.copy2(spec_src, out_dir / "SPEC.md")
            shutil.copy2(prog_src, artifacts_dir / prog_src.name)
            artifacts["source_crust"] = {
                "path": f"artifacts/{prog_src.name}",
                "bytes": prog_src.stat().st_size,
                "sha256": src["program_sha256"],
            }
            artifacts["spec_md"] = {
                "path": "SPEC.md",
                "bytes": spec_src.stat().st_size,
                "sha256": manifest["spec_sha256"],
            }

            staged_lean: Path | None = None
            if lean_src is not None:
                staged_lean = staging_root / lean_src.name
                shutil.copy2(lean_src, staged_lean)
                shutil.copy2(lean_src, artifacts_dir / lean_src.name)
                artifacts["lean_model_source"] = {
                    "path": f"artifacts/{lean_src.name}",
                    "bytes": lean_src.stat().st_size,
                    "sha256": manifest["lean_model"]["sha256"],
                }

            staged_fx: Path | None = None
            if fx_src is not None:
                staged_fx = staging_root / fx_src.name
                shutil.copy2(fx_src, staged_fx)
                shutil.copy2(fx_src, artifacts_dir / fx_src.name)
                artifacts["replay_fixtures"] = {
                    "path": f"artifacts/{fx_src.name}",
                    "bytes": fx_src.stat().st_size,
                    "sha256": manifest["fixtures"]["sha256"],
                }

            _make_tree_readonly(staging_root)

            build_tmp = work_tmp / "program_out"
            build_tmp.mkdir(parents=True, exist_ok=True)
            net_target = src.get("network_target", "both")
            prog_cmd = [
                sys.executable,
                str(repo_root / "crust"),
                "program",
                str(staged_prog),
                "--out-dir",
                str(build_tmp),
                "--network",
                net_target,
            ]
            prog_res = run_approved_tool(
                prog_cmd, cwd=repo_root, env=env, timeout_seconds=max_cpu, max_log_bytes=max_log
            )
            (logs_dir / "crust_program.stdout.log").write_text(prog_res.stdout, encoding="utf-8")
            (logs_dir / "crust_program.stderr.log").write_text(prog_res.stderr, encoding="utf-8")
            stage_timings["build_and_bytecode_check"] = prog_res.elapsed_seconds

            produced_names = sorted(p.name for p in build_tmp.iterdir())
            proof_files = [p for p in build_tmp.iterdir() if p.name.endswith(".proof.json")]
            if prog_res.timed_out:
                refusal_grounds.append(f"crust program timed out after {max_cpu}s")
                gates["bytecode_checked"] = {"verdict": "failed", "evidence_status": "blocked"}
                executable_proof["status"] = "blocked"
                executable_proof["verdict"] = "failed"
                journal.append_transition(
                    job_id, "failed", runner_id=runner_id, scope="build_timeout", artifact_hashes={}, lease=lease
                )
            elif not proof_files:
                refusal_grounds.append(f"crust program failed (rc={prog_res.returncode}) with no proof receipt")
                gates["bytecode_checked"] = {"verdict": "failed", "evidence_status": "blocked"}
                executable_proof["status"] = "blocked"
                executable_proof["verdict"] = "failed"
                journal.append_transition(
                    job_id, "failed", runner_id=runner_id, scope="build_failed", artifact_hashes={}, lease=lease
                )
            else:
                proof_path = proof_files[0]
                proof_doc = json.loads(proof_path.read_text(encoding="utf-8"))
                prog_name = proof_doc.get("program", staged_prog.stem)
                allowed_outputs = {f"{prog_name}.so", f"{prog_name}.idl.json", f"{prog_name}.proof.json"}
                unexpected = set(produced_names) - allowed_outputs
                if unexpected:
                    refusal_grounds.append(f"unexpected output filenames from build: {sorted(unexpected)}")

                normalized_proof = dict(proof_doc)
                normalized_proof.pop("seconds", None)
                dest_proof = artifacts_dir / f"{prog_name}.proof.json"
                dest_proof.write_text(canonical_pretty(proof_doc), encoding="utf-8")
                artifacts["proof_receipt"] = {
                    "path": f"artifacts/{prog_name}.proof.json",
                    "bytes": dest_proof.stat().st_size,
                    "sha256": sha256_file(dest_proof),
                    "normalized_sha256": sha256_json(normalized_proof),
                }

                rules = proof_doc.get("rules", [])
                proved_rules = sum(1 for r in rules if r.get("status") == "proved")
                bytes_proved = proof_doc.get("bytes", {}).get("status") == "proved"
                total_obligations = len(rules) + 1
                proved_obligations = proved_rules + (1 if bytes_proved else 0)

                if prog_res.returncode != 0 or proof_doc.get("status") != "proved" or unexpected:
                    broken_rules = [
                        f"{r.get('instruction')}: {r.get('rule')} ({r.get('status')})"
                        for r in rules
                        if r.get("status") != "proved"
                    ]
                    if broken_rules:
                        refusal_grounds.append("broken proof rules: " + "; ".join(broken_rules))
                    elif not unexpected:
                        refusal_grounds.append(f"crust program returned status={proof_doc.get('status')!r}, rc={prog_res.returncode}")
                    gates["bytecode_checked"] = {"verdict": "refused", "evidence_status": "blocked"}
                    executable_proof = {
                        "status": "blocked",
                        "verdict": "refused",
                        "schema": proof_doc.get("schema"),
                        "program": prog_name,
                        "network": proof_doc.get("network"),
                        "bytes_status": proof_doc.get("bytes", {}).get("status"),
                        "proved_count": proved_obligations,
                        "total_count": total_obligations,
                        "broken_rules": broken_rules,
                        "scope": "compiled sBPF bytes against source semantics and written rules; says nothing about Lean model or deployment",
                    }
                    journal.append_transition(
                        job_id,
                        "refused",
                        runner_id=runner_id,
                        scope="bytecode_checked",
                        artifact_hashes={"proof_receipt": artifacts["proof_receipt"]["normalized_sha256"]},
                        note="; ".join(refusal_grounds),
                        lease=lease,
                    )
                else:
                    so_src = build_tmp / f"{prog_name}.so"
                    idl_src = build_tmp / f"{prog_name}.idl.json"
                    so_dest = artifacts_dir / f"{prog_name}.so"
                    idl_dest = artifacts_dir / f"{prog_name}.idl.json"
                    shutil.copy2(so_src, so_dest)
                    shutil.copy2(idl_src, idl_dest)

                    artifacts["program_so"] = {
                        "path": f"artifacts/{prog_name}.so",
                        "bytes": so_dest.stat().st_size,
                        "sha256": sha256_file(so_dest),
                    }
                    artifacts["idl_json"] = {
                        "path": f"artifacts/{prog_name}.idl.json",
                        "bytes": idl_dest.stat().st_size,
                        "sha256": sha256_file(idl_dest),
                    }

                    if "client" in manifest["deliverables"]:
                        client_dir = artifacts_dir / "client"
                        cg_cmd = [
                            sys.executable,
                            str(repo_root / "crust"),
                            "client-gen",
                            str(idl_dest),
                            "--out-dir",
                            str(client_dir),
                            "--force",
                        ]
                        cg_res = run_approved_tool(
                            cg_cmd, cwd=repo_root, env=env, timeout_seconds=max_cpu, max_log_bytes=max_log
                        )
                        (logs_dir / "crust_client_gen.stdout.log").write_text(cg_res.stdout, encoding="utf-8")
                        (logs_dir / "crust_client_gen.stderr.log").write_text(cg_res.stderr, encoding="utf-8")
                        stage_timings["client_gen"] = cg_res.elapsed_seconds
                        if cg_res.returncode == 0:
                            for rel_client in ("rust/src/lib.rs", "cpi/src/lib.rs", "ts/client.ts", "abi.json"):
                                cp = client_dir / rel_client
                                if cp.is_file():
                                    key = "client_" + rel_client.replace("/", "_").replace(".", "_")
                                    artifacts[key] = {
                                        "path": f"artifacts/client/{rel_client}",
                                        "bytes": cp.stat().st_size,
                                        "sha256": sha256_file(cp),
                                    }

                    executable_proof = {
                        "status": "kernel_checked",
                        "verdict": "passed",
                        "schema": proof_doc.get("schema"),
                        "program": prog_name,
                        "network": proof_doc.get("network"),
                        "elf_sha256": proof_doc.get("elf_sha256"),
                        "elf_bytes": proof_doc.get("elf_bytes"),
                        "compiler_sha256": proof_doc.get("toolchain", {}).get("compiler_sha256"),
                        "z3_version": proof_doc.get("toolchain", {}).get("z3"),
                        "bytes_status": proof_doc.get("bytes", {}).get("status"),
                        "paths": proof_doc.get("bytes", {}).get("paths"),
                        "queries": proof_doc.get("bytes", {}).get("queries"),
                        "proved_count": proved_obligations,
                        "total_count": total_obligations,
                        "scope": "compiled sBPF bytes against source semantics and written rules; says nothing about Lean model or deployment",
                    }
                    gates["bytecode_checked"] = {"verdict": "passed", "evidence_status": "kernel_checked"}

                    journal.append_transition(
                        job_id,
                        "BUILT",
                        runner_id=runner_id,
                        scope="build",
                        artifact_hashes={
                            "program_so": artifacts["program_so"]["sha256"],
                            "idl_json": artifacts["idl_json"]["sha256"],
                        },
                        lease=lease,
                    )

                    model_ok = True
                    if "model_checked" in gates:
                        if staged_lean is None or manifest.get("lean_model") is None:
                            gates["model_checked"] = {"verdict": "unsupported", "evidence_status": "unsupported"}
                            model_ok = False
                            refusal_grounds.append("model_checked gate requested without lean_model pin")
                        else:
                            t_lm = time.monotonic()
                            lm = manifest["lean_model"]
                            lm_res = run_lean_model_check(
                                staged_lean,
                                lm["theorems"],
                                lm["allowed_axioms"],
                                env=env,
                                timeout_seconds=max_cpu,
                                max_log_bytes=max_log,
                            )
                            stage_timings["model_checked"] = round(time.monotonic() - t_lm, 4)
                            (logs_dir / "lean_model.stdout.log").write_text(lm_res.pop("stdout", ""), encoding="utf-8")
                            (logs_dir / "lean_model.stderr.log").write_text(lm_res.pop("stderr", ""), encoding="utf-8")
                            model_proof = lm_res
                            gates["model_checked"] = {
                                "verdict": lm_res["verdict"],
                                "evidence_status": lm_res["status"],
                            }
                            mp_dest = artifacts_dir / "model_proof.json"
                            mp_dest.write_text(canonical_pretty(model_proof), encoding="utf-8")
                            artifacts["model_proof"] = {
                                "path": "artifacts/model_proof.json",
                                "bytes": mp_dest.stat().st_size,
                                "sha256": sha256_file(mp_dest),
                            }
                            if lm_res["verdict"] != "passed":
                                model_ok = False
                                refusal_grounds.append(f"model_checked failed: {lm_res.get('reason')}")

                    if not model_ok:
                        journal.append_transition(
                            job_id,
                            "refused",
                            runner_id=runner_id,
                            scope="model_checked",
                            artifact_hashes={"program_so": artifacts["program_so"]["sha256"]},
                            note="; ".join(refusal_grounds),
                            lease=lease,
                        )
                    else:
                        journal.append_transition(
                            job_id,
                            "CHECKED",
                            runner_id=runner_id,
                            scope="proof_gates",
                            artifact_hashes={
                                "program_so": artifacts["program_so"]["sha256"],
                                "proof_normalized": artifacts["proof_receipt"]["normalized_sha256"],
                            },
                            lease=lease,
                        )

                        if "reference_replayed" in gates:
                            if staged_fx is None:
                                gates["reference_replayed"] = {"verdict": "unsupported", "evidence_status": "unsupported"}
                                refusal_grounds.append("reference_replayed gate requested without fixtures pin")
                                journal.append_transition(
                                    job_id, "unsupported", runner_id=runner_id, scope="replay", artifact_hashes={}, lease=lease
                                )
                            else:
                                t_rp = time.monotonic()
                                rp_res = run_litesvm_replay(
                                    repo_root=repo_root,
                                    elf_path=so_dest,
                                    idl_path=idl_dest,
                                    fixtures_path=staged_fx,
                                    program_name=prog_name,
                                )
                                stage_timings["reference_replayed"] = round(time.monotonic() - t_rp, 4)
                                runtime_replay = rp_res
                                gates["reference_replayed"] = {
                                    "verdict": rp_res["verdict"],
                                    "evidence_status": rp_res["status"],
                                }
                                rp_dest = artifacts_dir / "runtime_replay.json"
                                rp_dest.write_text(canonical_pretty(runtime_replay), encoding="utf-8")
                                artifacts["runtime_replay"] = {
                                    "path": "artifacts/runtime_replay.json",
                                    "bytes": rp_dest.stat().st_size,
                                    "sha256": sha256_file(rp_dest),
                                }
                                if rp_res["verdict"] != "passed":
                                    refusal_grounds.append(f"reference_replayed failed: {rp_res.get('reason')}")
                                    journal.append_transition(
                                        job_id,
                                        "failed",
                                        runner_id=runner_id,
                                        scope="reference_replayed",
                                        artifact_hashes={"runtime_replay": artifacts["runtime_replay"]["sha256"]},
                                        note="; ".join(refusal_grounds),
                                        lease=lease,
                                    )
                                else:
                                    journal.append_transition(
                                        job_id,
                                        "REFERENCE_REPLAYED",
                                        runner_id=runner_id,
                                        scope="reference_replayed",
                                        artifact_hashes={
                                            "program_so": artifacts["program_so"]["sha256"],
                                            "replay_digest": rp_res["replay_digest"],
                                        },
                                        lease=lease,
                                    )

        job_row = journal.get_job(job_id)
        final_state = job_row["state"]
        chain_head = job_row["event_chain_head"]
        all_gates_passed = all(g["verdict"] == "passed" for g in gates.values()) and not refusal_grounds

        deterministic_artifacts: dict[str, Any] = {}
        for k, v in artifacts.items():
            if k == "proof_receipt":
                deterministic_artifacts[k] = {
                    "path": v["path"],
                    "sha256": v["normalized_sha256"],
                }
            else:
                deterministic_artifacts[k] = v

        prog_stem = Path(manifest["source"]["program_path"]).stem
        passport: dict[str, Any] = {
            "schema": "crust/factory-passport/v1",
            "evidence_vocabulary_schema": "crust/lean-client-evidence/v1",
            "job_id": job_id,
            "job_sha256": job_sha,
            "policy_sha256": policy_sha,
            "state": final_state,
            "release_candidate": bool(all_gates_passed and final_state in ("RELEASE_CANDIDATE", "OWNER_RELEASE_REVIEW")),
            "source": manifest["source"],
            "spec_sha256": manifest["spec_sha256"],
            "artifacts": deterministic_artifacts,
            "gates": gates,
            "executable_proof": executable_proof,
            "model_proof": model_proof,
            "runtime_replay": runtime_replay,
            "independent_review": independent_review,
            "human_approval": None,
            "event_chain_head_sha256": chain_head,
            "refusal_grounds": refusal_grounds,
            "verification_commands": [
                "python3 research/software-factory/cli.py verify <bundle_dir>/receipt.json --repo-root .",
                f"python3 crust program {manifest['source']['program_path']} --receipt <bundle_dir>/artifacts/{prog_stem}.proof.json",
                "python3 -m verify.evidence_set check examples/evidence-set/agent_budget.json",
            ],
            "limits": [
                "Executable Z3 proof checks compiled sBPF instructions against source semantics and written rules only; it is not a human security audit.",
                "Hand-written Lean 4 model theorems prove properties of the model only and do not imply equivalence to the compiled sBPF binary.",
                "LiteSVM local replay runs offline with sigverify=False and does not prove consensus, whole-bank parity, or live Devnet/Mainnet state.",
                "Offline byte verification alone is not proof replay; independent review requires a distinct runner physically re-running all checkers.",
                "Mainnet and Devnet deployment, transaction signing, and fund transfers remain disabled and require explicit human owner authority.",
            ],
            "content_sha256": "",
            "environment_evidence": {
                "runner_id": runner_id,
                "platform": platform.system(),
                "machine": platform.machine(),
                "python_version": platform.python_version(),
                "wall_seconds": round(time.monotonic() - start_wall, 4),
                "stage_timings_seconds": stage_timings,
                "network_mode": "off",
                "reused_existing_registration": existed,
            },
        }
        passport["content_sha256"] = compute_passport_content_sha256(passport)
        validate_passport(passport)

        (out_dir / "receipt.json").write_text(canonical_pretty(passport), encoding="utf-8")
        (out_dir / "RESULT.md").write_text(render_result_md(passport), encoding="utf-8")

        sum_paths = ["factory.json", "receipt.json", "RESULT.md"] + [
            v["path"] for v in artifacts.values() if isinstance(v, dict) and "path" in v
        ]
        (out_dir / "SHA256SUMS").write_text(_collect_sha256sums(out_dir, sum_paths), encoding="utf-8")

        return passport
    finally:
        journal.release_lease(lease)
        _make_tree_writable(staging_root)
        shutil.rmtree(staging_root, ignore_errors=True)
        shutil.rmtree(work_tmp, ignore_errors=True)
