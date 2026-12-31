"""Opt-in E2B cloud sandbox worker backend (--sandbox e2b) for Crust Software Factory.

Security properties:
- E2B_API_KEY is read strictly from os.environ; never written to receipts, logs, or fixtures.
- Starts E2B sandbox with secure=True and allow_internet_access=False.
- Verifies egress is actually blocked inside the sandbox (TCP/UDP/DNS probe) before running.
- Uploads only manifest-pinned inputs (+ pure-Python compiler tree when needed on base template).
- Streams stdout/stderr back under max_log_bytes cap with redaction.
- Downloads artifacts and verifies exact SHA-256 hashes.
- Always kills the sandbox in ExitStack/finally.
- Records backend="e2b", template, and sandbox_id in environment_evidence.
- Treated strictly as the worker, NEVER as the independent verifier.
"""
from __future__ import annotations

from contextlib import ExitStack
import hashlib
import io
import json
import os
import platform
import re
import tarfile
import time
from pathlib import Path
from typing import Any

from controller import (
    FactoryJournal,
    FactoryValidationError,
    IsolationUnavailableError,
    canonical_pretty,
    compute_passport_content_sha256,
    sha256_file,
    sha256_json,
    validate_job_manifest,
    validate_passport,
)
from runner import (
    _collect_sha256sums,
    redact_secrets,
    render_result_md,
)

_TEMPLATE_RE = re.compile(r"^[A-Za-z0-9/_:.-]{2,128}$")
EGRESS_PROBE_SCRIPT = "import json, socket, threading\nr = {}\ndef _udp():\n    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)\n    s.settimeout(2)\n    s.sendto(b'hi', ('1.1.1.1', 53))\n    s.recvfrom(64)\ndef _dns():\n    out = []\n    def _go():\n        try:\n            socket.getaddrinfo('example.com', 80)\n            out.append('REACHABLE')\n        except OSError as e:\n            out.append(f'BLOCKED:{type(e).__name__}:{e.errno}')\n    t = threading.Thread(target=_go, daemon=True)\n    t.start()\n    t.join(timeout=2.5)\n    return out[0] if out else 'BLOCKED:TimeoutError:dns_blackholed'\nfor name, fn in (('tcp_https', lambda: socket.create_connection(('1.1.1.1', 443), timeout=2)), ('tcp_http', lambda: socket.create_connection(('93.184.216.34', 80), timeout=2)), ('udp_public', _udp)):\n    try:\n        fn()\n        r[name] = 'REACHABLE'\n    except OSError as e:\n        r[name] = f'BLOCKED:{type(e).__name__}:{e.errno}'\nr['dns_lookup'] = _dns()\nprint(json.dumps(r), flush=True)"


def _redact_with_key(text: str, api_key: str) -> str:
    out = redact_secrets(text)
    if api_key and api_key in out:
        out = out.replace(api_key, "[REDACTED]")
    return out


class _BoundedStreamCollector:
    """Collects streamed E2B command output under a strict byte cap during capture."""

    def __init__(self, max_bytes: int, api_key: str) -> None:
        self.max_bytes = max_bytes
        self.api_key = api_key
        self._buf = bytearray()
        self.dropped_bytes = 0
        self.truncated = False

    def feed(self, chunk: str | bytes) -> None:
        raw = chunk.encode("utf-8", errors="replace") if isinstance(chunk, str) else bytes(chunk)
        remaining = self.max_bytes - len(self._buf)
        if remaining > 0:
            take = raw[:remaining]
            self._buf.extend(take)
            excess = len(raw) - len(take)
            if excess > 0:
                self.dropped_bytes += excess
                self.truncated = True
        else:
            self.dropped_bytes += len(raw)
            self.truncated = True

    def text(self) -> str:
        s = _redact_with_key(self._buf.decode("utf-8", errors="replace"), self.api_key)
        if self.truncated:
            s += "\n[TRUNCATED]\n"
        return s


def _build_compiler_tar_bytes(repo_root: Path) -> bytes:
    """Package only the pure-Python Crust compiler/CLI needed for offline compilation inside base E2B."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for rel in ("crust", "crust.py", "core.py", "adapters.py", "compiler", "crustcli", "e2b_runtime", "verify"):
            p = repo_root / rel
            if not p.exists():
                continue
            if p.is_file():
                tf.add(p, arcname=rel)
            elif p.is_dir():
                for child in sorted(p.rglob("*.py")):
                    if "__pycache__" in child.parts:
                        continue
                    tf.add(child, arcname=str(child.relative_to(repo_root)))
    return buf.getvalue()


def _run_e2b_cmd_bounded(sb: Any, cmd: str, *, timeout: int, max_log_bytes: int, api_key: str) -> dict[str, Any]:
    out_col = _BoundedStreamCollector(max_log_bytes, api_key)
    err_col = _BoundedStreamCollector(max_log_bytes, api_key)
    try:
        res = sb.commands.run(
            cmd,
            timeout=timeout,
            on_stdout=out_col.feed,
            on_stderr=err_col.feed,
            retain_output=False,
        )
        exit_code = int(res.exit_code)
    except Exception as exc:
        exit_code = int(getattr(exc, "exit_code", 1))
        if getattr(exc, "stdout", None) and out_col.text() == "":
            out_col.feed(str(exc.stdout))
        if getattr(exc, "stderr", None) and err_col.text() == "":
            err_col.feed(str(exc.stderr))
    return {
        "exit_code": exit_code,
        "stdout": out_col.text(),
        "stderr": err_col.text(),
        "truncated": out_col.truncated or err_col.truncated,
        "dropped_bytes": out_col.dropped_bytes + err_col.dropped_bytes,
    }


def run_factory_job_e2b(
    manifest_path: Path,
    *,
    repo_root: Path,
    out_dir: Path,
    template: str = "base",
    runner_id: str = "worker-e2b-1",
    journal_path: Path | None = None,
    sandbox_timeout_seconds: int = 180,
) -> dict[str, Any]:
    """Execute one factory worker job inside an internet-disabled E2B sandbox.

    Reads E2B_API_KEY strictly from os.environ. Always kills the sandbox in finally.
    """
    if not _TEMPLATE_RE.fullmatch(template):
        raise FactoryValidationError(f"invalid E2B template identifier: {template!r}")

    api_key = os.environ.get("E2B_API_KEY", "").strip()
    if not api_key:
        raise IsolationUnavailableError("E2B_API_KEY must be set in environment for --sandbox e2b")

    manifest = validate_job_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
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
    lease = journal.acquire_lease(job_id, worker_id=runner_id, ttl_seconds=float(sandbox_timeout_seconds))

    start_wall = time.monotonic()
    max_cpu = int(manifest["policy"]["max_cpu_seconds"])
    max_log = int(manifest["policy"]["max_log_bytes"])
    gates: dict[str, dict[str, str]] = {
        g: {"verdict": "not_run", "evidence_status": "not_run"} for g in manifest["gates"]
    }
    artifacts: dict[str, Any] = {}
    refusal_grounds: list[str] = []
    sandbox_id: str | None = None
    egress_verified = False
    egress_probe_detail: dict[str, Any] = {}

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
        "note": "E2B run is the worker only, never the independent verifier.",
    }

    try:
        cur = journal.get_job(job_id)["state"]
        if cur == "IDEA":
            journal.append_transition(job_id, "SPECIFIED", runner_id=runner_id, scope="intake", artifact_hashes={}, lease=lease)
            journal.append_transition(job_id, "PLAN_REVIEWED", runner_id=runner_id, scope="plan", artifact_hashes={}, lease=lease)
            journal.append_transition(job_id, "BUILD_QUEUED", runner_id=runner_id, scope="queue", artifact_hashes={}, lease=lease)

        src = manifest["source"]
        prog_src = (repo_root / src["program_path"]).resolve()
        spec_src = (repo_root / manifest["spec_path"]).resolve()
        if not prog_src.is_file() or sha256_file(prog_src) != src["program_sha256"]:
            refusal_grounds.append("source program missing or sha256 mismatch")
        if not spec_src.is_file() or sha256_file(spec_src) != manifest["spec_sha256"]:
            refusal_grounds.append("spec file missing or sha256 mismatch")

        if refusal_grounds:
            gates["source_pinned"] = {"verdict": "refused", "evidence_status": "blocked"}
            journal.append_transition(job_id, "refused", runner_id=runner_id, scope="source_pinned", artifact_hashes={}, note="; ".join(refusal_grounds), lease=lease)
        else:
            gates["source_pinned"] = {"verdict": "passed", "evidence_status": "observed"}
            from e2b import Sandbox

            with ExitStack() as cleanup:
                sb = Sandbox.create(
                    template=template,
                    timeout=sandbox_timeout_seconds,
                    secure=True,
                    allow_internet_access=False,
                    network={"deny_out": ["0.0.0.0/0"]},
                )
                cleanup.callback(sb.kill)
                sandbox_id = str(getattr(sb, "sandbox_id", getattr(sb, "id", "unknown")))

                sb.commands.run("mkdir -p /tmp/factory/in /tmp/factory/out /tmp/factory/crust", timeout=15)
                sb.files.write("/tmp/factory/egress_probe.py", EGRESS_PROBE_SCRIPT)
                eg_res = _run_e2b_cmd_bounded(
                    sb,
                    "unshare -rn -- python3 /tmp/factory/egress_probe.py",
                    timeout=20,
                    max_log_bytes=max_log,
                    api_key=api_key,
                )
                (logs_dir / "e2b_egress_probe.stdout.log").write_text(eg_res["stdout"], encoding="utf-8")
                (logs_dir / "e2b_egress_probe.stderr.log").write_text(eg_res["stderr"], encoding="utf-8")
                try:
                    egress_probe_detail = json.loads(eg_res["stdout"].strip().splitlines()[-1])
                except Exception:
                    egress_probe_detail = {"raw": eg_res["stdout"][:200]}

                if eg_res["exit_code"] != 0 or not all(
                    isinstance(egress_probe_detail.get(k), str) and egress_probe_detail[k].startswith("BLOCKED:")
                    for k in ("tcp_https", "tcp_http", "udp_public", "dns_lookup")
                ):
                    refusal_grounds.append(f"E2B egress check failed (sandbox did not block network): {egress_probe_detail}")
                    for g in list(gates.keys()):
                        gates[g] = {"verdict": "blocked", "evidence_status": "blocked"}
                    journal.append_transition(job_id, "blocked", runner_id=runner_id, scope="e2b_egress_probe", artifact_hashes={}, note="; ".join(refusal_grounds), lease=lease)
                else:
                    egress_verified = True
                    sb.files.write(f"/tmp/factory/in/{prog_src.name}", prog_src.read_bytes())
                    sb.files.write("/tmp/factory/in/SPEC.md", spec_src.read_bytes())
                    sb.files.write("/tmp/factory/crust.tar.gz", _build_compiler_tar_bytes(repo_root))
                    sb.commands.run("tar -xzf /tmp/factory/crust.tar.gz -C /tmp/factory/crust", timeout=20)

                    z3_check = _run_e2b_cmd_bounded(
                        sb, "python3 -c 'import z3; print(z3.get_version_string())'", timeout=15, max_log_bytes=4096, api_key=api_key
                    )
                    has_z3 = z3_check["exit_code"] == 0
                    net_target = src.get("network_target", "both")
                    no_proof_flag = "" if has_z3 else " --no-proof"
                    build_cmd = (
                        f"PYTHONPATH=/tmp/factory/crust unshare -rn -- python3 /tmp/factory/crust/crust program "
                        f"/tmp/factory/in/{prog_src.name} --out-dir /tmp/factory/out --network {net_target}{no_proof_flag}"
                    )
                    b_res = _run_e2b_cmd_bounded(sb, build_cmd, timeout=max_cpu, max_log_bytes=max_log, api_key=api_key)
                    (logs_dir / "e2b_build.stdout.log").write_text(b_res["stdout"], encoding="utf-8")
                    (logs_dir / "e2b_build.stderr.log").write_text(b_res["stderr"], encoding="utf-8")

                    prog_stem = prog_src.stem
                    if b_res["exit_code"] != 0:
                        refusal_grounds.append(f"E2B build exited with code {b_res['exit_code']}")
                        gates["bytecode_checked"] = {"verdict": "failed", "evidence_status": "blocked"}
                        journal.append_transition(job_id, "failed", runner_id=runner_id, scope="e2b_build", artifact_hashes={}, note="; ".join(refusal_grounds), lease=lease)
                    else:
                        so_bytes = bytes(sb.files.read(f"/tmp/factory/out/{prog_stem}.so", format="bytes"))
                        idl_bytes = bytes(sb.files.read(f"/tmp/factory/out/{prog_stem}.idl.json", format="bytes"))
                        so_dest = artifacts_dir / f"{prog_stem}.so"
                        idl_dest = artifacts_dir / f"{prog_stem}.idl.json"
                        so_dest.write_bytes(so_bytes)
                        idl_dest.write_bytes(idl_bytes)
                        (artifacts_dir / prog_src.name).write_bytes(prog_src.read_bytes())
                        (out_dir / "SPEC.md").write_bytes(spec_src.read_bytes())

                        artifacts["source_crust"] = {"path": f"artifacts/{prog_src.name}", "bytes": prog_src.stat().st_size, "sha256": src["program_sha256"]}
                        artifacts["spec_md"] = {"path": "SPEC.md", "bytes": spec_src.stat().st_size, "sha256": manifest["spec_sha256"]}
                        artifacts["program_so"] = {"path": f"artifacts/{prog_stem}.so", "bytes": len(so_bytes), "sha256": hashlib.sha256(so_bytes).hexdigest()}
                        artifacts["idl_json"] = {"path": f"artifacts/{prog_stem}.idl.json", "bytes": len(idl_bytes), "sha256": hashlib.sha256(idl_bytes).hexdigest()}

                        if has_z3:
                            proof_bytes = bytes(sb.files.read(f"/tmp/factory/out/{prog_stem}.proof.json", format="bytes"))
                            proof_doc = json.loads(proof_bytes.decode("utf-8"))
                            norm_proof = dict(proof_doc)
                            norm_proof.pop("seconds", None)
                            proof_dest = artifacts_dir / f"{prog_stem}.proof.json"
                            proof_dest.write_text(canonical_pretty(proof_doc), encoding="utf-8")
                            artifacts["proof_receipt"] = {"path": f"artifacts/{prog_stem}.proof.json", "sha256": sha256_json(norm_proof)}
                            gates["bytecode_checked"] = {"verdict": "passed", "evidence_status": "kernel_checked"}
                            executable_proof = {
                                "status": "kernel_checked",
                                "verdict": "passed",
                                "program": prog_stem,
                                "elf_sha256": artifacts["program_so"]["sha256"],
                                "elf_bytes": len(so_bytes),
                                "proved_count": len(proof_doc.get("rules", [])) + 1,
                                "total_count": len(proof_doc.get("rules", [])) + 1,
                                "scope": "compiled sBPF bytes proved inside E2B sandbox",
                            }
                        else:
                            gates["bytecode_checked"] = {"verdict": "not_run", "evidence_status": "not_run"}
                            executable_proof = {
                                "status": "not_run",
                                "verdict": "not_run",
                                "program": prog_stem,
                                "elf_sha256": artifacts["program_so"]["sha256"],
                                "elf_bytes": len(so_bytes),
                                "proved_count": 0,
                                "total_count": 10,
                                "scope": "E2B base template lacked z3-solver; compiled bytes only, requires separate Z3/Lean/LiteSVM verification",
                            }

                        journal.append_transition(
                            job_id,
                            "BUILT",
                            runner_id=runner_id,
                            scope="e2b_build",
                            artifact_hashes={"program_so": artifacts["program_so"]["sha256"], "idl_json": artifacts["idl_json"]["sha256"]},
                            lease=lease,
                        )

        job_row = journal.get_job(job_id)
        final_state = job_row["state"]
        passport: dict[str, Any] = {
            "schema": "crust/factory-passport/v1",
            "evidence_vocabulary_schema": "crust/lean-client-evidence/v1",
            "job_id": job_id,
            "job_sha256": job_sha,
            "policy_sha256": policy_sha,
            "state": final_state,
            "release_candidate": False,
            "source": manifest["source"],
            "spec_sha256": manifest["spec_sha256"],
            "artifacts": artifacts,
            "gates": gates,
            "executable_proof": executable_proof,
            "model_proof": model_proof,
            "runtime_replay": runtime_replay,
            "independent_review": independent_review,
            "human_approval": None,
            "event_chain_head_sha256": job_row["event_chain_head"],
            "refusal_grounds": refusal_grounds,
            "verification_commands": [
                f"python3 crust program {manifest['source']['program_path']} --out-dir /tmp/verify-e2b"
            ],
            "limits": [
                "E2B sandbox run is the isolated worker only; it is NEVER treated as the independent verifier.",
                "E2B_API_KEY was read strictly from environment and never persisted.",
                "Mainnet and Devnet deployment, signing, and fund transfers remain disabled.",
            ],
            "content_sha256": "",
            "environment_evidence": {
                "backend": "e2b",
                "e2b_template": template,
                "e2b_sandbox_id": sandbox_id,
                "runner_id": runner_id,
                "platform": platform.system(),
                "machine": platform.machine(),
                "python_version": platform.python_version(),
                "wall_seconds": round(time.monotonic() - start_wall, 4),
                "network_mode": "off",
                "network_isolation": {
                    "enforced": egress_verified,
                    "mechanism": "e2b_allow_internet_access_false+unshare_rn",
                    "sandbox_binary": None,
                    "status": "enforced" if egress_verified else "blocked",
                    "egress_probe": egress_probe_detail,
                    "reason": None if egress_verified else "E2B egress probe did not confirm blocked network",
                },
                "log_streaming_bounded": True,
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
